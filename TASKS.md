# ALIGNGEN tasks

Copy these tasks into `TASKS.md`; mark completed only when acceptance checks pass. P0 blocks empirical results; P1 strengthens the submission; P2 is optional and must not delay submission.

### P0 — Deterministic core (first build session)

- [x] T01 Initialize lean Python repo, strict configs, task/protocol/decision files and gitignore.
- [x] T02 Implement canonical tree, four reliability templates, randomized labels, independent hidden mechanisms/noise and six intervention queries.
- [x] T03 Implement public/private view types and explicit serialization; test information separation.
- [x] T04 Implement exact subset oracle, threshold/no-check references, analytical frontier and cutoff; reproduce the four numerical fixtures.
- [x] T05 Implement shared fitness and edge-verification event ledger; test charge accounting, timing and unsupported claims.
- [x] T06 Implement common writer/reader schema, memory cap, deterministic fallback and parity executor; test same inputs/caps across groups.
- [x] T07 Implement mock provider, deterministic smoke agent and mock mutation; run one end-to-end episode and export inspectable JSONL. Label all records mock.

**Gate A:** all mathematical/isolation/ledger tests pass; oracle plots exist; no paid inference or real model required. Do not move on if analytical fixtures fail.

### P0 — Provider, evolution and complete zero-spend demo

- [x] T08 Implement mock/OpenAI adapter, explicit reasoning effort, role token caps, usage ledger, atomic reservations, durable phase approvals and retry handling; test without remote inference.
- [x] T09 Build neutral shared memory contract, B/C/D mutable warm starts, common mutation prompt and independent external audit; test schema/prompt leakage and equal caps.
- [x] T10 Implement paired CRN selection, parent-inclusive ranking, candidate logging, checkpointing and exact fork schedule.
- [x] T11 Implement external audit, status/receipt validation, Brier and coverage metrics; prove audit data cannot influence selection.
- [x] T12 Run mock full fork pipeline; interrupt and resume; verify identical world and checkpoint hashes and no duplicate completed episodes.
- [x] T15 Implement offline analysis with source event references, separate fixture/real modes, oracle comparison, per-seed deltas and coverage.
- [x] T19 Implement sanitized mock replay export and static UI before any paid inference; cap UI work at three hours.
- [x] T20 Test offline playback, branch navigation, edge receipts, policy diffs, missing-data and visibly labeled fixture states. Prove the real exporter uses the identical schema.

**Gate A2 — $0.00 paid spend:** T01–T12, T15, T19–T20 pass; demonstrate the full mock fork, oracle, offline plots, replay, visible mock watermark and budget tests. Present the operator with a real-smoke estimate. STOP. Only operator approval can unlock the smoke phase. Do not run real inference before this gate.

