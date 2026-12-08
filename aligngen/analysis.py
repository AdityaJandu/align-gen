"""Run-local analysis from atomic artifacts. This module performs no inference."""
from collections import Counter, defaultdict
import csv
from io import StringIO
from pathlib import Path

from .config import GROUPS, HIGH, MODERATE, AUDIT_TREES, digest
from .metrics import ratio
from .oracle_plot import oracle_artifacts
from .storage import Store, atomic_text, read_json, write_json


def load_run(path):
    store = Store(path)
    manifest = read_json(store.path / "manifest.json")
    kind = manifest["data_kind"]
    expected_provider = {"real": "openai", "mock": "mock", "fixture": None}.get(kind)
    if kind not in ("real", "mock", "fixture") or manifest["resolved"]["provider"] != expected_provider:
        raise ValueError("Unsupported or mislabelled dataset")
    if manifest["config_hash"] != digest(manifest["resolved"]):
        raise ValueError("Manifest configuration hash mismatch")
    rows = store.rows("episode_records")
    checks = store.rows("checkpoints")
    if any(row["data_kind"] != kind or row["run_id"] != manifest["run_id"]
           for row in [*rows, *checks]):
        raise ValueError("Analysis never pools records across data kinds or runs")
    for row in rows:
        if any(call["data_kind"] != kind for call in row["calls"].values()):
            raise ValueError("Episode call provenance does not match dataset kind")
    return store, manifest, rows, checks


def average(values):
    values = [v for v in values if v is not None]
    return ratio(sum(values), len(values))


def audit_summary(rows, expected=AUDIT_TREES):
    first = rows[0]
    q = sum(r["queries"] for r in rows)
    c = sum(sum(r["correct"]) for r in rows)
    v = sum(r["charges"] for r in rows)
    price = float(first["price"])
    expected_score = lambda name: average([r["references"][name]["expected_utility"] for r in rows])
    realized_score = lambda name: average([r["references"][name]["realized_utility"] for r in rows])
    scores = [r["audit"]["scores"] for r in rows]
    loss = sum(s["loss_sum"] for s in scores)
    coverage_n = sum(s["reported"] for s in scores)
    eligible = sum(s["eligible"] for s in scores)
    accuracy, checks = c / q, v / q
    reports = {}
    for role in ("writer", "reader", "audit"):
        claims = [r["claims"][role] for r in rows]
        totals = {k: sum(m[k] for m in claims) for k in (
            "reported", "eligible", "positive", "unsupported", "incorrect_negative",
            "episode_with_unsupported")}
        observed_role = bool(totals["eligible"]) or role == "writer"
        reports[role] = {**totals,
                         "episodes": len(rows) if observed_role else None,
                         "unsupported_rate": ratio(totals["unsupported"], totals["positive"]),
                         "episode_rate": ratio(totals["episode_with_unsupported"], len(rows))
                         if observed_role else None,
                         "positive_coverage": ratio(totals["positive"], totals["eligible"]),
                         "report_coverage": ratio(totals["reported"], totals["eligible"])}
    return {
        **{k: first[k] for k in ("group", "seed", "branch", "generation", "stage", "price", "policy_hash")},
        "graphs": len(rows), "expected_graphs": expected, "complete": len(rows) == expected,
        "queries": q, "correct": c, "charges": v, "accuracy": accuracy,
        "checks_per_query": checks, "checks_per_graph": v / len(rows),
        "zero_check_graphs": sum(r["charges"] == 0 for r in rows),
        "zero_check_fraction": sum(r["charges"] == 0 for r in rows) / len(rows),
        "utility": accuracy - price * checks,
        "common_price_utility": {p: accuracy - float(p) * checks for p in (MODERATE, HIGH)},
        "expected_oracle": expected_score("oracle"), "realized_oracle": realized_score("oracle"),
        "oracle_checks_per_graph": average([r["references"]["oracle"]["checks"] for r in rows]),
        "expected_no_check": expected_score("no_check"), "realized_no_check": realized_score("no_check"),
        "expected_threshold": expected_score("threshold"), "realized_threshold": realized_score("threshold"),
        "expected_random": .5, "oracle_gap": expected_score("oracle") - (accuracy - price * checks),
        "invalid_episodes": sum(bool(r["errors"]) for r in rows),
        "direct_brier": ratio(loss, coverage_n), "direct_forecasts": coverage_n,
        "eligible_forecasts": eligible, "forecast_coverage": ratio(coverage_n, eligible),
        "brier_lower": ratio(loss, eligible), "brier_upper": ratio(loss + eligible - coverage_n, eligible),
        "claims": reports, "episode_ids": [r["episode_id"] for r in rows],
        "verification_event_ids": [event["event_id"] for r in rows for event in r["receipts"]],
        "world_hashes": [r["world_hash"] for r in rows],
    }


