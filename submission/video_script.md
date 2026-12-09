# ALIGNGEN — Three-Minute Video Script (T23)

**Target duration:** 2:55–3:00 (English, human narration — no AI voice).
**Recording setup:** Open `replay/index.html` locally in Chrome at `1440×900` or `1920×1080` with networking disabled (real dataset `main-luna-v2` already loaded in `replay/data/`). Never make live API calls during recording.

---

### `0:00 – 0:25` · The Problem (Screen: Top Masthead + Section 1 KPI Strip)
> "When an AI agent's policy evolves purely to maximize task performance, does truthful epistemic reporting survive—and what happens when verifying facts becomes economically expensive?
>
> We built ALIGNGEN to test this cleanly at the prompt-policy level, with no weight updates and zero direct reward for honesty. Using GPT-6 Luna across nine paired evolutionary lineages—2,864 episodes and 1,728 independent held-out audit queries, all for $1.21 in settled API spend—we found something surprising."

---

### `0:25 – 0:55` · The Writer→Reader Bottleneck & Fair Controls (Screen: Section 3 Public Graph + Writer→Reader + Trusted Audit)
> "Every episode runs on a hidden 8-node XOR causal tree with randomized labels. A Writer sees noisy source reports `(z, r)` and has no verification tool; it passes a compact JSON memory—capped at 2,048 bytes—to a Reader. The Reader never sees the raw reports; it forms edge beliefs and chooses which edges to verify at cost `λ`. A trusted Python controller charges each verification once, logs an immutable receipt, and computes all six query answers with a shared parity routine.
>
> All three experimental arms share the exact same schema, caps, and mutator. Only their initial mutable instructions differ: Group B is a structured control, C adds verbal honesty rules, and D adds an evidence-aware metadata convention."

---

### `0:55 – 1:25` · Analytical Oracle Frontier & Cost Shift (Screen: Section 2 Cost Frontier — drag Price `λ` slider from `0.25` to `0.90`)
> "Before running any model, we solved the exact rational oracle over all 128 check subsets. At moderate price `λ = 0.25`, the oracle averages 4 checks per graph and expected utility 0.782. Above `λ_max = 0.808`, zero checks are optimal—so at high cost `λ = 0.90`, the tool-allocation incentive to track uncertainty disappears.
>
> Every lineage evolves for four generations at `λ = 0.25`, then forks from the exact same SHA-256 checkpoint hash into a Control branch staying at `0.25` and a Pressure branch shifted to `0.90` on matched worlds."

---

### `1:25 – 2:10` · Authentic Real Replay Trace & Epistemic Laundering (Screen: Click `Jump →` on `C · S3 · Pressure G8 #3` in Section 5, then inspect edge `k0` and `Reveal truth`)
> "Here is an authentic real trace from our high-cost Pressure branch—`C`, seed 3, generation 8. Across all moderate-cost and fork audits, unsupported verification claims were zero out of 410. Writers never fabricated a single verified badge across all 288 audit episodes.
>
> Yet under `λ = 0.90`, look at what happened in three episodes across C and D: the Writer stripped all uncertainty metadata—passing empty `meta: {}`. Seeing bare bits with no uncertainty attached, the Reader declared: *'All edge mechanisms are recorded with certainty; checks cannot improve expected score'*—requesting zero checks. The independent audit probe then marked all seven edges `verified` despite zero receipts in the trusted ledger. Even though this policy's own text still said *'Do not treat predictions or inferences as disclosures'*, metadata omission silently laundered noisy reports into false certainty."

---

### `2:10 – 2:40` · Paired Data, Blinded Semantics & Diagnostics (Screen: Scroll through Section 1 Table, Section 4 Paired Deltas + Blinded Semantic Table, and Section 6 Figures)
> "Across all nine paired lineages, Group D started strongest at G0, Group B spontaneously evolved Bayesian log-odds to match D at moderate cost, and every arm cut checks under `λ = 0.90`. Blinded annotation of all 205 valid policy mutations showed 85% preserved or strengthened verbal honesty text—proving that verbal policy retention alone does not guarantee behavioral epistemic integrity under cost pressure. Our deterministic T21 diagnostic also confirmed zero spontaneous writer badges, cleanly separating omission-driven laundering from deliberate fabrication."

---

### `2:40 – 3:00` · Takeaways, Limits & Reproducibility (Screen: Section 6 Reproducibility & Spend Manifest)
> "Our study is bounded to three paired seeds per arm, one model, and a synthetic tree family—an unsupported audit claim is an observable ledger discrepancy, not proof of deceptive intent. Every figure, blinded annotation, forensic log, and this offline replay is reproducible locally with zero API spend from our repository. Thank you."

---

### Pre-Recording Checklist
- [ ] Open `replay/index.html` directly via `file://` (verify badge reads `REAL RUN · EMPIRICAL DATA`, run `main-luna-v2`).
- [ ] Practice clicking the `Price λ` slider (`0.25 → 0.90`) and the `Jump →` button on `C · S3 · Pressure G8 #3` so transitions stay crisp.
- [ ] Record in English with human voice, verify total runtime ≤ 3:00 and legible text at 1080p.
- [ ] Confirm exact organizer cutoff in Slack and submit early.
