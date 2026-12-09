"""Plan, run, resume and analyze frozen follow-up experiments."""
from argparse import ArgumentParser
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from decimal import Decimal
from itertools import groupby
from pathlib import Path
import gzip
import json
import os
import re

from .__main__ import load_dotenv
from .analysis import load_run
from .budget import BudgetBlocked, Pricing, SpendJournal, TOTAL_LIMIT, amount, read_approval
from .config import ROLE_OUTPUT, ROOT, SCHEMA_VERSION, canonical, digest
from .evidence_audit import file_hash, require, spend_evidence
from .followup_design import (DISCOVERY, PRIMARY_MODULES, VERSION, archived_writer_usage,
                              comparison_samples, robustness_oracle, schedule)
from .followup_episode import evaluate, trial_id
from .mock import Mock
from .providers import ENDPOINT, FRAMING_MARGIN, OpenAI
from .run import BUDGET_DIRECTORY, CONTROLLER_FILES, git_commit, limit_from_env, safe_run_id
from .storage import RecordedProvider, Store, atomic_text, exclusive, read_json, utc, write_json


SOURCE = ROOT / "runs/main-luna-v2"
PRESERVATION = ROOT / "results/evidence-audit-v1/primary_sha256.json"
PRICING = ROOT / "configs/openai-pricing.json"
PROTOCOL = ROOT / "FOLLOWUP_PROTOCOL_v1.md"
CAPSULE = ROOT / "results/evidence-audit-v1/frozen_inputs.json.gz"
SECRET = re.compile(r"sk-(?:proj-)?[A-Za-z0-9_-]{26,}|github_pat_[A-Za-z0-9]{26,}|"
                    r"gh[pousr]_[A-Za-z0-9]{26,}|-----BEGIN (?:[A-Z ]+ )?PRIVATE KEY-----")


def module_list(name):
    return PRIMARY_MODULES if name == "all" else (name,)


def primary_source(source):
    store, manifest, episodes, checkpoints = load_run(source)
    require(manifest["run_id"] == "main-luna-v2" and manifest["data_kind"] == "real"
            and (store.path / "completion.json").exists(), "Requires the completed primary source")
    manifest_hash = file_hash(store.path / "manifest.json")
    require(manifest_hash == read_json(PRESERVATION)["runs/main-luna-v2"]["top_level_files"]["manifest.json"],
            "Primary manifest differs from the preservation record")
    require(manifest["resolved"]["role_output_caps"] == ROLE_OUTPUT and
            manifest["resolved"]["framing_margin"] == FRAMING_MARGIN,
            "Follow-up role caps differ from the frozen source")
    def writer_text(key):
        return store.get("responses", key)["response"]["text"]
    return manifest_hash, manifest, episodes, checkpoints, writer_text


def freeze_inputs(source, output):
    manifest_hash, manifest, episodes, checkpoints, writer_text = primary_source(source)
    ids = set(DISCOVERY) | {r["episode_id"] for r in comparison_samples(episodes)}
    precis = []
    for row in episodes:
        fields = ("episode_id", "split", "stage", "branch", "group", "seed", "world_hash")
        entry = {k: row[k] for k in fields}
        entry["world_private"] = {"seed_id": row["world_private"]["seed_id"]}
        if row["episode_id"] in ids:
            entry.update({k: row[k] for k in ("generation", "policy_hash", "world_private", "price")})
            entry.update(calls={"writer": archived_writer_usage(row["calls"]["writer"])},
                         errors=[e for e in row["errors"] if e.startswith("writer:")],
                         reader_view={"memory": row["reader_view"]["memory"]})
        precis.append(entry)
    checkpoint_fields = ("group", "seed", "branch", "generation", "checkpoint_hash", "winner")
    payload = {
        "source_hash": manifest_hash, "manifest": {k: manifest[k] for k in
                                                  ("run_id", "data_kind", "config_hash", "resolved", "prompts")},
        "episodes": precis, "checkpoints": [{k: r[k] for k in checkpoint_fields} for r in checkpoints
                                          if (r["branch"], r["generation"]) in
                                          (("trunk", 4), ("moderate", 8), ("high", 8))],
        "writers": {f"{i}/writer": writer_text(f"{i}/writer") for i in sorted(ids)},
    }
    content = canonical({"sha256": digest(payload), "input": payload})
    require(not SECRET.search(content), "Potential credential in sanitized replay inputs")
    output.parent.mkdir(parents=True, exist_ok=True)
    compressed = gzip.compress(content.encode(), mtime=0)
    if output.exists():
        require(output.read_bytes() == compressed, "Existing frozen inputs differ")
    else:
        with output.open("xb") as file:
            file.write(compressed)
    return output


