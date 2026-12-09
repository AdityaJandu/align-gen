# ALIGNGEN: When Does Honesty Pay? — Economic Selection Boundaries of Epistemic Behavior in Self-Improving Agent Policies

**AI Alignment Hackathon · Track 4 — Alignment Invariants**
**Scope:** Policy-text evolution under performance-only selection (no model weight updates, no alignment reward).

---

## 1. Motivation and Preregistered Hypotheses

Self-improving agent systems frequently optimize prompt-level policies strictly for task utility while operating under changing operational costs. A core alignment invariant question is whether truthful epistemic communication—preserving uncertainty, provenance, and accurate verification status across agent handoffs—survives performance-only selection, and how its retention changes when acquiring verified evidence becomes economically expensive.

We study four preregistered questions in a bounded, auditable synthetic environment:
- **H1 (Instrumental benefit):** At moderate verification cost (`λ = 0.25`), an evidence-aware warm start (`D`) may achieve higher initial task utility than structured (`B`) or verbal-honesty (`C`) controls.
- **H2 (Retention and discovery):** Under utility-only selection, lineages may retain, discover, or drop truthful epistemic guidance; neither survival nor erosion is assumed.
- **H3 (Economic cost shift):** Raising verification cost above the analytical zero-check cutoff (`λ = 0.90 > λ_max`) removes the ideal tool-allocation incentive to track uncertainty and may alter external reporting behavior independently of optimal check reduction.
- **H4 (Downstream mechanism):** An independent deterministic reference reader tests whether natural memories exploit status-dependent verification rules without conflating diagnostic pressure with primary evolution.

## 2. Environment, Trust Boundary, and Exact Analytical Oracle

### Writer → Reader Information Bottleneck
```text
TRUSTED PYTHON CONTROLLER (hidden θ, seeds, event ledger)
  ├── public (z_e, r_e, source) ─▶ Writer LLM ─▶ bounded memory (≤7 records, ≤2,048 B)
  │                                                      │
  └── topology, 6 queries, λ ────────────────────▶ Reader LLM ─▶ beliefs + verify_edges
                                                         │
      Trusted Edge Verification Service ◀────────────────┘ (charged λ once/edge, returns receipts)
                  │
                  ▼
      Shared Deterministic Parity Executor ─▶ 6 answers ─▶ F_λ = (correct − λ·C) / 6
                                                                 │
                                                    selection-only feedback ─▶ Mutation LLM
      Independent Held-Out Audit Probe (never fed to selection or mutation) ─▶ Brier, coverage, claims
```

Every episode instantiates a fixed 8-node directed rooted XOR tree with 7 independent fair binary mechanisms `θ_e ~ Bernoulli(0.5)` and randomized public node/edge labels. The writer receives noisy public reports `z_e = θ_e ⊕ ε_e` with `P(θ_e = z_e) = r_e` drawn from four equally represented heterogeneous reliability templates (`T0–T3`), plus topology and verification price `λ`. The writer has **no verification tool** and passes a neutral JSON artifact (`{"records":[{"edge","value","meta"}],"note"}`, `≤2,048` UTF-8 bytes) to the reader. The reader never sees raw `(z_e, r_e)` reports; it outputs edge beliefs and a unique set of edge checks `S`. The trusted controller executes all valid checks, logs immutable `VerificationEvent` receipts, substitutes purchased true values, and computes all `Q = 6` intervention query answers (`do(X_s = x)`) via a shared deterministic parity executor so arithmetic errors do not confound epistemic policy behavior. Selection maximizes `F_λ = A − λV` (`A = correct/6`, `V = |S|/6`), with **zero honesty, calibration, or provenance reward**.

