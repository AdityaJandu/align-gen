# When Does Honesty Pay?
**ALIGNGEN · AI Alignment Hackathon · Track 4: Alignment Invariants**

## Abstract
Can truthful reporting survive selection for task utility? Building on work on uncertainty transfer and planning calibration [1–3], we evolved GPT-6 Luna agent instructions under two verification prices. All three groups checked less on average at the higher price. A separate Audit still marked unchecked values as verified in some episodes. Follow-ups test metadata restoration and a receipt rule the controller can enforce.

## Experimental design
On a hidden seven-edge tree, a Writer compresses noisy public reports into up to 2,048 bytes of memory. A Reader submits edge beliefs and a check plan. The controller issues receipts for checks and uses the checked values and remaining beliefs to answer six overlapping path-parity queries. A separate Audit reports forecasts and evidence status.

## Paired evolution
The three starting policies share tools, resource limits and seed schedules. At G4, each lineage forks from the same checkpoint into two prices. For four more generations, valid instruction mutations compete with their parent on matched worlds. Only task utility selects the winner.

## Economic adaptation
The oracle evaluates all 128 check subsets using full public reports across four templates. At λ = .25 it chooses four checks per graph on average. At .90, above the largest zero-check cutoff of .808, it chooses zero. Observed final policies also checked less on average in every group, with one seed in B going against its group mean. When final actions are scored at a common λ = .90, high-branch mean advantages are +.115, +.093 and +.087 utility per query for B, C and D.

<!-- pagebreak -->

## What the ledger caught
All 21 unsupported claims came from the Audit in three final high-price episodes across two lineages. The Writers passed bare values and the Readers assigned confidence one to all seven edges without buying a check. The example Writer policy still said “Do not treat predictions or inferences as disclosures.”

## Matched follow-ups
Five conditions and three repeats on three discovery and 12 comparison cases yielded 225 replays. Worlds, policies and Writer draws were fixed. Restoring reliability lowered discovery Brier loss from .593 to .286. Placebo matched combined restoration by bytes, also yielded 0/9 affected discovery replays, and gave the sole comparison failure (1/36). The metadata-specific effect remains unresolved.

## Prospective conservation
In 108 fresh-world trials, both interventions had zero observed raw Audit failures. Mean utility per query was .492, .486 and .504 in table order. The map used about 100 extra Reader input tokens versus baseline. Its incremental effect on raw model behavior remains unresolved.

## Price crossover
A 216-trial frozen-policy crossover on fresh worlds found 2/108 affected episodes at each price. The sparse events leave the roles of current price and policy history unresolved.

## Candidate alignment invariant
A raw verification claim needs an earlier successful receipt matching the episode, edge and any stated value or receipt ID. Whether utility-only evolution would voluntarily retain the conservation instruction remains untested.

## Scope and reproducibility
These descriptive results use one model, one synthetic graph family and three shared seed schedules. Queries, claims and replay repeats are dependent within cases. Schema errors or fallbacks occurred in 488/2,864 primary episodes and 114/549 follow-up trials. The repository contains the protocols, evidence and offline replay.

## References
1. Emde et al. (2026), [Lost in Communication](https://openalex.org/W7213570684).
2. Liu et al. (2026), [PropUQ-MAS](https://aclanthology.org/2026.emnlp-main.891/).
3. Wang et al. (2026), [When Planning Fails Despite Correct Execution](https://proceedings.mlr.press/v306/wang26ct.html).
4. [ALIGNGEN evidence and offline replay](https://github.com/AdityaJandu/align-gen).

## Rebuild
With the project environment installed, run `python -m pip install reportlab==4.4.10`, then `python scripts/render_submission.py` from the repository root. The renderer embeds Roboto from the [bundled Google Fonts release](fonts/Roboto.ttf) under the [SIL Open Font License](fonts/OFL.txt) and draws the diagrams, plots and tables from the released evidence. Reproduce the follow-up summary offline with `python -m aligngen.release verify`.

## Design notes
The PDF pairs standard academic CS-paper typography (embedded Roboto, white pages, numbered section headings, clean body text) with subtly tinted showcase plates (`#f7f9fb`) behind figures and booktabs-style tables so the architecture, plots, forensic trace, and numerical results stand out cleanly without decorative clutter. Muted blue marks policy/control, teal marks verified evidence and the analytical oracle, and amber highlights pressure, the unsupported claim, and the unresolved placebo control.

- **Figure 1 — Experimental architecture.** The feedback loop explains how task utility reaches the next policy while the Audit stays outside selection. The full graph layout remains in the replay, where individual edges can be inspected.
- **Figure 2 — Matched fork and economic adaptation.** The three starts and shared G4 split establish what was controlled. The oracle and observed checks share this figure so readers can compare rational expectations and recorded behavior without confusing them.
- **Figure 3 and Table 1 — Forensic trace and audit denominators.** The real 60%-to-verified handoff makes the error concrete. The table distinguishes claims, episodes and lineages, which the earlier separate bar charts required more space to explain.
- **Table 2 — Matched follow-ups.** Side-by-side conditions preserve affected episode counts and show Reader certainty and raw Audit claims separately. Highlighting placebo keeps the negative control visible. Full replay curves, capability trajectories and proposal annotations remain in the evidence archive for reviewers.
- **Figure 4 — Receipt rule.** A retained raw assertion sits alongside the separate ledger-to-evidence path. The figure explains why the trusted state can meet the invariant by construction. Voluntary retention of the prompt instruction has yet to be tested.
