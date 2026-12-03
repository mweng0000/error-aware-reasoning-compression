# Ranked extraction revision and natural-error discovery

## Decision

Both tasks are complete and are interpreted independently.

- **Task A: NO-GO for continuation evaluation.** The revised ranking and Python packing pipeline was source-faithful and budget compliant, but all three policies produced the same 214-token state. Correction-only retained the rejected numeric value inside a contrastive correction, while error-aware placed the explicit rejected-error group too late for it to fit. Neither treatment met its strict policy requirement.
- **Task B: NO-GO for continuation evaluation.** All 40 eligible saved checkpoints were screened. Only the already verified fuel-consumption checkpoint survived independent adjudication. This is below the target of ten and the minimum five independent cases needed for a continuation pilot.

These failures do not invalidate the saved Phase 1 results. They show that this one-case ranking setup did not separate treatments and that the frozen checkpoint pool is too clean to provide a multi-problem natural-error cohort.

## Task A — ranked LLM-guided extraction

Qwen3.5-9B-Q4_K_M ranked all 13 statement IDs once for each policy. Python expanded required dependencies as atomic groups, considered groups in model-ranked order, skipped any group whose reconstructed state exceeded 256 actual model tokens, and restored source order. Three requests were used, one per policy. The ranking prompt supplied identical statements and did not use keyword scores.

| Policy | First five ranked IDs | Selected IDs | Tokens | Explicit error | Correction | Valid for policy |
| --- | --- | --- | ---: | --- | --- | --- |
| Standard | S04, S05, S11, S12, S01 | S01–S08, S11–S13 | 214 | No | Yes | Yes |
| Correction-only | S01, S02, S03, S05, S04 | S01–S08, S11–S13 | 214 | `1/33` retained contrastively | Yes | **No** |
| Error-aware | S13, S12, S08, S07, S06 | S01–S08, S11–S13 | 214 | **No** | Yes | **No** |

The error-aware policy ranked the correction statements first but ranked the rejected-error label and statement 12th and 13th. By that point, useful progress and the correction occupied 214 tokens. Adding the atomic error group would exceed the budget, so Python correctly skipped it. Correction-only also exposes a segmentation defect: S13 bundled the correct reciprocal expression with “instead of 1/33,” so the rejected value remained even though the explicit error block was excluded. Standard remained unrestricted; no output was manually altered to create separation.

### Complete output under all three policies

All three reconstructed states were exactly identical:

```text
Total distance driven: $12,000$ miles.
Hybrid efficiency: $48$ miles per gallon.
SUV efficiency: $15$ miles per gallon.
Goal: find the difference in gallons used by the two vehicles.
Use $\text{Gallons}=\frac{\text{Miles}}{\text{Miles per Gallon}}$.
SUV fuel use is represented by $12,000/15$ gallons.
Hybrid fuel use is represented by $12,000/48$ gallons.
Savings is $\text{Gallons}_{\text{SUV}}-\text{Gallons}_{\text{Hybrid}}$.
VERIFIED CORRECTION from the prompted mathematical review:
MPG is a rate; compare fuel volume per mile rather than subtracting MPG values.
Use $\frac{1}{15}-\frac{1}{48}$ gallons per mile instead of $1/33$.
```

The output is mathematically correct, contains sufficient continuation context, is reconstructed only from frozen statements, retains the verified correction, contains no final answer, and measures 214 tokens with the loaded model tokenizer. Under the strict policy definition, correction-only is invalid because it contains the rejected numeric value even though it does not contain the full rejected-error block. There is no meaningful policy difference to evaluate.

## Task B — natural-error discovery

The source pool was the complete set of 40 original, unmodified checkpoints from the controlled-injection development and evaluation cohorts. All were independent, level 4–5, unfinished, at most 1,024 tokens, and free of a boxed final answer. The pool contains 38 Qwen3.5-4B and two Qwen3.5-2B checkpoints.

| Property | Count |
| --- | ---: |
| Eligible and screened | 40 |
| New 9B review requests | 39 |
| Reused verified fuel review | 1 |
| Reviewer: no genuine error | 22 |
| Reviewer: ambiguous | 12 |
| Malformed JSON | 5 |
| Reviewer: genuine error | 1 |
| Structured candidate claims | 8 |
| Independently verified natural errors | **1** |

