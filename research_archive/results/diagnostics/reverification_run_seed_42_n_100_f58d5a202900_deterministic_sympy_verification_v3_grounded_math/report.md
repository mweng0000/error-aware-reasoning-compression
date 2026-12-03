# Offline natural-error re-verification

- Source run: `<LOCAL_USER>\OneDrive\Desktop\error-aware-reasoning\results\compression\run_seed_42_n_100_f58d5a202900`
- Verification version: `deterministic_sympy_verification_v3_grounded_math`
- Problem records: 100
- Detection failures: 8
- Candidate errors: 42
- Newly verified: 0

The source artifacts were read only. A candidate is never verified from the detector's opinion alone; verification requires checkpoint-grounded mathematics.

## Status counts

| Status | Count |
|---|---:|
| rejected | 29 |
| unverified | 13 |

## Diagnostic categories

| Category | Count |
|---|---:|
| false_positive | 7 |
| mathematical_equivalence | 2 |
| missing_context | 20 |
| parsing_limitation | 13 |

## Verification rates by detector error type

| Error type | Candidates | Verified | Rate |
|---|---:|---:|---:|
| Algebraic manipulation error | 6 | 0 | 0.0% |
| Arithmetic error | 2 | 0 | 0.0% |
| Invalid assumption | 11 | 0 | 0.0% |
| Other | 23 | 0 | 0.0% |

## Verification and rejection reasons

| Reason | Count |
|---|---:|
| Neither the claimed step, a sufficiently exact excerpt, nor the candidate's parsed mathematical relation could be located in the saved checkpoint | 20 |
| The allegedly incorrect equality is mathematically true | 2 |
| The candidate's own correction or explanation explicitly says the checkpoint step is mathematically correct or needs no correction | 7 |
| The grounded candidate is not expressible as one supported equality for both the bad step and correction: ; expected exactly one explicit equality | 1 |
| The grounded candidate is not expressible as one supported equality for both the bad step and correction: ; left: None; right: could not parse ' y(x+y+z) + xz': name 'Function' is… | 1 |
| The grounded candidate is not expressible as one supported equality for both the bad step and correction: ; left: None; right: unsupported notation in ' \\\\pm 3\\\\sqrt{5}' | 1 |
| The grounded candidate is not expressible as one supported equality for both the bad step and correction: expected exactly one explicit equality; | 1 |
| The grounded candidate is not expressible as one supported equality for both the bad step and correction: expected exactly one explicit equality; expected exactly one explicit equ… | 5 |
| The grounded candidate is not expressible as one supported equality for both the bad step and correction: expected exactly one explicit equality; left: unsupported notation in "Ve… | 1 |
| The grounded candidate is not expressible as one supported equality for both the bad step and correction: left: None; right: could not parse ' \\frac{\\omega}{1 + 13\\omega} where… | 1 |
| The grounded candidate is not expressible as one supported equality for both the bad step and correction: left: None; right: unsupported notation in ' (-b, 0) for some b > 0'; lef… | 1 |
| The grounded candidate is not expressible as one supported equality for both the bad step and correction: left: unsupported notation in 'Step 1 of the formulation: Calculate the p… | 1 |

## Candidates

