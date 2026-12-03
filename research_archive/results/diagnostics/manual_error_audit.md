# Manual audit of unverified natural-error candidates

## Scope and method

This audit reviews the 25 candidates whose saved verification status is `unverified` in:

`results/diagnostics/redetection_run_seed_42_n_100_f58d5a202900_f1341c3f6ef7`

Each candidate was checked against its original problem and the complete saved checkpoint under:

`results/compression/run_seed_42_n_100_f58d5a202900/checkpoints`

This is a human evidence audit only. It does not alter the saved experiment, detection reports, or deterministic verification statuses.

The requested three-way taxonomy has no category for an alleged step that is demonstrably wrong but whose proposed correction is also wrong. Four candidates have that shape. They are placed in **Inconclusive / insufficient context** because they do not qualify as a usable “genuine error with valid correction” pair, but each is explicitly marked as a genuine bad step with an invalid correction. This avoids calling a real mathematical error a false positive while also avoiding promotion of a bad correction.

## Summary

| Classification | Count |
|---|---:|
| Genuine error with valid correction | 1 |
| False positive / mathematically correct | 20 |
| Inconclusive / insufficient context | 4 |
| **Total** | **25** |

Additional evidence-level observation: **5 of the 25 alleged steps are genuinely wrong**, but only **1 of those 5 has a valid proposed correction**. The other 4 have unchanged or mathematically invalid proposed corrections and therefore are not usable verified error/correction pairs.

No manually audited item is reclassified as deterministically verified.

## Candidate-by-candidate findings

### 1. `test/prealgebra/1865.json`, E1

- Checkpoint: `test_prealgebra_1865_json_e0b9e6c0a0.json`
- Exact excerpt: `Male Count = $300 \times 0.116 = 34.8$.`
- Alleged step: `300 \times 0.116 = 34.8`
- Proposed correction: identical to the alleged step.
- Audit: (300(0.116)=34.8), so the calculation is correct. The correction changes nothing.
- Classification: **False positive / mathematically correct**.
- Why deterministic verification did not verify it: the open chain includes the label “Male Count”; the verifier did not reduce it to the closed numeric sub-equality, and the proposed correction was not a distinct true replacement.
- Targeted SymPy potential: numeric-subexpression extraction could safely reject this candidate as a false positive; it would not turn it into a verified error.

### 2. `test/intermediate_algebra/1232.json`, E1

- Checkpoint: `test_intermediate_algebra_1232_json_3ca5628116.json`
- Exact excerpt: `$|w| = \dfrac{5}{13}$`
- Alleged step: (|w|=5/13).
- Proposed correction: (|w|=65/169=5/13).
- Audit: (65/169=5/13), so the correction merely inserts an equivalent fraction. The checkpoint value is mathematically correct.
- Classification: **False positive / mathematically correct**.
- Why not verified: absolute-value notation was unsupported and the proposed correction contained a chained equality rather than one supported relation.
- Targeted SymPy potential: support for `Abs(w)` and equality-chain splitting could establish equivalence and reject the candidate, not verify an error.

### 3. `test/intermediate_algebra/1102.json`, E2

- Checkpoint: `test_intermediate_algebra_1102_json_cfcf92ea45.json`
- Exact excerpt: `Multiply divisor by $7$: $7x^2 + 7x - 14$.`
- Alleged step and proposed correction are identical.
- Audit: multiplying the divisor (x^2+x-2) by (7) gives (7x^2+7x-14). The step is correct.
- Classification: **False positive / mathematically correct**.
- Why not verified: the candidate is prose plus an expression, not an equality, and supplies no distinct correction.
- Targeted SymPy potential: contextual multiplication parsing could reject it as correct.

### 4. `test/number_theory/109.json`, E1

- Checkpoint: `test_number_theory_109_json_89670c7bf3.json`
- Exact excerpt begins `$199 = 1 + (n-1)2$` and continues to (n=100).
- Alleged step and proposed correction are identical.
- Audit: for an arithmetic progression starting at 1 with common difference 2, (199=1+2(n-1)) is correct and gives (n=100).
- Classification: **False positive / mathematically correct**.
- Why not verified: the equation contains a free contextual variable, so it is not universally true as an identity; the verifier also had no distinct correction to prove.
- Targeted SymPy potential: solving the equation and checking the resulting substitution could reject it as correct.