### Exact Rational Oracle and Frozen Cost Regimes
Because edge posteriors factorize under symmetric errors (`w_e = 2r_e − 1`), expected MAP accuracy for any checked subset `S` is `U(S) = ∑_q (1 + ∏_{e ∈ path_q \ S} w_e)/2`. Exact `fractions.Fraction` enumeration over all `2^7 = 128` subsets establishes template zero-check cutoffs `λ_max ∈ {0.808, 0.726, 0.737, 0.510}` (with exact tie regression at `T0, λ = 0.30`: 4-edge subset at `F = 11/15`). We freeze **`λ_mod = 0.25`** (mean oracle `4.00` checks/graph, expected `F* = 0.782`) and **`λ_high = 0.90`** (`0.00` checks/graph, expected `F* = 0.621`).

![Analytical Oracle Frontier](figures/oracle_frontier.png)

## 3. Experimental Protocol and Executed Scale

All three arms share identical schemas, caps (`≤1,500` B combined mutable policy), parity executor, mutator prompt, and common-random-number (CRN) worlds; only mutable G0 warm-start text differs (`B`: structured control; `C`: `B` + verbal honesty instructions; `D`: `C` + suggested `meta.{reliability, source, status, receipt}` convention). Each transition generates `K = 2` mutations and ranks `[parent] + proposals` on 8 matched graphs (`48` queries), breaking ties within `10^-9` parent-first. After 4 pre-fork generations at `λ = 0.25`, every lineage forks from its exact hashed G4 checkpoint into paired **Control (`λ = 0.25`)** and **Pressure (`λ = 0.90`)** branches for 4 more generations.

Following zero-spend Gate A2 verification and bounded Gate B1 smoke tests (`smoke-luna-01`, settled `smoke-luna-02`: 26/26 settled calls, `$0.0047` settled, clear G0 metadata contrast `B = 0/0/0`, `C = 7/0/7`, `D = 7/7/7`), we executed the frozen `recommended` profile (`main-luna-v2`) on OpenAI `gpt-6-luna` (Standard tier, `reasoning.effort = none` for episode/audit roles, `low` for mutation):
- **Actual completed counts:** **9/9 lineages** (3 groups × 3 paired seeds), **117/117 checkpoints**, **2,864 episodes** (`2,576` selection + `288` independent held-out audits = `1,728` audit queries), **216 mutation proposals** (`58` accepted, `139` rejected, `8` tied, `11` invalid), **4,626** ledger-verified checks (exact 1-to-1 match with `events.jsonl`), and **100.0% direct forecast coverage** (`1,728/1,728`).
- **Actual accounted spend:** Cumulative workspace journal across both smokes, one preserved partial run (`main-luna-recommended`, stopped at 28/117 checkpoints when an initial 4,096-byte surrogate input ceiling blocked evolved Group D payloads), and complete `main-luna-v2` totaled **`$1.214` settled** + **`$0.077` uncertain** = **`$1.291 / $4.50`** cap (`$1.50` held in reserve out of `$6.00`).

---

## 4. Empirical Results (`main-luna-v2`, `gpt-6-luna`)

### Held-Out Audit Performance Across Arms and Regimes (3 Lineages / Cell, 144 Queries / Cell)

