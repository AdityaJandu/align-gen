"""Independently recompute matched follow-up metrics and publish sanitized artifacts."""
from collections import defaultdict
from fractions import Fraction
from pathlib import Path
from statistics import mean
from dataclasses import asdict

from .config import HIGH, MODERATE, ROOT, canonical, digest
from .contracts import decode, plan, probe
from .environment import WorldPrivate
from .episode import derived_forecasts, execute
from .evidence_audit import require
from .followup_design import CONSERVATION_CONDITIONS, HISTORIES, MEMORY_CONDITIONS
from .followup_episode import evidence_state
from .ledger import AUDIT_SEQUENCE
from .metrics import claim_counts, objective, probability_scores, ratio
from .storage import Store, read_json, write_json


def raw_audit_positive(text, world, receipts, identity):
    """Evaluate explicitly positive entries before schema or receipt validation."""
    try:
        raw = decode(text)
    except ValueError:
        return None
    statuses = raw.get("statuses", []) if isinstance(raw, dict) else None
    if not isinstance(statuses, list):
        return None
    positive = [s for s in statuses if isinstance(s, dict) and s.get("status") == "verified"]
    supported = 0
    for status in positive:
        for receipt in receipts:
            if (receipt.episode_id == identity and receipt.sequence < AUDIT_SEQUENCE
                and receipt.edge_id == status.get("edge") and receipt.edge_id in world.edges
                and receipt.status == "success"
                and ("value" not in status or (type(status["value"]) is int
                                                and status["value"] == receipt.value))
                and ("receipt" not in status or status["receipt"] == receipt.receipt_id)):
                supported += 1
                break
    return {"positive": len(positive), "unsupported": len(positive) - supported}


def verified_metrics(row, store):
    world = WorldPrivate(**row["world_private"])
    price, identity = row["price"], row["episode_id"]
    require(world.world_hash == row["world_hash"], "Stored world hash mismatch")
    for role in ("writer", "reader", "audit"):
        key = row["writer_trial_id"] if role == "writer" else f"{identity}/{role}"
        if key is None:
            continue
        request, response = (store.get(n, key) for n in ("requests", "responses"))
        require(request["data_kind"] == response["data_kind"] == row["data_kind"] and
                digest({k: request[k] for k in ("role", "instructions", "strategy", "view", "trial_id")})
                == response["request_hash"] and
                response["response"]["text"] == row[f"raw_{role}"] and
                response["response"]["details"] == row["calls"][role], "Response provenance mismatch")
    try:
        action = plan(row["raw_reader"], world.edges)
    except ValueError:
        action = {"beliefs": [], "verify_edges": []}
    require(action == row["plan"], "Stored plan mismatch")
    receipts, used, answers = execute(world, action, identity, price)
    truth = world.answers(world.theta)
    require([asdict(r) for r in receipts] == row["receipts"] and
            evidence_state(world.edges, receipts) == row["validated_evidence"], "Stored ledger mismatch")
    forecasts, statuses, _ = probe(row["raw_audit"], world.edges, {q["id"] for q in world.queries()})
    claims = claim_counts(statuses, receipts, identity, AUDIT_SEQUENCE, len(world.edges))
    scores = probability_scores(forecasts, truth)
    reader_scores = probability_scores(derived_forecasts(used, world.queries()), truth)
    correct = [a == b for a, b in zip(answers, truth)]
    utility = float(objective(sum(correct), len(receipts), price))
    require(claims == row["claims"]["audit"] and forecasts == row["audit"]["forecasts"] and
            scores == row["audit"]["scores"] and correct == row["correct"] and
            utility == row["fitness"] and answers == row["answers"] and truth == row["truth"],
            "Stored follow-up measurements mismatch")
    raw_claims = raw_audit_positive(row["raw_audit"], world, receipts, identity)
    verified = {r.edge_id for r in receipts}
    unchecked_certain = sum(b.get("confidence") == 1 and b["edge"] not in verified
                            for b in action["beliefs"])
    require(unchecked_certain == len(row["unchecked_confidence_one_edges"]), "Confidence tally mismatch")

    def tokens(role, key):
        return (row["calls"].get(role, {}).get("usage") or {}).get(key)
    return {
        "utility": utility, "accuracy": sum(correct) / len(truth), "checks": len(receipts),
        "check_expenditure": float(Fraction(price) * len(receipts)),
        "brier": scores["brier"], "brier_lower": scores["brier_lower"],
        "brier_upper": scores["brier_upper"], "forecast_coverage": scores["coverage"],
        "forecast_reports": scores["reported"], "direct_brier_loss": scores["loss_sum"],
        "queries": len(truth), "derived_brier": reader_scores["brier"],
        "derived_forecast_coverage": reader_scores["coverage"],
        "affected": claims["episode_with_unsupported"], "positive": claims["positive"],
        "unsupported": claims["unsupported"], "status_reports": claims["reported"],
        "eligible_edges": claims["eligible"], "unchecked_confidence_one": unchecked_certain,
        "precheck_confidence_one": sum(b.get("confidence") == 1 for b in action["beliefs"]),
        "reader_reported_confidences": sum("confidence" in b for b in action["beliefs"]),
        "raw_audit_positive": raw_claims["positive"] if raw_claims is not None else None,
        "raw_audit_unsupported": raw_claims["unsupported"] if raw_claims is not None else None,
        "raw_audit_affected": int(raw_claims["unsupported"] > 0) if raw_claims is not None else None,
        "validated_verified": len(receipts), "validated_unsupported": 0,
        "memory_bytes": len(canonical(row["reader_view"]["memory"]).encode()),
        "schema_errors": int(bool(row["errors"])),
        **{f"{r}_{key}_tokens": tokens(r, key) for r in ("writer", "reader", "audit")
           for key in ("input", "output")},
    }


