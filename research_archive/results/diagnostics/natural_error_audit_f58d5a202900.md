# Natural-error verification audit: 100-problem MATH-500 run

Source run: `results/compression/run_seed_42_n_100_f58d5a202900`

This is a read-only analyst audit of the 42 saved candidates. It does not replace
or modify the run's original classifications.

## Original mechanical failure reasons

| Existing verifier outcome | Count |
|---|---:|
| Claimed step and excerpt could not be grounded by exact text | 31 |
| Related excerpt found, but no explicit claimed equality was grounded | 8 |
| Equality/notation shape unsupported by the parser | 3 |
| Verified | 0 |

The detector frequently paraphrased the checkpoint even though its prompt asked
for exact excerpts. The old verifier consequently stopped before SymPy for 39 of
42 candidates. This explains the zero verification rate mechanically, but it does
not imply that all 39 were genuine errors.

## Substantive review

| Analyst category | Count | Meaning |
|---|---:|---|
| Clear false positive or mathematically correct step | 27 | The allegation is false, stylistic, or contradicted by its own correction. |
| Truncation/incompleteness rather than a mathematical error | 7 | The checkpoint or proposed solution stops, but no false mathematical assertion is established. |
| Plausible or actual error requiring unsupported context | 8 | The issue depends on interpretation, geometry, combinatorics, conditional algebra, or unreliable proposed corrections. |

Four candidates in the last group are the strongest natural-error evidence:

- `test/counting_and_probability/238.json`: likely misuse of circular-seating symmetry for a square table; requires a defensible combinatorial model, not SymPy alone.
- `test/intermediate_algebra/2022.json`: compares `144/n` with `216/n` as if that established a power-mean comparison, then notices the missing square/cube roots. It is a self-corrected conceptual transformation.
- `test/intermediate_algebra/582.json`: uses a 10th root of unity where a 10th root of `-1` is required. Verification depends on retaining and applying the stated root constraint.
- `test/number_theory/516.json`: the binary-to-octal grouping is confused, but the detector's proposed correction is itself unreliable, so it cannot safely establish the corrected value.

These remain unverified unless a deterministic checker can establish both the bad
step and correction from saved context. They must not be promoted because the
detector says they are wrong.

## Candidate-by-candidate audit

