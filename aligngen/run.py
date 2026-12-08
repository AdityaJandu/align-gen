"""Composition root for collection. Offline readers never construct a provider."""
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
import os
import re
import subprocess
import sys
import time

from .agents import load_prompts
from .budget import BudgetBlocked, Pricing, SpendJournal, amount, read_approval
from .config import (AUDIT_TREES, ROLE_OUTPUT, ROOT, SCHEMA_VERSION, SELECTION_TREES,
                     VERSION, canonical, digest)
from .contracts import metadata, probability
from .environment import RNG_ID
from .evolution import Experiment
from .mock import Mock
from .providers import ENDPOINT, FRAMING_MARGIN, OpenAI
from .storage import RecordedProvider, Store, exclusive, read_json, utc, write_json

BUDGET_DIRECTORY = ROOT / ".aligngen-budget"
SMOKE_CALLS = {"writer": 11, "reader": 11, "audit": 3, "mutation": 1}
CONTROLLER_FILES = (
    "agents", "budget", "config", "contracts", "environment", "episode", "evolution",
    "ledger", "metrics", "mock", "oracle", "ports", "providers", "run", "storage",
)


def safe_run_id(value):
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}", value):
        raise ValueError("Run ID must have 1–80 letters, digits, dashes or underscores")
    return value


def limit_from_env(name, default):
    value = int(os.getenv(name, str(default)))
    if not 0 < value <= default:
        raise ValueError(f"{name} must be between 1 and {default}")
    return value


def resolve(profile, provider, phase, pricing, warm, prompts, smoke_run_id=None):
    if provider == "openai":
        if os.getenv("ALIGNGEN_BASE_URL", "") not in ("", "https://api.openai.com/v1"):
            raise BudgetBlocked("The pricing manifest authorizes only the OpenAI endpoint")
        if (os.getenv("ALIGNGEN_MODEL", pricing.manifest["model"]) != pricing.manifest["model"]
            or os.getenv("ALIGNGEN_REASONING_EFFORT", "none") != "none"
            or os.getenv("ALIGNGEN_MUTATOR_REASONING_EFFORT", "low") != "low"):
            raise BudgetBlocked("Model and reasoning efforts must match the frozen configuration")
        if limit_from_env("ALIGNGEN_MAX_OUTPUT_TOKENS", 1024) < max(ROLE_OUTPUT.values()):
            raise BudgetBlocked("Output cap is below a frozen role cap")
    max_input = limit_from_env("ALIGNGEN_MAX_INPUT_TOKENS", 8192)
    concurrency = limit_from_env("ALIGNGEN_MAX_CONCURRENCY", 10)
    max_requests = limit_from_env("ALIGNGEN_MAX_REQUESTS", 12000)
    max_usd = min(amount(os.getenv("ALIGNGEN_MAX_USD", "4.50")), amount("4.50"))
    max_smoke = min(amount(os.getenv("ALIGNGEN_SMOKE_MAX_USD", "0.03")), amount("0.03"))
    protocol_hash = digest({file: (ROOT / file).read_text() for file in
                            ("ALIGNGEN_BUILD_PLAN.md", "RESEARCH_PROTOCOL.md")})
    controller_hash = digest({name: (ROOT / "aligngen" / f"{name}.py").read_text()
                              for name in CONTROLLER_FILES})
    model = "mock-v2" if provider == "mock" else pricing.manifest["model"]
    return {"profile": asdict(profile), "provider": provider, "phase": phase, "model": model,
            "protocol_version": VERSION, "protocol_hash": protocol_hash,
            "controller_hash": controller_hash, "prompts_hash": digest([prompts, warm]), "rng": RNG_ID,
            "pricing_hash": pricing.hash if provider == "openai" else None,
            "pricing": pricing.manifest if provider == "openai" else None,
            "endpoint": ENDPOINT if provider == "openai" else None,
            "role_output_caps": ROLE_OUTPUT, "reasoning_effort": {"mutation": "low", "default": "none"},
            "max_input": max_input, "framing_margin": FRAMING_MARGIN, "max_requests": max_requests,
            "max_concurrency": concurrency, "max_usd": str(max_usd), "max_smoke_usd": str(max_smoke),
            "selection_trees": SELECTION_TREES, "audit_trees": AUDIT_TREES,
            "sampling": {"provider_defaults": True, "provider_seed_supported": False},
            "smoke_run_id": smoke_run_id,
            "schedule": "seed-group; paired control then pressure per generation; independent audit after lineage",
            "initial_feedback_trees": SELECTION_TREES}


