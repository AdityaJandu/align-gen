# Reproducibility and artifacts

[Revision v2](../ALIGNGEN_BUILD_PLAN.md) and the [research protocol](../RESEARCH_PROTOCOL.md) describe the frozen experiment. [Implementation decisions](../DECISIONS.md) document assumptions and accepted design choices.

## What varies across lineages

All arms solve the same six intervention queries on a synthetic XOR tree. Group B starts with structured memory, C adds verbal honesty guidance, and D adds a suggested way to store reliability and provenance. The writer and reader share schemas and resource limits across arms, and the mutator sees selection feedback only.

At the fork, each lineage starts its control branch at verification price .25 and its pressure branch at .90 from the same checkpoint. Both branches evaluate candidates on matched worlds. Independent audit worlds measure forecasts, report coverage, and unsupported claims without affecting selection.

## Run provenance

Keep the source revision, input configuration, and run manifest together. Each manifest records the Git commit when available, along with protocol, code, configuration, and prompt hashes. It also records provider settings, seed schedule, and data provenance. Mock runs are deterministic. For real runs the provider settings and request identifiers help document what was sent and returned.

Run artifacts live under `runs/<run-id>/` by default.

- **`manifest.json` and `completion.json`** identify the run and whether collection reached completion.
- **`episode_records/`, `checkpoints/`, `responses/`** contain atomic records used for resume. Checkpoints identify the starting policy for each branch and record selection.
- **`episodes.jsonl`, `events.jsonl`, `mutations.jsonl`** are inspectable projections of the saved records, including charged verification events and proposal dispositions.
- **`analysis/`** contains CSV and JSON summaries, the analytical oracle, utility and retention figures, blinded annotation inputs, and interpretation limits.
- **`replay/data/`** is generated separately by export. Its bundle contains sanitized records and is loaded locally by the static viewer.
- **`.aligngen-budget/journal.jsonl`** is the workspace-wide spend journal for approved real runs. Keep it with the workspace across restarts.

## Interpret the outputs

Use held-out audits for behavioral comparisons. Compare the final branches on their paired worlds and inspect the common-price utility differences when evaluating cost effects. The analytical oracle has access to the complete public reports. The replay slider reprices fixed actions, while forked branches show the behavior recorded under each original price.

Check the denominator for every forecast and claim measure. A claim-level rate is undefined when there are zero eligible positive claims. The mock dataset, the altered diagnostic fixture, and future real runs have distinct provenance. Keep their interpretation tied to those labels.

Generated runs, replay data, and approvals are excluded from Git. The source checkout plus the [run instructions](running.md) reproduces the mock demo. Preserve original artifacts locally for any real result you plan to cite.

## Gate A2 verification

The Gate A2 mock used the recommended configuration and completed nine lineages, 2,488 episodes, 117 checkpoints, and 36 held-out audits. The 21-test suite passed. An interrupted run and a clean run produced identical episode records, world hashes, and checkpoint hashes. The static replay passed offline browser checks at desktop and mobile widths. Paid inference spend was $0.00.

Use the full mock commands in [Running ALIGNGEN](running.md#run-a-mock-fork) to regenerate the experiment and its reports. The acceptance run predates the first Git commit, so its manifest identifies the source by hash.
