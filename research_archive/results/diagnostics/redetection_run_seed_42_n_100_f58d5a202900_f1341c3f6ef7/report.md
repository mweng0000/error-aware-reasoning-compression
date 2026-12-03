# Exact-grounding saved-checkpoint redetection

- Problems processed: 100
- Detection successes: 84
- Detection failures: 16
- Grounding warnings: 25
- Truncated request attempts: 6
- Candidates: 45
- Problems with verified errors: 0

Only a checkpoint-grounded candidate that passes deterministic verification is counted as verified. Detector confidence is not verification.

## Detection failure categories

| Category | Count |
|---|---:|
| invalid_or_missing_saved_checkpoint | 6 |
| malformed_structured_output | 6 |
| truncation | 4 |

## Verification statuses

| Status | Count |
|---|---:|
| rejected | 20 |
| unverified | 25 |

## Diagnostic categories

| Category | Count |
|---|---:|
| false_positive | 1 |
| invalid_or_unproved_correction | 6 |
| mathematical_equivalence | 3 |
| missing_context | 16 |
| parsing_limitation | 18 |
| unsupported_error_type | 1 |

## Verification rates by detector error type

| Error type | Candidates | Verified | Rate |
|---|---:|---:|---:|
| algebraic | 10 | 0 | 0.0% |
| arithmetic | 27 | 0 | 0.0% |
| invalid_assumption | 3 | 0 | 0.0% |
| unsupported | 5 | 0 | 0.0% |

## Candidates

