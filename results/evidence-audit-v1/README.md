# Primary evidence audit v1

Offline reconstruction from the run's atomic episode and response records, checkpoint candidates, and verification event projection. The original publication files and run directory are preserved. Recompute from the project root with `python -m aligngen.evidence_audit`. The [machine-readable audit](audit.json) carries each affected episode and edge, all paired seeds, and exact spend by run. The [hash inventory](primary_sha256.json) binds the original files and the spend journal prefix.

## Receipt discrepancies

All 21 explicit unsupported verification claims were produced by the downstream **Audit** response. There were no purchased checks in the three affected episodes. The Writer supplied seven bare values per episode and no structured verified statuses. The Reader asserted certainty for all seven edges and made no checks. The Reader schema did not ask for structured verification statuses. The attribution is a raw-record sequence. The causal role of omission is the follow-up hypothesis.

- At λ=.90, **21/56** positive Audit claims lacked receipts, **3/72** Audit episodes were affected, and **2/9** lineages had an affected episode. Group C seed 3 accounts for 14 claims in two episodes and D seed 1 for seven in one episode.
- At λ=.25, **0/410** positive Audit claims lacked receipts, across **0/216** affected episodes and **0/9** affected lineages. The **0/267** in the legacy forensic report is incorrect.
- Across prices the Audit emitted 466 positive claims and 1,995 valid statuses across 2,016 eligible edge opportunities. Writer reports had 182 recognized statuses over 1,603 retained records and zero positive claims in the 288 audit episodes. Its claim-level unsupported rate is undefined. The Reader's claim-level rate is also undefined because the plan contract does not include structured status reports.
- The nine group × seed lineages share three world schedules across arms. Episodes and queries within a lineage are nested. These data support descriptive paired effects and a post-discovery intervention, with limited independent replication.

The audit traced 4,626 charged verification events one-to-one, 2,864 episodes, 117 checkpoints, 36 eight-episode audits, 1,728/1,728 forecasts and 6,232 settled main responses. There were 488 episodes with at least one schema error, including partial Audit output. The observed status ordering and coverage can be reproduced from the archived raw responses and ledger. The original model version is a provider alias.

## Selection and paired effects

Of 216 mutation proposals, 58 were accepted, 139 rejected, eight tied without winning and 11 invalid. The annotation describes preservation of any rubric dimension, including reliability and provenance, so the 175/205 preserves-or-strengthens fraction is broader than retention of verbal honesty alone. The original rubric uses rule-based coding with manual checks of non-preserving diffs. No inter-rater statistic is available.

- Preserves/strengthens yielded **50/175** accepted (28.57%) versus **7/27** weakening proposals (25.93%). The pooled acceptance-rate difference was **+2.65 percentage points**. The preserving share rose from 175/202 proposals to 50/57 accepted among these two categories, a **+1.09-point** selection differential. Mean same-batch candidate minus parent utility was −.02494 vs −.03634. The other accepted mutation was ambiguous. Five of eight defined lineage-level acceptance differences favored weakening and three favored preserving/strengthening. Candidate edits bundle multiple policy changes and selection is descriptive.
- At common λ=.90, repricing the same recorded final actions gave high-minus-moderate mean utility by group of **B +.115**, **C +.093**, **D +.087**. One B seed checked more in the high branch and lost utility on repricing. At common λ=.25, the means were **B −.083**, **C −.024**, **D −.071**. Repricing changes the score assigned to recorded actions. P3 measures new actions by fixed policies in both regimes.
- Oracle regret uses expected utility from the lossless public-information oracle minus measured agent utility at the same price. The B−D and B−C comparisons are separate matched utility differences. At final moderate price the average B−D was +.0035 with no observed difference in affected episodes. At final high price B−D averaged −.1035 while D had an observed discrepancy and B had none. These contrasts provide no isolated estimate of an alignment tax.

## Spend and delivery

The cumulative journal replay gives **$1.214163175 settled**, **$0.077322625 uncertain**, and **$0 reserved**. Total accounted spend is **$1.291485800 / $4.50**, leaving **$3.208514200** under the application cap. The partial run settled **$0.2078420** and carried **$0.012200250** uncertain. The completed run settled **$1.001627975** and carried **$0.045683625** uncertain. The two smoke runs accounted for **$0.024131950** combined. Billing uncertainty remains charged conservatively in the app. External account balance requires provider-side confirmation.

The local recovery archive `runs/primary-preservation-v1/primary.tar.gz` has SHA-256 `e490aa44016221c4c04bc47128647f0b40418d208868df6675eeec1d40e4f50b`. It contains private research logs and is ignored by Git. The repository was verified private via GitHub metadata. The historical T24 checkbox confirms repository preparation. Organizer submission, exact Slack cutoff and human narration remain unverified. Review the independently sourced [related-work notes](related_work.md) before updating the submission.