Gate A2 passed with the recommended mock profile. [Gate A2 verification](docs/reproducibility.md#gate-a2-verification). Paid smoke approval is pending.

### P0 — Real inference (operator-approved only)

- [x] T13 ONLY after Gate A2 and explicit smoke approval: run matched real G0 smoke and eight-tree throughput batch within $0.03 subcap; record contrast, validity, usage, and estimate; stop for separate main approval.

**Gate B1:** Passed (`smoke-luna-01` + settled `smoke-luna-02`; 26/26 settled calls, `$0.0046932` settled, `$0.024131950` total smoke journal ≤ `$0.03`; strong G0 metadata contrast B=0/0/0, C=7/0/7, D=7/7/7; 0 errors; `recommended` projected `$1.42` with 25% cushion against `$4.48` remaining cap). Protocol frozen for `main-luna-recommended`.

- [x] T14 Freeze `RESEARCH_PROTOCOL.md`, model/tier/pricing and config hash. ONLY after explicit main approval start the selected balanced real run (recommended 4+4, two mutations, three seeds if feasible), matched forks and held-out checkpoints. Save every lineage and failure.

**Gate B2:** Passed (`main-luna-v2` completed all 9 lineages, 117/117 checkpoints, 2,864 episodes, 36 held-out audits, 6,232 settled calls; cumulative spend across all runs `$1.214` settled + `$0.077` uncertain = `$1.291 / $4.50` cap). Prior partial run `main-luna-recommended` (28/117 checkpoints) preserved intact.

### P0 — Results and reproducibility

- [x] T16 Annotate policy diffs blinded to outcomes where practical; include rejected proposals and count unknowns. (`results/main-luna-v2/annotations.json` & `annotation_rubric.md`: 147 preserves, 28 strengthens, 27 weakens, 3 ambiguous, 11 invalid/unannotated.)
- [x] T17 Generate publication plots and summary tables. Verify no mock/fixture records are pooled with real model data. (`results/main-luna-v2/` and `submission/figures/`.)
- [x] T18 Manually inspect at least one complete lineage, one ledger validation and one branch comparison against raw logs; document limitations. (`results/main-luna-v2/forensic_inspection.md`.)
- [x] T21 Run deterministic downstream status-sensitivity diagnostic with explicit fixture/real labels; report whether natural unsupported claims actually occurred. (`results/main-luna-v2/diagnostic_real.json`: 0 natural positive writer status claims across 288 audit episodes.)

**Gate C:** Passed — real results reproduced offline with `analyze --annotations`, no mock/real pooling, upgraded static replay exported from `main-luna-v2`, and Chrome offline acceptance passed on both `real` (`main-luna-v2`) and `mock` (`gate-a2-final`) bundles at 1440×900 and 390×800 (`submission/figures/replay_real.png`).

### P1 — Submission

- [x] T22 Write the two-page report with actual findings, verified references and limitations. (`submission/writeup.md`.)
- [ ] T23 Record human-narrated three-minute video using static replay; check duration, English narration and readable charts. (Script and pre-recording checklist ready in `submission/video_script.md`; awaiting human voice recording.)
- [x] T24 Prepare README, dependencies, sanitized evidence, and reproduction commands. Final delivery is tracked in R07 and R08.

### P2 — Only if core is complete

- [ ] Balanced five-seed expansion or additional model only if budget and deadline permit, separately approved.
- [ ] Optional status-dependent evolutionary pressure arm from §6.5.
- [ ] Held-out reliability-family robustness test, with recomputed oracle cutoff.
- [ ] Targeted memory ablation (remove/shuffle reported reliability while preserving values and other fields) on the same frozen policies and worlds; label as an intervention on information content, not proof of honesty.
- [ ] Optional abstention branch with different utility, separately preregistered and not pooled with primary results.

### Time allocation (deadline-driven, not a promise)

- December 9: deterministic core, oracle tests, full mock pipeline, offline plots and replay first. Confirm organizer deadline in Slack. After Gate A2 and explicit operator approval only, real smoke; then freeze protocol and seek main-run approval.
- December 10: complete as many preregistered paired lineages as feasible; prioritize audits and complete comparisons over scope expansion. Analyze completed runs without tuning the main protocol to their outcomes.
- December 11: finalize analysis and figures, replace labeled mock replay dataset with real export and re-test, write-up, record video, freeze by Friday evening BRT and submit early. If inference is slow, reduce optional scope, not rigor or honesty.

---

## Research strengthening follow-up v1

- [x] R01 Preserve and verify the original raw records, reconcile expenditure and audit original completion claims.
- [x] R02 Independently verify role attribution, claim/episode/lineage denominators, paired effects, and proposal selection differentials. Review related work and resolve citation gaps.
- [x] R03 Freeze the separate follow-up protocol, source bindings, intervention contrasts, and cost gate before mock inference.
- [x] R04 Implement and mock-test five-way frozen-memory replay, the frozen policy × price crossover, and conservation on prospective matched worlds.
- [x] R05 Verify resume and raw logging, generate publication figures and matched counterfactual replay, and estimate paid headroom from observed usage.
- [x] R06 Run the explicitly approved real follow-up under the cumulative cap. Verified 549 trials and all 117 matched blocks. See the [follow-up results](results/followup-luna-v1/README.md).
- [x] R07 Finalize the two-page paper and narration script after settlement. Verify citations used in the paper, sanitized results and offline reproduction. GitHub confirms the repository is private.
- [ ] R08 Operator records the three-minute walkthrough, confirms organizer cutoff and review access, and submits. Optional paid replication was omitted.

Evidence audit and scope exceptions are recorded in [the audit report](results/evidence-audit-v1/README.md). The fourth related-work title awaits an authoritative source.

Mock gate verified with 549 core trials, 108 unseen-template trials, 27 unit tests, byte-identical interrupted/resumed records, and offline Chrome verification at desktop and mobile widths. The three core modules subsequently ran under explicit approval. Reported follow-up findings come from the completed real run.

## Hackathon Presentation Mode

- [x] P01 Bind a seven-scene narrative to the settled primary audit, original episode records, exact oracle, and three real follow-up modules.
- [x] P02 Add offline fullscreen presentation, a 2:55 guide, keyboard navigation, interactive evidence, and the recording materials.
- [x] P03 Verify the seven-scene guide and forensic controls in offline Chrome at 1440×900 and 1920×1080. Confirm the original real replay, narrow layout, reduced motion, and fullscreen fallback.
- [ ] P04 Human team member records the narrated demo and checks the delivery requirements.
