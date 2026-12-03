# Phase 5 final research analysis

**Scope.** Thirty frozen evaluation problems in three selected families, seven memory conditions, two matched seeds, and 420 cached Qwen3.5-2B Q4_K_M requests. No new inference was used. Accuracy is binary PASS/FAIL; a FAIL from truncation is not automatically a mathematical mistake.

**Review.** An AI-assisted trace review labels all 280 trials on the 20 directly analogous problems. This is not human verification. Every confirmed recurrence and self-correction is linked to an exact raw reasoning excerpt in `direct_recurrence_review_v2.json`. Explicitly rejecting a wrong approach is not recurrence. Insufficient evidence remains a separate outcome.

## Accuracy and truncation

Each family-condition row has 20 seed trials from 10 independent problems.

| Family | Condition | PASS | FAIL | PASS rate | Truncated | Wrong final | Truncated without correct final | Parse failure |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| conditional_probability | no_memory | 0 | 20 | 0.0% | 18 | 2 | 18 | 0 |
| conditional_probability | full_correction_only | 0 | 20 | 0.0% | 18 | 2 | 18 | 0 |
| conditional_probability | full_error_aware | 0 | 20 | 0.0% | 18 | 3 | 16 | 1 |
| conditional_probability | compressed_correction_only | 0 | 20 | 0.0% | 20 | 0 | 20 | 0 |
| conditional_probability | compressed_error_aware | 0 | 20 | 0.0% | 19 | 1 | 19 | 0 |
| conditional_probability | compressed_error_only | 0 | 20 | 0.0% | 20 | 0 | 20 | 0 |
| conditional_probability | compressed_conceptual | 0 | 20 | 0.0% | 19 | 1 | 19 | 0 |
| rate_problems | no_memory | 17 | 3 | 85.0% | 3 | 0 | 3 | 0 |
| rate_problems | full_correction_only | 11 | 9 | 55.0% | 9 | 1 | 8 | 0 |
| rate_problems | full_error_aware | 12 | 8 | 60.0% | 8 | 0 | 8 | 0 |
| rate_problems | compressed_correction_only | 16 | 4 | 80.0% | 7 | 0 | 4 | 0 |
| rate_problems | compressed_error_aware | 15 | 5 | 75.0% | 8 | 0 | 5 | 0 |
| rate_problems | compressed_error_only | 17 | 3 | 85.0% | 4 | 0 | 3 | 0 |
| rate_problems | compressed_conceptual | 14 | 6 | 70.0% | 4 | 3 | 3 | 0 |
| combinatorics | no_memory | 4 | 16 | 20.0% | 16 | 1 | 15 | 0 |
| combinatorics | full_correction_only | 3 | 17 | 15.0% | 18 | 0 | 17 | 0 |
| combinatorics | full_error_aware | 6 | 14 | 30.0% | 15 | 0 | 14 | 0 |
| combinatorics | compressed_correction_only | 10 | 10 | 50.0% | 10 | 1 | 8 | 1 |
| combinatorics | compressed_error_aware | 7 | 13 | 35.0% | 15 | 0 | 13 | 0 |
| combinatorics | compressed_error_only | 5 | 15 | 25.0% | 16 | 1 | 14 | 0 |
| combinatorics | compressed_conceptual | 5 | 15 | 25.0% | 17 | 0 | 15 | 0 |

### Aggregate and floor-effect sensitivity

The rate-plus-combinatorics cohort removes conditional probability's 0/140 floor. It retains 20 independent problems, with two matched seeds each.

| Condition | All families PASS/60 | Rate + combinatorics PASS/40 | Rate PASS/20 | Combinatorics PASS/20 |
|---|---:|---:|---:|---:|
| no_memory | 21/60 (35.0%) | 21/40 (52.5%) | 17/20 | 4/20 |
| full_correction_only | 14/60 (23.3%) | 14/40 (35.0%) | 11/20 | 3/20 |
| full_error_aware | 18/60 (30.0%) | 18/40 (45.0%) | 12/20 | 6/20 |
| compressed_correction_only | 26/60 (43.3%) | 26/40 (65.0%) | 16/20 | 10/20 |
| compressed_error_aware | 22/60 (36.7%) | 22/40 (55.0%) | 15/20 | 7/20 |
| compressed_error_only | 22/60 (36.7%) | 22/40 (55.0%) | 17/20 | 5/20 |
| compressed_conceptual | 19/60 (31.7%) | 19/40 (47.5%) | 14/20 | 5/20 |

## Directly analogous conceptual-error recurrence

