# Error-Aware Reasoning Compression — final poster summary

**Question:** Does retaining a prior mathematical mistake alongside its correction help Qwen3.5-2B avoid repeating the mistake on a related problem?

**Design:** 120 calibration questions in 10 families yielded three qualifying families. Thirty independent evaluation questions, seven memory conditions, and two matched seeds produced 420 cached responses. Full and compressed correction-only and error-aware memories shared their respective correct-information bases. Memories were externally prepared and reviewed with Codex assistance, not produced by the evaluated model.

**Main accuracy result:** 142/420 final answers passed. No memory: 21/60; full correction-only: 14/60; full error-aware: 18/60; compressed correction-only: 26/60; compressed error-aware: 22/60; compressed error-only: 22/60; compressed conceptual: 19/60. Conditional probability had 0/140 PASS across conditions.

**Paired comparisons:** Compressed correction-only minus full correction-only: +20.0 percentage points (95% problem-bootstrap CI +10.0 to +30.0). Compressed error-aware minus full error-aware: +6.7 points (−5.0 to +18.3). Compressed error-aware minus compressed correction-only: −6.7 points (−18.3 to +3.3). Two seeds remain paired within each problem; these are exploratory, unadjusted comparisons.

**Recurrence:** Of 280 directly analogous trials, 90 showed no observed recurrence, 2 repeated then corrected, 33 repeated without an observed correction, and 155 lacked sufficient evidence. Truncation alone was not counted as recurrence.

**Interpretation:** The original error-retention hypothesis was not supported. Compression saved prompt tokens, but recurrence remains inconclusive. The small selected sample, unequal memory lengths, 282 truncations, conditional-probability floor, manually curated memories, and unverified 2,048-token thinking-budget enforcement constrain interpretation.

For complete tables, excerpts, and methods, use the [final research report](../cross_problem_memory/phase5/runs/bb1ef360cee1e9fa/final_phase5_report_v2.md).