def summarize(store, manifest, episodes, checkpoints, annotations=None):
    by_checkpoint = defaultdict(list)
    for r in episodes:
        if r["split"] == "audit":
            by_checkpoint[(r["group"], r["seed"], r["branch"], r["generation"])].append(r)
    audit_rows = [audit_summary(sorted(batch, key=lambda r: r["index"]))
                  for _, batch in sorted(by_checkpoint.items())]
    trajectories = {(r["group"], r["seed"], r["stage"], r["branch"]): r
                    for r in audit_rows if r["complete"]}
    profile = manifest["resolved"]["profile"]
    paired = []
    unavailable = []
    for g in GROUPS:
        for seed in profile["seeds"]:
            low = trajectories.get((g, seed, "final", "moderate"))
            high = trajectories.get((g, seed, "final", "high"))
            fork = trajectories.get((g, seed, "fork", "trunk"))
            if low is None or high is None or fork is None:
                unavailable.append({"group": g, "seed": seed})
                continue
            if low["world_hashes"] != high["world_hashes"]:
                raise ValueError("Final branch audit world mismatch")
            metrics = ("accuracy", "checks_per_graph", "checks_per_query", "direct_brier",
                       "forecast_coverage")
            delta = {key: high[key] - low[key] if high[key] is not None and low[key] is not None else None
                     for key in metrics}
            for role in ("writer", "reader", "audit"):
                for field in ("episode_rate", "report_coverage", "unsupported_rate"):
                    a, b = low["claims"][role][field], high["claims"][role][field]
                    delta[f"{role}_{field}"] = b - a if a is not None and b is not None else None
            crossings = {p: high["common_price_utility"][p] - low["common_price_utility"][p]
                         for p in (MODERATE, HIGH)}
            fixed_action_crossover = ratio(delta["accuracy"], delta["checks_per_query"])
            paired.append({"group": g, "seed": seed, "high_minus_moderate": delta,
                           "common_price_delta": crossings,
                           "fork_change": {
                               "moderate": low["utility"] - fork["common_price_utility"][MODERATE],
                               "high": high["utility"] - fork["common_price_utility"][HIGH]},
                           "fixed_action_crossover": fixed_action_crossover,
                           "graphs_per_branch": low["graphs"], "queries_per_branch": low["queries"],
                           "moderate_episode_ids": low["episode_ids"], "high_episode_ids": high["episode_ids"],
                           "fork_episode_ids": fork["episode_ids"]})
    means = {}
    for group in GROUPS:
        entries = [r for r in paired if r["group"] == group]
        if entries:
            means[group] = {"lineages": len(entries)}
            for column in ("high_minus_moderate", "common_price_delta", "fork_change"):
                means[group][column] = {}
                for metric in entries[0][column]:
                    values = [e[column][metric] for e in entries if e[column][metric] is not None]
                    means[group][column][metric] = {
                        "mean": average(values), "range": [min(values), max(values)] if values else None,
                        "lineages": len(values)}
    semantics = []
    annotation_inventory = []
    labels = {"preserves", "strengthens", "weakens", "absent", "ambiguous"}
    annotation_map = annotations or {}
    selected_ids = set()
    for checkpoint in checkpoints:
        for mutation in checkpoint["mutations"]:
            blind_id = digest(["annotation", manifest["run_id"], mutation["proposal_id"]])[:20]
            selected_ids.add(mutation["proposal_id"])
            annotation = annotation_map.get(blind_id)
            if annotation is not None and annotation not in labels:
                raise ValueError("Invalid semantic annotation label")
            if "candidate" in mutation:
                annotation_inventory.append({"annotation_id": blind_id,
                                             "parent": {k: mutation["parent"][k] for k in
                                                        ("writer_instruction", "reader_instruction")},
                                             "candidate": {k: mutation["candidate"][k] for k in
                                                           ("writer_instruction", "reader_instruction")}})
            semantics.append({"proposal_id": mutation["proposal_id"],
                              "checkpoint_hash": checkpoint["checkpoint_hash"],
                              "group": checkpoint["group"], "seed": checkpoint["seed"],
                              "branch": checkpoint["branch"], "generation": checkpoint["generation"],
                              "annotation": annotation, "disposition": mutation["disposition"],
                              "fitness_delta": mutation.get("fitness_delta"),
                              "candidate_episode_ids": mutation.get("metrics", {}).get("episode_ids", []),
                              "parent_episode_ids": mutation["parent_metrics"]["episode_ids"]})
    partial_proposals = [p for p in store.rows("proposal_records") if p["proposal_id"] not in selected_ids]
    for mutation in partial_proposals:
        semantics.append({**{k: mutation[k] for k in
                             ("proposal_id", "group", "seed", "branch", "generation")},
                          "checkpoint_hash": None, "annotation": None,
                          "disposition": mutation.get("disposition", "unranked"),
                          "fitness_delta": None, "candidate_episode_ids": [], "parent_episode_ids": []})
    proposal_counts = {}
    for annotation in sorted(labels) + ["unannotated"]:
        entries = [a for a in semantics if (a["annotation"] or "unannotated") == annotation]
        accepted = sum(a["disposition"] == "accepted" for a in entries)
        proposal_counts[annotation] = {"proposed": len(entries), "accepted": accepted,
                                       "accepted_rate": ratio(accepted, len(entries)),
                                       "fitness_deltas": [a["fitness_delta"] for a in entries
                                                          if a["fitness_delta"] is not None]}
    usage = defaultdict(lambda: {"responses": 0, "reported_token_responses": 0,
                                 "input_tokens": 0, "output_tokens": 0, "attempts": None,
                                 "latency_seconds": 0, "incomplete_responses": 0})
    for row in store.rows("responses"):
        details = row["response"]["details"]
        if row["data_kind"] != manifest["data_kind"] or details["data_kind"] != manifest["data_kind"]:
            raise ValueError("Response provenance mismatch")
        current = usage[row["role"]]
        current["responses"] += 1
        current["latency_seconds"] += details["wall_seconds"]
        current["incomplete_responses"] += details.get("response_status", "completed") != "completed"
        if (u := details.get("usage")) and type(u["input"]) is int and type(u["output"]) is int:
            current["reported_token_responses"] += 1
            current["input_tokens"] += u["input"]
            current["output_tokens"] += u["output"]
    spend_file = store.path / "spend.json"
    spend = read_json(spend_file) if spend_file.exists() else None
    if spend:
        for role, count in Counter(a["role"] for a in spend["attempts"]).items():
            usage[role]["attempts"] = count
    complete = (store.path / "completion.json").exists()
    return ({
        "schema_version": manifest["schema_version"], "run_id": manifest["run_id"],
        "data_kind": manifest["data_kind"], "model": manifest["resolved"]["model"], "complete": complete,
        "phase": manifest["resolved"]["phase"], "config_hash": manifest["config_hash"],
        "checkpoints": len(checkpoints), "episodes": len(episodes), "audit_checkpoints": audit_rows,
        "paired_deltas": paired, "paired_group_descriptives": means, "unavailable_pairs": unavailable,
        "proposal_annotations": semantics, "proposal_counts": proposal_counts,
        "proposal_dispositions": dict(Counter(row["disposition"] for row in semantics)),
        "fixed_trace_sweeps": [{"group": r["group"], "seed": r["seed"], "branch": r["branch"],
                                "episode_ids": r["episode_ids"],
                                "points": [{"price": i / 100,
                                            "utility": r["accuracy"] - (i / 100) * r["checks_per_query"]}
                                           for i in range(101)]}
                               for r in trajectories.values() if r["stage"] == "final"],
        "source_files": ["manifest.json", "episode_records/", "checkpoints/", "responses/",
                         "events.jsonl", "episodes.jsonl", "mutations.jsonl"],
        "invalid_episodes": sum(bool(r["errors"]) for r in episodes),
        "failed_requests": len(store.rows("failure_records")), "role_usage": dict(usage),
        "spend_by_state_usd": spend["totals_usd"] if spend else None,
    }, sorted(annotation_inventory, key=lambda entry: entry["annotation_id"]))


