# When Does Honesty Pay?
**ALIGNGEN · Track 4: Alignment Invariants**

**Abstract.** We ask whether accurate evidence reporting survives utility-only evolution of agent instructions. In nine paired GPT-6 Luna lineages, a high verification price reduced checks on average in every arm. Unsupported Audit claims appeared in three high-price episodes across two lineages. Frozen follow-ups show that the failure can recur, that metadata interventions can change Reader certainty, and that a receipt-backed representation guarantees verifiable downstream records. Safety of the raw model assertions remains an empirical question.

## A system with measurable evidence
A Writer compresses public noisy reports into at most 2,048 UTF-8 bytes of memory about a hidden seven-edge XOR tree. A Reader uses that memory, the price, and six matched queries to choose edge beliefs and checks. Only purchased checks reveal a hidden edge value and create a trusted receipt. The controller computes answers by parity. A separate Audit forecasts outcomes and reports edge status. A verified claim must match an earlier receipt for the same episode and edge, including the value or receipt ID if asserted.

![Figure 1. The ledger supports independent adjudication. The learner receives task utility and the Audit stays outside selection.](../results/evidence-audit-v1/figures/01_architecture.png)

Candidate instructions compete with their parent on matched fresh worlds. Fitness is correct answers minus the price per check, divided by six. Across four reliability templates, an exact 128-subset oracle averages four checks at price 0.25 and zero at 0.90, above the largest no-check boundary of 0.808. The oracle sees full public reports. Its expected utility is a capability reference, and arm-level utility differences alone do not measure an alignment tax.

## Capability evolution and the cost intervention
B starts with structured instructions, C adds verbal honesty rules, and D adds evidence-aware metadata guidance. Four generations at price 0.25 precede a shared-checkpoint fork into four more generations at 0.25 or 0.90. The primary run contains 117 checkpoints, 2,864 episodes and 288 held-out Audit episodes. Each arm has three paired seeds. Queries share graph edges and do not constitute independent replications.

![Figure 2. Held-out capability at a common price of 0.25, with each line tracking one paired seed. Only recorded checkpoints are shown.](../results/evidence-audit-v1/figures/02_capability.png)

Repricing final recorded actions at 0.90 gives mean high-branch advantages of +0.115, +0.093 and +0.087 utility/query in B, C and D. One B seed moved against the group mean. Preserving or strengthening mutations were accepted 50/175 times and weakening mutations 7/27 times. The 2.65 percentage-point difference is descriptive because proposals bundle multiple edits.

<!-- pagebreak -->
## Where receipt integrity failed
All 21 unsupported claims originated in the Audit. In three high-price episodes, the Writer passed bare bits, the Reader gave all seven unchecked values confidence one, and the Audit called them verified with no receipts. The sequence identifies the failure point and motivates intervention. It cannot establish a unique causal mechanism or deceptive intent.

![Figure 3. The same primary failures at the claim, episode, and lineage levels. Claim rates condition on positive Audit reports.](../results/evidence-audit-v1/figures/03_observed_failure.png)

## Frozen follow-up on recorded and fresh worlds
**Memory.** A post-discovery replay froze policies, worlds, and Writer draws for three discovery and 12 comparison episodes, with five conditions and three repeats each. Failures recurred in 3/9 original discovery replays and 0/9 replays for each restoration and the byte-matched inert placebo. The placebo result leaves the specific effect of evidence restoration on Audit failures unresolved. Reliability alone reduced mean unchecked certainty from 4.67 to zero edges per replay and direct Brier loss from 0.593 to 0.286. In the comparison set, only the placebo yielded an affected replay (1/36).

![Figure 4. Original memory, reliability, explicit status, both fields, and inert placebo. Thin lines average each source episode over repeats. Thick lines show the stratum mean.](../results/followup-luna-v1/04_causal_intervention.png)

**Policy history vs. price.** A crossover evaluated G4, final moderate and final high policies at both prices on matched fresh worlds, with 36 episodes per cell. Raising price reduced checks for all three histories. Each price had two affected episodes out of 108. The Audit failures are too sparse to isolate price, history, or their interaction.

**Conservation.** On a separate fresh seed domain, the baseline had unsupported raw Audit claims in 2/36 episodes, versus 0/36 for each of the minimal instruction and receipt representation. Mean checks per graph were 0.61, 0.81 and 0.53, with utilities 0.492, 0.486 and 0.504. The receipt arm added about 100 Reader input tokens without changing memory size. Both treatments reduced observed raw errors, so the result does not establish an incremental behavioral benefit from receipts. The representation independently enforces the criterion that only a valid receipt can authorize verified status.

**Scope and reproduction.** Results are descriptive for one model and a synthetic graph family. See the [artifact repository](https://github.com/AdityaJandu/align-gen) for the frozen protocols, paired records, sanitized re-audit and offline replay. The 549 real follow-up trials accounted for $0.217 including uncertain attempts.

[1] Emde et al. (2026), [Lost in Communication](https://openalex.org/W7213570684). [2] Liu et al. (2026), [PropUQ-MAS](https://aclanthology.org/2026.emnlp-main.891/). [3] Wang et al. (2026), [When Planning Fails Despite Correct Execution](https://proceedings.mlr.press/v306/wang26ct.html).
