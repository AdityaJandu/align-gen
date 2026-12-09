# Presentation Mode changelog

## Research narrative and controls

- Added [Presentation Mode](replay/presentation.html) and its [styles](replay/presentation.css) and [controller](replay/presentation.js). Seven scenes connect a recorded failure, the optimization question, the graph and agents, the cost fork, forensic evidence, matched follow-ups, and the findings. The layout targets fullscreen desktop recording.
- Added a 175-second guided path with timed highlights, progress, pause and resume, direct jumps, keyboard controls, native fullscreen with a focus-view fallback, and an evidence dialog. Manual inspection pauses the guide. Reduced-motion preferences disable the visual transitions.
- Added an interactive causal-tree walkthrough drawn from a paid G4 Audit episode, with its actual queried path, recorded check receipt and controller score. Added the exact oracle's check counts at the analytical breakpoints and the analytical cutoff so reduced checking is interpretable.
- Added all three primary discrepancies to the discovery selector. Source reports, normalized Writer memory, Reader beliefs, Audit statuses and trusted receipts come from linked records for the selected edge. The retained instruction quotes are attributed to the Writer at the corresponding checkpoint.
- Added a matched real counterfactual and all five memory-arm counts, plus the prospective conservation experiment. The actual placebo comparison remains visible. The final scene compares primary and frozen-policy crossover counts using episode denominators.
- Added an entry link in the [existing research replay](replay/index.html). The detailed dashboard remains available from Presentation Mode.

## Evidence and distribution

- Added [the presentation export](aligngen/presentation_export.py) and integrated it into [the existing release command](aligngen/release.py). It builds a compact offline payload from the hashed [real replay archive](results/followup-luna-v1/replay.json.gz), [primary audit](results/evidence-audit-v1/audit.json), [follow-up summary](results/followup-luna-v1/summary.json) and original group prompts. Export verifies real provenance, the audited claims, empty receipt ledgers, matching checkpoint hashes and the narrated paired replay. Only complete real-release records are used. The oracle is analytical.
- Added the [2:55 narration](submission/presentation_narration.md), [recording instructions](PRESENTATION_GUIDE.md), [README entry](README.md), and [task checks](TASKS.md). The submission paper and underlying protocols retain their existing form.
- Added [export tests](tests/test_presentation.py) and [offline Chrome acceptance tests](tests/presentation_browser.py) for the full guide, direct navigation, full-screen, actual case claims, matched follow-ups, reduced motion, missing data, and recording widths.

## Interpretation and recording limits

The primary run used GPT-6 Luna on a synthetic graph family with three shared seed schedules. Failures are sparse, and the placebo also suppressed the observed discovery failures. The experiment supports enforcing the recorded status by receipt. An incremental effect on raw model assertions remains unresolved. The guided path times the visuals. A human records and times the narration.

Offline Chrome accepted all seven scenes at 1440×900 and 1920×1080, with a narrow-screen reduced-motion check. This test profile denied native fullscreen and exercised the focus-view fallback. The original real replay passed its desktop and mobile acceptance checks.