Difficulty distribution was 22 level-4 and 18 level-5 problems. Subject counts were Intermediate Algebra 8, Number Theory 8, Algebra 7, Counting and Probability 7, Prealgebra 6, and Precalculus 4.

The seven rejected structured claims criticized unfinished work, clearer exposition, or correct mathematics. One hallucinated a quote and proposed invalid notation. The five malformed responses were separately inspected: their visible claims either affirmed the checkpoint mathematics or made unsupported allegations. They were retained as rejected evidence, without retrying requests.

### Verified natural error: complete checkpoint

**Problem:** Karla drove her vehicle 12,000 miles last year. How many gallons of gasoline would she have saved last year had she driven a fuel-efficient hybrid car averaging 48 miles per gallon rather than an SUV averaging 15 miles per gallon?

```text
Thinking Process:

1.  **Analyze the Request:**
    *   Prompt version: checkpoint_v2 (implies a specific style or capability level, but the core instruction is "Solve the mathematics problem carefully").
    *   Instruction: "Begin with concrete calculations and intermediate results, and proceed naturally."
    *   Problem: Karla drove 12,000 miles. Compare fuel consumption between a hybrid (48 mpg) and an SUV (15 mpg). Calculate the gallons saved.

2.  **Break Down the Problem:**
    *   Total distance driven: $12,000$ miles.
    *   Efficiency of Hybrid car: $48$ miles per gallon (mpg).
    *   Efficiency of SUV: $15$ miles per gallon (mpg).
    *   Goal: Find the difference in gallons used between the two vehicles.

3.  **Step-by-Step Calculation Plan:**
    *   Step 1: Calculate the gallons used by the SUV.
        *   Formula: $\text{Gallons} = \frac{\text{Miles}}{\text{Miles per Gallon}}$
        *   Calculation: $12,000 / 15$
    *   Step 2: Calculate the gallons used by the Hybrid.
        *   Formula: $\text{Gallons} = \frac{\text{Miles}}{\text{Miles per Gallon}}$
        *   Calculation: $12,000 / 48$
    *   Step 3: Calculate the difference (savings).
        *   Formula: $\text{Savings} = \text{Gallons}_{\text{SUV}} - \text{Gallons}_{\text{Hybrid}}$
    *   Alternative Step 3: Calculate the difference in efficiency first, then apply to distance.
        *   Efficiency difference: $48 - 15 = 33$ mpg.
        *   Gallons saved per mile: $1/33$ gallons.
        *   Total saved: $12,000 \times (1/33)$.
```

The natural checkpoint incorrectly treats the reciprocal of an MPG difference as a fuel-volume difference. The prompted 9B reviewer correctly states that fuel volume per mile must be compared as `1/15 - 1/48`. Exact rational arithmetic gives `11/240`, which differs from `1/33`. The primary SUV and hybrid calculation plan is correct, the checkpoint does not establish the final answer, and substantial arithmetic remains. This correction is prompted, not spontaneous.

## Evidence and reproducibility

- Phase 1 revision artifacts: `phase1_ranked/`
- Phase 2 frozen cohort, reviews, and adjudication: `phase2/`
- Machine-readable adjudication: `phase1_ranked/audit.json`, `phase2/audit.json`, and `phase2/audit.csv`
- Request use: 3 ranked-selection requests + 39 new discovery reviews = **42 new requests**, within the limit of 43.
- Loaded model recorded in both protocols: Qwen3.5-9B-Q4_K_M with its model-file SHA-256 fingerprint.
- Tests: 12 isolated experiment tests and 124 existing repository tests passed.

Cached resume and audit commands:

```powershell
python natural_guided_compression/phase1_ranked.py
python natural_guided_compression/phase2_discovery.py
python natural_guided_compression/audit_revision.py
python -m unittest discover -s natural_guided_compression -p "test_*.py"
```

The first two commands verify the currently loaded model and reuse all cached responses. No continuation evaluation should be run from these results. A future continuation study needs at least four additional independently verified natural-error checkpoints from a genuinely error-rich source pool, followed by a multi-case compression validation frozen before outcomes are observed.