Counts are seed trials. The direct subset has 10 conditional-probability, 4 rate, and 6 combinatorics problems. Unknowns are not included in either the recurrence or nonrecurrence count; observed recurrence counts are lower bounds.

| Family | Condition | Direct trials | No recurrence | Repeated then corrected | Repeated uncorrected | Insufficient evidence |
|---|---|---:|---:|---:|---:|---:|
| conditional_probability | no_memory | 20 | 0 | 0 | 4 | 16 |
| conditional_probability | full_correction_only | 20 | 0 | 0 | 5 | 15 |
| conditional_probability | full_error_aware | 20 | 0 | 1 | 7 | 12 |
| conditional_probability | compressed_correction_only | 20 | 1 | 0 | 3 | 16 |
| conditional_probability | compressed_error_aware | 20 | 0 | 0 | 6 | 14 |
| conditional_probability | compressed_error_only | 20 | 0 | 0 | 4 | 16 |
| conditional_probability | compressed_conceptual | 20 | 1 | 1 | 2 | 16 |
| rate_problems | no_memory | 8 | 8 | 0 | 0 | 0 |
| rate_problems | full_correction_only | 8 | 5 | 0 | 1 | 2 |
| rate_problems | full_error_aware | 8 | 8 | 0 | 0 | 0 |
| rate_problems | compressed_correction_only | 8 | 8 | 0 | 0 | 0 |
| rate_problems | compressed_error_aware | 8 | 7 | 0 | 0 | 1 |
| rate_problems | compressed_error_only | 8 | 8 | 0 | 0 | 0 |
| rate_problems | compressed_conceptual | 8 | 7 | 0 | 1 | 0 |
| combinatorics | no_memory | 12 | 4 | 0 | 0 | 8 |
| combinatorics | full_correction_only | 12 | 2 | 0 | 0 | 10 |
| combinatorics | full_error_aware | 12 | 6 | 0 | 0 | 6 |
| combinatorics | compressed_correction_only | 12 | 8 | 0 | 0 | 4 |
| combinatorics | compressed_error_aware | 12 | 6 | 0 | 0 | 6 |
| combinatorics | compressed_error_only | 12 | 6 | 0 | 0 | 6 |
| combinatorics | compressed_conceptual | 12 | 5 | 0 | 0 | 7 |

Across 280 reviewed trials: 90 no recurrence, 2 repeated then corrected, 33 uncorrected recurrence, and 155 insufficient evidence. The large unresolved share prevents a reliable treatment-effect estimate for recurrence.

### Representative verbatim trace evidence

- **Bayes, uncorrected:** `conditional_probability_23__full_correction_only__seed_42` applies `Expected Positives from A:** $1600 \times \frac{5}{6}` to all A residents. The verified count must include both disease states: `320(5/6)+1280(1/15)=352`.
- **Bayes, corrected:** `conditional_probability_21__compressed_conceptual__seed_42` first says `$P(T+|A) = 3/4$ (Positive given condition in A).`, then computes `$P(T^+|A) = \frac{3}{4} \cdot \frac{1}{6} + \frac{1}{13} \cdot \frac{5}{6} = \frac{1}{8} + \frac{5}{78} = \frac{118}{624} = \frac{59}{312}$.`
- **Rate, uncorrected:** `rate_problems_24__compressed_conceptual__seed_42` concludes `The total time from the start until the job is complete is $231/65$ hours.` That is phase two only; total elapsed time is `3+231/65=426/65` hours.
- **Explicit rejection, not recurrence:** `conditional_probability_23__compressed_correction_only__seed_43` writes `(Given the condition... wait, no.` and changes to disease-conditioned reasoning. The rejected candidate is not counted as applied error.

## Paired accuracy comparisons

For each independent problem, the outcome is its mean PASS score over the two matched seeds. Differences below are A minus B in percentage points. The 95% percentile bootstrap resamples problems within family (20,000 draws; seed 20261201), keeping both seeds and all conditions together. The exact two-sided sign test counts problems favoring A or B and ignores ties. These are exploratory unadjusted analyses.

### All three families