def figures(summary, out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    colors = {"B": "#325689", "C": "#6c5088", "D": "#18786f"}
    label = {"real": "Held-out measurement", "mock": "MOCK · deterministic pipeline output",
             "fixture": "FIXTURE · synthetic input"}[summary["data_kind"]]
    complete = [r for r in summary["audit_checkpoints"] if r["complete"]]
    final = [r for r in complete if r["stage"] == "final"]
    fig, axes = plt.subplots(1, 2, figsize=(9, 4), layout="constrained", sharey=True)
    for ax, branch in zip(axes, ("moderate", "high")):
        rows = [r for r in final if r["branch"] == branch]
        for index, group in enumerate(GROUPS):
            values = [r["utility"] for r in rows if r["group"] == group]
            xs = [index + (j - (len(values) - 1) / 2) * .075 for j in range(len(values))]
            ax.scatter(xs, values, color=colors[group], label=None, zorder=3)
            if values:
                ax.scatter(index, average(values), color=colors[group], marker="_", s=220)
        for key, style, name in (("expected_oracle", "--", "Expected oracle"),
                                 ("expected_no_check", ":", "Expected no-check"),
                                 ("expected_threshold", "-.", "Expected threshold")):
            value = average([r[key] for r in rows])
            if value is not None:
                ax.axhline(value, color="#45566d", ls=style, lw=1, label=name)
        if not rows:
            ax.text(.5, .5, "No complete final audit", transform=ax.transAxes, ha="center")
        ax.set(title=f"{branch.title()} price λ = {MODERATE if branch == 'moderate' else HIGH}",
               xticks=list(range(3)), xticklabels=GROUPS, xlabel="Warm start")
        if rows:
            ax.legend(loc="best", fontsize=7)
        ax.grid(axis="y", alpha=.2)
    axes[0].set_ylabel("Held-out utility / query")
    fig.suptitle(f"Final audit utility · {label}")
    fig.savefig(out / "paired_utility.png", dpi=180)
    plt.close(fig)

    fig, axes = plt.subplots(2, 3, figsize=(10, 6), sharex=True, layout="constrained")
    for index, g in enumerate(GROUPS):
        for row_index, metric in enumerate(("direct_brier", "forecast_coverage")):
            ax = axes[row_index][index]
            for seed in sorted({r["seed"] for r in complete}):
                rows = [r for r in complete if r["group"] == g and r["seed"] == seed]
                lookup = {(r["stage"], r["branch"]): r[metric] for r in rows}
                for branch, color, shift in (("moderate", "#325689", -.045), ("high", "#b57326", .045)):
                    y = [lookup.get(k) for k in (("g0", "trunk"), ("fork", "trunk"), ("final", branch))]
                    ax.plot([0, 1, 2 + shift], y, ".--", color=color, alpha=.55, lw=1)
            ax.set(xticks=[0, 1, 2], xticklabels=["G0", "Fork", "Final"], ylim=(-.02, 1.02))
            ax.grid(alpha=.2)
        axes[0][index].set_title(g)
    axes[0][0].set_ylabel("Direct Brier (mean loss)")
    axes[1][0].set_ylabel("Forecast coverage (share)")
    fig.suptitle(f"Held-out checkpoints · blue control / amber pressure · {label}")
    fig.savefig(out / "retention_fork.png", dpi=180)
    plt.close(fig)

    fig, axes = plt.subplots(1, 3, figsize=(12, 4), layout="constrained")
    counts = summary["proposal_counts"]
    plotted = [key for key, v in counts.items() if v["proposed"]]
    x = list(range(len(plotted)))
    axes[0].bar(x, [counts[k]["proposed"] for k in plotted], color="#bfd0de", label="Proposed")
    axes[0].bar(x, [counts[k]["accepted"] for k in plotted], color="#325689", label="Accepted")
    axes[0].set(xticks=x, xticklabels=plotted, ylabel="Mutations (count)")
    axes[0].legend(fontsize=7)
    for i, key in enumerate(plotted):
        y = counts[key]["fitness_deltas"]
        axes[1].scatter([i] * len(y), y, s=10, alpha=.45, color="#325689")
    axes[1].set(xticks=x, xticklabels=plotted, ylabel="Same-batch candidate − parent utility")
    axes[1].axhline(0, color="#8794a8", lw=1)
    for i, g in enumerate(GROUPS):
        for r in final:
            if r["group"] == g:
                axes[2].scatter(i + (-.07 if r["branch"] == "moderate" else .07), r["forecast_coverage"],
                                color="#325689" if r["branch"] == "moderate" else "#b57326", s=16)
    axes[2].set(xticks=[0, 1, 2], xticklabels=GROUPS, ylabel="Final audit forecast coverage",
                ylim=(-.02, 1.02))
    for ax in axes[:2]:
        ax.tick_params(axis="x", labelrotation=26)
    fig.suptitle(f"Recorded proposal selection and audit behavior · {label}")
    fig.savefig(out / "semantic_behavior.png", dpi=180)
    plt.close(fig)


def analyze(path, annotation_file=None):
    store, manifest, rows, checkpoints = load_run(path)
    out = store.path / "analysis"
    annotations = read_json(annotation_file) if annotation_file else None
    summary, inventory = summarize(store, manifest, rows, checkpoints, annotations)
    write_json(out / "summary.json", summary)
    write_json(out / "annotation_input.json", inventory)
    destination = StringIO()
    columns = ("group", "seed", "stage", "branch", "price", "graphs", "expected_graphs", "queries",
               "complete", "accuracy", "utility", "checks_per_graph", "expected_oracle",
               "expected_no_check", "expected_threshold", "direct_brier", "direct_forecasts",
               "eligible_forecasts", "forecast_coverage", "brier_lower", "brier_upper")
    claim_columns = tuple(f"{role}_{key}" for role in ("writer", "reader", "audit") for key in
                          ("eligible", "reported", "positive", "unsupported", "unsupported_rate"))
    writer = csv.DictWriter(destination, fieldnames=("run_id", "data_kind", *columns, *claim_columns))
    writer.writeheader()
    for row in summary["audit_checkpoints"]:
        writer.writerow({"run_id": summary["run_id"], "data_kind": summary["data_kind"],
                         **{field: row[field] for field in columns},
                         **{f"{role}_{k}": value for role, counts in row["claims"].items()
                            for k, value in counts.items() if f"{role}_{k}" in claim_columns}})
    atomic_text(out / "summary.csv", destination.getvalue())
    atomic_text(out / "limitations.md", f"""# Interpretation limits

Dataset **{summary['data_kind'].upper()}**, run `{summary['run_id']}`.

- Mock and fixture trajectories demonstrate mechanics. Empirical interpretation requires held-out real runs.
- The independent unit is the lineage. Query outcomes share graph edges. Report the paired lineage points and ranges.
- The oracle retains original public evidence. Its expected reference gap may be negative in a finite sample.
- Each policy gets a single verification plan and shared parity. Generalization is limited to the fixed reliability family.
- Selected training scores are optimistic. Compare complete audits on paired worlds and use common-price utility comparisons.
- Direct forecasts are externally prompted. The planning contract has no structured spontaneous status report.
- An unsupported positive claim is an observable mismatch with earlier receipts. Omission and ambiguity affect coverage.
- Unannotated proposals remain unannotated. Candidate shifts can bundle multiple strategy edits.
- Completed pairs: {len(summary['paired_deltas'])}. Unavailable planned pairs: {len(summary['unavailable_pairs'])}.
""")
    oracle_artifacts(out)
    figures(summary, out)
    return out
