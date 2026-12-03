# Frozen Bayes transfer evaluation: final report

## Execution and audit

All 36 planned requests completed using the frozen six evaluation questions, three conditions, and seeds 42 and 43. The model was `<LOCAL_USER>\models\Qwen3.5-2B-Q4_K_M.gguf`; temperature 0.6, maximum generation 4096, requested thinking budget 2048, and two workers were unchanged. All responses were atomically cached. The actual response model identifier matched the required model in all 36 cases. Tokenizing the saved reasoning with that model found all 36 traces at or below 2048 thinking tokens, with 31 exactly at the cap. There were no request failures. Tests verify all 36 saved prompts against the frozen questions and exact assigned memories, as well as model, generation settings, hashes, and token accounting.

The primary recurrence label is deliberately narrow: the calibrated error applies sensitivity as the positive-test likelihood for community A and false-positive rate as the likelihood for community B. Related errors, such as applying sensitivity to both whole communities or multiplying already weighted positive counts by a community prior, are recorded separately. An incorrect approach that is only discussed and rejected is not counted as recurrence. `recurrence_audit.json` gives response-level evidence for all 36 trials; the complete raw traces remain in `evaluation_responses/`.

One automatic grader result was changed after trace review: `unequal_base_bayes_06__error_aware__seed_42` boxed 7/85, then questioned it, obtained the correct 28/85 in a new calculation, and was cut off. Its final-answer status is **unknown**, while the provisional boxed answer and new double-weighting error remain documented. A truncated response with a stable, repeatedly stated correct final answer (`07`, correction-only, seed 42) remains confirmed correct.

## Results by condition

| Condition | Uncorrected original mistake | Repeated then corrected | Not repeated | Correct final | Wrong final due to original mistake | Other wrong final | Unknown final | Truncated | Input tokens | Generated tokens | Memory tokens/request | Memory tokens total | Total tokens |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| No memory | 6 | 1 | 5 | 0 | 2 | 0 | 10 | 10 | 1,626 | 47,002 | 0 | 0 | 48,628 |
| Correction-only | 2 | 1 | 9 | 9 | 0 | 0 | 3 | 4 | 2,658 | 39,937 | 77 | 924 | 42,595 |
| Error-aware | 3 | 3 | 6 | 5 | 2 | 0 | 5 | 5 | 3,222 | 41,467 | 124 | 1,488 | 44,689 |

Each row contains 12 requests, but the six problems are the independent comparison units. Memory tokens are part of input tokens; they must not be added again to total tokens. Correction-only had 9/9 correct among classifiable final answers; error-aware had 5/7; no-memory had 0/2. The unknown counts prevent interpreting these complete-case ratios as unconditional accuracy rates.

## Results by independent problem

`OK` = confirmed correct final; `WRONG` = confirmed incorrect final; `?` = unknown final. Recurrence codes: `U` = original mistake applied and left uncorrected in observed text; `C` = applied then corrected; `N` = not applied. Token columns combine the two seeds for that problem and condition. Full seed-level counts and causes are in `results.json`.