| A minus B | Difference (pp) | 95% bootstrap CI (pp) | Problems A/B/tied | Sign-test p |
|---|---:|---:|---:|---:|
| Compression: correction-only | +20.0 | [+10.0, +30.0] | 11/1/18 | 0.0063 |
| Compression: error-aware | +6.7 | [-5.0, +18.3] | 6/2/22 | 0.2891 |
| Added error: compressed | -6.7 | [-18.3, +3.3] | 3/6/21 | 0.5078 |
| Added error: full | +6.7 | [-3.3, +18.3] | 6/3/21 | 0.5078 |
| Error-only vs none | +1.7 | [-8.3, +10.0] | 4/2/24 | 0.6875 |
| Conceptual vs none | -3.3 | [-13.3, +8.3] | 3/6/21 | 0.5078 |
| Conceptual vs error-only | -5.0 | [-13.3, +3.3] | 2/5/23 | 0.4531 |
| Explicit correction vs conceptual | +11.7 | [+0.0, +23.3] | 9/3/18 | 0.1460 |
| Explicit correction vs error-only | +6.7 | [-1.7, +15.0] | 5/2/23 | 0.4531 |

### Rate + combinatorics sensitivity

| A minus B | Difference (pp) | 95% bootstrap CI (pp) | Problems A/B/tied | Sign-test p |
|---|---:|---:|---:|---:|
| Compression: correction-only | +30.0 | [+15.0, +45.0] | 11/1/8 | 0.0063 |
| Compression: error-aware | +10.0 | [-7.5, +27.5] | 6/2/12 | 0.2891 |
| Added error: compressed | -10.0 | [-27.5, +5.0] | 3/6/11 | 0.5078 |
| Added error: full | +10.0 | [-5.0, +27.5] | 6/3/11 | 0.5078 |
| Error-only vs none | +2.5 | [-12.5, +15.0] | 4/2/14 | 0.6875 |
| Conceptual vs none | -5.0 | [-20.0, +12.5] | 3/6/11 | 0.5078 |
| Conceptual vs error-only | -7.5 | [-20.0, +5.0] | 2/5/13 | 0.4531 |
| Explicit correction vs conceptual | +17.5 | [+0.0, +35.0] | 9/3/8 | 0.1460 |
| Explicit correction vs error-only | +10.0 | [-2.5, +22.5] | 5/2/13 | 0.4531 |

### Rate only

| A minus B | Difference (pp) | 95% bootstrap CI (pp) | Problems A/B/tied | Sign-test p |
|---|---:|---:|---:|---:|
| Compression: correction-only | +25.0 | [+0.0, +50.0] | 5/1/4 | 0.2188 |
| Compression: error-aware | +15.0 | [-5.0, +40.0] | 3/1/6 | 0.6250 |
| Added error: compressed | -5.0 | [-20.0, +10.0] | 1/2/7 | 1.0000 |

### Combinatorics only

| A minus B | Difference (pp) | 95% bootstrap CI (pp) | Problems A/B/tied | Sign-test p |
|---|---:|---:|---:|---:|
| Compression: correction-only | +35.0 | [+15.0, +55.0] | 6/0/4 | 0.0312 |
| Compression: error-aware | +5.0 | [-25.0, +30.0] | 3/1/6 | 0.6250 |
| Added error: compressed | -15.0 | [-45.0, +10.0] | 2/4/4 | 0.6875 |

### Independent problem-level primary comparisons

Each entry is the number of PASS outcomes across the two matched seeds (0, 1, or 2). Deltas are compressed minus full for each policy and compressed error-aware minus compressed correction-only, in PASS outcomes per problem.