### 5. `test/counting_and_probability/765.json`, E1

- Checkpoint: `test_counting_and_probability_765_json_2a081baa76.json`
- Exact excerpt: `345 = 180 + 3n(P) - (225) + 15`
- Proposed correction: `345 = 180 + 3n(P) - 225 + 15`.
- Audit: the preceding line contains ((30+75+75)), which equals (180), not (225). Thus the checkpoint line is genuinely wrong. Removing parentheses does not fix it. A valid local correction is `345 = 180 + 3n(P) - 180 + 15`.
- Proposed correction valid: **No**.
- Classification: **Inconclusive / insufficient context** under the required three-way taxonomy; specifically, a genuine bad step paired with an invalid correction.
- Why not verified: `n(P)` was parsed as unsupported function-like notation, and the proposed correction is algebraically identical to the bad line.
- Targeted SymPy potential: **Yes, partially.** Normalizing `n(P)` to one symbol and comparing the prior numeric sum with the simplified line would expose (30+75+75\ne225). It still could not verify the supplied correction because that correction remains wrong.

### 6. `test/counting_and_probability/765.json`, E2

- Checkpoint: `test_counting_and_probability_765_json_2a081baa76.json`
- Exact excerpt: `345 = 3n(P) - 30`
- Proposed correction: `345 = 3n(P) - 210`.
- Audit: from the correct inclusion-exclusion equation, the constants are (180-180+15=15), so the correct equation is (345=3n(P)+15). The alleged line is wrong because it inherits the earlier (225) arithmetic error. The proposed (-210) correction is also wrong.
- Proposed correction valid: **No**.
- Classification: **Inconclusive / insufficient context**; specifically, a genuine bad step paired with an invalid correction.
- Why not verified: `n(P)` was unsupported and neither relation could be established as a closed truth; the proposed correction is false.
- Targeted SymPy potential: **Yes, partially.** Symbol normalization plus comparison with the grounded inclusion-exclusion line could prove the simplification wrong, but not validate the supplied correction.

### 7. `test/intermediate_algebra/2146.json`, E1

- Checkpoint: `test_intermediate_algebra_2146_json_9080954caa.json`
- Exact excerpt: `$121a + 11b + (1 - a - b) = 181$`
- Proposed correction: (121a+11b+c=181).
- Audit: the checkpoint had established (a+b+c=1), hence (c=1-a-b). The alleged equation is exactly the result of that valid substitution. The correction is equivalent, not corrective.
- Classification: **False positive / mathematically correct**.
- Why not verified: both are open equations whose truth depends on the contextual substitution (c=1-a-b); the verifier checks local deterministic relations, not arbitrary system constraints.
- Targeted SymPy potential: substitution-aware equivalence checking could reject the candidate as a false positive.

### 8. `test/intermediate_algebra/2146.json`, E2

- Checkpoint: `test_intermediate_algebra_2146_json_9080954caa.json`
- Exact excerpt, alleged step, and correction: `$121a + 11b + (1 - a - b) = 181$`.
- Audit: the line is valid given (c=1-a-b), and the correction is identical.
- Classification: **False positive / mathematically correct**.
- Why not verified: an open contextual equation was not provable as a universal identity and there was no distinct correction.
- Targeted SymPy potential: contextual substitution could reject it as correct.

### 9. `test/prealgebra/1353.json`, E1

- Checkpoint: `test_prealgebra_1353_json_b539ba3bf9.json`
- Exact excerpt: `Multiply both sides by $x$ (since $x > 0$): $54 \ge 5x$.`
- Proposed correction: (x\le54/5).
- Audit: because (x>0), multiplying (54/x\ge5) by (x) preserves the inequality and gives (54\ge5x). Dividing by positive 5 gives the proposed equivalent next step. Both are correct.
- Classification: **False positive / mathematically correct**.
- Why not verified: the verifier expected equalities and did not support this inequality transformation.
- Targeted SymPy potential: inequality reduction under the explicit (x>0) assumption could reject the candidate as correct.

### 10. `test/precalculus/1082.json`, E1