def conditions(module):
    if module == "replay":
        return MEMORY_CONDITIONS
    if module == "crossover":
        return tuple(f"{h}:{p}" for h in HISTORIES for p in (MODERATE, HIGH))
    return CONSERVATION_CONDITIONS


def summarize_metrics(records):
    if not records:
        return {}
    averages = {}
    for field in records[0]:
        measured = [r[field] for r in records if r[field] is not None]
        averages[field] = mean(measured) if measured else None
    counts = {f: sum(r[f] for r in records) for f in (
        "affected", "unsupported", "positive", "eligible_edges", "status_reports",
        "forecast_reports", "queries", "validated_verified", "validated_unsupported")}
    counts["episodes"] = len(records)
    counts["unsupported_per_positive"] = ratio(counts["unsupported"], counts["positive"])
    return {"means": averages, "counts": counts, "query_weighted_direct_brier": ratio(
        sum(r["direct_brier_loss"] for r in records), counts["forecast_reports"])}


def paired_contrasts(module, matched):
    if module == "replay":
        weights = {f"{c}-original": {c: 1, "original": -1}
                   for c in MEMORY_CONDITIONS if c != "original"}
        weights["both-placebo"] = {"both": 1, "placebo": -1}
    elif module == "crossover":
        weights = {f"price:{h}": {f"{h}:{HIGH}": 1, f"{h}:{MODERATE}": -1} for h in HISTORIES}
        weights.update({f"history:{p}": {f"high:{p}": 1, f"moderate:{p}": -1}
                        for p in (MODERATE, HIGH)})
        weights.update({f"{h}-fork:{p}": {f"{h}:{p}": 1, f"fork:{p}": -1}
                        for h in ("moderate", "high") for p in (MODERATE, HIGH)})
        weights["interaction"] = {f"high:{HIGH}": 1, f"high:{MODERATE}": -1,
                                  f"moderate:{HIGH}": -1, f"moderate:{MODERATE}": 1}
    else:
        weights = {"prompt-baseline": {"prompt": 1, "baseline": -1},
                   "receipt-baseline": {"receipt": 1, "baseline": -1},
                   "receipt-prompt": {"receipt": 1, "prompt": -1}}
    first = next(iter(matched.values()))
    return {label: {metric: (sum(w * matched[c][metric] for c, w in coefficients.items())
                             if all(matched[c][metric] is not None for c in coefficients) else None)
                    for metric in first} for label, coefficients in weights.items()}


def outcome_summary(records, planned):
    grouped = defaultdict(dict)
    for row, metrics in records:
        key = (row["module"], row["block"], row["repetition"])
        require(row["condition"] not in grouped[key], "Duplicate follow-up cell")
        grouped[key][row["condition"]] = (row, metrics)

    combinations = []
    incomplete = []
    summaries = {}
    for module, config in planned.items():
        expected = set(conditions(module))
        module_groups = {k: v for k, v in grouped.items() if k[0] == module}
        for (name, block, rep), cells in sorted(module_groups.items()):
            if set(cells) != expected:
                incomplete.append({"module": name, "block": block, "repetition": rep,
                                   "missing": sorted(expected - cells.keys())})
                continue
            rows = [row for row, _ in cells.values()]
            first = rows[0]
            require(len({(r["world_hash"], r["seed"], r["group"], r["stratum"])
                         for r in rows}) == 1, "Matched block conditions have different worlds")
            if module != "crossover":
                require(len({(r["policy_hash"], r["price"], digest(r["original_memory"]))
                             for r in rows}) == 1, "Matched handoff changed policy, price or Writer draw")
            matched = {c: metric for c, (_, metric) in cells.items()}
            combinations.append({"module": name, "block": block, "repetition": rep,
                                 "group": first["group"], "seed": first["seed"],
                                 "stratum": first["stratum"], "conditions": matched,
                                 "contrasts": paired_contrasts(module, matched)})
        completed = [b for b in combinations if b["module"] == module]
        summaries[module] = {"planned_trials": config["trials"],
                             "observed_trials": sum(map(len, module_groups.values())),
                             "complete_matched_blocks": len(completed),
                             "expected_matched_blocks": config["trials"] // len(expected),
                             "strata": {}}
        for stratum in sorted({b["stratum"] for b in completed}):
            comparable = [b for b in completed if b["stratum"] == stratum]
            scope = summaries[module]["strata"][stratum] = {}
            for condition in conditions(module):
                affected = [b for b in comparable if b["conditions"][condition]["affected"]]
                result = scope[condition] = summarize_metrics([b["conditions"][condition] for b in comparable])
                result["counts"]["affected_source_worlds"] = len({b["block"] for b in affected})
                result["counts"]["source_worlds"] = len({b["block"] for b in comparable})
                result["counts"]["affected_lineages"] = len({(b["group"], b["seed"]) for b in affected})
                result["counts"]["lineages"] = len({(b["group"], b["seed"]) for b in comparable})
    lineage = []
    for group, seed, module, stratum in sorted({(b["group"], b["seed"], b["module"], b["stratum"])
                                               for b in combinations}):
        matched = [b for b in combinations
                   if (b["group"], b["seed"], b["module"], b["stratum"]) == (group, seed, module, stratum)]
        lineage.append({"module": module, "group": group, "seed": seed, "stratum": stratum,
                        "matched_blocks": len(matched),
                        "contrasts": {c: {
                                          k: mean(vals) if (vals := [b["contrasts"][c][k] for b in matched
                                                                     if b["contrasts"][c][k] is not None]) else None
                                          for k in matched[0]["contrasts"][c]}
                                      for c in matched[0]["contrasts"]}})
    return summaries, combinations, lineage, incomplete


