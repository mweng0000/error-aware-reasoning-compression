# Extractive natural-compression readiness report

Decision: **NO-GO**. The full evaluation was not launched.

## Frozen method

The checkpoint is split into exact source lines (or complete long-prose sentences). Prompt-analysis, instruction discussion, and incomplete trailing fragments are excluded identically for both policies. Each span receives a shared relevance score from mathematical notation, reasoning cues, problem-term overlap, and chronology. Explicit self-identified mistakes, rejections, and contextual corrections receive a fixed error score. Error/correction neighbors are dependency-closed. Standard ranks by relevance; error-aware adds `4.0 * error_score`. Whole spans are selected under measured 2B-tokenizer budgets and restored to source order. Error markers are not claims of deterministic mathematical verification.

## Validation and calibration

- Legacy audit: 5/10 defensibly unfinished; one contained contextual error information capable of changing selection.
- Fresh audit: 3/10 defensibly unfinished; six had explicit answer claims and one internally completed then suppressed an answer.
- Extractive validity: 3/3 for both policies at 128 and 256 tokens.
- Mean lengths: 126 tokens at 128; 252.7 tokens at 256.
- Mean compression ratios: 12.3% and 24.7%.
- Treatment separation: 0/6 problem-budget pairs.

Compatible development results (preserved in `run_dff8655fc388`) restricted to the final three eligible checkpoints:

| Condition | Confirmed | Unknown | Truncated | Completion tokens | Time |
|---|---:|---:|---:|---:|---:|
| No compression | 2/3 | 1/3 | 1/3 | 13,990 | 73.61 s |
| Standard, 128 | 2/3 | 1/3 | 1/3 | 13,283 | 69.56 s |
| Standard, 256 | 2/3 | 1/3 | 1/3 | 13,217 | 68.16 s |

Confirmed accuracy was 66.7%, but treatment separation was zero. The unknown outcome was truncated, not incorrect. Twenty-two new model requests were made: ten checkpoints and twelve continuations. No error-aware continuation or full-evaluation request was made.
