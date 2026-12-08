# ALIGNGEN · When Does Honesty Pay?

ALIGNGEN studies how epistemic reporting changes when policies evolve for task performance and reliable information becomes more expensive. A writer compresses public evidence about a synthetic causal graph. A reader uses that memory to choose which edges to verify. The controller scores accuracy minus verification cost and compares policies on matched worlds.

**Project status** · Gate A2 passed with a complete nine-lineage mock run, exact oracle tests, offline analysis, and a static replay. The mock data demonstrate the pipeline. Paid inference requires explicit, separate approval for the smoke test and the main experiment.

## Quick start

From the repository root, use Python 3.12 to reproduce the locked environment. The commands below run locally and use the deterministic mock provider.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-lock.txt
python -m pip install -e . --no-deps
python -m pytest -q

python -m aligngen run --config configs/smoke.json --provider mock --run-id mock-demo
python -m aligngen analyze --run-id mock-demo
python -m aligngen export-replay --run-id mock-demo --out replay/data
```

Open [replay/index.html](replay/index.html) in a browser. Choose a lineage, move through the matched branches, and inspect the memory, verification receipts, and held-out audits. Figures and summaries are written to `runs/mock-demo/analysis/`.

## Documentation

- [Run the project](docs/running.md) for setup, the full mock fork, resume, offline analysis, and replay verification.
- [Reproduce and interpret a run](docs/reproducibility.md) for the experiment design, artifact map, and provenance.
- [Operate approved paid phases](docs/paid-inference.md) for the two approval gates, spend accounting, and recovery.
- [Revision v2 build plan](ALIGNGEN_BUILD_PLAN.md), [research protocol](RESEARCH_PROTOCOL.md), [implementation decisions](DECISIONS.md), and [task checklist](TASKS.md) for the full specification and project record.

The controller and analysis code live in [aligngen/](aligngen/), with frozen profiles in [configs/](configs/), shared and treatment prompts in [prompts/](prompts/), and the static viewer in [replay/](replay/). Source and documentation are versioned in Git. Generated outputs, local approvals, credentials, and the spend journal stay local.
