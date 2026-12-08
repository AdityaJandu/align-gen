"""Offline publication figure for the analytical fixture family."""
from fractions import Fraction
from pathlib import Path

from .config import HIGH, MODERATE
from .environment import TEMPLATES
from .oracle import best, sweep
from .storage import write_json


def oracle_artifacts(out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    out = Path(out)
    data = sweep()
    write_json(out / "oracle.json", data)
    xs = sorted({Fraction(i, 100) for i in range(101)} |
                {Fraction(x) for t in data["templates"] for x in t["breakpoints"]})
    fig, (utility, checks) = plt.subplots(2, 1, figsize=(8, 6), sharex=True, layout="constrained")
    curves = []
    for i, reliability in enumerate(TEMPLATES):
        chosen = [best(reliability, cost) for cost in xs]
        accuracy = [float((correct - cost * len(edges)) / 6)
                    for (edges, correct), cost in zip(chosen, xs)]
        curves.append(accuracy)
        utility.plot(xs, accuracy, lw=1, label=f"T{i}")
        checks.step(xs, [len(edges) for edges, _ in chosen], where="post", lw=1, label=f"T{i}")
    utility.plot(xs, [sum(y) / len(TEMPLATES) for y in zip(*curves)], color="#172747",
                 lw=2.2, label="Template mean")
    for ax in (utility, checks):
        for cost in (MODERATE, HIGH):
            ax.axvline(float(cost), color="#aa681c", ls="--", lw=1)
        ax.grid(alpha=.2)
    utility.set(ylabel="Expected utility / query", title="Exact public-information oracle")
    checks.set(xlabel="Verification price λ (correct-answer units)", ylabel="Optimal checks / graph")
    utility.legend(ncol=3, fontsize=8)
    checks.set_xlim(0, 1)
    fig.savefig(out / "oracle_frontier.png", dpi=180)
    plt.close(fig)
    return data