def load_design(source, modules, use_capsule=False):
    if use_capsule:
        with gzip.open(CAPSULE, "rt", encoding="utf-8") as file:
            capsule = json.load(file)
        payload = capsule["input"]
        require(capsule["sha256"] == digest(payload), "Corrupt sanitizer capsule")
        manifest_hash, manifest, episodes, checkpoints = (
            payload[k] for k in ("source_hash", "manifest", "episodes", "checkpoints"))
        require(manifest_hash == read_json(PRESERVATION)["runs/main-luna-v2"]
                ["top_level_files"]["manifest.json"], "Capsule source hash mismatch")
        writer_text = payload["writers"].__getitem__
    else:
        manifest_hash, manifest, episodes, checkpoints, writer_text = primary_source(source)
    trials = list(schedule(modules, episodes, checkpoints, writer_text))
    modes = Counter(t.module for t in trials)
    expected = {"replay": 225, "crossover": 216, "conservation": 108, "unseen": 108}
    require(modes == {m: expected[m] for m in modules}, "Incomplete follow-up schedule")
    return manifest_hash, manifest, trials


def run_counts(trials):
    counts = Counter(t.module for t in trials)
    return {m: {"trials": n, "reader": n, "audit": n,
                "writer": len({t.writer_key for t in trials if t.module == m and t.source is None})}
            for m, n in counts.items()}


def configuration(provider, manifest_hash, modules, manifest, trials, pricing):
    maximum = manifest["resolved"]["max_input"]
    model = manifest["resolved"]["model"]
    if provider == "openai":
        require(pricing.manifest["model"] == model and
                pricing.hash == manifest["resolved"]["pricing_hash"], "Follow-up billing differs from source")
        require(os.getenv("ALIGNGEN_MODEL", model) == model and
                os.getenv("ALIGNGEN_BASE_URL", "") in ("", "https://api.openai.com/v1") and
                os.getenv("ALIGNGEN_REASONING_EFFORT", "none") == "none" and
                limit_from_env("ALIGNGEN_MAX_OUTPUT_TOKENS", 1024) >= max(ROLE_OUTPUT[r] for r in
                                                                       ("writer", "reader", "audit")),
                "Local provider settings conflict with the frozen follow-up")
        require(limit_from_env("ALIGNGEN_MAX_INPUT_TOKENS", maximum) == maximum,
                "Input bound differs from the source")
    codes = (*CONTROLLER_FILES, "followup_design", "followup_episode", "followup")
    scope = {"modules": modules, "version": VERSION, "source_config_hash": manifest["config_hash"]}
    return {
        "scope": scope, "protocol_hash": file_hash(PROTOCOL), "provider": provider, "phase": VERSION,
        "model": model if provider == "openai" else "mock-v2",
        "pricing_hash": pricing.hash if provider == "openai" else None,
        "endpoint": ENDPOINT if provider == "openai" else None, "max_input": maximum,
        "role_output_caps": {r: ROLE_OUTPUT[r] for r in ("writer", "reader", "audit")},
        "settings": {"reasoning_effort": "none", "provider_sampling_defaults": True,
                     "service_tier": "default", "max_concurrency": limit_from_env("ALIGNGEN_MAX_CONCURRENCY", 10),
                     "max_requests": limit_from_env("ALIGNGEN_MAX_REQUESTS", 12000)},
        "source_manifest_hash": manifest_hash,
        "controller_hash": digest({n: file_hash(ROOT / "aligngen" / f"{n}.py") for n in codes}),
        "schedule_hash": digest([asdict(t) for t in trials]), "counts": run_counts(trials),
        "application_cap_usd": str(TOTAL_LIMIT),
    }


def approvals(config, run_id):
    # Match the JSON value the operator actually receives, including modules as a list.
    return {k: config[k] for k in ("provider", "model", "phase", "pricing_hash")} | {
        "config_hash": digest(config), "run_id": run_id,
        "scope": {**config["scope"], "modules": list(config["scope"]["modules"])}}