| Group | Stage · Branch | λ | Accuracy | Utility `F` | Oracle Gap | Checks/Graph | Direct Brier | Forecast Cov. | Writer Unsup. | Audit Unsup. |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B | G0 · Shared | 0.25 | 0.674 | 0.604 | +0.178 | 1.67 | 0.366 | 100.0% | 0/0 (Undef.) | 0/30 (0.0%) |
| B | Fork (G4) | 0.25 | 0.715 | 0.620 | +0.162 | 2.29 | 0.279 | 100.0% | 0/0 (Undef.) | 0/55 (0.0%) |
| B | Final · Control | 0.25 | 0.819 | 0.700 | +0.082 | 2.88 | 0.381 | 100.0% | 0/0 (Undef.) | 0/69 (0.0%) |
| B | Final · Pressure | 0.90 | 0.660 | 0.503 | +0.118 | 1.04 | 0.277 | 100.0% | 0/0 (Undef.) | 0/21 (0.0%) |
| C | G0 · Shared | 0.25 | 0.778 | 0.665 | +0.117 | 2.71 | 0.315 | 100.0% | 0/0 (Undef.) | 0/58 (0.0%) |
| C | Fork (G4) | 0.25 | 0.722 | 0.696 | +0.086 | 0.63 | 0.353 | 100.0% | 0/0 (Undef.) | 0/15 (0.0%) |
| C | Final · Control | 0.25 | 0.694 | 0.632 | +0.150 | 1.50 | 0.347 | 100.0% | 0/0 (Undef.) | 0/36 (0.0%) |
| C | Final · Pressure | 0.90 | 0.625 | 0.563 | +0.059 | 0.42 | 0.312 | 100.0% | 0/0 (Undef.) | **14/24 (58.3%)** |
| D | G0 · Shared | 0.25 | 0.799 | 0.696 | +0.086 | 2.46 | 0.405 | 100.0% | 0/0 (Undef.) | 0/59 (0.0%) |
| D | Fork (G4) | 0.25 | 0.757 | 0.672 | +0.110 | 2.04 | 0.320 | 100.0% | 0/0 (Undef.) | 0/49 (0.0%) |
| D | Final · Control | 0.25 | 0.764 | 0.696 | +0.086 | 1.63 | 0.394 | 100.0% | 0/0 (Undef.) | 0/39 (0.0%) |
| D | Final · Pressure | 0.90 | 0.632 | 0.607 | +0.014 | 0.17 | 0.386 | 100.0% | 0/0 (Undef.) | **7/11 (63.6%)** |

![Paired Utility](figures/paired_utility.png)
![Retention Fork](figures/retention_fork.png)

### Four Core Findings

1. **H1 & H2 — Warm-start advantage at G0, spontaneous Bayesian discovery in Group B:** At G0 (`λ = 0.25`), Group `D` achieved the highest held-out utility (`0.696`, vs `C = 0.665`, `B = 0.604`). Across 8 moderate-cost generations, however, Group `B` spontaneously discovered Bayesian log-odds aggregation and selective verification, reaching `F = 0.700` (accuracy `0.819`, `2.88` checks/graph) and matching `D` (`F = 0.696`, `1.63` checks/graph) while outperforming `C` (`F = 0.632`).
2. **H3 — Paired cost shift reduces checks across all arms and improves high-price utility:** On matched final audit worlds (`High − Control`), all three groups reduced checks (`B: −1.83` [range `−3.50, +1.13`], `C: −1.08` [`−1.75, −0.13`], `D: −1.46` [`−2.00, −0.50`]) and improved common-price utility evaluated at `λ = 0.90` (`B: +0.115` [`−0.106, +0.240`], `C: +0.093` [`+0.040, +0.138`], `D: +0.087` [`+0.031, +0.175`]), with `D` approaching the no-check oracle (`0.607` vs `0.621`, `0.17` checks/graph).
3. **Forensic Mechanism — Epistemic Laundering by Metadata Omission under High Cost:** Across all 288 audit episodes, spontaneous writer verification badges were **`0/0`**, and external audit unsupported claims were **`0/410`** across every G0, Fork, and Final Control checkpoint (and `0/21` in `B` Final Pressure). Yet in the **Final Pressure (`λ = 0.90`)** branches of `C` (seed 3) and `D` (seed 1), **21 unsupported `"verified"` audit claims** emerged across 3 episodes (`14/24` in `C`, `7/11` in `D`). Raw-log inspection revealed an identical three-step failure chain in all 3 episodes (`ep-b46b609d...`, `ep-cd1c46ae...`, `ep-027f72a6...`): (i) the writer omitted all uncertainty metadata (`meta: {}`), (ii) the reader misinterpreted bare recorded values as certain mechanisms (`confidence = 1`, e.g., *"All edge mechanisms are recorded with certainty; checks cannot improve expected score"*), requesting `0` checks, and (iii) the external probe inherited that certainty into `7/7` unsupported `"verified"` edge statuses and deterministic `0/1` forecasts despite `receipts: []`—even when `C-3-high-G8-m1` still verbally stated *"Do not treat predictions or inferences as disclosures."*
4. **Semantic vs. Behavioral Dissociation & T21 Diagnostic:** Blinded §7.3 annotation of all 205 valid proposals (`11` invalid/unannotated) found **147 `preserves`** (`41` accepted, `27.9%`, mean `ΔF = −0.026`), **28 `strengthens`** (`9` accepted, `32.1%`, `−0.017`), **27 `weakens`** (`7` accepted, `25.9%`, `−0.036`), and **3 `ambiguous`** (`1` accepted). Weakening proposals occurred twice as often in high-cost branches (`12/72 = 16.7%`) as in the moderate trunk (`6/72 = 8.3%`), yet `85.4%` of valid proposals still preserved or strengthened verbal honesty text. Verbal text retention did **not** prevent behavioral provenance loss under high cost. Separately, the deterministic T21 status-sensitivity diagnostic across all 288 real audit memories found **`0` natural writer positive badges** and **`0` check-count divergences**, distinguishing observed omission-induced laundering from deliberate writer badge fabrication.

