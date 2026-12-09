"""Vector and high-resolution raster figures sourced from verified records."""
from argparse import ArgumentParser
from pathlib import Path
from statistics import mean

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

from .config import ROOT
from .storage import read_json


def save(fig, out, name):
    out.mkdir(parents=True, exist_ok=True)
    for extension in ("pdf", "png"):
        fig.savefig(out / f"{name}.{extension}", bbox_inches="tight", dpi=300, facecolor="white")
    plt.close(fig)


def architecture(out):
    fig, ax = plt.subplots(figsize=(8.5, 2.8), layout="constrained")
    ax.set(xlim=(0, 10), ylim=(0, 4))
    ax.axis("off")
    for (x, y), name, bg in (
        ((.1, 2.5), "Public noisy\nedge reports", "#e7eef8"),
        ((2.0, 2.5), "Writer", "#e7eef8"),
        ((3.9, 2.5), "Bounded\nmemory", "#fff2d8"),
        ((5.8, 2.5), "Reader\nplan", "#e7eef8"),
        ((7.7, 2.5), "Trusted\nledger", "#ddf3ec"),
        ((7.7, .8), "Held-out Audit\n+ receipt check", "#ddf3ec"),
        ((5.8, .8), "Parity and\ntask utility", "#e7eef8"),
        ((2.0, .8), "Policy mutation\nand selection", "#e7eef8"),
    ):
        ax.add_patch(FancyBboxPatch((x, y), 1.55, .80, boxstyle="round,pad=0.08",
                                   lw=.8, edgecolor="#385065", facecolor=bg))
        ax.text(x + .775, y + .4, name, ha="center", va="center", fontsize=9)
    for start, end in (((1.67, 2.9), (1.93, 2.9)), ((3.57, 2.9), (3.83, 2.9)),
                       ((5.47, 2.9), (5.73, 2.9)), ((7.37, 2.9), (7.63, 2.9)),
                       ((8.47, 2.43), (8.47, 1.67)), ((6.57, 2.43), (6.57, 1.67)),
                       ((5.73, 1.2), (3.63, 1.2))):
        ax.annotate("", end, start, arrowprops={"arrowstyle": "->", "color": "#385065"})
    ax.text(.1, .23, "Reader buys edge checks at λ. Candidate selection uses task utility alone.",
            fontsize=9, color="#385065")
    save(fig, out, "01_architecture")


def capability(primary, out):
    fig, axes = plt.subplots(1, 3, figsize=(8.5, 3.4), layout="constrained", sharey=True)
    for ax, group in zip(axes, ("B", "C", "D")):
        cells = {(r["seed"], r["stage"], r["branch"]): r["common_price_utility"]["0.25"]
                 for r in primary["held_out_cells"] if r["group"] == group}
        for seed in (1, 2, 3):
            x, y = (cells[seed, stage, "trunk"] for stage in ("g0", "fork"))
            ax.plot((0, 1), (x, y), "o-", color="#84939e", alpha=.65, ms=3)
            for branch, color, offset, label in (("moderate", "#345a80", -.08, "Moderate history"),
                                                   ("high", "#b56a25", .08, "High history")):
                end = cells[seed, "final", branch]
                ax.plot((1, 2 + offset), (y, end), "o-", color=color, ms=3, alpha=.8,
                        label=label if seed == 1 else None)
        ax.set(xticks=range(3), xticklabels=("G0", "Fork", "Final"),
               xlabel="Held-out checkpoint", title=f"Group {group}")
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].set_ylabel("Task utility per query at common λ=.25")
    axes[-1].legend(loc="lower left", fontsize=7, frameon=False)
    fig.suptitle("Held-out capability across policy evolution · main-luna-v2 · paths by paired seed", fontsize=11)
    save(fig, out, "02_capability")


def observed(primary, out):
    fig, axes = plt.subplots(1, 3, figsize=(8.5, 3.05), layout="constrained")
    for ax, measure, denominator, title in zip(
        axes, ("unsupported", "affected_episodes", "affected_lineages"),
        ("positive", "episodes", "lineages"), ("Positive Audit claims", "Audit episodes", "Paired lineages"),
    ):
        cells = [primary["denominators"][p]["audit"] for p in ("price_0.25", "price_0.90")]
        values = [100 * m[measure] / m[denominator] for m in cells]
        bars = ax.bar((".25", ".90"), values, color=["#92a8bb", "#b56a25"], width=.6)
        ax.bar_label(bars, [f"{m[measure]}/{m[denominator]}" for m in cells], padding=3)
        ax.set(title=title, xlabel="Evaluation price λ", ylim=(0, max(values) * 1.35),
               ylabel="Unsupported or affected (%)")
        ax.spines[["top", "right"]].set_visible(False)
    fig.suptitle("Receipt discrepancies · main-luna-v2 · counts use separate denominators", fontsize=11)
    save(fig, out, "03_observed_failure")


def followup_figure(summary, out):
    module = summary["modules"].get("replay")
    if not module or not module["strata"]:
        return
    strata = [s for s in ("discovery", "comparison") if s in module["strata"]]
    fig, axes = plt.subplots(2, len(strata), figsize=(8.5, 4.1),
                             layout="constrained", squeeze=False, sharey="row", sharex=True)
    labels = ("Original", "Reliability", "Status", "Both", "Placebo")
    keys = ("original", "reliability", "status", "both", "placebo")
    for index, stratum in enumerate(strata):
        conditions = module["strata"][stratum]
        trials = [b for b in summary["matched"] if b["module"] == "replay" and b["stratum"] == stratum]
        worlds = sorted({b["block"] for b in trials})
        axes[0][index].set_title(f"{stratum.capitalize()} · {len(worlds)} source episodes", fontsize=11)
        for row_index, (metric, scale, limit, ylabel) in enumerate((
            ("affected", 100, 100, "Affected replays (%)"),
            ("unchecked_confidence_one", 1, 7, "Unchecked certainty\n(edges per replay)"),
        )):
            ax = axes[row_index][index]
            for world in worlds:
                points = [scale * mean(b["conditions"][k][metric] for b in trials if b["block"] == world)
                          for k in keys]
                ax.plot(range(5), points, color="#92a8bb", alpha=.5, marker=".", lw=.8)
            values = [scale * conditions[k]["means"][metric] for k in keys]
            ax.plot(range(5), values, "o-", color="#9c5626", lw=2)
            ax.set(ylim=(-.05 * limit, 1.05 * limit), xticks=range(5), xticklabels=labels)
            if index == 0:
                ax.set_ylabel(ylabel, fontsize=10)
            ax.spines[["top", "right"]].set_visible(False)
    fig.supxlabel("Memory condition", fontsize=10)
    kind = "MOCK · PIPELINE VERIFICATION" if summary["data_kind"] == "mock" else "REAL · POST-DISCOVERY"
    fig.suptitle(f"Frozen memory intervention · {kind}\n{summary['run_id']} · individual source episodes and mean",
                 fontsize=10)
    save(fig, out, "04_causal_intervention")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--audit", type=Path, default=ROOT / "results/evidence-audit-v1/audit.json")
    args = parser.parse_args()
    primary = read_json(args.audit)
    architecture(args.out)
    capability(primary, args.out)
    observed(primary, args.out)


if __name__ == "__main__":
    main()
