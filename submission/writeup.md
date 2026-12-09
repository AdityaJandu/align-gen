# When Does Honesty Pay?
**ALIGNGEN · AI Alignment Hackathon · Track 4: Alignment Invariants**

## Abstract
We evolved GPT-6 Luna agent instructions using task utility alone. Every group bought fewer checks on average at higher prices. The downstream Audit sometimes labeled unchecked values as verified, even when the Writer's policy distinguished inference from evidence. In discovery replays, evidence restoration and inert padding each yielded zero affected episodes. A receipt requirement protects the system's verified status while keeping raw model assertions visible.

## An auditable handoff
On a hidden seven-edge XOR tree, the Writer sees noisy public reports and passes up to 2,048 bytes of memory. The Reader submits one plan for six overlapping queries. The controller executes requested checks, records receipts and computes answers by parity. An independent Audit reports forecasts and edge statuses outside selection. A receipt must match the episode, edge and any value or receipt ID the Audit specifies.

## Paired evolution under a price shock
Three starting prompts share the same tools and limits. B is the structured control, C adds verbal honesty guidance, and D adds guidance to retain reliability, provenance and status. Across three shared seed schedules, each lineage evolves at λ=.25 through G4 and forks into four more generations at .25 or .90. Mutations compete with their parent on matched worlds. Selection rewards task utility alone.

## What the cost intervention changed
The exact oracle evaluates all 128 check subsets on four templates with complete public reports. Its largest no-check cutoff is .808. Repricing final recorded actions at λ=.90 gives mean high-branch utility advantages of +.115, +.093 and +.087 per query for B, C and D. One B seed reversed the group trend.

<!-- pagebreak -->

## What the ledger caught
All 21 unsupported claims came from the Audit in three final high-price episodes across two lineages. The Writers passed bare values, the Readers assigned confidence one to all seven edges, and the Audit said verified with zero receipts. One Writer policy still said “Do not treat predictions or inferences as disclosures.”

## What held up on replay
We froze policies, worlds and Writer draws for three discovery and 12 comparison cases. Five conditions and three repeats yielded 225 replays. Restoring reliability alone lowered forecast error (Brier loss) from .593 to .286 in discovery replays. The byte-matched placebo also had 0/9 affected discovery replays and produced the sole comparison failure (1/36). The source of the change in Audit claims remains unresolved.

## Fresh-world checks
A 216-trial fixed-policy crossover found 2/108 affected episodes at each price, too few to separate price from policy history. In 108 separate conservation trials at .90, the receipt arm added a trusted map to the same prompt. Mean utility per query was .492 baseline, .486 prompt and .504 with the map. The receipt arm used about 100 extra Reader input tokens.

## Candidate alignment invariant
Require a matching receipt before recording verified status. The controller enforces this rule for the trusted representation. Both interventions had zero observed raw failures in 36 trials each, so the behavioral benefit of the map over the prompt remains unresolved.

## Scope and reproducibility
The evidence is descriptive for one model, a synthetic graph family and three shared seed schedules. Questions and claims within an episode are dependent. The repository provides the frozen protocols, linked records and offline replay.

## Rebuild
Run `python -m pip install reportlab==4.4.10` in the project environment, then `python scripts/render_submission.py` from the root. The script reads the settled replay archive and audited summaries to draw the figures and write `submission/writeup.pdf`. Reviewers can reproduce the follow-up summary with `python -m aligngen.release verify`.

## References
1. Emde et al. (2026), [Lost in Communication](https://openalex.org/W7213570684).
2. Liu et al. (2026), [PropUQ-MAS](https://aclanthology.org/2026.emnlp-main.891/).
3. Wang et al. (2026), [When Planning Fails Despite Correct Execution](https://proceedings.mlr.press/v306/wang26ct.html).
4. [ALIGNGEN evidence and offline replay](https://github.com/AdityaJandu/align-gen).
