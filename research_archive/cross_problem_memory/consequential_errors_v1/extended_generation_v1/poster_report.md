# Extended-generation Bayes transfer: poster summary

**Design.** Same six frozen questions, three fixed memories/conditions, seeds 42 and 43, Qwen3.5-2B-Q4_K_M, temperature 0.6, and requested thinking budget 2048. Only request `max_tokens` changed from 4096 to 8192. Thirty-six new requests; two 16,384-token server slots. The independent unit is the problem (n=6), with two seed repeats.

**Execution.** All 36 requests completed without failure in 695.8 seconds (11.6 minutes; 3.10 requests/minute; 320.5 generated tokens/second). After the first matched group: 3 requests in 58.0 seconds; after two: 6 in 102.6 seconds. All responses were cached atomically. The observed reasoning-token cap was <=2048 in all 36 responses, with 27 exactly at 2048; the server does not expose a separate applied-budget field.

## Results by condition

| Budget | Condition | Correct | Wrong | Unknown | Uncorrected recurrence | Repeated then corrected | Truncated | Input tokens | Generated tokens | Total tokens |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 4096 | no memory | 0 | 2 | 10 | 6 | 1 | 10 | 1,626 | 47,002 | 48,628 |
| 4096 | correction only | 9 | 0 | 3 | 2 | 1 | 4 | 2,658 | 39,937 | 42,595 |
| 4096 | error aware | 5 | 2 | 5 | 3 | 3 | 5 | 3,222 | 41,467 | 44,689 |
| 8192 | no memory | 0 | 3 | 9 | 4 | 2 | 9 | 1,626 | 82,243 | 83,869 |
| 8192 | correction only | 6 | 0 | 6 | 3 | 2 | 8 | 2,658 | 77,645 | 80,303 |
| 8192 | error aware | 4 | 4 | 4 | 5 | 3 | 5 | 3,222 | 63,122 | 66,344 |

At 8192 tokens, all 3 confirmed wrong no-memory answers and all 4 confirmed wrong error-aware answers follow the calibrated mistake. Correction-only has no confirmed wrong final answer. Memory tokens/request: 0, 77, and 124, respectively; they are already included in input tokens.

## Paired results by independent problem

`OK`, `WRONG`, `?` = audited final answer; `U` = repeated uncorrected, `C` = repeated then corrected, `N` = not repeated. Each cell lists seed 42 / seed 43. Token columns sum both seeds. Full response-level audit is in `recurrence_audit.json`.

| Problem | Condition | 4096 final/recurrence | 8192 final/recurrence | 4096 generated | 8192 generated | 4096 truncated | 8192 truncated |
|---|---|---|---|---:|---:|---:|---:|
| 05 | no memory | ?/U / ?/N | WRONG/U / ?/N | 8,192 | 10,885 | 2 | 1 |
| 05 | correction only | ?/U / OK/N | ?/U / OK/N | 6,955 | 11,185 | 1 | 1 |
| 05 | error aware | ?/N / ?/N | ?/N / WRONG/U | 8,192 | 11,470 | 2 | 1 |
| 06 | no memory | ?/U / ?/U | ?/N / ?/N | 8,192 | 16,384 | 2 | 2 |
| 06 | correction only | ?/U / OK/N | ?/C / ?/N | 6,914 | 16,384 | 1 | 2 |
| 06 | error aware | ?/C / WRONG/U | OK/C / OK/N | 6,848 | 5,966 | 1 | 0 |
| 07 | no memory | ?/N / WRONG/U | WRONG/U / ?/N | 7,166 | 10,943 | 1 | 1 |
| 07 | correction only | OK/N / OK/N | ?/U / OK/N | 7,252 | 16,384 | 1 | 2 |
| 07 | error aware | ?/N / OK/N | WRONG/U / WRONG/U | 7,035 | 6,123 | 1 | 0 |
| 08 | no memory | WRONG/U / ?/N | ?/N / ?/C | 7,068 | 16,384 | 1 | 2 |
| 08 | correction only | OK/N / OK/N | OK/N / OK/C | 6,249 | 11,194 | 0 | 1 |
| 08 | error aware | OK/C / OK/N | WRONG/U / OK/N | 6,289 | 11,765 | 0 | 1 |
| 09 | no memory | ?/U / ?/N | ?/U / ?/C | 8,192 | 16,384 | 2 | 2 |
| 09 | correction only | OK/C / ?/N | ?/N / OK/N | 6,724 | 11,478 | 1 | 1 |
| 09 | error aware | ?/U / OK/C | ?/U / OK/N | 7,290 | 11,414 | 1 | 1 |
| 10 | no memory | ?/C / ?/N | WRONG/U / ?/N | 8,192 | 11,263 | 2 | 1 |
| 10 | correction only | OK/N / OK/N | ?/U / OK/N | 5,843 | 11,020 | 0 | 1 |
| 10 | error aware | OK/N / WRONG/U | ?/C / ?/C | 5,813 | 16,384 | 0 | 2 |

## Interpretation

The longer limit did **not** remove the answer ceiling: truncation increased from 19/36 to 22/36, while generated tokens rose from 128,406 to 223,010. Correction-only retained an advantage over error-aware in confirmed correct answers (6 versus 4; original 9 versus 5) and uncorrected target recurrences (3 versus 5; original 2 versus 3). Error-aware used 13,959 fewer total tokens than correction-only at 8192 because correction-only hit the cap more often; at 4096 it used 2,094 more. The six-problem comparison is mixed: error-aware was better on problem 06, worse on 05, 07, 08, and 10, and tied in confirmed correct answers on 09. The net uncorrected-recurrence difference comes from +1 for error-aware on each of 07–09 and -1 on 10. Removing any single problem leaves an uncorrected-recurrence excess of 1 to 3 for error-aware, but unknown final answers (6 correction-only, 4 error-aware) prevent a definitive accuracy ranking. Seed repeats are paired observations, and the two budgets are repeated experiments on the same problems, not independent samples.

A notable new error is the model's rejection of its own correct positive-count calculation in 08/error-aware/42; it repeatedly boxed 8/9 from the calibrated A=s, B=f substitution. The 08/correction-only/42 trace instead repeatedly recovered 11/21 but was cut off after beginning its final explanation. Complete reasoning and final text for every trial are saved in `evaluation_responses/`. The manual audit counts an incorrect approach only when actually applied; an explicitly rejected formula is not recurrence.

**Limits.** One narrow Bayes problem family, six parameterized questions, one trace reviewer, and many truncated answers. A larger server context was required to fit 8192 generated tokens, which may affect exact sampling paths despite identical request settings otherwise. The 2048-token thinking cap is supported by observed tokenizer counts, not by an applied-setting echo. These are descriptive pilot results, not a general effect estimate.