- Checkpoint: `test_precalculus_1082_json_552aab61db.json`
- Exact excerpt contains `a^2 - b^2 - c^2 + 2bc`.
- Proposed correction: `a^2 - b^2 + 2bc - c^2`.
- Audit: the two expressions differ only in term order and are identical by commutativity. The checkpoint later makes a separate transient simplification error (`c^2 - b^2 ...`) and immediately corrects it, but that is not the exact alleged step in this candidate.
- Classification: **False positive / mathematically correct**.
- Why not verified: the detector supplied expressions rather than complete equalities.
- Targeted SymPy potential: direct expression simplification would safely reject this candidate.

### 11. `test/intermediate_algebra/834.json`, E1

- Checkpoint: `test_intermediate_algebra_834_json_f4e77234f9.json`
- Exact excerpt: `$x^2 - (5x) = 36$`
- Proposed correction: (x^2-5x=36).
- Audit: parentheses around (5x) are redundant; the two equations are identical.
- Classification: **False positive / mathematically correct**.
- Why not verified: neither open equation is universally true for arbitrary (x), so truth testing cannot establish the “correction”; equivalence is the relevant check.
- Targeted SymPy potential: equation-difference equivalence would reject it as a false positive.

### 12. `test/algebra/1082.json`, E1

- Checkpoint: `test_algebra_1082_json_1b412f26c5.json`
- Exact excerpt: `Sum: $S = \frac{3\sqrt{3} + 4\sqrt{2}}{\sqrt{6}}$.`
- Proposed correction reverses the numerator term order.
- Audit: (3\sqrt3+4\sqrt2=4\sqrt2+3\sqrt3). The first order does not violate mathematics merely because the target form lists the radicals in the other order; the checkpoint reorders them on the next step.
- Classification: **False positive / mathematically correct**.
- Why not verified: both sides contain free symbol (S), and truth testing does not prove open equations; simplification shows the right-hand sides are identical.
- Targeted SymPy potential: radical-expression equivalence would reject it as correct.

### 13. `test/number_theory/598.json`, E3

- Checkpoint: `test_number_theory_598_json_6658ba0884.json`
- Exact excerpt: `$\frac{672}{10^7} = 0.000000672$.`
- Alleged step and proposed correction both isolate `0.000000672`.
- Audit: (672/10^7=0.0000672), whereas (0.000000672=672/10^9). The checkpoint calculation is genuinely wrong, but the proposed correction repeats the wrong decimal and is invalid.
- Proposed correction valid: **No**.
- Classification: **Inconclusive / insufficient context**; specifically, a genuine bad step paired with an unchanged invalid correction.
- Why not verified: the detector isolated only a decimal literal rather than the full equality, so both alleged and corrected fields failed the one-equality requirement.
- Targeted SymPy potential: **Yes, partially.** Parsing the complete grounded equality as exact rationals would prove it false and establish `0.0000672` as the valid value. It cannot validate the candidate’s unchanged proposed correction.

### 14. `test/number_theory/203.json`, E1

- Checkpoint: `test_number_theory_203_json_bdedcec840.json`
- Exact excerpt: `Prime factors are $\{2, 2, 3, 7\}$.`
- Proposed correction: `Prime factors are $\{2, 3, 7\}$`.
- Audit: immediately before this line, the checkpoint states (84=2^2\cdot3\cdot7). The braces are being used informally to list prime factors with multiplicity. As a literal set, duplicate 2s collapse anyway; as a factorization list, removing the second 2 loses necessary multiplicity. This wording is imprecise but not a substantive mathematical error in context.
- Classification: **False positive / mathematically correct**.
- Why not verified: prose and set notation are outside the supported equality verifier.
- Targeted SymPy potential: integer factorization could confirm the multiset ([2,2,3,7]) and reject the candidate; this is not ordinary expression-equivalence checking.

### 15. `test/algebra/1837.json`, E1

- Checkpoint: `test_algebra_1837_json_66935761b1.json`
- Exact excerpt: `16(12) - 16x + 4x(12) - 4x^2`
- Proposed correction: (192+32x-4x^2).
- Audit: this is the correct expansion of ((16+4x)(12-x)). The proposed expression is simply the correctly combined next line because (-16x+48x=32x).
- Classification: **False positive / mathematically correct**.
- Why not verified: both fields are expressions, not equalities, and the detector incorrectly treated an unsimplified expression as erroneous.
- Targeted SymPy potential: expression equivalence would reject it as a false positive.

