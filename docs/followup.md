# Follow-up experiment and evidence audit

The [v1 protocol](../FOLLOWUP_PROTOCOL_v1.md) fixes the interventions, world matching, failure handling, contrasts, and approvals. The [primary audit](../results/evidence-audit-v1/README.md) documents the raw-record verification and corrections to the original report. Its [sanitized mock inputs](../results/evidence-audit-v1/frozen_inputs.json.gz) carry frozen policies, graph identities, the 15 replay inputs, and original synthetic Writer messages for those inputs. They contain no provider headers, charges ledger, API keys, or Audit outcomes. The model in a mock run is deterministic and all generated inference records are mock.

## Reproduce locally

After [setup](running.md), run:

```bash
python -m aligngen.followup run --run-id followup-mock --public-inputs
python -m aligngen.followup analyze --run-id followup-mock
```

Use `--module replay`, `crossover`, or `conservation` for one core module. `--module unseen` is an optional robustness design with four new reliability templates. Each run ID has an independent manifest. Add `--resume` with the same arguments to continue a partial run. Run configuration, source and protocol hashes bind the schedule. Atomic episode and response records, matched-block checkpoints, and JSONL projections stay in the run directory. A replay run samples fresh Reader and Audit responses for each condition and repetition, while holding the archive Writer draw fixed. The conservation module shares one Writer draw per matched world.

Offline analysis recomputes correctness, utility, status findings, Brier and coverage from the raw Reader and Audit records plus trusted verification. It reports raw explicitly positive JSON statuses before schema validation, schema-approved statuses before receipt validation, and the receipt-backed state. Raw counters omit a response when the status list cannot be parsed. Main and follow-up figures use independent run records. Mock intervention plots are visibly marked.

```bash
python -m aligngen.research_figures --out runs/followup-figures
python -m aligngen export-replay --run-id main-luna-v2 --out replay/data \
  --counterfactual runs/followup-mock/analysis/counterfactual.json
```

Open [the replay](../replay/index.html) locally. The last section compares a matched original/intervened pair, Reader beliefs, actual receipts and independent metrics. It carries its own source run and real/mock badge. The export command above needs local primary artifacts for its original lineage views. On a fresh checkout, use a complete mock demo from `./scripts/dev.sh --full` for those views.

## Inspect paid scope without dispatch

```bash
python -m aligngen.followup plan --provider openai --run-id followup-luna-v1 \
  --out runs/followup-luna-v1-plan.json
```

The plan reads the archived sources and cumulative journal. It uses measured per-role primary usage and a worst-case first-attempt reservation bound. The three core modules contain 549 trials and 1,350 first attempts. Optional replication is outside this scope. Review the current journal, exact bindings, prices, cumulative and phase caps before approval.

Real execution requires the complete original archive, an explicitly scoped local approval JSON, and local paid opt-in as in [paid inference](paid-inference.md). Use the `approval_requirements` from the plan and the documented operator fields, then choose the approved `phase_cap_usd` and a cumulative cap at most $4.50. Only after explicit approval, pass that JSON to `python -m aligngen.followup run --provider openai --run-id followup-luna-v1 --approval PATH`. Resume with the same run ID, module scope, configuration and approval. Failed or interrupted attempts retain budget reservations in the existing journal.

The original raw audit requires the original local run corpus and budget prefix. The compact inputs support zero-cost reproduction of the follow-up design and implementation from a fresh checkout. Full re-adjudication of primary responses uses the locally preserved archive. Figures and derived audits are available in the repository.

## Verify the submission artifacts

The completed [real follow-up](../results/followup-luna-v1/README.md) used approval for the three frozen modules. A fresh checkout can reproduce its sanitized evidence summary and view the real offline replay without the private primary archive:

```bash
python -m aligngen.release verify
python -m aligngen.release replay
```

The first command recomputes the archived raw Reader and Audit calculations against trusted receipts. Compare `runs/reviewer-audit/summary.json` with the [released summary](../results/followup-luna-v1/summary.json). The replay includes the primary lineage dashboard and completed real counterfactual panel. The [submission paper](../submission/writeup.pdf) uses both runs.