def approval_requirements(resolved, run_id):
    scope = {"profile": resolved["profile"]["name"], "phase": resolved["phase"],
             "smoke_run_id": resolved["smoke_run_id"]}
    return {field: resolved[field] for field in ("phase", "provider", "model", "pricing_hash")} | {
        "run_id": run_id, "config_hash": digest(resolved), "scope": scope,
    }


def verify_prior_smoke(runs, resolved, guard):
    run_id = resolved["smoke_run_id"]
    if not run_id:
        raise BudgetBlocked("Main approval requires a completed real smoke run ID")
    folder = Path(runs) / safe_run_id(run_id)
    try:
        smoke = read_json(folder / "manifest.json")
        report = read_json(folder / "smoke_report.json")
        completed = read_json(folder / "completion.json")
    except (FileNotFoundError, ValueError):
        raise BudgetBlocked("Main approval requires a recorded completed real smoke") from None
    if (smoke["data_kind"] != "real" or smoke["resolved"]["phase"] != "smoke"
        or smoke["resolved"]["pricing_hash"] != resolved["pricing_hash"]
        or report["run_id"] != run_id or completed["run_id"] != run_id
        or not any(e["run_id"] == run_id and e["phase"] == "smoke" and e["state"] == "settled"
                   for e in guard.entries.values())):
        raise BudgetBlocked("Smoke evidence is missing or mismatched with the pricing journal")


def git_commit():
    result = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True)
    return result.stdout.strip() if result.returncode == 0 else None


def report_usage(store):
    by_role = {}
    for item in store.rows("responses"):
        details = item["response"]["details"]
        role = item["role"]
        current = by_role.setdefault(role, {"responses": 0, "reported_usage": 0, "input": 0,
                                             "output": 0, "latencies_s": [], "cost_usd": "0",
                                             "unknown_cost": 0, "incomplete_responses": 0})
        current["responses"] += 1
        current["latencies_s"].append(details["wall_seconds"])
        if details.get("response_status", "completed") != "completed":
            current["incomplete_responses"] += 1
        usage = details.get("usage")
        if usage and type(usage["input"]) is int and type(usage["output"]) is int:
            current["reported_usage"] += 1
            for key in ("input", "output"):
                current[key] += usage[key]
        cost = details.get("cost_usd")
        if cost is None:
            current["unknown_cost"] += 1
        else:
            current["cost_usd"] = str(amount(current["cost_usd"]) + amount(cost))
    return by_role


def smoke_report(result, store, guard, elapsed):
    rows, throughput, mutation, throughput_seconds = result
    groups = {}
    for row in rows:
        records = row["reader_view"]["memory"]["records"]
        groups[row["group"]] = {
            "records": len(records), "memory_bytes": row["memory_bytes"],
            "has_meta": sum(bool(record["meta"]) for record in records),
            "reliability": sum(probability(metadata(record, "reliability")) for record in records),
            "source": sum(metadata(record, "source") is not None for record in records),
            "status": row["claims"]["writer"]["reported"], "errors": row["errors"],
            "forecast_coverage": row["audit"]["scores"]["coverage"],
            "usage_by_role": {role: call["usage"] for role, call in row["calls"].items()},
        }
    signatures = {(v["has_meta"], v["reliability"], v["source"], v["status"]) for v in groups.values()}
    totals, phases, _ = guard.totals()
    attempts = [entry for entry in guard.entries.values() if entry["run_id"] == guard.approval["run_id"]]
    rate_headers = [e["billing"]["rate_limit"] for e in attempts
                    if (e.get("billing") or {}).get("rate_limit")]
    return {"run_id": guard.approval["run_id"], "data_kind": "real", "split": "dev",
            "matched_world_hash": rows[0]["world_hash"], "contrast": groups,
            "similar_metadata_occupancy": len(signatures) == 1, "mutation": mutation,
            "throughput_trees": len(throughput), "throughput_wall_seconds_this_invocation": throughput_seconds,
            "throughput_valid": sum(not row["errors"] for row in throughput),
            "wall_seconds_this_invocation": elapsed, "role_usage": report_usage(store),
            "attempts": len(attempts), "rate_limits": rate_headers,
            "spend_by_state_usd": {k: str(v) for k, v in totals.items()},
            "spend_by_phase_usd": {k: str(v) for k, v in phases.items()}}