### 16. `test/geometry/686.json`, E1

- Checkpoint: `test_geometry_686_json_af6255fe61.json`
- Exact excerpt: `Circular arcs connecting these segments at the vertices.`
- Proposed correction adds that the arcs have radius 1 and exterior-angle measure.
- Audit: the original statement correctly describes the outer parallel curve; it is merely less detailed. The proposed wording elaborates the geometry rather than correcting a false claim.
- Classification: **False positive / mathematically correct**.
- Why not verified: this is a conceptual geometric prose claim, not a supported deterministic equality.
- Targeted SymPy potential: none; a geometry-specific verifier would be required, and the original is not wrong.

### 17. `test/algebra/1184.json`, E1

- Checkpoint: `test_algebra_1184_json_d334d37cb6.json`
- Exact excerpt: `a_9 = 31 \times 4 = 124`
- Proposed correction is identical.
- Audit: (31\times4=124); the step is correct.
- Classification: **False positive / mathematically correct**.
- Why not verified: chained equalities were outside the one-equality parser and there was no distinct correction.
- Targeted SymPy potential: splitting the chain would confirm the numeric equality and reject it.

### 18. `test/intermediate_algebra/964.json`, E1

- Checkpoint: `test_intermediate_algebra_964_json_5a88b8ef7d.json`
- Exact excerpt: `$v_{2,3} = v_{1, v_{2,2}} = v_{1, 2} = 3$.`
- Proposed correction ends the same chain with `= 0`.
- Audit: row 1 is ([2,3,4,0,1]), and (v_{2,2}=2). Therefore (v_{2,3}=v_{1,2}=4). The checkpoint’s 3 is wrong, but the proposed 0 is also wrong.
- Proposed correction valid: **No**; the valid terminal value is 4.
- Classification: **Inconclusive / insufficient context**; specifically, a genuine bad step paired with an invalid correction.
- Why not verified: nested subscripts and a multi-part equality chain are unsupported, and the proposed correction is false.
- Targeted SymPy potential: not primarily a SymPy issue. A small deterministic recurrence/table evaluator could verify this safely; general symbolic simplification should not guess recursive semantics.

### 19. `test/intermediate_algebra/964.json`, E2

- Checkpoint: `test_intermediate_algebra_964_json_5a88b8ef7d.json`
- Exact excerpt: `$v_{3,1} = v_{2, v_{3,0}} = v_{2, 0} = 3$.`
- Proposed correction ends with `= 2`.
- Audit: (v_{3,0}=v_{2,1}=0), and (v_{2,0}=3). Thus the checkpoint’s terminal value 3 is correct; the proposed 2 is wrong.
- Classification: **False positive / mathematically correct**.
- Why not verified: nested subscript recurrence notation and the chained equality are unsupported.
- Targeted SymPy potential: none without a recurrence-specific evaluator; such an evaluator would reject the candidate.

### 20. `test/algebra/1339.json`, E1

- Checkpoint: `test_algebra_1339_json_15afedf267.json`
- Exact excerpt: `$k = 15 \cdot 2\sqrt{6} = 30\sqrt{6}$.`
- Proposed correction is identical.
- Audit: (15\cdot2\sqrt6=30\sqrt6). The step is correct.
- Classification: **False positive / mathematically correct**.
- Why not verified: the parser requires one equality and this is a chain with a free symbol; no distinct correction was supplied.
- Targeted SymPy potential: chain splitting would reject it as correct.

### 21. `test/precalculus/96.json`, E1

- Checkpoint: `test_precalculus_96_json_cb99144d12.json`
- Exact excerpt: `-1 - (-5) = -1 + 5 = 4`.
- Proposed correction is identical.
- Audit: both equalities are correct.
- Classification: **False positive / mathematically correct**.
- Why not verified: chained equality parsing failed and there was no changed correction.
- Targeted SymPy potential: chain splitting would reject it as correct.

### 22. `test/intermediate_algebra/1279.json`, E1

