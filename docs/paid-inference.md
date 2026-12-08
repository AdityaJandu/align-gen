# Paid inference operations

The default provider is mock. Real inference has two approval gates. Gate A2 covers a bounded smoke run after the offline mock demo. Gate B1 requires a separate approval for the frozen main configuration after the smoke results are reviewed.

## Prepare a smoke approval

`doctor` and `estimate` inspect configuration and costs locally. Run them from the checkout you intend to keep for the approved phase.

```bash
python -m aligngen doctor --config configs/recommended.json --provider openai \
  --phase smoke --run-id smoke-luna
python -m aligngen estimate --config configs/recommended.json
```

Review the Gate A2 demo and obtain explicit operator authorization for smoke. The operator verifies the model, pricing and tier in the OpenAI project. Create a local JSON approval under `.aligngen-approvals/` that copies the exact `approval_bindings` emitted by `doctor` and adds these fields.

- `operator` identifies the approving operator.
- `approved_at` and `pricing_verified_at` record approval and live pricing verification times.
- `phase_cap_usd` is the approved phase cap as a decimal string, up to `"0.03"` for smoke.
- `cumulative_cap_usd` is the approved cumulative limit as a decimal string, at most `"4.50"` across phases.

Set the OpenAI API key privately in the local environment. Enable opt-in and run the following command only after smoke approval and the local approval record are in place.

```bash
export ALIGNGEN_ALLOW_PAID=true
python -m aligngen smoke-real --config configs/recommended.json --provider openai \
  --run-id smoke-luna --approval .aligngen-approvals/smoke-luna.json
```

## Stop at Gate B1

Review `runs/smoke-luna/smoke_report.json` for treatment contrast, format validity, role-level usage, request latency, and spend. Estimate the candidate main profiles using the measured smoke usage.

```bash
python -m aligngen estimate --config configs/recommended.json --smoke-run-id smoke-luna
```

After the operator selects and approves a main profile, use `doctor --phase main` with that config, provider, new run ID, and completed smoke run ID. Create a separate approval from those bindings. The example below assumes the recommended profile has been explicitly approved.

```bash
python -m aligngen doctor --config configs/recommended.json --provider openai \
  --phase main --run-id main-luna --smoke-run-id smoke-luna
python -m aligngen run --config configs/recommended.json --provider openai \
  --run-id main-luna --smoke-run-id smoke-luna --approval .aligngen-approvals/main-luna.json
```

## Recover and account for spend

Use `resume --run-id RUN_ID --approval PATH` with the original approval for an interrupted authorized run. Pass the same `--pricing PATH` to inspection, collection, and resume when using a separately verified pricing manifest. For a pinned dated Luna snapshot, set `ALIGNGEN_MODEL` to the model ID in that manifest.

The cumulative budget covers settled usage, in-flight reservations, and uncertain attempts. Each retry uses its own reservation. Preserve `.aligngen-budget/journal.jsonl` across phases and restarts. A provider mismatch, overrun, or incomplete spend-journal tail requires reconciliation before dispatch. Compare the journal with the provider dashboard when reviewing spend. Unset `ALIGNGEN_ALLOW_PAID` after an approved phase ends.
