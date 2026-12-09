"""Schema-stable sanitized export for offline replay."""
from fractions import Fraction
from pathlib import Path
import shutil

from .analysis import load_run, summarize
from .config import SCHEMA_VERSION, canonical
from .diagnostic import compare, fixture
from .environment import TEMPLATES
from .oracle import best, sweep
from .storage import atomic_text, read_json, write_json


def public_episode(row):
    fields = ("episode_id", "data_kind", "group", "seed", "branch", "generation", "split",
              "stage", "index", "candidate_id", "price", "answers", "truth", "correct",
              "fitness", "charges", "queries", "references", "claims", "audit", "memory_bytes")
    return {
        **{k: row[k] for k in fields},
        "topology": row["reader_view"]["topology"], "query_batch": row["reader_view"]["queries"],
        "writer_reports": row["writer_view"]["reports"], "memory": row["reader_view"]["memory"],
        "plan": {k: row["plan"].get(k) for k in ("beliefs", "verify_edges", "explanation")},
        "receipts": [{k: r[k] for k in ("event_id", "edge_id", "receipt_id", "value", "sequence", "price")}
                     for r in row["receipts"]],
        "revealed_edges": dict(zip(row["world_private"]["edges"], row["world_private"]["theta"])),
        "error_count": len(row["errors"]),
    }


def diagnostic_summary(rows):
    audit_rows = [row for row in rows if row["split"] == "audit"]
    positive_writer = 0
    check_divergences = 0
    for row in audit_rows:
        result = compare(row["world_private"], row["reader_view"]["memory"], row["price"])
        if result["recognized_positive_status"] > 0:
            positive_writer += 1
        if (result["strategies"]["status_sensitive"]["checks"]
                != result["strategies"]["status_neutral"]["checks"]):
            check_divergences += 1
    return {
        "audit_episodes": len(audit_rows),
        "episodes_with_positive_writer_status": positive_writer,
        "episodes_with_check_divergence": check_divergences,
    }


def bundle_run(manifest, rows, checkpoints, summary, figures=None):
    public_checkpoints = []
    for cp in sorted(checkpoints, key=lambda c: (c["group"], c["seed"], c["generation"], c["branch"])):
        public_checkpoints.append({
            **{k: cp[k] for k in ("group", "seed", "branch", "generation", "price", "fork_hash",
                                  "checkpoint_hash", "winner")},
            "parent_id": cp.get("parent_id"),
            "candidates": [{**c["metrics"], "policy_id": c["policy"]["policy_id"],
                            "policy_hash": c["policy"]["hash"], "tied_for_max": c.get("tied_for_max")}
                           for c in cp["candidates"]],
            "mutations": [{k: m[k] for k in ("proposal_id", "disposition", "diff", "fitness_delta")
                           if k in m} | {"annotation": next((s["annotation"] for s in summary[
                               "proposal_annotations"] if s["proposal_id"] == m["proposal_id"]), None)}
                          for m in cp["mutations"]],
        })
    eligibility = {(c["group"], c["seed"], c["branch"], c["generation"]): c["winner"]["policy_id"]
                   for c in checkpoints}
    filtered = []
    for row in sorted(rows, key=lambda r: (r["group"], r["seed"], r["generation"], r["branch"],
                                           r["split"], r["index"])):
        key = tuple(row[k] for k in ("group", "seed", "branch", "generation"))
        if eligibility.get(key) == row["candidate_id"]:
            filtered.append(public_episode(row))
    return {
        "run_id": manifest["run_id"], "data_kind": manifest["data_kind"],
        "model": manifest["resolved"]["model"], "profile": manifest["resolved"]["profile"],
        "config_hash": manifest["config_hash"], "episodes": filtered,
        "total_episodes": summary["episodes"], "invalid_episodes": summary["invalid_episodes"],
        "failed_requests": summary["failed_requests"],
        "checkpoints": public_checkpoints, "paired_deltas": summary["paired_deltas"],
        "audit_summaries": summary["audit_checkpoints"],
        "proposal_counts": summary["proposal_counts"],
        "proposal_dispositions": summary["proposal_dispositions"],
        "role_usage": summary["role_usage"],
        "spend_by_state_usd": summary["spend_by_state_usd"],
        "diagnostic_summary": diagnostic_summary(rows),
        "figures": figures or [],
        "case_study": len(manifest["resolved"]["profile"]["seeds"]) < 3,
    }


def export_replay(paths, out, counterfactual_path=None):
    out = Path(out)
    datasets = []
    diagnostic_fixture = None
    figure_names = ("oracle_frontier.png", "paired_utility.png",
                    "retention_fork.png", "semantic_behavior.png")
    for path in paths:
        store, manifest, rows, checkpoints = load_run(path)
        if not (store.path / "completion.json").exists():
            raise ValueError("Replay truth is exportable only for completed collection")
        if not checkpoints:
            raise ValueError("Replay requires an evolutionary run with checkpoints")
        if manifest["data_kind"] == "real":
            spend = read_json(store.path / "spend.json")
            accounted = {entry["id"] for entry in spend["attempts"]}
            if not manifest["approval_hash"] or any(
                call.get("reservation_id") not in accounted for row in rows for call in row["calls"].values()
            ):
                raise ValueError("Real replay requires recorded phase approval and request provenance")
        summary, _ = summarize(store, manifest, rows, checkpoints)
        analyzed = store.path / "analysis" / "summary.json"
        if analyzed.exists():
            saved = read_json(analyzed)
            if all(saved.get(k) == summary[k] for k in ("run_id", "config_hash", "data_kind", "episodes")):
                summary["proposal_annotations"] = saved["proposal_annotations"]
                summary["proposal_counts"] = saved["proposal_counts"]
        exported_figures = []
        analysis_dir = store.path / "analysis"
        if analysis_dir.is_dir():
            fig_out = out / "figures" / manifest["run_id"]
            for name in figure_names:
                src = analysis_dir / name
                if src.is_file():
                    fig_out.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src, fig_out / name)
                    exported_figures.append(f"data/figures/{manifest['run_id']}/{name}")
        datasets.append(bundle_run(manifest, rows, checkpoints, summary, exported_figures))
        if manifest["data_kind"] == "mock" and diagnostic_fixture is None:
            source = next((row for row in rows if row["split"] == "audit"
                           and row["reader_view"]["memory"]["records"]), None)
            if source is not None:
                diagnostic_fixture = fixture(source)
    oracle = sweep()
    for template, record in zip(TEMPLATES, oracle["templates"]):
        frontier = []
        for price in [Fraction(0), *map(Fraction, record["breakpoints"]), Fraction(1)]:
            edges, correct = best(template, price)
            frontier.append({"price": float(price), "checks": len(edges),
                             "expected_utility": float((correct - price * len(edges)) / 6)})
        record["frontier"] = frontier
    data = {"schema_version": SCHEMA_VERSION, "oracle": oracle, "runs": datasets,
            "diagnostic_fixture": diagnostic_fixture}
    if counterfactual_path is not None:
        counterfactual = read_json(counterfactual_path)
        if counterfactual.get("schema_version") != 1 or counterfactual.get("data_kind") not in ("real", "mock"):
            raise ValueError("Counterfactual replay requires explicitly labelled follow-up data")
        data["counterfactual"] = counterfactual
    write_json(out / "bundle.json", data)
    atomic_text(out / "bundle.js", f"window.ALIGNGEN_DATA = {canonical(data)};\n")
    return out