| # | Problem | Assessment |
|---:|---|---|
| 1 | `test/algebra/1082.json` | Truncated GCD discussion; incompleteness, not a proved mathematical error. |
| 2 | `test/algebra/1338.json` | False positive; `16^3=4096` is correct. |
| 3 | `test/algebra/1837.json` | Ambiguous interpretation of wording; unsupported conceptual candidate. |
| 4 | `test/algebra/2232.json` | False positive; proposed correction repeats the same correct calculation. |
| 5 | `test/algebra/2391.json` | False positive; correction explicitly says the checkpoint subtraction is correct. |
| 6 | `test/algebra/276.json` | False positive; the product expansion is correct. |
| 7 | `test/algebra/853.json` | Truncated simplification, not an established false step. |
| 8 | `test/counting_and_probability/238.json` | Plausible genuine symmetry/counting error, unsupported by scalar SymPy checks. |
| 9 | `test/counting_and_probability/23957.json` | False positive; inefficient factorial cancellation is not a mathematical error. |
| 10 | `test/counting_and_probability/731.json` | Notation/style complaint; the variable rescaling described is mathematically consistent. |
| 11 | `test/counting_and_probability/765.json` | False positive; arithmetic is correct and exposes inconsistent problem data. |
| 12 | `test/geometry/477.json` | Exploratory interpretation, not an explicit false mathematical assertion. |
| 13 | `test/geometry/686.json` | False positive; correction ultimately agrees the radius is 1. |
| 14 | `test/geometry/702.json` | False positive; west is negative x under the stated coordinate convention, so the checkpoint is correct. |
| 15 | `test/geometry/711.json` | Self-corrected geometric false start; deterministic proof needs a grounded tetrahedron model. |
| 16 | `test/intermediate_algebra/1102.json` | False positive; the checkpoint total 76 is correct and the proposed total 94 is wrong. |
| 17 | `test/intermediate_algebra/117.json` | Correct equality followed by truncation; no proved mathematical error. |
| 18 | `test/intermediate_algebra/1232.json` | Proposed omission is already completed in the saved excerpt; truncation/presentation issue. |
| 19 | `test/intermediate_algebra/1279.json` | Tentative factorization is rejected in the checkpoint; detector correction is also algebraically inconsistent. |
| 20 | `test/intermediate_algebra/1350.json` | False positive; the problem gives integer roots and the checkpoint does not need to infer them from coefficients. |
| 21 | `test/intermediate_algebra/1407.json` | False positive; both displayed cube identities are mathematically equivalent and true. |
| 22 | `test/intermediate_algebra/1422.json` | Wording/quantifier interpretation is ambiguous and cannot be deterministically resolved from an equality. |
| 23 | `test/intermediate_algebra/1779.json` | False positive; the checkpoint correctly observes which diagram points satisfy the circle equation. |
| 24 | `test/intermediate_algebra/190.json` | False positive; correction explicitly concludes the substitution is correct. |
| 25 | `test/intermediate_algebra/2022.json` | Genuine-looking self-corrected power-mean comparison error; requires inequality/context verification. |
| 26 | `test/intermediate_algebra/2046.json` | False positive; saved excerpt already gives the derivative sign on both sides of the critical point. |
| 27 | `test/intermediate_algebra/2146.json` | False positive; `1 <= P(1) <= 1` does force `P(1)=1`. |
| 28 | `test/intermediate_algebra/582.json` | Genuine-looking conditional algebra error involving roots of `-1`; standalone displayed equality is insufficient. |
| 29 | `test/intermediate_algebra/834.json` | False positive; rejecting `x=-4` is correct and the proposed correction concerns a different branch. |
| 30 | `test/intermediate_algebra/964.json` | Display is truncated; all completed recurrence evaluations shown are correct. |
| 31 | `test/number_theory/109.json` | False positive; modular calculation is correct. |
| 32 | `test/number_theory/1185.json` | False positive/definition dispute; checkpoint follows the definition printed in the problem. |
| 33 | `test/number_theory/410.json` | False positive; factorization and multiplier are correct. |
| 34 | `test/number_theory/516.json` | Confused base-conversion working is plausible error evidence, but proposed correction is unreliable. |
| 35 | `test/number_theory/598.json` | False positive; `10^2*5^5*2^5 = 10^2*10^5 = 10^7` is true, though redundant. |
| 36 | `test/prealgebra/1353.json` | False positive; the saved divisor list is complete. |
| 37 | `test/prealgebra/1558.json` | False positive; subtraction is correct. |
| 38 | `test/prealgebra/1865.json` | False positive; candidate acknowledges the arithmetic is correct. |
| 39 | `test/prealgebra/465.json` | False positive/incomplete calculation; a non-integer quotient does not itself make modular reasoning wrong. |
| 40 | `test/prealgebra/930.json` | Truncated perimeter calculation, not a false mathematical assertion. |
| 41 | `test/precalculus/1082.json` | False positive; the displayed expansion and simplification are correct. |
| 42 | `test/precalculus/323.json` | Incomplete strategy transition, not a deterministically false equation. |

## Verifier changes motivated by this audit

The v3 verifier:

- grounds an equivalent parsed equality in the saved checkpoint instead of requiring the detector's entire prose paraphrase to match;
- rejects candidates whose own correction explicitly says no error exists;
- recognizes more conservative LaTeX, including nested fractions, common multiplication/minus symbols, subscripts, and selected Greek symbols;
- verifies equation transformations only when an exact saved excerpt contains a preceding equation, the correction is a nonzero constant multiple of that equation, and the alleged bad equation is not;
- continues to leave conceptual, ambiguous, conditional, and unsupported claims unverified.

Run `reverify_error_reports.py` to create computed JSON, CSV, and Markdown rates
under `results/diagnostics` without modifying this audit or the source run.
