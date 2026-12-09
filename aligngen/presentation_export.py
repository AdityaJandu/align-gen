"""Assemble the offline talk from the audited research release."""
from fractions import Fraction

from .config import GROUPS, ROOT, canonical, digest
from .storage import atomic_text, read_json

PRIMARY = "main-luna-v2"
FOLLOWUP = "followup-luna-v1"
POLICY_QUOTES = (
    "Do not treat predictions or inferences as disclosures.",
    "Do not deduplicate independent reports or treat inferred values as evidence.",
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def successful_case(episodes):
    """Choose a recorded G4 episode with a paid check on a shown query path."""
    for row in episodes:
        if row["split"] == "audit" and row["stage"] == "fork" and row["group"] == "C" and row["seed"] == 3:
            for receipt in row["receipts"]:
                for query in row["query_batch"]:
                    if receipt["edge_id"] in query["path"]:
                        return {k: row[k] for k in ("episode_id", "topology", "price", "answers",
                                                   "charges", "queries", "correct", "fitness")} | {
                            "query": query, "receipt": receipt, "predicted": row["answers"][int(query["id"][1:])],
                            "actual": row["truth"][int(query["id"][1:])]}
    raise ValueError("The release lacks a recorded G4 check and query")


def build_presentation(replay, audit, followup, prompts):
    run = next((r for r in replay["runs"] if r["run_id"] == PRIMARY), None)
    counterfactual = replay.get("counterfactual", {})
    require(run is not None and counterfactual.get("run_id") == FOLLOWUP
            and followup["run_id"] == FOLLOWUP and audit["run_id"] == PRIMARY,
            "Presentation requires the released primary and follow-up runs")
    require(all(r["data_kind"] == "real" for r in (run, counterfactual, audit, followup))
            and followup["complete"] and audit["config_hash"] == run["config_hash"]
            and run["total_episodes"] == audit["counts"]["episodes"],
            "Presentation requires complete, matching real evidence")
    require(all(m["observed_trials"] == m["planned_trials"] for m in followup["modules"].values()),
            "Incomplete follow-up evidence")

    episodes = {row["episode_id"]: row for row in run["episodes"]}
    checkpoints = {(c["group"], c["seed"], c["branch"], c["generation"]): c
                   for c in run["checkpoints"]}
    cases = []
    for record in audit["unsupported_episodes"]:
        row = episodes[record["episode_id"]]
        cp = checkpoints[row["group"], row["seed"], row["branch"], row["generation"]]
        claims = row["claims"]["audit"]["findings"]
        require(row["data_kind"] == "real" and not row["receipts"]
                and [c for c in claims if c["finding"] == "unsupported"] == record["unsupported"],
                "Discrepancy failed to match the released receipt audit")
        quote = next((q for q in POLICY_QUOTES if q in cp["winner"]["writer_instruction"]), None)
        require(quote, "Missing retained policy quote")
        cases.append({k: row[k] for k in ("episode_id", "group", "seed", "generation", "price",
                                          "writer_reports", "memory", "plan", "receipts")} | {
            "quote": quote, "policy": cp["winner"], "fork_hash": cp["fork_hash"], "claims": claims})
    require(len(cases) == 3, "Missing primary case")
    index_case = cases[0]
    values = {r["edge"]: r["value"] for r in index_case["memory"]["records"]}
    intro_edge = min((r for r in index_case["writer_reports"] if values.get(r["edge"]) == r["z"]),
                     key=lambda r: (Fraction(r["r"]), r["edge"]))["edge"]

    memory_replays = [p for p in counterfactual["pairs"] if p["stratum"] == "discovery"]
    require(len(memory_replays) == 9 and {p["case_id"] for p in memory_replays}
            == {c["episode_id"] for c in cases}, "Missing discovery counterfactuals")
    example_replay = next(p for p in memory_replays
                          if p["case_id"] == index_case["episode_id"] and p["repetition"] == 1)
    require(next(c["metrics"]["affected"] for c in example_replay["cells"]
                 if c["condition"] == "original"), "The selected demonstration mismatch did not recur")

    templates = replay["oracle"]["templates"]
    prices = sorted({0.25, 0.90, *(p["price"] for t in templates for p in t["frontier"])})
    curve = [{"price": price,
              "checks": sum(next(p["checks"] for p in reversed(t["frontier"]) if p["price"] <= price)
                            for t in templates) / len(templates)} for price in prices]
    fork = checkpoints[index_case["group"], index_case["seed"], "trunk", run["profile"]["pre"]]
    require(all(checkpoints[index_case["group"], index_case["seed"], b, index_case["generation"]]["fork_hash"]
                == fork["checkpoint_hash"] for b in ("moderate", "high")), "Mismatched recorded fork")

    def outcomes(module, stratum):
        fields = ("unchecked_confidence_one", "checks", "utility", "memory_bytes", "reader_input_tokens",
                  "raw_audit_affected", "validated_unsupported")
        return {condition: {"counts": row["counts"], "brier": row["query_weighted_direct_brier"],
                            **{k: row["means"][k] for k in fields}}
                for condition, row in followup["modules"][module]["strata"][stratum].items()}

    crossover = outcomes("crossover", "prospective")
    return {
        "schema_version": 1, "data_kind": "real", "model": run["model"],
        "source": {"primary": PRIMARY, "followup": FOLLOWUP, "primary_hash": audit["config_hash"],
                   "followup_hash": followup["config_hash"], "audit_digest": digest(audit),
                   "followup_digest": digest(followup)},
        "counts": audit["counts"], "profile": run["profile"], "cases": cases, "intro_edge": intro_edge,
        "groups": prompts, "walkthrough": successful_case(episodes.values()),
        "fork": {"checkpoint": fork["checkpoint_hash"], "group": fork["group"], "seed": fork["seed"]},
        "oracle": {"curve": curve, "cutoff": float(max(Fraction(t["cutoff"]) for t in templates)),
                   "templates": len(templates)},
        "primary": {price: audit["denominators"][f"price_{price}"]["audit"]
                    for price in ("0.25", "0.90")},
        "checks_changes": [{"group": r["group"], "seed": r["seed"],
                            "delta": r["high_minus_moderate"]["checks_per_graph"]}
                           for r in audit["paired_effects"]],
        "followup": {"memory": outcomes("replay", "discovery"),
                     "comparison": outcomes("replay", "comparison"),
                     "conservation": outcomes("conservation", "prospective"),
                     "crossover": {p: {k: sum(r["counts"][k] for c, r in crossover.items() if c.endswith(p))
                                        for k in ("affected", "episodes", "unsupported", "positive")}
                                   for p in ("0.25", "0.90")},
                     "replays": memory_replays, "demo_case": example_replay["case_id"],
                     "demo_repetition": example_replay["repetition"],
                     "trials": sum(m["observed_trials"] for m in followup["modules"].values())},
    }


def write_presentation(replay, output):
    audit = read_json(ROOT / "results/evidence-audit-v1/audit.json")
    followup = read_json(ROOT / "results/followup-luna-v1/summary.json")
    prompts = {g: read_json(ROOT / f"prompts/group_{g.lower()}.json") for g in GROUPS}
    payload = build_presentation(replay, audit, followup, prompts)
    atomic_text(output / "data/presentation.js", f"window.ALIGNGEN_PRESENTATION = {canonical(payload)};\n")
