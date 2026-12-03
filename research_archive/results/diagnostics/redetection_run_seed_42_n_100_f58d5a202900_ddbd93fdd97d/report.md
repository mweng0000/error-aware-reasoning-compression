# Exact-grounding saved-checkpoint redetection

- Problems processed: 100
- Detection successes: 65
- Detection failures: 35
- Candidates: 12
- Problems with verified errors: 0

Only a checkpoint-grounded candidate that passes deterministic verification is counted as verified. Detector confidence is not verification.

## Verification statuses

| Status | Count |
|---|---:|
| rejected | 2 |
| unverified | 10 |

## Diagnostic categories

| Category | Count |
|---|---:|
| false_positive | 1 |
| invalid_or_unproved_correction | 2 |
| mathematical_equivalence | 1 |
| parsing_limitation | 7 |
| unsupported_error_type | 1 |

## Verification rates by detector error type

| Error type | Candidates | Verified | Rate |
|---|---:|---:|---:|
| algebraic | 3 | 0 | 0.0% |
| arithmetic | 6 | 0 | 0.0% |
| unsupported | 3 | 0 | 0.0% |

## Candidates

| Problem | ID | Status | Type | Incorrect equation | Correction |
|---|---|---|---|---|---|
| test/number_theory/516.json | E1 | unverified | arithmetic | $010$ | $011$ |
| test/intermediate_algebra/582.json | E1 | unverified | algebraic | x_k = \frac{\lambda_k}{13 \lambda_k - 1} | x_k = \frac{\lambda_k}{1 - 13 \lambda_k} |
| test/intermediate_algebra/1407.json | E1 | rejected | arithmetic | $S_1 S_2 = 24$ | $S_1 S_2 = 24$ |
| test/counting_and_probability/765.json | E1 | unverified | arithmetic | 345 = 180 + 3n(P) - 225 + 15 | 345 = 180 + 3n(P) - 180 + 15 |
| test/intermediate_algebra/2146.json | E1 | unverified | unsupported | \Delta_1 \le 0 | \Delta_1 \le 0 (but the calculation of \Delta_1 is incomplete in the truncated text) |
| test/prealgebra/1353.json | E1 | rejected | arithmetic | $54 = 2 \times 27$ | $54 = 2 \times 3^3$ |
| test/precalculus/1082.json | E1 | unverified | algebraic | RHS $= (b^2 + c^2 - 2bc \cos A) - b^2 - c^2 + 2bc$ | RHS $= (b^2 + c^2 - 2bc \cos A) - (b^2 - 2bc + c^2)$ |
| test/intermediate_algebra/834.json | E1 | unverified | arithmetic | $x^2 - (5x) = 36$ | $x^2 - 5x = 36$ |
| test/intermediate_algebra/345.json | E1 | unverified | unsupported | Prompt version: checkpoint_v2 | N/A (Non-mathematical content) |
| test/prealgebra/930.json | E1 | unverified | arithmetic | $P_h = 6 \times 16 \text{ cm}$ | $P_h = 96 \text{ cm}$ |
| test/precalculus/1201.json | E1 | unverified | unsupported | $z^4+4iz^3-6z^2-4iz-i=0$ | $z^4+4iz^3-6z^2-4iz-i=0$ |
| test/algebra/2193.json | E1 | unverified | algebraic | x^2 - 8x + 16 = 11 - 2x | x^2 - 6x + 5 = 0 |