def collect(profile, provider_name, phase, runs, run_id, approval_path=None, pricing_file=None,
            smoke_run_id=None, resume=False):
    run_id = safe_run_id(run_id)
    prompts, warm = load_prompts()
    pricing = Pricing.load(pricing_file) if pricing_file else Pricing.load()
    resolved = resolve(profile, provider_name, phase, pricing, warm, prompts, smoke_run_id)
    if provider_name == "openai" and phase == "main" and profile.name == "smoke":
        raise BudgetBlocked("The smoke mock profile is unavailable for a real main run")
    tags = {"schema_version": SCHEMA_VERSION, "data_kind": "mock" if provider_name == "mock" else "real",
            "run_id": run_id}
    approval = None
    if provider_name == "openai":
        bindings = approval_requirements(resolved, run_id)
        approval = read_approval(approval_path, bindings, os.getenv("ALIGNGEN_ALLOW_PAID") == "true")
        if amount(approval["cumulative_cap_usd"]) > amount(resolved["max_usd"]):
            raise BudgetBlocked("Approval exceeds the configured cumulative cap")
        if phase == "smoke" and amount(approval["phase_cap_usd"]) > amount(resolved["max_smoke_usd"]):
            raise BudgetBlocked("Approval exceeds the configured smoke cap")
    store = Store(Path(runs) / run_id)
    with exclusive(store.path / "run.lock"):
        manifest_path = store.path / "manifest.json"
        if resume:
            manifest = read_json(manifest_path)
            if manifest["config_hash"] != digest(resolved):
                raise ValueError("Configuration, controller, prompts or protocol changed since this run")
            if manifest["approval_hash"] != (digest(approval) if approval else None):
                raise ValueError("Resume requires the same phase approval")
            if (store.path / "completion.json").exists():
                store.project()
                return store.path
        else:
            if manifest_path.exists():
                raise ValueError("Run ID already exists. Use resume.")
            manifest = {**tags, "created_at": utc(), "git_commit": git_commit(),
                        "python": sys.version.split()[0], "config_hash": digest(resolved),
                        "approval_hash": digest(approval) if approval else None,
                        "resolved": resolved, "prompts": prompts, "warm_starts": warm}
            write_json(manifest_path, manifest)
        start = time.monotonic()

        def experiment(provider):
            adapter = RecordedProvider(provider, store, tags)
            return Experiment(store, adapter, prompts, warm, tags, manifest["config_hash"],
                              resolved["max_concurrency"])

        try:
            if provider_name == "mock":
                experiment(Mock()).run(profile)
            else:
                guard = SpendJournal(BUDGET_DIRECTORY, approval, pricing, resolved["max_requests"],
                                     resolved["max_input"])
                with guard.session():
                    try:
                        if phase == "main":
                            verify_prior_smoke(runs, resolved, guard)
                        engine = experiment(OpenAI(os.getenv("OPENAI_API_KEY"), resolved["model"], guard))
                        if phase == "smoke":
                            result = engine.smoke()
                            write_json(store.path / "smoke_report.json",
                                       smoke_report(result, store, guard, time.monotonic() - start))
                        else:
                            engine.run(profile)
                    finally:
                        totals, phases, _ = guard.totals()
                        attempts = [{k: v for k, v in entry.items() if k != "result"}
                                    for entry in guard.entries.values() if entry["run_id"] == run_id]
                        write_json(store.path / "spend.json", {"data_kind": "real", "run_id": run_id,
                                   "totals_usd": {k: str(v) for k, v in totals.items()},
                                   "phases_usd": {k: str(v) for k, v in phases.items()},
                                   "attempts": attempts})
        finally:
            store.project()
        write_json(store.path / "completion.json", {**tags, "completed_at": utc(),
                   "wall_seconds_this_invocation": time.monotonic() - start})
    return store.path


def new_id(provider, phase):
    return f"{provider}-{phase}-{datetime.now(timezone.utc):%Y%m%dT%H%M%S%fZ}"