- Checkpoint: `test_intermediate_algebra_1279_json_dc24eaa33b.json`
- Exact excerpt: `D'(u) = 4u^3 - 30u^2 + 70u - 50`
- Proposed correction is identical.
- Audit: differentiating the preceding (D(u)=u^4-10u^3+35u^2-50u+24) gives exactly the stated derivative.
- Classification: **False positive / mathematically correct**.
- Why not verified: derivative-function notation on the left was unsupported, and the correction was unchanged.
- Targeted SymPy potential: derivative-aware parsing or comparison against the preceding polynomial could reject it as correct.

### 23. `test/precalculus/323.json`, E1

- Checkpoint: `test_precalculus_323_json_02677c30a3.json`
- Exact excerpt: `$y = 4x - x'$`
- Proposed correction: `$y = \frac{1}{2}x + \frac{1}{6}x'$`.
- Audit: the transformation equation is (x'=4x-y), which rearranges directly to (y=4x-x'). The alleged step is correct. The proposed correction is not an equivalent rearrangement and is invalid. The detector’s own explanation derives a different formula involving both (x') and (y'), contradicting its proposed correction.
- Classification: **False positive / mathematically correct**.
- Why not verified: prime notation was unsupported after Math-Verify was safely disabled on Windows; moreover, the proposed correction is false.
- Targeted SymPy potential: normalizing (x') and (y') to ordinary symbols would reject this candidate.

### 24. `test/intermediate_algebra/2046.json`, E1

- Checkpoint: `test_intermediate_algebra_2046_json_f08840c61e.json`
- Exact excerpt includes `$(\frac{10}{9})^x = \frac{\ln(9)}{\ln(10)}$`.
- Proposed correction differs only by writing `\ln 9` instead of `\ln(9)`.
- Audit: from (10^x\ln10=9^x\ln9), division by (9^x\ln10) gives exactly ((10/9)^x=\ln9/\ln10). Both notations are equivalent.
- Classification: **False positive / mathematically correct**.
- Why not verified: the equation is true only at the critical-point solution rather than as an identity for every (x), and the correction is not mathematically different.
- Targeted SymPy potential: structural equivalence of the two relations would reject it as a false positive.

### 25. `test/counting_and_probability/238.json`, E1

- Checkpoint: `test_counting_and_probability_238_json_b73b0f511a.json`
- Exact excerpt: `$(8-1)! = 7! = 5040$.`
- Proposed correction: `8!/4 = 10080`.
- Audit: the checkpoint itself identifies that a square table has only four allowed rotations, not eight cyclic seat shifts. With eight distinct people, no nonidentity square rotation fixes a seating, so the number of orbits is (8!/4=10080). Applying the circular-table formula (7!) is the wrong symmetry quotient. The proposed correction is valid.
- Classification: **Genuine error with valid correction**.
- Why not verified: the bad chain (7!=5040) is numerically true in isolation, factorial/chained-equality parsing was unsupported, and the actual error is conceptual—using a group of size 8 instead of the square’s rotation group of size 4.
- Targeted SymPy potential: factorial support can confirm both numeric values but cannot establish which symmetry group applies. A conservative group-action/domain rule, not a basic SymPy improvement, would be needed for deterministic verification.

## Implications for verifier improvements

Targeted symbolic improvements would mostly reduce false positives rather than create verified errors. Useful conservative additions include:

1. Compare alleged and corrected expressions for mathematical equivalence before attempting truth classification. This would reject candidates 2, 7–12, 15, and 24.
2. Split fully numeric equality chains and evaluate exact decimal/rational arithmetic. This would reject 17, 20, and 21, and expose the wrong equality in 13.
3. Normalize function-like count symbols such as `n(P)` to atomic symbols when the checkpoint clearly defines them. With preceding-line comparison, this could expose the arithmetic failures in 5 and 6.
4. Normalize prime-marked variables such as (x') to safe symbols. This would reject 23.
5. Do not use generic SymPy to infer recursive definitions, geometry, or symmetry groups. Candidate 18 needs a recurrence-specific evaluator, while 25 needs explicit group-action reasoning.

Of the single genuine error/valid-correction pair, candidate 25 is not safely verifiable through a targeted SymPy parsing improvement alone. The best immediate gain from SymPy would be stronger rejection of false positives and deterministic exposure of malformed candidate pairs, not an artificial increase in verified-error counts.