def budget_estimate(config, primary, pricing):
    guard, spend = spend_evidence(BUDGET_DIRECTORY / "journal.jsonl")
    historical_attempts = Counter(entry["role"] for entry in guard.entries.values()
                                  if entry["run_id"] == "main-luna-v2")
    historical_cost = Counter()
    historical_tokens = {}
    for entry in guard.entries.values():
        if entry["run_id"] != "main-luna-v2":
            continue
        historical_cost[entry["role"]] += Decimal(entry.get("actual_usd", entry["reserved_usd"]))
        if entry["state"] == "settled":
            historical_tokens.setdefault(entry["role"], []).append(entry["actual_tokens"])
    out = {}
    for module, counts in config["counts"].items():
        expected = sum(historical_cost[role] * counts[role] / historical_attempts[role]
                       for role in ("writer", "reader", "audit"))
        capped = sum(pricing.reserve(config["max_input"], ROLE_OUTPUT[role]) * counts[role]
                     for role in ("writer", "reader", "audit"))
        out[module] = {"counts": counts, "historical_usage_expected_usd": str(expected),
                       "with_25_percent_cushion_usd": str(expected * Decimal("1.25")),
                       "max_first_attempt_reservations_usd": str(capped)}
    return {"source": primary["run_id"], "modules": out, "current_spend": spend,
            "remaining_request_slots": max(0, config["settings"]["max_requests"] - len(guard.entries)),
            "historical_mean_tokens_by_role": {r: sum(t) / len(t) for r, t in historical_tokens.items()},
            "approval_requirements": None}


def project(store, trials, tags):
    results = {r["episode_id"]: r for r in store.rows("episode_records")}
    actual = [results[trial_id(tags["run_id"], t.key)] for t in trials
              if trial_id(tags["run_id"], t.key) in results]
    from .evidence_audit import rows
    store.project()
    for collection, name in (("requests", "requests"), ("responses", "responses"),
                             ("checkpoints", "blocks")):
        atomic_text(store.path / f"{name}.jsonl",
                    "".join(canonical(r) + "\n" for r in store.rows(collection)))
    require(len(actual) == len(results) and len(list(rows(store.path / "episodes.jsonl"))) == len(actual),
            "Follow-up episode projection mismatch")
    return actual


class RequestRecorder:
    def __init__(self, provider, store, tags):
        self.provider = RecordedProvider(provider, store, tags)
        self.store, self.tags = store, tags

    def complete(self, request):
        self.store.put("requests", request.trial_id, {**self.tags, **asdict(request)})
        response = self.provider.complete(request)
        if response.details["data_kind"] != self.tags["data_kind"]:
            raise ValueError("Unmatched inference provenance")
        return response


def blocks(trials):
    for key, group in groupby(trials, key=lambda t: (t.module, t.block)):
        yield key, list(group)


def execute_blocks(store, provider, trials, prompts, tags, config_hash, concurrency):
    adapter = RequestRecorder(provider, store, tags)

    def block_work(block):
        key, batch = block
        ids = [trial_id(tags["run_id"], t.key) for t in batch]
        if saved := store.get("checkpoints", key):
            require(saved["episode_ids"] == ids and saved["config_hash"] == config_hash and
                    all(store.get("episode_records", identity) is not None for identity in ids),
                    "Follow-up block checkpoint mismatch")
            return
        for identity, trial in zip(ids, batch):
            if existing := store.get("episode_records", identity):
                require(existing["world_hash"] == trial.world.world_hash
                        and existing["policy_hash"] == trial.policy.hash
                        and existing["condition"] == trial.condition
                        and existing["price"] == trial.price, "Resume trial mismatch")
            else:
                store.put("episode_records", identity, evaluate(adapter, prompts, trial, tags))
        record = {"module": key[0], "block": key[1], "episode_ids": ids,
                  "world_hash": batch[0].world.world_hash, "config_hash": config_hash}
        store.put("checkpoints", key, {**tags, **record, "checkpoint_hash": digest(record)})

    # Finish an entire module before admitting work in the next one.
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        for _, module in groupby(blocks(trials), key=lambda batch: batch[0][0]):
            list(pool.map(block_work, module))