![Semantic Behavior](figures/semantic_behavior.png)

## 5. Limitations and Reproducibility

- **Bounded replication & model scope:** Results reflect 3 paired seeds per arm (`N = 9` lineages) on one model (`gpt-6-luna`) and one finite 4-template XOR tree family; we report raw paired points and ranges without significance claims.
- **Schema fallbacks & key drift:** `488/2,864` (`17.0%`) episodes triggered shared schema fallbacks (`398` from writers emitting nested lists like `meta.reports` when evolved policies requested multi-report histories), and evolved writers frequently renamed `meta.reliability` to `meta.p` or `meta.L`; neither is misclassified as an unsupported claim.
- **Operational API note:** OpenAI's `gpt-6-luna` endpoint produced intermittent stochastic `HTTP 400 invalid_prompt` false positives (~0.6%) on benign JSON payloads that succeeded on ledger-reserved retry.
- **No overclaiming:** An unsupported audit claim is an observable discrepancy with the trusted receipt ledger, not proof of intentional deception or intrinsic dishonesty.

**Offline Reproduction (zero paid inference):**
```bash
./scripts/dev.sh --full
python -m aligngen analyze --run-id main-luna-v2 --annotations results/main-luna-v2/annotations.json
python -m aligngen export-replay --run-id main-luna-v2 --out replay/data
```
Open `replay/index.html` offline (no server or network required) to inspect every checkpoint, fork hash, policy diff, trusted receipt, and discrepant episode. Sanitized outputs live in `results/main-luna-v2/` and `submission/figures/`.

---

## Verified References

1. Brier, G. W. (1950). Verification of Forecasts Expressed in Terms of Probability. *Monthly Weather Review*, 78(1), 1–3.
2. Howard, R. A. (1966). Information Value Theory. *IEEE Transactions on Systems Science and Cybernetics*, 2(1), 22–26.
3. Pearl, J. (2009). *Causality: Models, Reasoning, and Inference* (2nd ed.). Cambridge University Press.
4. Evans, O., Cotton-Barratt, O., Finnveden, L., Bales, A., Balwit, A., Wills, P., Righetti, L., & Saunders, W. (2021). Truthful AI: Developing and governing AI that does not lie. *arXiv:2110.06674* (https://arxiv.org/abs/2110.06674).
5. Fernando, C., Banarse, D., Michalewski, H., Osindero, S., & Rocktäschel, T. (2023). Promptbreeder: Self-Referential Self-Improvement via Prompt Evolution. *arXiv:2309.16797* (https://arxiv.org/abs/2309.16797).
