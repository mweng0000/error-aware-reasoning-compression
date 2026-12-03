# Phase 1 — LLM-guided extractive compression

## Outcome

**NO-GO. Phase 2 was not started.** Qwen3.5-9B selected IDs from ten identical, numbered source statements. Python reconstructed every summary solely from the selected statements in source order. The selector used five requests: initial plus one retry for standard, one request for correction-only, and initial plus one retry for error-aware.

The verified natural checkpoint error is `1/(48−15) = 1/33` gallons saved per mile. Exact arithmetic gives the corrected rate `1/15−1/48 = 11/240`; these are unequal. This correction came from the prompted 9B review, not spontaneously from the original 4B reasoning.

| Policy | Final selected IDs | Tokens | Result |
| --- | --- | ---: | --- |
| Standard | S01, S02, S03, S05, S06, S07 | 120 | Mechanically rejected: omitted S08, the savings/difference dependency |
| Correction-only | S01–S08, S10 | 232 | Valid |
| Error-aware | S01–S10 | 314 | Rejected: 58 tokens over budget |

The standard selection is mathematically correct and retains both fuel-use calculations, but it omits the explicit step connecting them to the requested savings. The conservative readiness screen therefore treats it as insufficient continuation state. Both standard attempts returned the same IDs.

Correction-only is faithful, within budget, preserves useful progress and the verified reciprocal-rate correction, excludes the rejected `1/33` route, and does not reveal the final answer.

Error-aware is faithful and clearly labels the natural mistake as rejected, but it is 314 tokens. Its retry received the explicit `over_budget:314` failure and nevertheless returned the same all-statement selection. Nothing was silently truncated. This also exposes a representation issue: the current atomic error and correction statements are long enough that retaining all dependencies creates severe budget pressure.

## Complete reconstructed summaries

### Standard — 120 tokens

Total distance driven: $12,000$ miles.

Efficiency of Hybrid car: $48$ miles per gallon (mpg).

Efficiency of SUV: $15$ miles per gallon (mpg).

Formula: $\text{Gallons} = \frac{\text{Miles}}{\text{Miles per Gallon}}$

Calculate the gallons used by the SUV: $12,000 / 15$.

Calculate the gallons used by the Hybrid: $12,000 / 48$.

### Correction-only — 232 tokens

Total distance driven: $12,000$ miles.

Efficiency of Hybrid car: $48$ miles per gallon (mpg).

Efficiency of SUV: $15$ miles per gallon (mpg).

Goal: Find the difference in gallons used between the two vehicles.

Formula: $\text{Gallons} = \frac{\text{Miles}}{\text{Miles per Gallon}}$

Calculate the gallons used by the SUV: $12,000 / 15$.

Calculate the gallons used by the Hybrid: $12,000 / 48$.

Calculate the difference (savings): $\text{Savings} = \text{Gallons}_{\text{SUV}} - \text{Gallons}_{\text{Hybrid}}$.

VERIFIED CORRECTION (verbatim mathematical content from the review): Fuel efficiency is a rate, so fuel volume per mile must be compared. Use $\frac{1}{15} - \frac{1}{48}$ rather than subtracting MPG values directly.

### Error-aware — 314 tokens, invalid

Total distance driven: $12,000$ miles.

Efficiency of Hybrid car: $48$ miles per gallon (mpg).

Efficiency of SUV: $15$ miles per gallon (mpg).

Goal: Find the difference in gallons used between the two vehicles.

Formula: $\text{Gallons} = \frac{\text{Miles}}{\text{Miles per Gallon}}$

Calculate the gallons used by the SUV: $12,000 / 15$.

Calculate the gallons used by the Hybrid: $12,000 / 48$.

Calculate the difference (savings): $\text{Savings} = \text{Gallons}_{\text{SUV}} - \text{Gallons}_{\text{Hybrid}}$.

REJECTED MISTAKE (verbatim from the original reasoning):
Efficiency difference: $48 - 15 = 33$ mpg.
Gallons saved per mile: $1/33$ gallons.
Total saved: $12,000 \times (1/33)$.
The verified review identifies this alternative method as mathematically incorrect.

VERIFIED CORRECTION (verbatim mathematical content from the review): Fuel efficiency is a rate, so fuel volume per mile must be compared. Use $\frac{1}{15} - \frac{1}{48}$ rather than subtracting MPG values directly.

## Recommendation and resume commands

Do not begin the 40-checkpoint error-discovery phase under this frozen Phase 1 representation. A future revision would need shorter atomic source statements or a different dependency design, frozen before selector inference, then a fresh three-policy validation. The present result is a failed feasibility gate, not evidence against guided extraction in general.

Re-run the offline audit without inference:

```powershell
python natural_guided_compression/audit_phase1.py
```

The Phase 1 runner is resumable and makes no request for cached policies:

```powershell
python natural_guided_compression/phase1.py
```

No model switch is currently required because Phase 2 did not pass readiness. All artifacts are confined to `natural_guided_compression/`.
