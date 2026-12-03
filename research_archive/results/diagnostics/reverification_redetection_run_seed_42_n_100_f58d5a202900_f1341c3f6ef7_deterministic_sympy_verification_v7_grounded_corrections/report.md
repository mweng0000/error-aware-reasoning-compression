# Offline natural-error re-verification

- Source run: `<LOCAL_USER>\OneDrive\Desktop\error-aware-reasoning\results\compression\run_seed_42_n_100_f58d5a202900`
- Candidate source: `<LOCAL_USER>\OneDrive\Desktop\error-aware-reasoning\results\diagnostics\redetection_run_seed_42_n_100_f58d5a202900_f1341c3f6ef7\redetection_results.jsonl`
- Verification version: `deterministic_sympy_verification_v7_grounded_corrections`
- Problem records: 100
- Detection failures: 16
- Candidate errors: 52
- Newly verified: 1
- Deterministically derived corrections: 1

The source artifacts were read only. A candidate is never verified from the detector's opinion alone; verification requires checkpoint-grounded mathematics.

## Status counts

| Status | Count |
|---|---:|
| rejected | 34 |
| unverified | 17 |
| verified | 1 |

## Diagnostic categories

| Category | Count |
|---|---:|
| false_positive | 1 |
| invalid_or_unproved_correction | 3 |
| mathematical_equivalence | 14 |
| missing_context | 19 |
| parsing_limitation | 14 |
| verified_supported_operation | 1 |

## Verification rates by detector error type

| Error type | Candidates | Verified | Rate |
|---|---:|---:|---:|
| Algebraic manipulation error | 15 | 0 | 0.0% |
| Arithmetic error | 27 | 1 | 3.7% |
| Invalid assumption | 5 | 0 | 0.0% |
| Other | 5 | 0 | 0.0% |

## Verification and rejection reasons

| Reason | Count |
|---|---:|
| A false closed numeric equality was recovered from the exact source excerpt and its correction was computed with exact arithmetic | 1 |
| Every link in the allegedly incorrect equality chain is true | 2 |
| The alleged mistake and proposed correction are mathematically equivalent expressions | 2 |
| The alleged mistake and proposed correction are mathematically equivalent relations | 10 |
| The candidate's own correction or explanation explicitly says the checkpoint step is mathematically correct or needs no correction | 1 |
| The candidate's source excerpt is not a literal checkpoint substring, or that exact excerpt does not contain the alleged step or parsed mathematical relation | 19 |
| The grounded candidate is not expressible as one supported equality for both the bad step and correction: expected exactly one explicit equality; expected exactly one explicit equ… | 8 |
| The grounded candidate is not expressible as one supported equality for both the bad step and correction: expected exactly one explicit equality; left: unsupported notation in '8!… | 1 |
| The grounded candidate is not expressible as one supported equality for both the bad step and correction: left: None; right: unsupported notation in " 4x - x'"; Math-Verify parsin… | 1 |
| The grounded candidate is not expressible as one supported equality for both the bad step and correction: left: None; right: unsupported notation in ' (-b, 0)'; Math-Verify parsin… | 1 |
| The grounded candidate is not expressible as one supported equality for both the bad step and correction: left: unsupported notation in "D'(u) "; Math-Verify parsing is disabled o… | 1 |
| The grounded candidate is not expressible as one supported equality for both the bad step and correction: left: unsupported notation in 'r_k \\overline{r_k} '; Math-Verify parsing… | 1 |
| The grounded candidate is not expressible as one supported equality for both the bad step and correction: left: unsupported notation in '\|w\| '; Math-Verify parsing is disabled o… | 1 |
| The proposed correction could not be deterministically established as true | 3 |

## Candidates