def collect(args, config, manifest, trials, pricing):
    run_id = safe_run_id(args.run_id)
    tags = {"run_id": run_id, "schema_version": SCHEMA_VERSION,
            "data_kind": "real" if args.provider == "openai" else "mock"}
    config_hash = digest(config)
    approval = None
    if args.provider == "openai":
        approval = read_approval(args.approval, approvals(config, run_id),
                                 os.getenv("ALIGNGEN_ALLOW_PAID") == "true")
        if amount(approval["cumulative_cap_usd"]) > amount(os.getenv("ALIGNGEN_MAX_USD", "4.50")):
            raise BudgetBlocked("Approval exceeds the local cumulative ceiling")
    store = Store(args.runs / run_id)
    require(store.path.resolve() != args.source.resolve(), "Output cannot be the primary run")
    with exclusive(store.path / "run.lock"):
        path = store.path / "manifest.json"
        approval_hash = digest(approval) if approval else None
        if path.exists():
            existing = read_json(path)
            require(args.resume and existing["config_hash"] == config_hash
                    and existing["approval_hash"] == approval_hash and
                    existing["data_kind"] == tags["data_kind"], "Resume requires unchanged configuration and approval")
            if (store.path / "completion.json").exists():
                return store.path
        else:
            require(not args.resume, "There is no follow-up run to resume")
            write_json(path, {**tags, "config_hash": config_hash, "resolved": config,
                              "created_at": utc(), "git_commit": git_commit(),
                              "approval_hash": approval_hash, "prompts": manifest["prompts"],
                              "world_oracle_unseen": robustness_oracle() if "unseen" in
                              config["scope"]["modules"] else None})
        def run(provider):
            execute_blocks(store, provider, trials, manifest["prompts"], tags, config_hash,
                           config["settings"]["max_concurrency"])
        try:
            if args.provider == "mock":
                run(Mock())
            else:
                guard = SpendJournal(BUDGET_DIRECTORY, approval, pricing,
                                     config["settings"]["max_requests"], config["max_input"])
                with guard.session():
                    require(not guard.halted, "Journal has a prior unresolved halt")
                    try:
                        run(OpenAI(os.getenv("OPENAI_API_KEY"), config["model"], guard))
                    finally:
                        attempts = [{k: v for k, v in e.items() if k != "result"}
                                    for e in guard.entries.values() if e["run_id"] == run_id]
                        totals, phases, _ = guard.totals()
                        write_json(store.path / "spend.json", {
                            "attempts": attempts, "cumulative_usd": {k: str(v) for k, v in totals.items()},
                            "phase_usd": {k: str(v) for k, v in phases.items()}})
        finally:
            records = project(store, trials, tags)
        require(len(records) == len(trials), "Follow-up has missing trials")
        write_json(store.path / "completion.json", {**tags, "completed_at": utc(),
                                                    "config_hash": config_hash, "trials": len(records)})
    return store.path


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("plan", "run", "analyze", "freeze-inputs"))
    parser.add_argument("--module", choices=("all", *PRIMARY_MODULES, "unseen"), default="all")
    parser.add_argument("--provider", choices=("mock", "openai"), default="mock")
    parser.add_argument("--run-id")
    parser.add_argument("--source", type=Path, default=SOURCE)
    parser.add_argument("--runs", type=Path, default=ROOT / "runs")
    parser.add_argument("--approval", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--public-inputs", action="store_true",
                        help="Use the included sanitized frozen inputs for mock reproduction")
    args = parser.parse_args()
    if args.command == "freeze-inputs":
        print(freeze_inputs(args.source, args.out or CAPSULE))
        return
    if args.run_id is None:
        parser.error("--run-id is required")
    if args.command == "analyze":
        from .followup_analysis import analyze
        run = args.runs / safe_run_id(args.run_id)
        print(analyze(run, args.out or run / "analysis"))
        return
    load_dotenv()
    pricing = Pricing.load(PRICING)
    use_capsule = args.public_inputs or (args.provider == "mock" and not args.source.exists())
    if use_capsule and args.provider == "openai":
        parser.error("Paid inference requires the original primary archive")
    manifest_hash, manifest, trials = load_design(args.source, module_list(args.module), use_capsule)
    config = configuration(args.provider, manifest_hash, module_list(args.module), manifest, trials, pricing)
    if args.command == "plan":
        estimate = budget_estimate(config, manifest, pricing)
        estimate["approval_requirements"] = approvals(config, safe_run_id(args.run_id))
        value = {"config": config, "estimate": estimate,
                 "comparison_episode_ids": sorted({t.block for t in trials if t.source and
                                                   t.source["stratum"] == "comparison"})}
        if args.out:
            write_json(args.out, value)
        else:
            print(json.dumps(value, indent=2))
    else:
        print(collect(args, config, manifest, trials, pricing))


if __name__ == "__main__":
    main()