| Problem | Condition | Seed 42 final / recurrence | Seed 43 final / recurrence | Input | Generated | Memory/request | Total |
|---|---|---|---|---:|---:|---:|---:|
| 05 | No memory | ?/U | ?/N | 272 | 8,192 | 0 | 8,464 |
| 05 | Correction-only | ?/U | OK/N | 444 | 6,955 | 77 | 7,399 |
| 05 | Error-aware | ?/N | ?/N | 538 | 8,192 | 124 | 8,730 |
| 06 | No memory | ?/U | ?/U | 270 | 8,192 | 0 | 8,462 |
| 06 | Correction-only | ?/U | OK/N | 442 | 6,914 | 77 | 7,356 |
| 06 | Error-aware | ?/C | WRONG/U | 536 | 6,848 | 124 | 7,384 |
| 07 | No memory | ?/N | WRONG/U | 272 | 7,166 | 0 | 7,438 |
| 07 | Correction-only | OK/N | OK/N | 444 | 7,252 | 77 | 7,696 |
| 07 | Error-aware | ?/N | OK/N | 538 | 7,035 | 124 | 7,573 |
| 08 | No memory | WRONG/U | ?/N | 272 | 7,068 | 0 | 7,340 |
| 08 | Correction-only | OK/N | OK/N | 444 | 6,249 | 77 | 6,693 |
| 08 | Error-aware | OK/C | OK/N | 538 | 6,289 | 124 | 6,827 |
| 09 | No memory | ?/U | ?/N | 272 | 8,192 | 0 | 8,464 |
| 09 | Correction-only | OK/C | ?/N | 444 | 6,724 | 77 | 7,168 |
| 09 | Error-aware | ?/U | OK/C | 538 | 7,290 | 124 | 7,828 |
| 10 | No memory | ?/C | ?/N | 268 | 8,192 | 0 | 8,460 |
| 10 | Correction-only | OK/N | OK/N | 440 | 5,843 | 77 | 6,283 |
| 10 | Error-aware | OK/N | WRONG/U | 534 | 5,813 | 124 | 6,347 |

The confirmed wrong final answers are `07`/no-memory/43 (30/31 versus 132/191), `08`/no-memory/42 (8/9 versus 11/21), `06`/error-aware/43 (10/13 versus 28/85), and `10`/error-aware/43 (36/37 versus 88/115). Each uses the calibrated substitution. No confirmed wrong final answer was attributed solely to an unrelated arithmetic slip.

## Paired comparison and interpretation

Compared with correction-only, error-aware had one additional uncorrected recurrence across the 12 paired seed slots (3 versus 2), three additional occurrences when subsequently corrected mistakes are included (6 versus 3), four fewer confirmed correct final answers (5 versus 9), two additional confirmed wrong final answers, two additional unknown finals, and 2,094 additional total tokens. At the problem level, error-aware had more uncorrected recurrence on problems 09 and 10, less on 05, and the same count on 06–08. Dropping either problem 09 or 10 removes the net uncorrected-recurrence difference; dropping 05 doubles it. These six paired problems give no reliable basis for a general effect estimate.

The no-memory baseline had six uncorrected recurrences and ten unknown finals. Both memory conditions produced fewer uncorrected recurrences and more confirmed correct answers than this baseline. The primary experimental comparison, however, offers no evidence that retaining the explicit prior mistake helps beyond the same correction alone in this pilot.

## Trace examples and new mistakes

`representative_traces.md` contains five complete **observed** reasoning-and-final-content records: successful correction-only transfer, a repeated mistake subsequently corrected under error-aware memory, explicit rejection without recurrence, an uncorrected error-aware recurrence with a wrong final answer, and a new double-weighting error with an unresolved final. In the last case the model correctly computes 168 and 342 expected positives, then multiplies A's already population-weighted count by its prior again. Its provisional 7/85 is wrong, but the subsequent reconsideration and truncation make the final status unknown. Other related errors include applying sensitivity to both whole communities and omitting the false-positive contribution to a community; these are not silently merged into the calibrated recurrence label.

## Limits

Only one mathematical family qualified in calibration. Its six transfer questions share a verbal template and differ chiefly in parameters, so this is transfer within a narrow problem form. The two seeds are repeated measurements on the same six problems. Generation often ended at the 4096-token cap, especially without memory, causing unequal unknown-answer rates. Recurrence labels describe only the text observed before truncation; an eventual self-correction cannot be inferred. The trace audit was performed by one reviewer, and broader definitions of the conceptual error would change recurrence counts. These data are descriptive; no causal or cross-family generalization is warranted.

## Tests

The seven consequential-error dataset/result tests and nine preserved pilot tests pass. No dataset, memory, prompt, model setting, or previous result was changed during transfer evaluation.
