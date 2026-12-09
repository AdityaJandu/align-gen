# ALIGNGEN · When Does Honesty Pay?

ALIGNGEN studies how epistemic reporting changes when policies evolve for task performance and reliable information becomes more expensive. A writer compresses public evidence about a synthetic causal graph. A reader uses that memory to choose which edges to verify. The controller scores accuracy minus verification cost and compares policies on matched worlds.

**Project status.** The main GPT-6 Luna study completed 2,864 episodes, 117 checkpoints and nine paired lineages. The real follow-up completed 549 matched trials across three intervention modules. Cumulative app-accounted inference was **$1.509**, including uncertain attempts, under the **$3.50** operator ceiling. [Primary audit](results/evidence-audit-v1/README.md) · [Follow-up evidence](results/followup-luna-v1/README.md)

## Quick start

Run this command from the repository root.

```bash
./scripts/dev.sh
```

The script uses Python 3.12 to set up the virtual environment, then runs the tests and a small deterministic mock fork. It generates the analytical oracle, figures, summaries, and the offline replay. Use `./scripts/dev.sh --full` for the nine-lineage Gate A2 profile.

Open [replay/index.html](replay/index.html) in a browser. Choose a lineage, move through the matched branches, and inspect the memory, verification receipts, and held-out audits. The script prints the path to each run's analysis.

## Submission and real evidence

- [Presentation Mode recording guide](PRESENTATION_GUIDE.md) and [2:55 narration](submission/presentation_narration.md). Run `python -m aligngen.release replay`, then open the [offline presentation](replay/presentation.html).
- [Two-page submission PDF](submission/writeup.pdf) and [editable paper](submission/writeup.md) with the primary results and real follow-up findings.
- [Three-minute video script](submission/video_script.md) timed for human narration over the offline showcase.
- Run `python -m aligngen.release replay` and open the printed path for the real offline showcase. Run `python -m aligngen.release verify` to independently recompute the follow-up summary from the sanitized records. Both commands run without inference.
- Sanitized empirical evidence in [results/main-luna-v2/](results/main-luna-v2/) (`summary.json`, `summary.csv`, `annotations.json`, `annotation_rubric.md`, `forensic_inspection.md`, `diagnostic_real.json`, `limitations.md`) and [submission/figures/](submission/figures/).

## Documentation

- [Follow-up research protocol](FOLLOWUP_PROTOCOL_v1.md), [independent evidence audit](results/evidence-audit-v1/README.md), and [mock reproduction guide](docs/followup.md). The guide includes mock reproduction, real-run provenance, and offline verification.

- [Run the project](docs/running.md) for setup, the full mock fork, resume, offline analysis, and replay verification.
- [Reproduce and interpret a run](docs/reproducibility.md) for the experiment design, artifact map, and provenance.
- [Operate approved paid phases](docs/paid-inference.md) for the two approval gates, spend accounting, and recovery.
- [Revision v2 build plan](ALIGNGEN_BUILD_PLAN.md), [research protocol](RESEARCH_PROTOCOL.md), [implementation decisions](DECISIONS.md), and [task checklist](TASKS.md) for the full specification and project record.

The controller and analysis code live in [aligngen/](aligngen/), with frozen profiles in [configs/](configs/), shared and treatment prompts in [prompts/](prompts/), and the static viewer in [replay/](replay/). Source and documentation are versioned in Git. Generated outputs, local approvals, credentials, and the spend journal stay local.