| Problem | ID | Type | Old | New | Category | Validated correction | Claimed step |
|---|---|---|---|---|---|---|---|
| test/intermediate_algebra/117.json | E1 | Invalid assumption | rejected | rejected | missing_context |  | We need to find a and b. |
| test/prealgebra/1865.json | E1 | Arithmetic error | unverified | rejected | mathematical_equivalence |  | 300 \times 0.116 = 34.8 |
| test/number_theory/516.json | E1 | Arithmetic error | rejected | rejected | missing_context |  | 011 |
| test/intermediate_algebra/1232.json | E1 | Arithmetic error | unverified | unverified | parsing_limitation |  | $\|w\| = \dfrac{5}{13}$ |
| test/intermediate_algebra/1102.json | E1 | Arithmetic error | rejected | rejected | mathematical_equivalence |  | $(11x^2 - 4x^2) + (-x - (-8x)) - 14 = 7x^2 + 7x - 14$ |
| test/intermediate_algebra/1102.json | E2 | Arithmetic error | unverified | unverified | parsing_limitation |  | Multiply divisor by $7$: $7x^2 + 7x - 14$ |
| test/prealgebra/1512.json | E1 | Other | rejected | rejected | missing_context |  | Layer 3: Circle radius 4, filled white |
| test/prealgebra/1733.json | E1 | Invalid assumption |  | rejected | missing_context |  | Term 2 is always +2 because it's preceded by + |
| test/geometry/711.json | E1 | Other | rejected | rejected | missing_context |  | C=(0, -1, z2), D=(0, 1, z2) |
| test/intermediate_algebra/582.json | E1 | Invalid assumption |  | unverified | parsing_limitation |  | $r_k \overline{r_k} = \|r_k\|^2$ |
| test/number_theory/109.json | E1 | Arithmetic error | unverified | rejected | mathematical_equivalence |  | $199 = 1 + (n-1)2$ |
| test/intermediate_algebra/1407.json | E1 | Algebraic manipulation e… |  | rejected | missing_context |  | $E = S_1 S_2 - 3 S_3$ |
| test/geometry/477.json | E1 | Invalid assumption | rejected | rejected | missing_context |  | Usually, when a sphere is 'made' from a cube by cutting corners, it implies the sphere is the largest possible sphere t… |
| test/counting_and_probability/765.json | E1 | Arithmetic error | unverified | rejected | mathematical_equivalence |  | 345 = 180 + 3n(P) - (225) + 15 |
| test/counting_and_probability/765.json | E2 | Arithmetic error | unverified | unverified | invalid_or_unproved_correction |  | 345 = 3n(P) - 30 |
| test/prealgebra/1044.json | E1 | Arithmetic error | rejected | rejected | missing_context |  | $12 \times 6 = 72$ cents |
| test/counting_and_probability/159.json | E1 | Arithmetic error | rejected | rejected | mathematical_equivalence |  | Total members: $5 + 5 + 1 = 11$ |
| test/counting_and_probability/159.json | E2 | Arithmetic error | rejected | rejected | mathematical_equivalence |  | $2 \times 14400 = 28800$ |
| test/intermediate_algebra/1779.json | E1 | Algebraic manipulation e… |  | unverified | invalid_or_unproved_correction |  | c = \frac{2}{m} |
| test/intermediate_algebra/2146.json | E1 | Arithmetic error | unverified | unverified | invalid_or_unproved_correction |  | 121a + 11b + (1 - a - b) = 181 |
| test/intermediate_algebra/2146.json | E2 | Arithmetic error | unverified | rejected | mathematical_equivalence |  | 121a + 11b + (1 - a - b) = 181 |
| test/prealgebra/1353.json | E1 | Algebraic manipulation e… | unverified | unverified | parsing_limitation |  | $54 \ge 5x$ |
| test/precalculus/1082.json | E1 | Algebraic manipulation e… | unverified | rejected | mathematical_equivalence |  | a^2 - b^2 - c^2 + 2bc |
| test/intermediate_algebra/834.json | E1 | Algebraic manipulation e… | unverified | rejected | mathematical_equivalence |  | $x^2 - (5x) = 36$ |
| test/intermediate_algebra/1350.json | E1 | Arithmetic error | rejected | rejected | missing_context |  | \\\{r_1, \", |
| test/intermediate_algebra/2196.json | E1 | Arithmetic error | rejected | rejected | missing_context |  | $g'(t) = \frac{3 - 3t^4}{(t^4+3)^2}$ |
| test/algebra/1082.json | E1 | Algebraic manipulation e… | unverified | rejected | mathematical_equivalence |  | S = \frac{3\sqrt{3} + 4\sqrt{2}}{\sqrt{6}} |
| test/number_theory/598.json | E1 | Arithmetic error | rejected | rejected | missing_context |  | 21 * 32 = 672 |
| test/number_theory/598.json | E2 | Algebraic manipulation e… | rejected | rejected | missing_context |  | 672 / 10^2 * 5^5 * 2^5 = 672 / 10^7 |
| test/number_theory/598.json | E3 | Arithmetic error | unverified | verified | verified_supported_operation | \frac{672}{10^7} = 0.0000672 | 0.000000672 |
| test/number_theory/203.json | E1 | Algebraic manipulation e… | unverified | unverified | parsing_limitation |  | Prime factors are $\{2, 2, 3, 7\}$ |
| test/algebra/1837.json | E1 | Algebraic manipulation e… | unverified | rejected | mathematical_equivalence |  | 16(12) - 16x + 4x(12) - 4x^2 |
| test/geometry/686.json | E1 | Algebraic manipulation e… | unverified | unverified | parsing_limitation |  | Circular arcs connecting these segments at the vertices. |
| test/prealgebra/930.json | E1 | Arithmetic error | rejected | rejected | missing_context |  | P_h = 6 * 16 cm |
| test/algebra/1184.json | E1 | Arithmetic error | unverified | unverified | parsing_limitation |  | a_9 = 31 \times 4 = 124 |
| test/intermediate_algebra/964.json | E1 | Arithmetic error | unverified | unverified | parsing_limitation |  | v_{2,3} = v_{1, v_{2,2}} = v_{1, 2} = 3 |
| test/intermediate_algebra/964.json | E2 | Arithmetic error | unverified | unverified | parsing_limitation |  | v_{3,1} = v_{2, v_{3,0}} = v_{2, 0} = 3 |
| test/algebra/1339.json | E1 | Arithmetic error | unverified | unverified | parsing_limitation |  | $k = 15 \cdot 2\sqrt{6} = 30\sqrt{6}$ |
| test/algebra/276.json | E1 | Arithmetic error | rejected | rejected | missing_context |  | $B = \frac{1 \pm \sqrt{961}}{16}$ |
| test/precalculus/1201.json | E1 | Algebraic manipulation e… |  | rejected | missing_context |  | $4iz(z^2-1)$ |
| test/precalculus/96.json | E1 | Arithmetic error | unverified | rejected | mathematical_equivalence |  | -1 - (-5) = -1 + 5 = 4 |
| test/counting_and_probability/731.json | E1 | Algebraic manipulation e… | rejected | rejected | missing_context |  | 2a / 2b = k => a/b = k |
| test/intermediate_algebra/1279.json | E1 | Arithmetic error | unverified | unverified | parsing_limitation |  | D'(u) = 4u^3 - 30u^2 + 70u - 50 |
| test/precalculus/323.json | E1 | Algebraic manipulation e… | unverified | unverified | parsing_limitation |  | $y = 4x - x'$ |
| test/intermediate_algebra/1354.json | E1 | Invalid assumption | rejected | rejected | missing_context |  | (none) |
| test/number_theory/978.json | E1 | Arithmetic error | rejected | rejected | false_positive |  | The number of divisors is $(3+1)(1+1) = 4 \cdot 2 = 8$. |
| test/intermediate_algebra/2046.json | E1 | Other | unverified | rejected | mathematical_equivalence |  | (\frac{10}{9})^x = \frac{\ln(9)}{\ln(10)} |
| test/geometry/702.json | E1 | Algebraic manipulation e… |  | unverified | parsing_limitation |  | $B = (-b, 0)$ |
| test/algebra/1275.json | E1 | Algebraic manipulation e… |  | rejected | mathematical_equivalence |  | $\left(3^{-3}\right)^{1/3} = 3^{-3 \cdot \frac{1}{3}} = 3^{-1} = \frac{1}{3}$ |
| test/number_theory/914.json | E1 | Other | rejected | rejected | missing_context |  | Set B = {1, 3, 5, 7, 9, 11, 13, 15, 17, 19, 21, 23, 25, 27, 29, ...} |
| test/counting_and_probability/238.json | E1 | Other | unverified | unverified | parsing_limitation |  | (8-1)! = 7! = 5040 |
| test/algebra/509.json | E1 | Arithmetic error | rejected | rejected | missing_context |  | 3 = (3 * 36) / 36 = 108/36 |
