# Real follow-up results

The [frozen protocol](../../FOLLOWUP_PROTOCOL_v1.md) ran on GPT-6 Luna Standard in 549 complete trials: 225 memory replays, 216 policy-by-price evaluations and 108 conservation evaluations. The [verified summary](summary.json) includes all 117 matched blocks, condition summaries and per-lineage contrasts. Of 3,294 query forecasts, 3,288 were parseable. There were 114 episodes with one or more schema errors or fallbacks. All nine group × seed lineages were retained in each prospective module. Their three seed schedules share worlds across groups.

## Frozen memory replay

In the three discovery cases, unsupported Audit claims recurred in **3/9 original replays** across two source episodes and two lineages. The original had 21/28 positive claims unsupported. Each metadata restoration arm and the inert placeholder had 0/9 affected replays. The placebo is byte-matched to both fields and used about 45 fewer Reader input tokens on average in this stratum. The equality of the restored and placebo failure counts leaves the specific role of evidence content in Audit failures unresolved.

The Reader averaged **4.67 unchecked confidence-one edges** in original discovery replays, compared with **0** for reliability alone, **1.56** for status, **0** for both and **0.78** for placebo. Direct Brier loss was **0.593, 0.286, 0.370, 0.394 and 0.426**, respectively, with full discovery forecast coverage. In the 12 comparison source episodes, only placebo produced an unsupported claim episode, with **1/36** affected replays and **7/40** unsupported positive claims. Comparison reliability reports had 210/216 forecast coverage. See the [intervention figure](04_causal_intervention.pdf).

## Frozen price crossover

Each of the six history-price cells used 36 episodes, matched on four worlds per lineage. At 0.90 versus 0.25, G4, final moderate and final high policies used 1.22, 0.75 and 0.83 fewer checks per graph, respectively. Each price had **2/108 affected episodes**. Summaries retain the pairing of worlds and policies. The unsupported claim counts were **14/210** at 0.25 and **14/109** at 0.90. The sparse failures leave the contributions of current price and policy history unresolved. For example, a G4 episode at 0.25 had seven unsupported Audit claims despite zero unchecked Reader beliefs at confidence one. At the common evaluation price of 0.90, high-history policies scored +0.0542 utility/query against moderate-history policies and used 0.92 fewer checks per graph.

## Prospective conservation

Across 36 matched blocks at 0.90, baseline had **2/36 affected episodes** and **2/9 affected lineages**, versus **0/36 episodes** and **0/9 lineages** under both the prompt and receipt arms. Raw model output and schema-approved statuses gave the same unsupported counts. Positive Audit claim denominators were **14/36**, **0/29** and **0/19** for baseline, prompt and receipt conditions. These compare model assertions before validation. Receipt-backed evidence state had zero unsupported verified entries in all three arms by construction.

Mean direct Brier losses were **.292, .275, .273**. Mean checks were **.61, .81, .53** per graph and utilities were **.492, .486, .504** per query. The Writer draw was shared and mean memory size was 215 bytes in each arm. Receipt representation used 100 more Reader input tokens and 113 more Audit input tokens than baseline on average. Both interventions reduced the observed failure burden relative to baseline. The rare event counts leave the incremental effect of the representation on model behavior unresolved. The utility changes are descriptive.

## Spend and integrity

The follow-up settled 1,350 requests for **$0.212058050**. Six ambiguous retry attempts count at their **$0.005007000** reservation value. No terminal request failure remained. The phase totals **$0.217065050**, and the cumulative journal totals **$1.508550850** under the **$3.50** operator ceiling. The original application's upper bound remains **$4.50**. Prior raw observations and journal prefix remain preserved.

From the repository root, `python -m aligngen.release verify` recreates the exact summary from [sanitized evidence](evidence.json.gz), with provider identifiers and response headers removed. `python -m aligngen.release replay` extracts the [offline replay](replay.json.gz) into `replay/`. Both commands operate without inference or credentials.