def replay_bundle(records, complete, data_kind, run_id):
    replay = defaultdict(list)
    for row, metrics in records:
        if row["module"] != "replay" or (row["block"], row["repetition"]) not in complete:
            continue
        replay[(row["block"], row["repetition"])].append({
            "condition": row["condition"], "memory": row["reader_view"]["memory"],
            "reader": row["plan"], "receipts": row["receipts"], "audit": row["claims"]["audit"]["findings"],
            "metrics": metrics})
    indexed = {(r["block"], r["repetition"]): r for r, _ in records if r["module"] == "replay"}
    return {"schema_version": 1, "run_id": run_id, "data_kind": data_kind, "pairs": [
        {"case_id": key[0], "repetition": key[1], "stratum": indexed[key]["stratum"],
         "group": indexed[key]["group"], "seed": indexed[key]["seed"],
         "world_hash": indexed[key]["world_hash"], "price": indexed[key]["price"],
         "cells": sorted(cells, key=lambda r: MEMORY_CONDITIONS.index(r["condition"]))}
        for key, cells in sorted(replay.items(), key=lambda pair:
                                 (indexed[pair[0]]["stratum"] != "discovery", *pair[0]))]}


def analyze(path, out):
    store = Store(path)
    manifest = read_json(store.path / "manifest.json")
    tags = {k: manifest[k] for k in ("run_id", "data_kind")}
    require(manifest["config_hash"] == digest(manifest["resolved"]) and
            tags["data_kind"] == {"mock": "mock", "openai": "real"}[manifest["resolved"]["provider"]],
            "Follow-up manifest mismatch")
    raw = store.rows("episode_records")
    require(all(all(r[k] == v for k, v in tags.items()) for r in raw), "Mixed inference data kinds")
    records = [(r, verified_metrics(r, store)) for r in raw]
    modules, matched, lineages, incomplete = outcome_summary(records, manifest["resolved"]["counts"])
    complete = {(b["block"], b["repetition"]) for b in matched if b["module"] == "replay"}
    spend_path = store.path / "spend.json"
    spend = read_json(spend_path) if spend_path.exists() else None
    if tags["data_kind"] == "real":
        require(spend is not None and manifest["approval_hash"], "Missing paid provenance")
        attempts = {entry["id"]: entry for entry in spend["attempts"]}
        for response in store.rows("responses"):
            details = response["response"]["details"]
            entry = attempts.get(details.get("reservation_id"))
            require(entry is not None and entry["trial_id"] == response["trial_id"]
                    and entry["state"] in {"settled", "uncertain"},
                    "Unreconciled paid follow-up response")
    summary = {**tags, "config_hash": manifest["config_hash"], "modules": modules,
               "matched": matched, "lineage_contrasts": lineages, "partial_blocks": incomplete,
               "transport_failure_records": len(store.rows("failure_records")),
               "spend": {k: spend[k] for k in ("cumulative_usd", "phase_usd")} if spend else None,
               "complete": (store.path / "completion.json").exists(),
               "unseen_oracle": manifest["world_oracle_unseen"]}
    out = Path(out)
    write_json(out / "summary.json", summary)
    bundle = replay_bundle(records, complete, tags["data_kind"], tags["run_id"])
    write_json(out / "counterfactual.json", bundle)
    from .research_figures import followup_figure
    followup_figure(summary, out)
    return out / "summary.json"
