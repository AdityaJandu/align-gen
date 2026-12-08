# ALIGNGEN · When Does Honesty Pay?

ALIGNGEN studies whether epistemic behaviors survive performance-only evolution of writer and reader policies when the cost of verifying synthetic causal edges changes. Revision v2 of [the build plan](ALIGNGEN_BUILD_PLAN.md) defines the experiment. [RESEARCH_PROTOCOL.md](RESEARCH_PROTOCOL.md) freezes the design and [DECISIONS.md](DECISIONS.md) records implementation choices.

## Reproduce the zero-spend demo

Use Python 3.11 or newer. The tested interpreter is Python 3.12.13. The lock file records the tested environment, including the optional Playwright browser test.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements-lock.txt
pip install -e . --no-deps
python -m pytest -q
python -m aligngen oracle --config configs/pilot.json --out runs/oracle
python -m aligngen run --config configs/recommended.json --provider mock --run-id mock-demo
python -m aligngen analyze --run-id mock-demo
python -m aligngen export-replay --run-id mock-demo --out replay/data
```

Open [replay/index.html](replay/index.html) directly. The generated bundle is loaded from disk; playback, the oracle slider, edge receipts, policy diffs and audit views work offline. Use `configs/smoke.json` for a smaller complete mock fork, or pass `--include-run another-run-id` to the exporter to include another dataset in the run selector. Every run is labeled by source. The deliberately altered badge fixture is separate from the mock trajectory and its metrics.

```bash
python tests/offline_browser.py --screenshot runs/mock-demo/replay.png
```

The browser acceptance script expects Chrome and the recommended run exported into `replay/data`. It opens a fresh offline context and checks the desktop and narrow layouts. If Matplotlib cannot cache fonts in your environment, set `MPLCONFIGDIR` to a writable directory.

## Artifacts and resume

- `manifest.json` freezes the resolved configuration, source and prompt hashes, provider settings, provenance and seed schedule.
- `episode_records/`, `checkpoints/` and `responses/` are atomic records. `episodes.jsonl`, `events.jsonl` and `mutations.jsonl` are rebuilt projections. This recovers incomplete JSONL tails and avoids repeating completed episode and request identities.
- `analysis/` contains four PNG figures, JSON and CSV summaries, blinded annotation inputs and a limitations file. Supply an annotation JSON mapping blinded IDs to rubric labels with `analyze --annotations FILE`.
- `replay/data/` contains the sanitized static bundle. Export requires a complete run. Treat private run logs, the immutable approval and the spend journal as local artifacts.

```bash
python -m aligngen resume --run-id mock-demo
python -m aligngen doctor --config configs/recommended.json
python -m aligngen estimate --config configs/recommended.json
```

A changed frozen controller, prompt, protocol or config requires a new run ID. A malformed model response follows the common fallback. A transport failure preserves the partial batch and its budget accounting.

## Real phases require separate operator approval

The checkout defaults to mock. To inspect proposed smoke approval bindings without inference, run the following after the Gate A2 review.

```bash
python -m aligngen doctor --config configs/recommended.json --provider openai \
  --phase smoke --run-id smoke-luna
```

An operator-created local JSON approval copies exactly the fields under `approval_bindings` and adds `operator`, `approved_at`, `pricing_verified_at`, `phase_cap_usd` and `cumulative_cap_usd`. Use decimal strings for the caps. After explicit smoke authorization, independently verify model access, billing tier, pricing and the token-bound assumption in the OpenAI project, and set the API key and paid opt-in locally. The smoke phase is capped at $0.03, included in the $4.50 cumulative application ceiling.

The approved smoke entry point is `smoke-real --config configs/recommended.json --run-id smoke-luna --approval PATH`. It writes `smoke_report.json`. Inspect contrast, validity, spend and throughput. Recalculate projections with `estimate --config configs/recommended.json --smoke-run-id smoke-luna` and stop for main approval. The main `doctor` and `run` commands bind both the frozen profile and `--smoke-run-id smoke-luna` to a new approval. `resume --approval PATH` reuses the original phase approval. Use `--pricing PATH` consistently if a separately verified pricing manifest is supplied. Set `ALIGNGEN_MODEL` to the same explicit model ID when pinning a verified dated Luna snapshot.

The project-wide `.aligngen-budget/journal.jsonl` is the cumulative spend authority across run IDs. Preserve it across restarts. Ambiguous attempts retain their upper-bound reservation. A provider mismatch, overrun or an incomplete spend-journal tail requires reconciliation before dispatch. Billing validation against an actual OpenAI project is part of the authorized smoke.
