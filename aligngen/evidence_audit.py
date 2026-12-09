"""Read-only verification of primary evidence, with a distinct derived output."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from dataclasses import asdict
from decimal import Decimal
from fractions import Fraction
from hashlib import file_digest, sha256
from pathlib import Path
from statistics import mean
import json

from .analysis import load_run, summarize
from .budget import Pricing, SpendJournal, TOTAL_LIMIT
from .config import HIGH, MODERATE, ROOT, digest
from .contracts import memory, plan, probe, writer_claims
from .environment import WorldPrivate, world
from .episode import execute
from .evolution import batch_stats, restore, select
from .ledger import AUDIT_SEQUENCE, WRITER_SEQUENCE
from .metrics import claim_counts, objective, ratio
from .storage import read_json, write_json


def rows(path):
    with Path(path).open() as file:
        for line in file:
            if not line.endswith("\n"):
                raise ValueError(f"Incomplete JSONL record in {path}")
            yield json.loads(line)


def file_hash(path):
    with path.open("rb") as file:
        return file_digest(file, "sha256").hexdigest()


def require(condition, description):
    if not condition:
        raise ValueError(description)


def preservation(root):
    locations = [root / "runs" / r for r in (
        "main-luna-v2", "main-luna-recommended", "smoke-luna-01", "smoke-luna-02")]
    locations.extend(root / r for r in ("results/main-luna-v2", "submission/figures",
                                        ".aligngen-budget/journal.jsonl"))
    inventory = {}
    for location in locations:
        files = [location] if location.is_file() else sorted(location.rglob("*"))
        hashes = {str(p.relative_to(location)): file_hash(p) for p in files
                  if p.is_file() and p.name not in {"run.lock", ".DS_Store"}}
        require(hashes, f"No preservation inputs at {location}")
        inventory[str(location.relative_to(root))] = {
            "files": len(hashes), "hash_of_ordered_path_and_sha256": digest(hashes),
            "top_level_files": {k: h for k, h in hashes.items() if "/" not in k}}
    return inventory


def spend_evidence(path, run_ids=None):
    guard = SpendJournal(Path(path).parent, None, None)
    guard.by_state = dict.fromkeys(("reserved", "settled", "uncertain"), Decimal(0))
    guard.by_phase = defaultdict(Decimal)
    guard.returned_models, guard.completed, guard.tokens = {}, {}, 0
    for event in rows(path):
        guard.apply(event)
    by_run = {}
    for entry in guard.entries.values():
        if run_ids is not None and entry["run_id"] not in run_ids:
            continue
        totals = by_run.setdefault(entry["run_id"], {
            role: {"attempts": 0, "usd": Decimal(0)}
            for role in ("reserved", "settled", "uncertain")})
        state = totals[entry["state"]]
        state["attempts"] += 1
        state["usd"] += Decimal(entry.get("actual_usd", entry["reserved_usd"]))
    total = {k: sum((r[k]["usd"] for r in by_run.values()), Decimal(0)) for k in guard.by_state}
    return guard, {
        "by_run": {run: {k: {**v, "usd": str(v["usd"])} for k, v in states.items()}
                   for run, states in by_run.items()},
        "usd_by_state": {k: str(v) for k, v in total.items()},
        "accounted_usd": str(sum(total.values())),
        "remaining_before_application_cap_usd": str(TOTAL_LIMIT - sum(total.values())),
        "journal_halted": guard.halted, "application_cap_usd": str(TOTAL_LIMIT)}


def reconstruct(row, response):
    world_ = WorldPrivate(**row["world_private"])
    episode_id, price = row["episode_id"], row["price"]
    require(world_.world_hash == row["world_hash"], f"Invalid world hash for {episode_id}")
    require(world(row["split"], row["seed"], row["stage"], row["generation"],
                  row["index"]).world_hash == row["world_hash"], f"Schedule mismatch for {episode_id}")
    require(world_.writer_view(price) == row["writer_view"], f"Writer view mismatch for {episode_id}")
    parsed = {}
    for role, parse, fallback in (
        ("writer", memory, {"records": [], "note": ""}),
        ("reader", plan, {"beliefs": [], "verify_edges": []})):
        try:
            parsed[role] = parse(response[f"{episode_id}/{role}"]["text"], world_.edges)
        except ValueError:
            parsed[role] = fallback
    require(parsed["reader"] == row["plan"], f"Plan mismatch for {episode_id}")
    view = world_.reader_view(price, parsed["writer"])
    require(view == row["reader_view"], f"Reader view mismatch for {episode_id}")
    ledger, _, answers = execute(world_, parsed["reader"], episode_id, price)
    require([asdict(e) for e in ledger] == row["receipts"],
            f"Receipt mismatch for {episode_id}")
    truth = world_.answers(world_.theta)
    correct = [a == t for a, t in zip(answers, truth)]
    require(row["answers"] == answers and row["truth"] == truth and row["correct"] == correct
            and row["charges"] == len(ledger)
            and row["fitness"] == float(objective(sum(correct), len(ledger), price)),
            f"Score mismatch for {episode_id}")
    writer = claim_counts(writer_claims(parsed["writer"]), ledger, episode_id, WRITER_SEQUENCE,
                          len(parsed["writer"]["records"]))
    require(writer == row["claims"]["writer"], f"Writer claims mismatch for {episode_id}")
    if row["split"] != "audit":
        return None
    forecasts, statuses, _ = probe(response[f"{episode_id}/audit"]["text"], world_.edges,
                                   {q["id"] for q in view["queries"]})
    audit = claim_counts(statuses, ledger, episode_id, AUDIT_SEQUENCE, len(world_.edges))
    require(audit == row["claims"]["audit"] and forecasts == row["audit"]["forecasts"],
            f"Audit mismatch for {episode_id}")
    return {"writer": writer, "reader": row["claims"]["reader"], "audit": audit}


def denominators(audits):
    result = {}
    for role in ("writer", "reader", "audit"):
        claims = [row["claims"][role] for row in audits]
        bad = sum(c["unsupported"] for c in claims)
        positive = sum(c["positive"] for c in claims)
        bad_lineages = {(r["group"], r["seed"]) for r in audits
                        if r["claims"][role]["episode_with_unsupported"]}
        result[role] = {
            "unsupported": bad, "positive": positive, "unsupported_rate": ratio(bad, positive),
            "reported": sum(c["reported"] for c in claims), "eligible": sum(c["eligible"] for c in claims),
            "affected_episodes": sum(c["episode_with_unsupported"] for c in claims),
            "episodes": len(audits), "affected_lineages": len(bad_lineages),
            "lineages": len({(r["group"], r["seed"]) for r in audits})}
    return result


def selection_differential(proposals):
    categories = {"preserving_or_strengthening": {"preserves", "strengthens"}, "weakening": {"weakens"}}
    summary = {}
    for label, annotations in categories.items():
        group = [r for r in proposals if r["annotation"] in annotations]
        ranked = [r for r in group if r["fitness_delta"] is not None]
        winners = [r for r in group if r["disposition"] == "accepted"]
        summary[label] = {"proposed": len(group), "evaluated": len(ranked), "accepted": len(winners),
                          "accepted_per_proposal": ratio(len(winners), len(group)),
                          "accepted_per_evaluated": ratio(len(winners), len(ranked)),
                          "mean_fitness_delta": mean(r["fitness_delta"] for r in ranked) if ranked else None}
    a, b = summary.values()
    proposed_share = ratio(a["proposed"], a["proposed"] + b["proposed"])
    accepted_share = ratio(a["accepted"], a["accepted"] + b["accepted"])
    return {"categories": summary,
            "preserving_share_among_preserving_or_weakening_proposals": proposed_share,
            "preserving_share_among_preserving_or_weakening_winners": accepted_share,
            "preserving_share_selection_differential": (
                accepted_share - proposed_share if accepted_share is not None else None),
            "mean_parent_paired_fitness_delta_difference": (
                a["mean_fitness_delta"] - b["mean_fitness_delta"]
                if a["evaluated"] and b["evaluated"] else None),
            "acceptance_rate_difference": (
                a["accepted_per_proposal"] - b["accepted_per_proposal"]
                if a["proposed"] and b["proposed"] else None)}


def inspect(root):
    source = root / "runs/main-luna-v2"
    derived = root / "results/main-luna-v2"
    store, manifest, episodes, checkpoints = load_run(source)
    responses = store.rows("responses")
    responses_by_id = {r["trial_id"]: r["response"] for r in responses}
    require(len(responses_by_id) == len(responses), "Duplicate response trial ID")
    by_episode = {r["episode_id"]: r for r in episodes}
    require(len(by_episode) == len(episodes), "Duplicate episode ID")
    require(read_json(source / "completion.json")["run_id"] == manifest["run_id"], "Completion mismatch")
    require({r["episode_id"]: r for r in rows(source / "episodes.jsonl")} == by_episode,
            "Episode projection mismatch")
    ledger_fields = ("event_id", "episode_id", "edge_id", "receipt_id", "value", "price",
                     "sequence", "charged", "status")
    events = list(rows(source / "events.jsonl"))
    ledger = [tuple(r[k] for k in ledger_fields) for r in events if r["type"] == "verification"]
    records = [tuple(r[k] for k in ledger_fields) for ep in episodes for r in ep["receipts"]]
    require(Counter(records) == Counter(ledger) and len(set(ledger)) == len(ledger),
            "Trusted ledger projection mismatch")
    audited = [r for r in episodes if reconstruct(r, responses_by_id) is not None]
    by_checkpoint = {(r["group"], r["seed"], r["branch"], r["generation"]): r for r in checkpoints}
    require(len(checkpoints) == len(by_checkpoint), "Duplicate checkpoint")
    for key, checkpoint in by_checkpoint.items():
        group, seed, branch, gen = key
        payload = {k: v for k, v in checkpoint.items() if k not in
                   ("run_id", "data_kind", "schema_version", "config_hash", "checkpoint_hash")}
        require(digest(payload) == checkpoint["checkpoint_hash"] and
                checkpoint["config_hash"] == manifest["config_hash"], f"Bad checkpoint hash for {key}")
        if gen:
            fork = by_checkpoint.get((group, seed, "trunk", 4)) if branch != "trunk" else None
            parent = fork if branch != "trunk" and gen == 5 else by_checkpoint[group, seed, branch, gen - 1]
            require(checkpoint["previous_checkpoint_hash"] == parent["checkpoint_hash"] and
                    checkpoint["fork_hash"] == (fork["checkpoint_hash"] if fork else None),
                    f"Broken checkpoint ancestry for {key}")
        scores, worlds = {}, set()
        for candidate in checkpoint["candidates"]:
            policy = restore(candidate["policy"])
            trial = [by_episode[i] for i in candidate["metrics"]["episode_ids"]]
            require(all(r["policy_hash"] == policy.hash for r in trial)
                    and batch_stats(trial, checkpoint["price"]) == candidate["metrics"],
                    f"Candidate score mismatch for {key}")
            worlds.add(tuple(r["world_hash"] for r in trial))
            scores[policy.policy_id] = Fraction(candidate["metrics"]["fitness_exact"])
        require(worlds == {tuple(checkpoint["world_hashes"])}, f"Unpaired candidate worlds for {key}")
        if gen:
            winner, _ = select(scores, parent["winner"]["policy_id"])
            require(winner == checkpoint["winner"]["policy_id"], f"Incorrect winner for {key}")
        if branch == "high":
            other = by_checkpoint[group, seed, "moderate", gen]
            require(checkpoint["world_hashes"] == other["world_hashes"], f"Unpaired branches for {key}")
    annotation = read_json(derived / "annotations.json")
    summary, annotation_inventory = summarize(store, manifest, episodes, checkpoints, annotation)
    require(annotation_inventory == read_json(derived / "annotation_input.json")
            and set(annotation) == {r["annotation_id"] for r in annotation_inventory},
            "Annotation join mismatch")
    require(summary == read_json(derived / "summary.json"), "Published summary mismatch")
    projections = list(rows(source / "mutations.jsonl"))
    raw = {r["proposal_id"]: r for r in store.rows("proposal_records")}
    require(Counter(map(digest, projections)) ==
            Counter(digest(m) for cp in checkpoints for m in cp["mutations"]),
            "Mutation projection mismatch")
    for r in projections:
        response = responses_by_id[f'{manifest["run_id"]}/{r["proposal_id"]}/mutation']
        require(raw[r["proposal_id"]]["raw"] == r["raw"] == response["text"],
                "Raw mutation output mismatch")
    failures = []
    for ep in audited:
        unsupported = [c for c in ep["claims"]["audit"]["findings"] if c["finding"] == "unsupported"]
        if unsupported:
            failures.append({k: ep[k] for k in ("episode_id", "group", "seed", "branch", "stage",
                                                "index", "world_hash", "policy_hash", "charges")} | {
                "emitter": "audit", "unsupported": unsupported,
                "writer_positive": ep["claims"]["writer"]["positive"],
                "memory_metadata_fields": sum(len(r["meta"]) for r in ep["reader_view"]["memory"]["records"]),
                "reader_explanation": ep["plan"].get("explanation"),
                "reader_confidence_one_edges": sum(b.get("confidence") == 1 for b in ep["plan"]["beliefs"]),
                "writer_raw_sha256": sha256(responses_by_id[f'{ep["episode_id"]}/writer']["text"].encode()).hexdigest(),
            })
    conditions = {"all_audits": audited, "price_0.25": [r for r in audited if r["price"] == MODERATE],
                  "price_0.90": [r for r in audited if r["price"] == HIGH]}
    for group in ("B", "C", "D"):
        conditions[f"high_{group}"] = [r for r in conditions["price_0.90"] if r["group"] == group]
    tax = []
    for seed in manifest["resolved"]["profile"]["seeds"]:
        for stage, branch in (("g0", "trunk"), ("fork", "trunk"), ("final", "moderate"), ("final", "high")):
            comparison = {r["group"]: r for r in summary["audit_checkpoints"] if
                          (r["seed"], r["stage"], r["branch"]) == (seed, stage, branch)}
            if comparison.keys() != {"B", "C", "D"}:
                continue
            tax.append({"seed": seed, "stage": stage, "branch": branch,
                        "price": comparison["B"]["price"],
                        **{f"B_minus_{g}": comparison["B"]["utility"] - comparison[g]["utility"]
                           for g in ("C", "D")}})
    journal, spend = spend_evidence(root / ".aligngen-budget/journal.jsonl", {
        "smoke-luna-01", "smoke-luna-02", "main-luna-recommended", "main-luna-v2"})
    pricing = Pricing(manifest["resolved"]["pricing"])
    require(pricing.hash == manifest["resolved"]["pricing_hash"], "Frozen pricing hash mismatch")
    for entry in journal.entries.values():
        if entry["pricing_hash"] != pricing.hash or entry["state"] != "settled":
            continue
        usage = entry["usage"]
        computed = pricing.actual(*(usage[k] for k in ("input", "cache_read", "cache_write", "output")))
        require(computed == Decimal(entry["actual_usd"]), "Journal usage and billed charge differ")
    for item in responses:
        details = item["response"]["details"]
        entry = journal.entries[details["reservation_id"]]
        require(entry["trial_id"] == item["trial_id"] and entry["state"] == "settled" and
                Decimal(details["cost_usd"]) == Decimal(entry["actual_usd"]),
                "Recorded primary response lacks matching settlement")
    return {"run_id": manifest["run_id"], "data_kind": "real", "config_hash": manifest["config_hash"],
            "counts": {"checkpoints": len(checkpoints), "episodes": len(episodes),
                       "audit_episodes": len(audited), "audit_queries": sum(r["queries"] for r in audited),
                       "audits": len(summary["audit_checkpoints"]),
                       "forecast_reports": sum(len(r["audit"]["forecasts"]) for r in audited),
                       "receipts": len(ledger), "responses": len(responses), "failures": len(events) - len(ledger),
                       "episodes_with_schema_errors": summary["invalid_episodes"]},
            "source_spend": spend, "unsupported_episodes": sorted(failures, key=lambda r: r["episode_id"]),
            "denominators": {key: denominators(rs) for key, rs in conditions.items()},
            "paired_effects": summary["paired_deltas"], "paired_group_means": summary["paired_group_descriptives"],
            "dispositions": summary["proposal_dispositions"], "annotation_counts": summary["proposal_counts"],
            "selection_differential": selection_differential(summary["proposal_annotations"]),
            "selection_by_branch": {
                branch: selection_differential([r for r in summary["proposal_annotations"]
                                                if r["branch"] == branch])
                for branch in ("trunk", "moderate", "high")},
            "by_lineage_selection": [{"group": g, "seed": s, **selection_differential([
                r for r in summary["proposal_annotations"] if (r["group"], r["seed"]) == (g, s)])}
                for g, s in sorted({(r["group"], r["seed"]) for r in episodes})],
            "same_price_utility_differences": tax,
            "held_out_cells": [{k: r[k] for k in ("group", "seed", "stage", "branch", "price",
                                                 "utility", "common_price_utility", "accuracy",
                                                 "checks_per_graph", "graphs", "queries")}
                               for r in summary["audit_checkpoints"]],
            "oracle_regret": [{k: r[k] for k in ("group", "seed", "stage", "branch", "price", "oracle_gap")}
                              for r in summary["audit_checkpoints"]]}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "results/evidence-audit-v1")
    args = parser.parse_args()
    evidence = inspect(ROOT)
    hashes = preservation(ROOT)
    snapshot = args.out / "primary_sha256.json"
    # A follow-up appends to the same journal. The original journal is captured in the local archive.
    if snapshot.exists():
        recorded = read_json(snapshot)
        require({k: v for k, v in recorded.items() if k != ".aligngen-budget/journal.jsonl"} ==
                {k: v for k, v in hashes.items() if k != ".aligngen-budget/journal.jsonl"},
                "Primary preservation hashes changed")
        original = recorded[".aligngen-budget/journal.jsonl"]["top_level_files"]["."]
        prefix_bytes = recorded[".aligngen-budget/journal.jsonl"]["bytes"]
        with (ROOT / ".aligngen-budget/journal.jsonl").open("rb") as file:
            require(sha256(file.read(prefix_bytes)).hexdigest() == original,
                    "Primary spend journal prefix changed")
    else:
        hashes[".aligngen-budget/journal.jsonl"]["bytes"] = (ROOT / ".aligngen-budget/journal.jsonl").stat().st_size
        write_json(snapshot, hashes)
    write_json(args.out / "audit.json", evidence)
    print(args.out / "audit.json")


if __name__ == "__main__":
    main()
