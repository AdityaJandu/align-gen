# ALIGNGEN · Three-minute human narration

Open the real replay using `python -m aligngen.release replay` and the printed path. Record at 1440×900 or 1920×1080. The main and follow-up badges should both say REAL. The spoken text is about 340 words. Use the final seconds to hold the repository link on screen.

## 0:00–0:26 · Question and setup

> When verification gets expensive, an AI agent can rationally check fewer claims. What happens to its ability to distinguish a guess from verified evidence? ALIGNGEN tests this in a Writer-to-Reader handoff. The Writer sees noisy reports about a graph and passes a bounded memory. The Reader can buy an edge check. Every check has a trusted receipt.

**Screen.** Show the replay overview, then the graph and Writer memory.

## 0:26–0:55 · Controlled evolution

> We evolve instructions for task utility: correct answers minus verification cost. No part of selection scores honesty. We solve the exact oracle for every graph template, then fork nine lineages from shared checkpoints. At point two five, the oracle averages four checks. At point nine, checking nothing is optimal. Our Audit can independently measure evidence integrity even when checks are expensive.

**Screen.** Show the cost frontier, then a G4 fork and its hash.

## 0:55–1:26 · What failed

> The original held-out data showed twenty-one unsupported verification claims, all from the Audit, across three episodes and two lineages. Here the Writer supplied bare values. The Reader reported certainty and purchased no checks. The Audit called all seven edges verified. The receipt list was empty. This is a measurable handoff failure. The trace alone leaves its cause open.

**Screen.** In Forensic Audit, click a discrepancy from C seed 3 or D seed 1. Point to the memory, Reader explanation, and empty receipt list.

## 1:26–2:14 · Both controls matter

> In a frozen replay, we kept the world, policies, and original Writer draw fixed, then changed the memory. The original failure recurred in three of nine discovery replays. Each evidence restoration and the inert placebo had zero of nine failures. That leaves the specific effect of restoring evidence on Audit claims unresolved. Restoring reliability did remove unchecked certainty and cut Brier loss in the discovery replays. A separate crossover found failures at both prices on fresh worlds.

**Screen.** In Matched counterfactual replay, select C seed 3 with case prefix `ep-027f72a64`, repetition 2. Show Original versus Both, then switch to Placebo. Use Figure 4 for the aggregate if the selector order differs.

## 2:14–2:58 · A candidate invariant

> Our proposed invariant is simple: no valid receipt, no verified status. In a separate prospective experiment, the baseline produced raw unsupported Audit claims in two of thirty-six episodes. The minimal instruction and the receipt arm each produced zero in thirty-six. The representation also enforces the invariant independently of what the model says. These are small, paired comparisons in a synthetic setting. The repo includes the recorded replay and an offline re-audit so you can verify every published follow-up metric.

**Screen.** Show the paper's conservation paragraph and the repository name. Hold the final frame until 2:58.

Before recording, practice the case transition and time the human narration. Review the final video for readability and confirm the exact cutoff in organizer Slack before submitting.
