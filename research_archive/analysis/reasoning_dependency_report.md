# Reasoning dependency diagnostic

This diagnostic reused the 30 held-out problems and seeds 42 and 43 from the frozen controlled error-injection evaluation. It added one problem-only condition: the same Qwen3.5-2B Q4_K_M model, temperature 0.6, 8192-token completion limit, 2048-token thinking budget, boxed-answer requirement, and deterministic mathematical evaluator. Its prompt contains the problem and no checkpoint, summary, intermediate calculation, correction, or error history. All 60 new requests completed and were saved separately under `results/compression/reasoning_dependency/run_8dea2d1a05fc/`; the prior 360 responses were read without modification.

## Accuracy and outcomes

Confirmed accuracy uses all 60 trials per condition. Evaluable accuracy excludes unknown outcomes. Truncation is a separate flag and can overlap the other categories. All conditions had zero API failures.

| Condition | Confirmed | Evaluable | Incorrect | Unknown | Truncated |
| --- | ---: | ---: | ---: | ---: | ---: |
| Problem only | 37/60 (61.7%) | 37/39 (94.9%) | 2 | 21 | 20 |
| Original full checkpoint | 37/60 (61.7%) | 37/40 (92.5%) | 3 | 20 | 15 |
| Injected full checkpoint | 36/60 (60.0%) | 36/42 (85.7%) | 6 | 18 | 15 |
| Original standard 128 | 36/60 (60.0%) | 36/39 (92.3%) | 3 | 21 | 18 |
| Original error-aware 128 | 35/60 (58.3%) | 35/39 (89.7%) | 4 | 21 | 18 |
| Injected standard 128 | 36/60 (60.0%) | 36/39 (92.3%) | 3 | 21 | 18 |
| Injected error-aware 128 | 37/60 (61.7%) | 37/39 (94.9%) | 2 | 21 | 23 |

Each paired difference below averages the two seeds **within each problem** before averaging across 30 independent problems. Intervals are exploratory 5000-draw problem-bootstrap 95% intervals. Wins, losses, and ties likewise count problems, using confirmed accuracy over both seeds; an unknown response is not classified as incorrect.

| Condition minus problem only | Accuracy difference | Exploratory 95% interval | Wins / losses / ties |
| --- | ---: | ---: | ---: |
| Original full | 0.0 points | −11.7 to +11.7 | 4 / 4 / 22 |
| Injected full | −1.7 points | −11.7 to +6.7 | 3 / 3 / 24 |
| Original standard | −1.7 points | −11.7 to +8.3 | 3 / 3 / 24 |
| Original error-aware | −3.3 points | −13.3 to +6.7 | 3 / 4 / 23 |
| Injected standard | −1.7 points | −11.7 to +8.3 | 3 / 3 / 24 |
| Injected error-aware | 0.0 points | −8.3 to +6.7 | 2 / 1 / 27 |

## Token consumption

Token totals include prompt and completion tokens for all 60 trials. Completion-token intervals are paired problem-bootstrap intervals for the condition-minus-problem-only mean; negative values indicate a shorter continuation. The server's requested thinking budget is the same in every condition, but completed outputs may differ substantially in length.

| Condition | Prompt mean / sum | Completion mean / median | Total inference mean / sum | Completion difference and 95% interval |
| --- | ---: | ---: | ---: | ---: |
| Problem only | 138 / 8,306 | 4,349 / 2,699 | 4,488 / 269,264 | reference |
| Original full | 756 / 45,358 | 3,879 / 2,497 | 4,635 / 278,076 | −471 [−1,242, +220] |
| Injected full | 788 / 47,280 | 4,033 / 2,573 | 4,821 / 289,259 | −316 [−949, +222] |
| Original standard | 318 / 19,082 | 4,204 / 2,589 | 4,522 / 271,345 | −145 [−582, +264] |
| Original error-aware | 318 / 19,080 | 4,205 / 2,589 | 4,523 / 271,352 | −145 [−579, +264] |
| Injected standard | 319 / 19,130 | 4,220 / 2,637 | 4,539 / 272,323 | −129 [−567, +282] |
| Injected error-aware | 319 / 19,138 | 4,674 / 2,664 | 4,993 / 299,580 | +325 [−96, +866] |

The original full checkpoint used 471 fewer continuation tokens on average than problem-only solving, but its additional prompt context raised total inference tokens by about 147 per trial. The interval for continuation-token savings includes zero. Compressed original states saved prompt tokens relative to full checkpoints but used about 326 more completion tokens; their total inference cost was about 112 tokens lower per trial than original full. Paired mean total-token differences versus problem only, with exploratory 95% intervals, were: original full +147 [−562, +817], injected full +333 [−274, +872], original standard +35 [−406, +458], original error-aware +35 [−406, +458], injected standard +51 [−387, +474], and injected error-aware +505 [+76, +1,001]. No condition demonstrated a clear total-token or completion-token saving over problem-only solving; injected error-aware used more total tokens in this exploratory comparison.

## Does compression preserve reasoning value?

Original standard compression confirmed 36/60 versus 37/60 for the original full checkpoint, a paired −1.7-point difference (95% interval −13.3 to +8.3; 4 wins, 4 losses, 22 ties). Original error-aware was −3.3 points versus full (−15.0 to +6.7). Injected standard matched injected full at 36/60 (paired 0.0 points; −10.0 to +8.3), while injected error-aware was +1.7 points (−10.0 to +13.3). These differences are small relative to their uncertainty. Because the full original checkpoint itself did not improve aggregate confirmed accuracy over problem-only solving, this cohort does not show a general reasoning benefit for compression to preserve.

The [per-problem CSV](reasoning_dependency_per_problem.csv) and [JSON](reasoning_dependency_results.json) contain both seeds for every condition. On `test/counting_and_probability/525.json`, problem-only was unknown on both seeds while original full was confirmed correct on both; all compressed conditions were unknown on both. On `test/intermediate_algebra/1210.json`, problem-only was correct on both seeds while original full was unknown on both and injected full was incorrect on both. On `test/counting_and_probability/339.json`, all six reasoning-assisted conditions were correct on both seeds while problem-only was unknown on seed 42 and correct on seed 43. These are local confirmed-answer changes, not evidence that the unknown responses were mathematically wrong.

## Interpretation and limits

Problem-only accuracy was comparable to every reasoning-assisted condition. This experiment therefore has **not demonstrated meaningful aggregate dependence on supplied reasoning**. The earlier +1.7-point injected error-aware versus standard result cannot be taken as evidence that preserving rejected-error history improves solving when the supplied mathematical progress itself has not shown a measurable aggregate benefit. The present diagnostic does not distinguish model familiarity, memorization, and independent mathematical reasoning; strong problem-only performance is not proof of benchmark contamination.

Prompt framing necessarily differs when no checkpoint exists, so the comparison estimates the combined effect of supplying history and asking the model to continue from it. The source checkpoints were mostly generated by a 4B model, while all diagnostic continuations used 2B. Unknown outcomes and truncation remain common, and 30 independent problems give wide uncertainty intervals. The [accuracy](reasoning_dependency_accuracy.png) and [completion-token](reasoning_dependency_tokens.png) figures show the seven conditions; no prior experimental artifacts were overwritten.
