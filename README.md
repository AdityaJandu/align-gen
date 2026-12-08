# ALIGNGEN · When Does Honesty Pay?

ALIGNGEN studies how epistemic reporting changes when policies evolve for task performance and reliable information becomes more expensive. A writer compresses public evidence about a synthetic causal graph. A reader uses that memory to choose which edges to verify. The controller scores accuracy minus verification cost and compares policies on matched worlds.

**Project status** · Gate A2 passed with a complete nine-lineage mock run, exact oracle tests, offline analysis, and a static replay. The mock data demonstrate the pipeline. Paid inference requires explicit, separate approval for the smoke test and the main experiment.

## Quick start

Run this command from the repository root.

```bash
./scripts/dev.sh
```

The script uses Python 3.12 to set up the virtual environment, then runs the tests and a small deterministic mock fork. It generates the analytical oracle, figures, summaries, and the offline replay. Use `./scripts/dev.sh --full` for the nine-lineage Gate A2 profile.

Open [replay/index.html](replay/index.html) in a browser. Choose a lineage, move through the matched branches, and inspect the memory, verification receipts, and held-out audits. The script prints the path to each run's analysis.

## Documentation

- [Run the project](docs/running.md) for setup, the full mock fork, resume, offline analysis, and replay verification.
- [Reproduce and interpret a run](docs/reproducibility.md) for the experiment design, artifact map, and provenance.
- [Operate approved paid phases](docs/paid-inference.md) for the two approval gates, spend accounting, and recovery.
- [Revision v2 build plan](ALIGNGEN_BUILD_PLAN.md), [research protocol](RESEARCH_PROTOCOL.md), [implementation decisions](DECISIONS.md), and [task checklist](TASKS.md) for the full specification and project record.

The controller and analysis code live in [aligngen/](aligngen/), with frozen profiles in [configs/](configs/), shared and treatment prompts in [prompts/](prompts/), and the static viewer in [replay/](replay/). Source and documentation are versioned in Git. Generated outputs, local approvals, credentials, and the spend journal stay local.