| Problem | ID | Status | Type | Incorrect equation | Correction |
|---|---|---|---|---|---|
| test/intermediate_algebra/117.json | E1 | rejected | invalid_assumption | We need to find a and b. | We need to find a, b, and c. |
| test/prealgebra/1865.json | E1 | unverified | arithmetic | 300 \times 0.116 = 34.8 | 300 \times 0.116 = 34.8 |
| test/number_theory/516.json | E1 | rejected | arithmetic | 011 | 001 |
| test/intermediate_algebra/1232.json | E1 | unverified | arithmetic | $\|w\| = \dfrac{5}{13}$ | $\|w\| = \dfrac{65}{169} = \dfrac{5}{13}$ |
| test/intermediate_algebra/1102.json | E1 | rejected | arithmetic | $(11x^2 - 4x^2) + (-x - (-8x)) - 14 = 7x^2 + 7x - 14$ | $(11x^2 - 4x^2) + (-x - (-8x)) - 14 = 7x^2 + 7x - 14$ |
| test/intermediate_algebra/1102.json | E2 | unverified | arithmetic | Multiply divisor by $7$: $7x^2 + 7x - 14$ | Multiply divisor by $7$: $7x^2 + 7x - 14$ |
| test/prealgebra/1512.json | E1 | rejected | unsupported | Layer 3: Circle radius 4, filled white | Layer 3: Circle radius 4, filled white (overwriting the center) |
| test/geometry/711.json | E1 | rejected | unsupported | C=(0, -1, z2), D=(0, 1, z2) | C=(0, -1, z2), D=(0, 1, z2) |
| test/number_theory/109.json | E1 | unverified | arithmetic | $199 = 1 + (n-1)2$ | $199 = 1 + (n-1)2$ |
| test/geometry/477.json | E1 | rejected | invalid_assumption | Usually, when a sphere is 'made' from a cube by cutting corners, it implies the sphere is the largest possible sphere that can ... | The sphere is inscribed in the cube; the phrase 'made by removing metal from the corners' implies the sphere is the remaining c... |
| test/counting_and_probability/765.json | E1 | unverified | arithmetic | 345 = 180 + 3n(P) - (225) + 15 | 345 = 180 + 3n(P) - 225 + 15 |
| test/counting_and_probability/765.json | E2 | unverified | arithmetic | 345 = 3n(P) - 30 | 345 = 3n(P) - 210 |
| test/prealgebra/1044.json | E1 | rejected | arithmetic | $12 \times 6 = 72$ cents | $12 \times 6 = 72$ cents |
| test/counting_and_probability/159.json | E1 | rejected | arithmetic | Total members: $5 + 5 + 1 = 11$ | Total members: $5 + 5 + 1 = 11$ (Correct) |
| test/counting_and_probability/159.json | E2 | rejected | arithmetic | $2 \times 14400 = 28800$ | $2 \times 14400 = 28800$ |
| test/intermediate_algebra/2146.json | E1 | unverified | arithmetic | 121a + 11b + (1 - a - b) = 181 | 121a + 11b + c = 181 |
| test/intermediate_algebra/2146.json | E2 | unverified | arithmetic | 121a + 11b + (1 - a - b) = 181 | 121a + 11b + (1 - a - b) = 181 |
| test/prealgebra/1353.json | E1 | unverified | algebraic | $54 \ge 5x$ | $x \le \frac{54}{5}$ |
| test/precalculus/1082.json | E1 | unverified | algebraic | a^2 - b^2 - c^2 + 2bc | a^2 - b^2 + 2bc - c^2 |
| test/intermediate_algebra/834.json | E1 | unverified | algebraic | $x^2 - (5x) = 36$ | $x^2 - 5x = 36$ |
| test/intermediate_algebra/1350.json | E1 | rejected | arithmetic | \\\{r_1, \", | \\\{r_1, \", |
| test/intermediate_algebra/2196.json | E1 | rejected | arithmetic | $g'(t) = \frac{3 - 3t^4}{(t^4+3)^2}$ | $g'(t) = \frac{1(t^4+3) - t(4t^3)}{(t^4+3)^2} = \frac{3 - 3t^4}{(t^4+3)^2}$ |
| test/algebra/1082.json | E1 | unverified | algebraic | S = \frac{3\sqrt{3} + 4\sqrt{2}}{\sqrt{6}} | S = \frac{4\sqrt{2} + 3\sqrt{3}}{\sqrt{6}} |
| test/number_theory/598.json | E1 | rejected | arithmetic | 21 * 32 = 672 | 21 * 32 = 672 |
| test/number_theory/598.json | E2 | rejected | algebraic | 672 / 10^2 * 5^5 * 2^5 = 672 / 10^7 | 672 / (10^2 * 10^5) = 672 / 10^7 |
| test/number_theory/598.json | E3 | unverified | arithmetic | 0.000000672 | 0.000000672 |
| test/number_theory/203.json | E1 | unverified | algebraic | Prime factors are $\{2, 2, 3, 7\}$ | Prime factors are $\{2, 3, 7\}$ |
| test/algebra/1837.json | E1 | unverified | algebraic | 16(12) - 16x + 4x(12) - 4x^2 | 192 + 32x - 4x^2 |
| test/geometry/686.json | E1 | unverified | algebraic | Circular arcs connecting these segments at the vertices. | Circular arcs with radius 1 and angle equal to the exterior angle (180 - interior angle). |
| test/prealgebra/930.json | E1 | rejected | arithmetic | P_h = 6 * 16 cm | P_h = 96 cm |
| test/algebra/1184.json | E1 | unverified | arithmetic | a_9 = 31 \times 4 = 124 | a_9 = 31 \times 4 = 124 |
| test/intermediate_algebra/964.json | E1 | unverified | arithmetic | v_{2,3} = v_{1, v_{2,2}} = v_{1, 2} = 3 | v_{2,3} = v_{1, v_{2,2}} = v_{1, 2} = 0 |
| test/intermediate_algebra/964.json | E2 | unverified | arithmetic | v_{3,1} = v_{2, v_{3,0}} = v_{2, 0} = 3 | v_{3,1} = v_{2, v_{3,0}} = v_{2, 0} = 2 |
| test/algebra/1339.json | E1 | unverified | arithmetic | $k = 15 \cdot 2\sqrt{6} = 30\sqrt{6}$ | $k = 15 \cdot 2\sqrt{6} = 30\sqrt{6}$ |
| test/algebra/276.json | E1 | rejected | arithmetic | $B = \frac{1 \pm \sqrt{961}}{16}$ | $B = \frac{1 \pm 31}{16}$ |
| test/precalculus/96.json | E1 | unverified | arithmetic | -1 - (-5) = -1 + 5 = 4 | -1 - (-5) = -1 + 5 = 4 |
| test/counting_and_probability/731.json | E1 | rejected | algebraic | 2a / 2b = k => a/b = k | 2x / 2y = k => x/y = k |
| test/intermediate_algebra/1279.json | E1 | unverified | arithmetic | D'(u) = 4u^3 - 30u^2 + 70u - 50 | D'(u) = 4u^3 - 30u^2 + 70u - 50 |
| test/precalculus/323.json | E1 | unverified | algebraic | $y = 4x - x'$ | $y = \frac{1}{2}x + \frac{1}{6}x'$ |
| test/intermediate_algebra/1354.json | E1 | rejected | invalid_assumption | (none) | (none) |
| test/number_theory/978.json | E1 | rejected | arithmetic | The number of divisors is $(3+1)(1+1) = 4 \cdot 2 = 8$. | The number of divisors is $(3+1)(1+1) = 4 \cdot 2 = 8$. |
| test/intermediate_algebra/2046.json | E1 | unverified | unsupported | (\frac{10}{9})^x = \frac{\ln(9)}{\ln(10)} | (\frac{10}{9})^x = \frac{\ln 9}{\ln 10} |
| test/number_theory/914.json | E1 | rejected | unsupported | Set B = {1, 3, 5, 7, 9, 11, 13, 15, 17, 19, 21, 23, 25, 27, 29, ...} | Set B = {x ∈ ℤ \| x > 0, x is odd} |
| test/counting_and_probability/238.json | E1 | unverified | unsupported | (8-1)! = 7! = 5040 | 8!/4 = 10080 |
| test/algebra/509.json | E1 | rejected | arithmetic | 3 = (3 * 36) / 36 = 108/36 | 3 = (3 * 36) / 36 = 108/36 (but 3 = 108/36 is false) |