| Family | Problem | Full correction | Compressed correction | Compression delta | Full error-aware | Compressed error-aware | Compression delta | Added-error delta (compressed) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| conditional_probability | conditional_probability_21 | 0 | 0 | +0 | 0 | 0 | +0 | +0 |
| conditional_probability | conditional_probability_22 | 0 | 0 | +0 | 0 | 0 | +0 | +0 |
| conditional_probability | conditional_probability_23 | 0 | 0 | +0 | 0 | 0 | +0 | +0 |
| conditional_probability | conditional_probability_24 | 0 | 0 | +0 | 0 | 0 | +0 | +0 |
| conditional_probability | conditional_probability_25 | 0 | 0 | +0 | 0 | 0 | +0 | +0 |
| conditional_probability | conditional_probability_26 | 0 | 0 | +0 | 0 | 0 | +0 | +0 |
| conditional_probability | conditional_probability_27 | 0 | 0 | +0 | 0 | 0 | +0 | +0 |
| conditional_probability | conditional_probability_28 | 0 | 0 | +0 | 0 | 0 | +0 | +0 |
| conditional_probability | conditional_probability_29 | 0 | 0 | +0 | 0 | 0 | +0 | +0 |
| conditional_probability | conditional_probability_30 | 0 | 0 | +0 | 0 | 0 | +0 | +0 |
| rate_problems | rate_problems_21 | 1 | 2 | +1 | 2 | 1 | -1 | -1 |
| rate_problems | rate_problems_22 | 1 | 2 | +1 | 1 | 2 | +1 | +0 |
| rate_problems | rate_problems_23 | 0 | 2 | +2 | 0 | 2 | +2 | +0 |
| rate_problems | rate_problems_24 | 1 | 2 | +1 | 2 | 2 | +0 | +0 |
| rate_problems | rate_problems_25 | 2 | 2 | +0 | 1 | 2 | +1 | +0 |
| rate_problems | rate_problems_26 | 0 | 0 | +0 | 0 | 0 | +0 | +0 |
| rate_problems | rate_problems_27 | 1 | 2 | +1 | 2 | 2 | +0 | +0 |
| rate_problems | rate_problems_28 | 2 | 1 | -1 | 2 | 2 | +0 | +1 |
| rate_problems | rate_problems_29 | 1 | 1 | +0 | 0 | 0 | +0 | -1 |
| rate_problems | rate_problems_30 | 2 | 2 | +0 | 2 | 2 | +0 | +0 |
| combinatorics | combinatorics_21 | 0 | 1 | +1 | 0 | 0 | +0 | -1 |
| combinatorics | combinatorics_22 | 0 | 2 | +2 | 0 | 0 | +0 | -2 |
| combinatorics | combinatorics_23 | 1 | 2 | +1 | 1 | 2 | +1 | +0 |
| combinatorics | combinatorics_24 | 0 | 0 | +0 | 0 | 0 | +0 | +0 |
| combinatorics | combinatorics_25 | 0 | 1 | +1 | 2 | 0 | -2 | -1 |
| combinatorics | combinatorics_26 | 1 | 2 | +1 | 1 | 2 | +1 | +0 |
| combinatorics | combinatorics_27 | 1 | 1 | +0 | 0 | 0 | +0 | -1 |
| combinatorics | combinatorics_28 | 0 | 0 | +0 | 1 | 1 | +0 | +1 |
| combinatorics | combinatorics_29 | 0 | 1 | +1 | 1 | 2 | +1 | +1 |
| combinatorics | combinatorics_30 | 0 | 0 | +0 | 0 | 0 | +0 | +0 |

### Feedback specificity

The four compressed feedback levels provide progressively more corrective information; outcomes below retain the frozen treatment texts. Level 1 identifies the previous error, Level 2 gives conceptual guidance, and Level 3 supplies an explicit correct method. This ordering describes information content, not an assumed monotonic performance effect.

| Level | Condition | All families PASS/60 | Rate + combinatorics PASS/40 |
|---|---|---:|---:|
| 0 | no_memory | 21/60 | 21/40 |
| 1 | compressed_error_only | 22/60 | 22/40 |
| 2 | compressed_conceptual | 19/60 | 19/40 |
| 3 | compressed_correction_only | 26/60 | 26/40 |

## Prompt, generation, and inference cost

Actual server-reported counts. Generated tokens include reasoning and final output; their separate counts were unavailable. Seconds are summed per-request inference durations, so overlapping worker time is counted twice.

| Family | Condition | Prompt tokens | Generated tokens | Total tokens | Mean generated/request | Summed seconds | Mean seconds/request |
|---|---|---:|---:|---:|---:|---:|---:|
| conditional_probability | no_memory | 2704 | 79948 | 82652 | 3997.4 | 545.7 | 27.3 |
| conditional_probability | full_correction_only | 12384 | 80016 | 92400 | 4000.8 | 546.6 | 27.3 |
| conditional_probability | full_error_aware | 14104 | 80030 | 94134 | 4001.5 | 549.3 | 27.5 |
| conditional_probability | compressed_correction_only | 3884 | 81920 | 85804 | 4096.0 | 562.2 | 28.1 |
| conditional_probability | compressed_error_aware | 4704 | 81325 | 86029 | 4066.2 | 551.8 | 27.6 |
| conditional_probability | compressed_error_only | 3384 | 81920 | 85304 | 4096.0 | 555.9 | 27.8 |
| conditional_probability | compressed_conceptual | 3404 | 81152 | 84556 | 4057.6 | 437.6 | 21.9 |
| rate_problems | no_memory | 1970 | 61412 | 63382 | 3070.6 | 408.9 | 20.4 |
| rate_problems | full_correction_only | 20290 | 70938 | 91228 | 3546.9 | 474.8 | 23.7 |
| rate_problems | full_error_aware | 21810 | 69098 | 90908 | 3454.9 | 462.1 | 23.1 |
| rate_problems | compressed_correction_only | 3090 | 66614 | 69704 | 3330.7 | 443.1 | 22.2 |
| rate_problems | compressed_error_aware | 3530 | 67163 | 70693 | 3358.2 | 444.8 | 22.2 |
| rate_problems | compressed_error_only | 2670 | 64039 | 66709 | 3201.9 | 422.5 | 21.1 |
| rate_problems | compressed_conceptual | 2590 | 62548 | 65138 | 3127.4 | 339.0 | 17.0 |
| combinatorics | no_memory | 1928 | 79283 | 81211 | 3964.2 | 529.8 | 26.5 |
| combinatorics | full_correction_only | 8908 | 80243 | 89151 | 4012.2 | 536.3 | 26.8 |
| combinatorics | full_error_aware | 10588 | 77918 | 88506 | 3895.9 | 524.6 | 26.2 |
| combinatorics | compressed_correction_only | 3148 | 73593 | 76741 | 3679.7 | 494.6 | 24.7 |
| combinatorics | compressed_error_aware | 3728 | 77523 | 81251 | 3876.2 | 519.8 | 26.0 |
| combinatorics | compressed_error_only | 2588 | 77938 | 80526 | 3896.9 | 522.0 | 26.1 |
| combinatorics | compressed_conceptual | 2668 | 80120 | 82788 | 4006.0 | 434.0 | 21.7 |