| Problem | ID | Type | Old | New | Category | Claimed step |
|---|---|---|---|---|---|---|
| test/intermediate_algebra/117.json | E1 | Other | rejected | rejected | missing_context | The derivation of P(3) = 6\alpha + 2\beta |
| test/prealgebra/1865.json | E1 | Other | rejected | rejected | missing_context | The calculation of the absolute difference between the actual number of male riders and 135% of the female riders for t… |
| test/algebra/2232.json | E1 | Other | rejected | rejected | mathematical_equivalence | Step 4: Square the result of the ceiling function for the second term. $( ceil 3.6 ceil)^2 = 4^2 = 16$. Step 5: Perform… |
| test/number_theory/516.json | E1 | Algebraic manipulation e… | rejected | rejected | missing_context | The reasoning incorrectly identifies the bits for the middle groups as '011' and '010' based on a misreading of the inp… |
| test/number_theory/1185.json | E1 | Other | rejected | rejected | false_positive | The reasoning assumes the tower height is 24 (n!) and calculates the units digit of a tower of 24's of height 24. It co… |
| test/algebra/1338.json | E1 | Other | rejected | rejected | false_positive | Step 1: Calculate 16^3 |
| test/intermediate_algebra/1232.json | E1 | Other | rejected | rejected | missing_context | Method 2, Step 6 |
| test/intermediate_algebra/1102.json | E1 | Arithmetic error | rejected | rejected | missing_context | The calculation of P(2) is incorrect. |
| test/prealgebra/1558.json | E1 | Other | rejected | rejected | false_positive | Step 3 calculation for final y-coordinate |
| test/prealgebra/465.json | E1 | Arithmetic error | unverified | unverified | parsing_limitation | The model calculates 10^5 modulo 41 by performing a division that results in a non-integer, implying an incorrect direc… |
| test/counting_and_probability/23957.json | E1 | Other | unverified | unverified | parsing_limitation | The expansion of 7! includes terms that cancel out unnecessarily in the simplified fraction calculation. |
| test/geometry/711.json | E1 | Invalid assumption | rejected | rejected | missing_context | Assumption that edges AB and CD are parallel to the x and y axes respectively in the standard embedding without verifyi… |
| test/intermediate_algebra/582.json | E1 | Algebraic manipulation e… | unverified | unverified | parsing_limitation | x = \frac{\omega}{1 + 13\omega} where \omega is a 10th root of unity. |
| test/number_theory/109.json | E1 | Other | rejected | rejected | missing_context | The calculation of 10000 mod 7 using the property that 100 = 2 mod 7 |
| test/intermediate_algebra/190.json | E1 | Other | rejected | unverified | parsing_limitation | Substituting $x+y+z = \frac{1}{xyz}$ into $E = y(x+y+z) + xz$ to get $E = \frac{1}{xz} + xz$ |
| test/intermediate_algebra/1407.json | E1 | Invalid assumption | rejected | rejected | mathematical_equivalence | The identity $(x+y+z)^3 = x^3 + y^3 + z^3 + 3(x+y)(y+z)(z+x)$ is incorrect. The correct identity is $(x+y+z)^3 = x^3+y^… |
| test/geometry/477.json | E1 | Invalid assumption | rejected | rejected | missing_context | The model attempts to visualize the physical process of cutting corners to form a sphere and lists multiple conflicting… |
| test/counting_and_probability/765.json | E1 | Other | rejected | rejected | missing_context | The verification calculation of the union size resulting in 390 and the subsequent derivation of -30 for students takin… |
| test/algebra/2391.json | E1 | Other | rejected | rejected | false_positive | The user subtracted 75 from 63 to get -12, resulting in the equation -4(5-a)^2 / 3 = -12. |
| test/intermediate_algebra/1779.json | E1 | Invalid assumption | rejected | unverified | parsing_limitation | The user analyzes the coordinates provided in the [asy] diagram code (A, B, C, D) to identify the points of tangency, e… |
| test/intermediate_algebra/2146.json | E1 | Other | rejected | rejected | missing_context | Deduction that P(1) = 1 based on L(1) and R(1) both being 1. |
| test/prealgebra/1353.json | E1 | Other | rejected | rejected | missing_context | The list of divisors is incomplete; the process stops abruptly at x=27 without listing the final divisor. |
| test/precalculus/1082.json | E1 | Other | rejected | rejected | missing_context | The expansion of a^2 - (b-c)^2 was incorrectly calculated as a^2 - b^2 - c^2 + 2bc, but the subsequent substitution int… |
| test/intermediate_algebra/834.json | E1 | Invalid assumption | rejected | unverified | parsing_limitation | The reasoning claims $x = -4$ is extraneous because $y^2 = -20$ implies $y$ is not real, and also because the argument … |
| test/algebra/853.json | E1 | Other | rejected | rejected | missing_context | The 'Calculations check' section stops abruptly at '1/2x^4' without completing the simplification, while the earlier ev… |
| test/intermediate_algebra/1350.json | E1 | Invalid assumption | unverified | unverified | parsing_limitation | Step 1: Analyze the properties of the polynomial |
| test/algebra/1082.json | E1 | Other | rejected | rejected | missing_context | The model stops mid-sentence and fails to complete the GCD check or conclude the irreducibility. |
| test/number_theory/410.json | E1 | Other | rejected | rejected | false_positive | The reasoning correctly identifies the prime factorization of 160 as 2^5 × 5^1 and states that multiplying by 5^4 yield… |
| test/number_theory/598.json | E1 | Algebraic manipulation e… | unverified | unverified | parsing_limitation | The checkpoint incorrectly expands the denominator as '10^2 * 5^5 * 2^5' and then simplifies it to '10^2 * 10^5'. |
| test/algebra/1837.json | E1 | Invalid assumption | rejected | rejected | missing_context | Step 4: The model interprets the phrase "would be the same if [A] or if [B]" as "Ratio(A) = Ratio(B)" because interpret… |
| test/geometry/686.json | E1 | Other | rejected | rejected | false_positive | The boundary consists of segments parallel to the sides and circular arcs connecting them. |
| test/intermediate_algebra/1422.json | E1 | Invalid assumption | rejected | rejected | missing_context | The reasoning assumes the question asks for the set of all rational numbers that *can* be a root for *some* choice of c… |
| test/prealgebra/930.json | E1 | Other | unverified | unverified | parsing_limitation | Step 1 of the formulation: Calculate the perimeter of the hexagon. P_h = 6 * 16 cm |
| test/intermediate_algebra/964.json | E1 | Other | unverified | unverified | parsing_limitation | In calculating v_{3,4}, the reasoning states v_{3,4} = v_{2, v_{3,3}} = v_{2, 3} = 3. |
| test/algebra/276.json | E1 | Other | unverified | rejected | false_positive | The expansion of the factored form $(Ax - 8)(Bx + 3)$ is stated as $ABx^2 + (3A - 8B)x - 24$ |
| test/counting_and_probability/731.json | E1 | Algebraic manipulation e… | rejected | rejected | missing_context | The reasoning incorrectly defines the semi-width and semi-height variables in a way that creates ambiguity. It states '… |
| test/intermediate_algebra/1279.json | E1 | Algebraic manipulation e… | rejected | rejected | missing_context | The user calculates the coefficients of the polynomial D(u) = (u-1)(u-2)(u-3)(u-4) by incorrectly asserting that one fa… |
| test/precalculus/323.json | E1 | Other | unverified | unverified | parsing_limitation | Substitute x' and y' into the original line equation y = 2x + 1. Wait, it's easier to express x and y in terms of x', y… |
| test/intermediate_algebra/2046.json | E1 | Algebraic manipulation e… | unverified | unverified | parsing_limitation | Claiming that f'(x) > 0 for all x, and asserting the function is strictly increasing for all x > x_0 without verifying … |
| test/geometry/702.json | E1 | Invalid assumption | unverified | unverified | parsing_limitation | B = (-b, 0) for some b > 0 |
| test/intermediate_algebra/2022.json | E1 | Invalid assumption | rejected | rejected | missing_context | The reasoning explicitly writes the inequality as \frac{144}{n} \le \frac{216}{n} and claims this check corresponds to … |
| test/counting_and_probability/238.json | E1 | Invalid assumption | rejected | rejected | missing_context | The reasoning concludes that because one person can be fixed to break rotational symmetry, the answer is simply 7! (or … |
