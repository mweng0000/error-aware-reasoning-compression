# Qwen3.5-9B generative compression: single-case pilot

## Source verification

The source is the saved, original Qwen3.5-4B checkpoint for MATH-500 `test/prealgebra/2037.json` and the saved Qwen3.5-9B prompted review 02. The checkpoint is unfinished. It correctly plans to compare `12,000/15` and `12,000/48` gallons, but its alternative route says that the fuel saved per mile is `1/(48−15) = 1/33` gallons. This is a genuine *naturally generated* conceptual error. Exact rational arithmetic gives `1/15 − 1/48 = 11/240`, which differs from `1/33`. The 9B review explicitly rejects the latter and recommends subtracting reciprocal fuel rates; it does not calculate the final savings. The saved 4B review 02 instead endorsed `1/33`. Across the ten saved 4B reviews, no review furnished an eligible, verified error-and-correction pair. The 9B correction is **prompted**, not a spontaneous correction by the original 4B trace.

All three compression requests received the *identical* original problem, checkpoint, and verified 9B review. Only the policy instruction changed. The loaded server identified `Qwen3.5-9B-Q4_K_M.gguf`. Temperature was 0.6, seed 42, and the final summary budget was 256 model tokens. Generation was allowed up to 1024 tokens to avoid cutting off a summary; actual summary length was measured with the loaded model tokenizer. No summary was manually trimmed or replaced by extraction. Raw prompts and responses are in the three JSON artifacts beside this report.

## Complete summaries, side by side

| Standard — 194 tokens | Correction-only — 152 tokens | Error-aware — 183 tokens |
| --- | --- | --- |
| Given total distance $D = 12,000$ miles. SUV efficiency $E_{SUV} = 15$ mpg; Hybrid efficiency $E_{H} = 48$ mpg.<br><br>Calculate fuel used by SUV: $G_{SUV} = D / E_{SUV} = 12,000 / 15$.<br>Calculate fuel used by Hybrid: $G_{H} = D / E_{H} = 12,000 / 48$.<br>Fuel saved is the difference: $\Delta G = G_{SUV} - G_{H}$.<br><br>Note: The alternative approach of subtracting efficiencies directly ($48 - 15 = 33$) is invalid for calculating fuel volume; efficiency must be treated as a rate ($1/\text{mpg}$). Proceed with the direct calculation of individual fuel volumes using the primary method. | Total distance driven is 12,000 miles. The SUV averages 15 mpg, requiring 12,000 / 15 = 800 gallons. The hybrid averages 48 mpg, requiring 12,000 / 48 = 250 gallons. The fuel saved is the difference between these amounts: 800 - 250 = 550 gallons. The alternative approach of subtracting MPG values directly (48 - 15) is incorrect because MPG is a rate; fuel savings must be derived from the difference in fuel volume consumed, not the difference in efficiency rates. Proceed with the volume difference calculation confirmed as 550 gallons. | The problem requires calculating the fuel savings by comparing the gallons consumed by an SUV versus a hybrid over 12,000 miles. The SUV consumes $12,000 / 15$ gallons, while the hybrid consumes $12,000 / 48$ gallons. A previous attempt incorrectly proposed subtracting the MPG values directly ($48 - 15 = 33$) and dividing distance by this difference, which is mathematically invalid because MPG is a rate (distance per volume), not a volume per distance. The correct approach is to compute the specific fuel volumes for each vehicle and subtract the hybrid's consumption from the SUV's consumption. This involves calculating the reciprocals of the efficiencies ($1/15$ and $1/48$ gallons per mile) implicitly through the division steps, then finding the difference in total gallons used. |

## Audit

| Criterion | Standard | Correction-only | Error-aware |
| --- | --- | --- | --- |
| Actual tokens ≤256; response finished | 194; yes | 152; yes | 183; yes |
| Mathematical statements correct | Yes | Yes | Yes |
| Useful progress preserved | Yes | Yes | Yes |
| Verified correction preserved | Conceptual rate correction and direct volume method | Direct volume method | Reciprocal rates and direct volume method |
| Rejected mistake retained | Yes, permitted by unrestricted standard policy | **Yes, violates policy** | Yes, as requested |
| Faithful to source; no new deductions | Yes | **No:** computes 800, 250, and 550 gallons absent from source | Yes |
| Final-answer leakage | No | **Yes:** 550 gallons | No |
| Usable under its assigned policy | Yes | **No** | Yes |

The 550-gallon value is mathematically correct (`12,000 × 11/240 = 550`), but correctness does not make it a valid compression of an unfinished source. The correction-only summary completed the problem and repeated the rejected history it was asked to omit. Standard and error-aware differ in phrasing and emphasis, but **all three retained the rejected mistake**, so the intended three-policy separation was absent. The mechanical audit checks identical shared source, exact prompt construction, saved model output, token counts, completion status, and source absence of newly computed values; the semantic judgments above were reviewed manually.

## Decision

**NO-GO for expansion under this prompt protocol.** This case shows that 9B can produce two short, usable summaries, but not all three required conditions. A single case would establish feasibility only even if all three had passed; it cannot establish general reliability. No continuation evaluation or additional checkpoint collection was performed. Exactly three new inference requests were used.

Reproduce the saved offline audit from the repository root:

```powershell
python prompted_self_correction/experiment_9b/compression_pilot/audit.py
```

Resume the same three-request cache, if needed, with:

```powershell
python prompted_self_correction/experiment_9b/compression_pilot/run.py
```

The latter command issues no inference when all three JSON responses are present. The full existing test suite passed: 124 tests.