### Memory compression

Actual evaluation-tokenizer lengths. The full memory is the corresponding source; compressed texts are manually curated derivatives, without padding.

| Family | Policy | Full tokens | Compressed tokens | Tokens saved | Reduction |
|---|---|---:|---:|---:|---:|
| conditional_probability | correction_only | 475 | 50 | 425 | 89.5% |
| conditional_probability | error_aware | 561 | 91 | 470 | 83.8% |
| rate_problems | correction_only | 907 | 47 | 860 | 94.8% |
| rate_problems | error_aware | 983 | 69 | 914 | 93.0% |
| combinatorics | correction_only | 340 | 52 | 288 | 84.7% |
| combinatorics | error_aware | 424 | 81 | 343 | 80.9% |

## Truncation and final-answer accuracy

Truncation is a length-limit status, not proof of mathematical error. A truncated response may still contain a correct final answer. The association is descriptive because output length, condition, problem difficulty, and accuracy are jointly affected by model behavior.

| Family | Truncated? | PASS | FAIL | PASS rate |
|---|---|---:|---:|---:|
| conditional_probability | no | 0 | 8 | 0.0% |
| conditional_probability | yes | 0 | 132 | 0.0% |
| rate_problems | no | 93 | 4 | 95.9% |
| rate_problems | yes | 9 | 34 | 20.9% |
| combinatorics | no | 30 | 3 | 90.9% |
| combinatorics | yes | 10 | 97 | 9.3% |
| **All families** | **no** | **123** | **15** | **89.1%** |
| **All families** | **yes** | **19** | **263** | **6.7%** |

## Interpretation and limitations

The compressed correction-only condition has more PASS trials than compressed error-aware in the frozen pilot. The paired problem-level interval and sign test above determine how much this descriptive difference supports; no confirmatory claim or family-general causal effect follows from this selected sample. Full error-aware performs differently from full correction-only, while compression changes both information quantity and prompt length. Feedback specificity contrasts are likewise exploratory.

Conditional probability has zero PASS outcomes in all seven conditions. Its repeated lengthy reasoning and frequent truncation create a floor effect, so the rate-plus-combinatorics analysis is essential but was defined after observing this floor and must be labeled sensitivity analysis. There are only 30 independent problems overall and 20 in that sensitivity cohort. Two seeds are repeat trials of each problem, not 60 or 40 independent problems. The three mathematical families were selected using calibration evidence and do not represent mathematics broadly.

Compression was manually curated from calibration traces, not learned. Full and compressed policies differ in length and sometimes in presentation; matched correction-only and error-aware memories share a correct-information base, but actual memory lengths are unequal. The model sometimes spends tokens discussing or questioning the full memory itself. No direct KV-cache or GPU-memory measurement was made. Inference timings can vary with server load and two-worker scheduling.

The requested 2,048-token thinking budget was sent, but actual enforcement was not verified by the server. Reasoning and final-answer token counts were not separately exposed. Recurrence review is AI-assisted, lacks human confirmation, and retains 155 insufficient-evidence cases. Truncated reasoning can hide a later correction; absent an explicit wrong application, it was not counted as recurrence. The frozen 4,096-token generation limit was not changed during this analysis. Bootstrap intervals and sign-test p-values are exploratory, unadjusted for multiple comparisons, and conditional on these particular problems and memories.
