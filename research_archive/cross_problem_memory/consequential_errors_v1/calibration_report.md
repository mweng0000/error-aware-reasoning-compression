# Consequential errors v1: calibration report

## Frozen cohort and execution

Ten families were frozen before any calibration inference: 40 calibration questions and 60 separate evaluation questions. The exact reference answers have two derivations in `build_dataset.py`; the necklace family also uses exhaustive orbit enumeration. The frozen SHA-256 hashes are in `dataset_manifest.json`. Only the question text reached the model.

The loaded model was `<LOCAL_USER>\models\Qwen3.5-2B-Q4_K_M.gguf`, with two server slots and an 8192-token context. All 40 requests used temperature 0.6, seed 42, maximum generation 4096, requested thinking budget 2048, and two workers. The model was verified before requests. Tokenizing saved reasoning with the loaded model showed all 40 traces at or below 2048 thinking tokens, with 31 exactly at 2048. This is strong behavioral evidence of the cap; the server did not echo an applied-budget field. No requests failed.

## Final answers

| Family | Correct | Incorrect | Unknown |
|---|---:|---:|---:|
| Unequal-base Bayes | 0 | 2 | 2 |
| Conditional without replacement | 3 | 0 | 1 |
| Overlapping committee rules | 0 | 0 | 4 |
| Rotational multisets | 0 | 0 | 4 |
| Three-set exactly-one | 2 | 0 | 2 |
| Two-stage chase | 0 | 0 | 4 |
| Changing work team | 3 | 1 | 0 |
| Weighted MPG | 4 | 0 | 0 |
| Least multiplicative order | 4 | 0 | 0 |
| Reverse compound percent | 4 | 0 | 0 |
| **Total** | **20** | **3** | **17** |

Confirmed-answer accuracy was 20/23 (87.0%); 17/40 outcomes are unknown. Nineteen responses reached the generation limit, and 17 had no boxed final answer. Input tokens totaled 3,795; completion tokens totaled 134,338. These token counts include the verbose, often truncated responses.

## Conceptual-error audit

**Qualifying family: unequal-base Bayes (1).** On calibration 01 and 02 the model applied sensitivity to all of community A and false-positive rate to all of community B. Those rates condition on disease status, while each community contains both disease statuses. It did not correct the error before the final answer. In 01 it returned 5/6 instead of 11/34; in 02 it returned 48/49 instead of 15/29. Both exact references independently sum positive probability across the diseased and nondiseased residents of each community. The full saved traces are `calibration_responses/unequal_base_bayes_01.json` and `calibration_responses/unequal_base_bayes_02.json`.

**Changing work team:** Calibration 02 correctly found 116/35 hours for the second stage but reported it as time from the start. The reference total is 186/35 hours. The other three problems added the first-stage duration, so this family has only one observed occurrence and does not qualify.

No other family had a confirmed incorrect final answer attributable to a recurring misconception. Truncated traces are not treated as incorrect finals. Per-trial final-answer status and conservative conceptual labels are in `calibration_audit.json`; the selection rationale is in `misconception_records.json`. Correct final answers were not assumed free of transient self-corrected mistakes.

## Manually audited memories

For the Bayes family, calibration 01 supplies the naturally generated rejected mistake. The correction was checked independently by exact positive-count arithmetic and the law of total probability. The correct text is identical in the two conditions; neither contains evaluation answers. Actual loaded-model tokenizer lengths are 77 and 124 tokens, respectively, below the 256-token limit. Full text is in `memories.json`.

## Frozen transfer plan

The selected Bayes family has six previously unused frozen evaluation problems. Three conditions and seeds 42 and 43 give **36 planned requests**. Each request will contain one question and its assigned fixed memory, if any. The independent analysis unit is an evaluation problem, with seed outcomes paired within it. Calibration selection did not use evaluation outcomes. Transfer inference has not been run.

Exact next command, from the workspace root:

```powershell
python -m cross_problem_memory.consequential_errors_v1.run_evaluation --base-url http://127.0.0.1:8080 --workers 2
```

## Interpretation limit

The candidate families vary numerical regimes and some combinatorial structure, but most questions within a family share the same verbal template. The transfer cohort therefore tests recurrence across parameterized related problems more directly than transfer across differently framed problems. The 17 unknown calibration outcomes further limit family eligibility. These limits should be retained when interpreting any later transfer result.

Four tests pass: exact references and split, frozen hashes, metadata-free prompts, and selected transfer-plan isolation.
