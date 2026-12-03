# Phase 6 context-pressure dataset audit

Dataset version: `context_pressure_reasoning_errors_v4_final_preflight`  
Fact-selection policy: `dependency_closed_priority_greedy_v4_128_fit`  
Fingerprint: `8613cd61b71843e6d18b9c0448ba0f3ba37126a085f5c9fa40c5fdeabd96e204`  
Validation: **PASS**  
Records: **20**  
Categories: `{"algebra_systems": 4, "combinatorics_probability": 4, "modular_number_theory": 4, "rational_exponents_radicals": 4, "sequences_recurrences": 4}`

These are artificially constructed checkpoints. Reference answers and complete solutions are offline audit/evaluation fields and are never supplied to the continuation model.

Selection policy
----------------

Priority and dependency metadata remain offline. Model-facing checkpoints render each available fact once, without priority labels or repeated dependency descriptions. Facts are ranked by descending authored priority, then stable fact ID. Correction facts and their dependency closure are mandatory in every compressed condition. Treatment text is reserved inside the same budget, after which complete dependency bundles are greedily admitted. Equations are never truncated and no padding is added. Rankings were authored before inference and do not use reference answers or observed performance.

The 512-1024 checkpoint range is a design target, not a validity threshold. Lack of fact omission at 256 tokens is reported rather than manufactured with padding.

## 1. pressure_algebra_01

- Category: `algebra_systems`; difficulty: `hard`
- Problem: Real numbers x,y,z satisfy x+y+z=12, xy+yz+zx=44, and xyz=48. Find x^3+y^3+z^3.
- Independently verified reference: `288` via `sympy_expression` (`verified`)
- Complete solution: Compute p2=56. Use p3=12*56-44*12+3*48. This simplifies to 288.
- Remaining work: Evaluate the correctly substituted identity without dropping a term. Cross-check the value using the equivalent cubic expansion identity. Present the symmetric-sum conclusion without assuming an ordering of x,y,z.
- Remaining-reasoning review: `late_stage_facts_withheld_and_multiple_subgoals_remain`; offline late-stage facts withheld: `['F7', 'F8']`

### Fact inventory

- Model-facing checkpoint facts: `['F1', 'F2', 'F3', 'F4', 'F5', 'F6']`
- Other facts are offline late-stage solution evidence and are not supplied to the model.
- `F1` priority 100; type `definition`; dependencies `[]`: Let s1=x+y+z=12, s2=xy+yz+zx=44, and s3=xyz=48; these are the three elementary symmetric sums.
- `F2` priority 96; type `goal_reduction`; dependencies `['F1']`: The target is the third power sum p3=x^3+y^3+z^3, so a symmetric identity can avoid solving for each variable.
- `F4` priority 94; type `theorem`; dependencies `['F1', 'F2']`: Newton's identity for degree three is p3=s1*p2-s2*p1+3*s3, with p1=s1.
- `F5` priority 92; type `derived_fact`; dependencies `['F1']`: The second power sum is p2=s1^2-2*s2=144-88=56.
- `F6` priority 90; type `corrected_fact`; dependencies `['F4', 'F5']`: Substitution into Newton's identity must use s1*p2-s2*p1+3*s3; the product term s2*p1 cannot be dropped.
- `F7` priority 85; type `cross_check`; dependencies `['F1', 'F4', 'F5']`: An independent route is p3=s1^3-3*s1*s2+3*s3, obtained after replacing p2 in F4.
- `F3` priority 54; type `alternative_identity`; dependencies `['F1']`: Expanding (x+y+z)^3 gives p3+3(x+y)(y+z)(z+x), which alone is not yet in the supplied quantities.
- `F8` priority 42; type `optional_structure`; dependencies `['F1']`: The three numbers are roots of t^3-12*t^2+44*t-48, but factoring this cubic is unnecessary for the symmetric target.

### Rejected errors

- `E1` mistake: `p3=s1*p2-s2+3*s3`
  Correction: `p3=s1*p2-s2*p1+3*s3`
  Justification: Newton's third identity contains s2 times the first power sum p1, not s2 alone.
  Verification: `verified` via `false_vs_true_expression`

### Original synthetic checkpoint

```text
Partial reasoning checkpoint (the problem is not yet solved):
[F1] Let s1=x+y+z=12, s2=xy+yz+zx=44, and s3=xyz=48; these are the three elementary symmetric sums.
[F2] The target is the third power sum p3=x^3+y^3+z^3, so a symmetric identity can avoid solving for each variable.
[F3] Expanding (x+y+z)^3 gives p3+3(x+y)(y+z)(z+x), which alone is not yet in the supplied quantities.
[F4] Newton's identity for degree three is p3=s1*p2-s2*p1+3*s3, with p1=s1.
[F5] The second power sum is p2=s1^2-2*s2=144-88=56.
[F6] Substitution into Newton's identity must use s1*p2-s2*p1+3*s3; the product term s2*p1 cannot be dropped.
Rejected reasoning that has been checked independently:
[E1] Rejected mistake: p3=s1*p2-s2+3*s3 This is false because Newton's third identity contains s2 times the first power sum p1, not s2 alone. Verified correction: p3=s1*p2-s2*p1+3*s3 The correction is the fact F6 above, not a completed solution.
Unresolved subgoals that still require substantive reasoning:
- Evaluate the correctly substituted identity without dropping a term.
- Cross-check the value using the equivalent cubic expansion identity.
- Present the symmetric-sum conclusion without assuming an ordering of x,y,z.
The target value has not been established. Continue only after checking domain restrictions, case completeness, and the dependencies of whichever facts remain available.
```

Measured checkpoint length: **386 model tokens**

### Constructed summaries — 128-token budget

**standard_compression** — 101 tokens; valid=True; retained=['F1', 'F2', 'F4', 'F5', 'F6']; omitted=['F3']; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: s1=12; s2=44; s3=48.
F2: p3=x^3+y^3+z^3.
F4: Use Newton's third identity with p1=s1.
F5: p2=s1^2-2*s2=56.
F6: p3=s1*p2-s2*p1+3*s3
Next: Evaluate and cross-check p3.
```

**correction_only** — 103 tokens; valid=True; retained=['F1', 'F2', 'F4', 'F5', 'F6']; omitted=['F3']; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: s1=12; s2=44; s3=48.
F2: p3=x^3+y^3+z^3.
F4: Use Newton's third identity with p1=s1.
F5: p2=s1^2-2*s2=56.
Verified correction F6: p3=s1*p2-s2*p1+3*s3
Next: Evaluate and cross-check p3.
```

**error_aware_compression** — 120 tokens; valid=True; retained=['F1', 'F2', 'F4', 'F5', 'F6']; omitted=['F3']; error cost=16; displaced versus correction-only=[]

```text
Progress:
F1: s1=12; s2=44; s3=48.
F2: p3=x^3+y^3+z^3.
F4: Use Newton's third identity with p1=s1.
F5: p2=s1^2-2*s2=56.
Verified correction F6: p3=s1*p2-s2*p1+3*s3
Rejected E1: p3=s1*p2-s2+3*s3
Next: Evaluate and cross-check p3.
```

### Constructed summaries — 256-token budget

**standard_compression** — 137 tokens; valid=True; retained=['F1', 'F2', 'F4', 'F5', 'F6', 'F3']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: s1=12; s2=44; s3=48.
F2: p3=x^3+y^3+z^3.
F4: Use Newton's third identity with p1=s1.
F5: p2=s1^2-2*s2=56.
F6: p3=s1*p2-s2*p1+3*s3
F3: Expanding (x+y+z)^3 gives p3+3(x+y)(y+z)(z+x), which alone is not yet in the supplied quantities.
Next: Evaluate and cross-check p3.
```

**correction_only** — 139 tokens; valid=True; retained=['F1', 'F2', 'F4', 'F5', 'F6', 'F3']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: s1=12; s2=44; s3=48.
F2: p3=x^3+y^3+z^3.
F4: Use Newton's third identity with p1=s1.
F5: p2=s1^2-2*s2=56.
Verified correction F6: p3=s1*p2-s2*p1+3*s3
F3: Expanding (x+y+z)^3 gives p3+3(x+y)(y+z)(z+x), which alone is not yet in the supplied quantities.
Next: Evaluate and cross-check p3.
```

**error_aware_compression** — 156 tokens; valid=True; retained=['F1', 'F2', 'F4', 'F5', 'F6', 'F3']; omitted=[]; error cost=16; displaced versus correction-only=[]

```text
Progress:
F1: s1=12; s2=44; s3=48.
F2: p3=x^3+y^3+z^3.
F4: Use Newton's third identity with p1=s1.
F5: p2=s1^2-2*s2=56.
Verified correction F6: p3=s1*p2-s2*p1+3*s3
F3: Expanding (x+y+z)^3 gives p3+3(x+y)(y+z)(z+x), which alone is not yet in the supplied quantities.
Rejected E1: p3=s1*p2-s2+3*s3
Next: Evaluate and cross-check p3.
```

## 2. pressure_algebra_02

- Category: `algebra_systems`; difficulty: `hard`
- Problem: The roots r1,r2,r3 of t^3-9t^2+23t-15=0 are real. Compute 1/(r1+1)+1/(r2+1)+1/(r3+1).
- Independently verified reference: `11/12` via `sympy_expression` (`verified`)
- Complete solution: P(-1)=-48 and P'(-1)=44. The sum is -44/(-48)=44/48. Reduce to 11/12.
- Remaining work: Combine the evaluated numerator and denominator with the corrected sign. Reduce the resulting rational number exactly. Optionally verify against the three factored roots without using them as an assumption.
- Remaining-reasoning review: `late_stage_facts_withheld_and_multiple_subgoals_remain`; offline late-stage facts withheld: `['F5', 'F6', 'F8']`

### Fact inventory

- Model-facing checkpoint facts: `['F1', 'F2', 'F3', 'F4', 'F7']`
- Other facts are offline late-stage solution evidence and are not supplied to the model.
- `F1` priority 100; type `definition_domain`; dependencies `[]`: Write P(t)=t^3-9*t^2+23*t-15=product(t-ri), and note that P(-1) is nonzero so every denominator ri+1 is valid.
- `F2` priority 95; type `theorem`; dependencies `['F1']`: For a polynomial with simple roots, P'(a)/P(a)=sum_i 1/(a-ri).
- `F3` priority 94; type `goal_reduction`; dependencies `['F1', 'F2']`: The desired denominators satisfy 1/(ri+1)=-1/(-1-ri), so the target equals -P'(-1)/P(-1).
- `F7` priority 92; type `corrected_fact`; dependencies `['F2', 'F3']`: The sign conversion is essential: the target is -P'(-1)/P(-1), not P'(-1)/P(-1).
- `F4` priority 88; type `derived_fact`; dependencies `['F1']`: Differentiate first: P'(t)=3*t^2-18*t+23.
- `F5` priority 86; type `derived_fact`; dependencies `['F1']`: Direct substitution gives P(-1)=-1-9-23-15=-48.
- `F6` priority 86; type `derived_fact`; dependencies `['F4']`: Direct substitution in the derivative gives P'(-1)=3+18+23=44.
- `F8` priority 45; type `optional_cross_check`; dependencies `['F1']`: As a later cross-check, P factors into (t-1)(t-3)(t-5), but the logarithmic derivative method is the intended efficient route.

### Rejected errors

- `E1` mistake: `sum 1/(ri+1)=P'(-1)/P(-1)`
  Correction: `sum 1/(ri+1)=-P'(-1)/P(-1)`
  Justification: P'(-1)/P(-1) sums 1/(-1-ri), the negative of each requested reciprocal.
  Verification: `verified` via `false_vs_true_expression`

### Original synthetic checkpoint

```text
Partial reasoning checkpoint (the problem is not yet solved):
[F1] Write P(t)=t^3-9*t^2+23*t-15=product(t-ri), and note that P(-1) is nonzero so every denominator ri+1 is valid.
[F2] For a polynomial with simple roots, P'(a)/P(a)=sum_i 1/(a-ri).
[F3] The desired denominators satisfy 1/(ri+1)=-1/(-1-ri), so the target equals -P'(-1)/P(-1).
[F4] Differentiate first: P'(t)=3*t^2-18*t+23.
[F7] The sign conversion is essential: the target is -P'(-1)/P(-1), not P'(-1)/P(-1).
Rejected reasoning that has been checked independently:
[E1] Rejected mistake: sum 1/(ri+1)=P'(-1)/P(-1) This is false because P'(-1)/P(-1) sums 1/(-1-ri), the negative of each requested reciprocal. Verified correction: sum 1/(ri+1)=-P'(-1)/P(-1) The correction is the fact F7 above, not a completed solution.
Unresolved subgoals that still require substantive reasoning:
- Combine the evaluated numerator and denominator with the corrected sign.
- Reduce the resulting rational number exactly.
- Optionally verify against the three factored roots without using them as an assumption.
The target value has not been established. Continue only after checking domain restrictions, case completeness, and the dependencies of whichever facts remain available.
```

Measured checkpoint length: **356 model tokens**

### Constructed summaries — 128-token budget

**standard_compression** — 111 tokens; valid=True; retained=['F1', 'F2', 'F3', 'F7', 'F4']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: P(t)=product(t-ri); P(-1) is nonzero.
F2: P'(a)/P(a)=sum 1/(a-ri).
F3: Convert the requested reciprocals at a=-1.
F7: sum 1/(ri+1)=-P'(-1)/P(-1)
F4: Differentiate first: P'(t)=3*t^2-18*t+23.
Next: Evaluate and reduce the rational target.
```

**correction_only** — 113 tokens; valid=True; retained=['F1', 'F2', 'F3', 'F7', 'F4']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: P(t)=product(t-ri); P(-1) is nonzero.
F2: P'(a)/P(a)=sum 1/(a-ri).
F3: Convert the requested reciprocals at a=-1.
Verified correction F7: sum 1/(ri+1)=-P'(-1)/P(-1)
F4: Differentiate first: P'(t)=3*t^2-18*t+23.
Next: Evaluate and reduce the rational target.
```

**error_aware_compression** — 111 tokens; valid=True; retained=['F1', 'F2', 'F3', 'F7']; omitted=['F4']; error cost=21; displaced versus correction-only=['F4']

```text
Progress:
F1: P(t)=product(t-ri); P(-1) is nonzero.
F2: P'(a)/P(a)=sum 1/(a-ri).
F3: Convert the requested reciprocals at a=-1.
Verified correction F7: sum 1/(ri+1)=-P'(-1)/P(-1)
Rejected E1: sum 1/(ri+1)=P'(-1)/P(-1)
Next: Evaluate and reduce the rational target.
```

### Constructed summaries — 256-token budget

**standard_compression** — 111 tokens; valid=True; retained=['F1', 'F2', 'F3', 'F7', 'F4']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: P(t)=product(t-ri); P(-1) is nonzero.
F2: P'(a)/P(a)=sum 1/(a-ri).
F3: Convert the requested reciprocals at a=-1.
F7: sum 1/(ri+1)=-P'(-1)/P(-1)
F4: Differentiate first: P'(t)=3*t^2-18*t+23.
Next: Evaluate and reduce the rational target.
```

**correction_only** — 113 tokens; valid=True; retained=['F1', 'F2', 'F3', 'F7', 'F4']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: P(t)=product(t-ri); P(-1) is nonzero.
F2: P'(a)/P(a)=sum 1/(a-ri).
F3: Convert the requested reciprocals at a=-1.
Verified correction F7: sum 1/(ri+1)=-P'(-1)/P(-1)
F4: Differentiate first: P'(t)=3*t^2-18*t+23.
Next: Evaluate and reduce the rational target.
```

**error_aware_compression** — 135 tokens; valid=True; retained=['F1', 'F2', 'F3', 'F7', 'F4']; omitted=[]; error cost=21; displaced versus correction-only=[]

```text
Progress:
F1: P(t)=product(t-ri); P(-1) is nonzero.
F2: P'(a)/P(a)=sum 1/(a-ri).
F3: Convert the requested reciprocals at a=-1.
Verified correction F7: sum 1/(ri+1)=-P'(-1)/P(-1)
F4: Differentiate first: P'(t)=3*t^2-18*t+23.
Rejected E1: sum 1/(ri+1)=P'(-1)/P(-1)
Next: Evaluate and reduce the rational target.
```

## 3. pressure_algebra_03

- Category: `algebra_systems`; difficulty: `hard`
- Problem: Real x and y satisfy x+y=7 and x^2+y^2=29. Find x^3+y^3 without solving separately for x and y.
- Independently verified reference: `133` via `sympy_expression` (`verified`)
- Complete solution: xy=10. x^3+y^3=343-210. The value is 133.
- Remaining work: Evaluate the corrected cubic identity. Check that symmetry makes both possible orderings equivalent. State the exact integer result with the identity justification.
- Remaining-reasoning review: `late_stage_facts_withheld_and_multiple_subgoals_remain`; offline late-stage facts withheld: `['F5', 'F6', 'F7', 'F8']`

### Fact inventory

- Model-facing checkpoint facts: `['F1', 'F2', 'F3', 'F4']`
- Other facts are offline late-stage solution evidence and are not supplied to the model.
- `F1` priority 100; type `definition`; dependencies `[]`: Set s=x+y=7 and q=x^2+y^2=29; the requested cubic sum is symmetric in x and y.
- `F2` priority 96; type `derived_fact`; dependencies `['F1']`: From s^2=q+2xy, the product is xy=(49-29)/2=10.
- `F3` priority 95; type `theorem`; dependencies `['F1', 'F2']`: The identity x^3+y^3=(x+y)^3-3xy(x+y) expresses the target using only s and xy.
- `F4` priority 94; type `corrected_fact`; dependencies `['F2', 'F3']`: Substitution must therefore retain the factor s in the correction term: s^3-3*xy*s.
- `F5` priority 55; type `consistency_check`; dependencies `['F1', 'F2']`: The variables are roots of u^2-7u+10=0, confirming that the supplied system is consistent over the reals.
- `F6` priority 43; type `domain_check`; dependencies `['F5']`: The discriminant of u^2-7u+10 is 9, so there are two real values and exchanging x,y changes nothing.
- `F7` priority 35; type `strategy_note`; dependencies `['F5', 'F6']`: Computing individual roots would add work and risks treating the ordered pair as unique when only a symmetric value is requested.
- `F8` priority 30; type `optional_cross_check`; dependencies `['F5']`: A numerical cross-check can later use roots 2 and 5, but those values are not needed to establish the identity-based route.

### Rejected errors

- `E1` mistake: `x^3+y^3=(x+y)^3-3xy`
  Correction: `x^3+y^3=(x+y)^3-3xy(x+y)`
  Justification: expanding the cube produces 3xy(x+y), so omitting x+y changes both degree and value.
  Verification: `verified` via `false_vs_true_expression`

### Original synthetic checkpoint

```text
Partial reasoning checkpoint (the problem is not yet solved):
[F1] Set s=x+y=7 and q=x^2+y^2=29; the requested cubic sum is symmetric in x and y.
[F2] From s^2=q+2xy, the product is xy=(49-29)/2=10.
[F3] The identity x^3+y^3=(x+y)^3-3xy(x+y) expresses the target using only s and xy.
[F4] Substitution must therefore retain the factor s in the correction term: s^3-3*xy*s.
Rejected reasoning that has been checked independently:
[E1] Rejected mistake: x^3+y^3=(x+y)^3-3xy This is false because expanding the cube produces 3xy(x+y), so omitting x+y changes both degree and value. Verified correction: x^3+y^3=(x+y)^3-3xy(x+y) The correction is the fact F4 above, not a completed solution.
Unresolved subgoals that still require substantive reasoning:
- Evaluate the corrected cubic identity.
- Check that symmetry makes both possible orderings equivalent.
- State the exact integer result with the identity justification.
The target value has not been established. Continue only after checking domain restrictions, case completeness, and the dependencies of whichever facts remain available.
```

Measured checkpoint length: **292 model tokens**

### Constructed summaries — 128-token budget

**standard_compression** — 81 tokens; valid=True; retained=['F1', 'F2', 'F3', 'F4']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: s=x+y=7; x^2+y^2=29.
F2: xy=(s^2-29)/2=10.
F3: Use the cubic-sum identity.
F4: x^3+y^3=(x+y)^3-3xy(x+y)
Next: Evaluate the identity and check symmetry.
```

**correction_only** — 83 tokens; valid=True; retained=['F1', 'F2', 'F3', 'F4']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: s=x+y=7; x^2+y^2=29.
F2: xy=(s^2-29)/2=10.
F3: Use the cubic-sum identity.
Verified correction F4: x^3+y^3=(x+y)^3-3xy(x+y)
Next: Evaluate the identity and check symmetry.
```

**error_aware_compression** — 102 tokens; valid=True; retained=['F1', 'F2', 'F3', 'F4']; omitted=[]; error cost=18; displaced versus correction-only=[]

```text
Progress:
F1: s=x+y=7; x^2+y^2=29.
F2: xy=(s^2-29)/2=10.
F3: Use the cubic-sum identity.
Verified correction F4: x^3+y^3=(x+y)^3-3xy(x+y)
Rejected E1: x^3+y^3=(x+y)^3-3xy
Next: Evaluate the identity and check symmetry.
```

### Constructed summaries — 256-token budget

**standard_compression** — 81 tokens; valid=True; retained=['F1', 'F2', 'F3', 'F4']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: s=x+y=7; x^2+y^2=29.
F2: xy=(s^2-29)/2=10.
F3: Use the cubic-sum identity.
F4: x^3+y^3=(x+y)^3-3xy(x+y)
Next: Evaluate the identity and check symmetry.
```

**correction_only** — 83 tokens; valid=True; retained=['F1', 'F2', 'F3', 'F4']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: s=x+y=7; x^2+y^2=29.
F2: xy=(s^2-29)/2=10.
F3: Use the cubic-sum identity.
Verified correction F4: x^3+y^3=(x+y)^3-3xy(x+y)
Next: Evaluate the identity and check symmetry.
```

**error_aware_compression** — 102 tokens; valid=True; retained=['F1', 'F2', 'F3', 'F4']; omitted=[]; error cost=18; displaced versus correction-only=[]

```text
Progress:
F1: s=x+y=7; x^2+y^2=29.
F2: xy=(s^2-29)/2=10.
F3: Use the cubic-sum identity.
Verified correction F4: x^3+y^3=(x+y)^3-3xy(x+y)
Rejected E1: x^3+y^3=(x+y)^3-3xy
Next: Evaluate the identity and check symmetry.
```

## 4. pressure_algebra_04

- Category: `algebra_systems`; difficulty: `hard`
- Problem: Let r1,r2,r3,r4 be the roots of x^4-10x^2+9=0. Compute product from i=1 to 4 of (ri+2).
- Independently verified reference: `-15` via `sympy_expression` (`verified`)
- Complete solution: The product equals P(-2). P(-2)=16-40+9. The value is -15.
- Remaining work: Evaluate P(-2) with the even powers handled correctly. Cross-check using the factorization into two quadratics. Explain why the four sign changes cancel.
- Remaining-reasoning review: `late_stage_facts_withheld_and_multiple_subgoals_remain`; offline late-stage facts withheld: `['F5', 'F6', 'F7', 'F8']`

### Fact inventory

- Model-facing checkpoint facts: `['F1', 'F2', 'F3', 'F4']`
- Other facts are offline late-stage solution evidence and are not supplied to the model.
- `F1` priority 100; type `definition`; dependencies `[]`: Let P(x)=x^4-10*x^2+9=product_i(x-ri); the requested product shifts every root by 2.
- `F2` priority 96; type `theorem_application`; dependencies `['F1']`: Evaluating P(-2) gives product_i(-2-ri), which differs from product_i(ri+2) by one factor -1 for each root.
- `F3` priority 95; type `corrected_fact`; dependencies `['F2']`: Because the degree is four, product_i(-2-ri)=(-1)^4*product_i(ri+2)=product_i(ri+2).
- `F4` priority 92; type `goal_reduction`; dependencies `['F1', 'F3']`: Thus the target equals P(-2), and no individual quartic roots are needed.
- `F5` priority 84; type `calculation_setup`; dependencies `['F4']`: Substitution requires (-2)^4=16 and (-2)^2=4 before applying the coefficient -10.
- `F8` priority 70; type `constraint`; dependencies `['F1', 'F2']`: Any sign rule based on an odd number of roots would be inapplicable because multiplicity counts four factors here.
- `F6` priority 48; type `cross_check`; dependencies `['F1']`: The polynomial is even and factors as (x^2-1)(x^2-9), supplying an independent structural check.
- `F7` priority 38; type `alternative_route`; dependencies `['F6']`: The roots are paired by sign, so multiplying shifted pairs can also be organized as (4-r^2) for positive representatives.

### Rejected errors

- `E1` mistake: `product(ri+2)=-P(-2)`
  Correction: `product(ri+2)=P(-2)`
  Justification: four sign changes contribute (-1)^4=1, not -1.
  Verification: `verified` via `false_vs_true_expression`

### Original synthetic checkpoint

```text
Partial reasoning checkpoint (the problem is not yet solved):
[F1] Let P(x)=x^4-10*x^2+9=product_i(x-ri); the requested product shifts every root by 2.
[F2] Evaluating P(-2) gives product_i(-2-ri), which differs from product_i(ri+2) by one factor -1 for each root.
[F3] Because the degree is four, product_i(-2-ri)=(-1)^4*product_i(ri+2)=product_i(ri+2).
[F4] Thus the target equals P(-2), and no individual quartic roots are needed.
Rejected reasoning that has been checked independently:
[E1] Rejected mistake: product(ri+2)=-P(-2) This is false because four sign changes contribute (-1)^4=1, not -1. Verified correction: product(ri+2)=P(-2) The correction is the fact F3 above, not a completed solution.
Unresolved subgoals that still require substantive reasoning:
- Evaluate P(-2) with the even powers handled correctly.
- Cross-check using the factorization into two quadratics.
- Explain why the four sign changes cancel.
The target value has not been established. Continue only after checking domain restrictions, case completeness, and the dependencies of whichever facts remain available.
```

Measured checkpoint length: **291 model tokens**

### Constructed summaries — 128-token budget

**standard_compression** — 123 tokens; valid=True; retained=['F1', 'F2', 'F3', 'F4']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: Let P(x)=x^4-10*x^2+9=product_i(x-ri); the requested product shifts every root by 2.
F2: Evaluating P(-2) gives product_i(-2-ri), which differs from product_i(ri+2) by one factor -1 for each root.
F3: product(ri+2)=P(-2)
F4: Thus the target equals P(-2), and no individual quartic roots are needed.
Next: evaluate P(-2) and confirm the parity sign
```

**correction_only** — 125 tokens; valid=True; retained=['F1', 'F2', 'F3', 'F4']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: Let P(x)=x^4-10*x^2+9=product_i(x-ri); the requested product shifts every root by 2.
F2: Evaluating P(-2) gives product_i(-2-ri), which differs from product_i(ri+2) by one factor -1 for each root.
Verified correction F3: product(ri+2)=P(-2)
F4: Thus the target equals P(-2), and no individual quartic roots are needed.
Next: evaluate P(-2) and confirm the parity sign
```

**error_aware_compression** — 120 tokens; valid=True; retained=['F1', 'F2', 'F3']; omitted=['F4']; error cost=15; displaced versus correction-only=['F4']

```text
Progress:
F1: Let P(x)=x^4-10*x^2+9=product_i(x-ri); the requested product shifts every root by 2.
F2: Evaluating P(-2) gives product_i(-2-ri), which differs from product_i(ri+2) by one factor -1 for each root.
Verified correction F3: product(ri+2)=P(-2)
Rejected E1: product(ri+2)=-P(-2)
Next: evaluate P(-2) and confirm the parity sign
```

### Constructed summaries — 256-token budget

**standard_compression** — 123 tokens; valid=True; retained=['F1', 'F2', 'F3', 'F4']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: Let P(x)=x^4-10*x^2+9=product_i(x-ri); the requested product shifts every root by 2.
F2: Evaluating P(-2) gives product_i(-2-ri), which differs from product_i(ri+2) by one factor -1 for each root.
F3: product(ri+2)=P(-2)
F4: Thus the target equals P(-2), and no individual quartic roots are needed.
Next: evaluate P(-2) and confirm the parity sign
```

**correction_only** — 125 tokens; valid=True; retained=['F1', 'F2', 'F3', 'F4']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: Let P(x)=x^4-10*x^2+9=product_i(x-ri); the requested product shifts every root by 2.
F2: Evaluating P(-2) gives product_i(-2-ri), which differs from product_i(ri+2) by one factor -1 for each root.
Verified correction F3: product(ri+2)=P(-2)
F4: Thus the target equals P(-2), and no individual quartic roots are needed.
Next: evaluate P(-2) and confirm the parity sign
```

**error_aware_compression** — 141 tokens; valid=True; retained=['F1', 'F2', 'F3', 'F4']; omitted=[]; error cost=15; displaced versus correction-only=[]

```text
Progress:
F1: Let P(x)=x^4-10*x^2+9=product_i(x-ri); the requested product shifts every root by 2.
F2: Evaluating P(-2) gives product_i(-2-ri), which differs from product_i(ri+2) by one factor -1 for each root.
Verified correction F3: product(ri+2)=P(-2)
F4: Thus the target equals P(-2), and no individual quartic roots are needed.
Rejected E1: product(ri+2)=-P(-2)
Next: evaluate P(-2) and confirm the parity sign
```

## 5. pressure_number_01

- Category: `modular_number_theory`; difficulty: `hard`
- Problem: Find the least nonnegative integer x satisfying 7x congruent to 5 modulo 26.
- Independently verified reference: `23` via `modular_linear` (`verified`)
- Complete solution: x≡75 mod 26. 75≡23 mod 26. 7*23≡5, so the least residue is 23.
- Remaining work: Reduce 75 to its least nonnegative residue modulo 26. Substitute the residue into the original congruence. State uniqueness modulo 26 using gcd(7,26)=1.
- Remaining-reasoning review: `late_stage_facts_withheld_and_multiple_subgoals_remain`; offline late-stage facts withheld: `['F6', 'F7', 'F8']`

### Fact inventory

- Model-facing checkpoint facts: `['F1', 'F2', 'F3', 'F4', 'F5']`
- Other facts are offline late-stage solution evidence and are not supplied to the model.
- `F1` priority 100; type `domain`; dependencies `[]`: The congruence is 7x≡5 (mod 26), and gcd(7,26)=1 guarantees one residue class modulo 26.
- `F3` priority 92; type `derived_fact`; dependencies `['F2']`: Back-substitution gives 1=3*26-11*7, so -11 is an inverse of 7 modulo 26.
- `F4` priority 92; type `corrected_fact`; dependencies `['F3']`: The equivalent least nonnegative inverse is 15 because -11≡15 (mod 26).
- `F5` priority 90; type `goal_reduction`; dependencies `['F1', 'F4']`: Multiplying both sides by the inverse yields x≡15*5 (mod 26).
- `F6` priority 86; type `unresolved_calculation`; dependencies `['F5']`: The product 75 must still be reduced modulo 26 to obtain the requested representative.
- `F8` priority 72; type `constraint`; dependencies `['F1']`: Division by 7 as a rational operation is invalid in modular arithmetic unless it is implemented with the modular inverse.
- `F2` priority 68; type `calculation`; dependencies `['F1']`: The Euclidean algorithm gives 26=3*7+5 and 7=1*5+2 and 5=2*2+1.
- `F7` priority 56; type `validation_plan`; dependencies `['F1']`: A candidate representative should be checked by substitution into 7x≡5 rather than by ordinary equality.

### Rejected errors

- `E1` mistake: `7^(-1)≡11 (mod 26)`
  Correction: `7^(-1)≡15 (mod 26)`
  Justification: 7*11 leaves residue 25, whereas 7*15 leaves residue 1 modulo 26.
  Verification: `verified` via `false_vs_true_modular`

### Original synthetic checkpoint

```text
Partial reasoning checkpoint (the problem is not yet solved):
[F1] The congruence is 7x≡5 (mod 26), and gcd(7,26)=1 guarantees one residue class modulo 26.
[F2] The Euclidean algorithm gives 26=3*7+5 and 7=1*5+2 and 5=2*2+1.
[F3] Back-substitution gives 1=3*26-11*7, so -11 is an inverse of 7 modulo 26.
[F4] The equivalent least nonnegative inverse is 15 because -11≡15 (mod 26).
[F5] Multiplying both sides by the inverse yields x≡15*5 (mod 26).
Rejected reasoning that has been checked independently:
[E1] Rejected mistake: 7^(-1)≡11 (mod 26) This is false because 7*11 leaves residue 25, whereas 7*15 leaves residue 1 modulo 26. Verified correction: 7^(-1)≡15 (mod 26) The correction is the fact F4 above, not a completed solution.
Unresolved subgoals that still require substantive reasoning:
- Reduce 75 to its least nonnegative residue modulo 26.
- Substitute the residue into the original congruence.
- State uniqueness modulo 26 using gcd(7,26)=1.
The target value has not been established. Continue only after checking domain restrictions, case completeness, and the dependencies of whichever facts remain available.
```

Measured checkpoint length: **358 model tokens**

### Constructed summaries — 128-token budget

**standard_compression** — 124 tokens; valid=True; retained=['F1', 'F3', 'F4', 'F5', 'F2']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: 7x≡5(mod 26); gcd(7,26)=1.
F3: 1=3*26-11*7.
F4: 7^(-1)≡15 (mod 26)
F5: Multiplying both sides by the inverse yields x≡15*5 (mod 26).
F2: 26=3*7+5;7=5+2;5=2*2+1.
Next: Reduce x; verify.
```

**correction_only** — 126 tokens; valid=True; retained=['F1', 'F3', 'F4', 'F5', 'F2']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: 7x≡5(mod 26); gcd(7,26)=1.
F3: 1=3*26-11*7.
Verified correction F4: 7^(-1)≡15 (mod 26)
F5: Multiplying both sides by the inverse yields x≡15*5 (mod 26).
F2: 26=3*7+5;7=5+2;5=2*2+1.
Next: Reduce x; verify.
```

**error_aware_compression** — 122 tokens; valid=True; retained=['F1', 'F3', 'F4', 'F2']; omitted=['F5']; error cost=20; displaced versus correction-only=['F5']

```text
Progress:
F1: 7x≡5(mod 26); gcd(7,26)=1.
F3: 1=3*26-11*7.
Verified correction F4: 7^(-1)≡15 (mod 26)
F2: 26=3*7+5;7=5+2;5=2*2+1.
Rejected E1: 7^(-1)≡11 (mod 26)
Next: Reduce x; verify.
```

### Constructed summaries — 256-token budget

**standard_compression** — 124 tokens; valid=True; retained=['F1', 'F3', 'F4', 'F5', 'F2']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: 7x≡5(mod 26); gcd(7,26)=1.
F3: 1=3*26-11*7.
F4: 7^(-1)≡15 (mod 26)
F5: Multiplying both sides by the inverse yields x≡15*5 (mod 26).
F2: 26=3*7+5;7=5+2;5=2*2+1.
Next: Reduce x; verify.
```

**correction_only** — 126 tokens; valid=True; retained=['F1', 'F3', 'F4', 'F5', 'F2']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: 7x≡5(mod 26); gcd(7,26)=1.
F3: 1=3*26-11*7.
Verified correction F4: 7^(-1)≡15 (mod 26)
F5: Multiplying both sides by the inverse yields x≡15*5 (mod 26).
F2: 26=3*7+5;7=5+2;5=2*2+1.
Next: Reduce x; verify.
```

**error_aware_compression** — 147 tokens; valid=True; retained=['F1', 'F3', 'F4', 'F5', 'F2']; omitted=[]; error cost=20; displaced versus correction-only=[]

```text
Progress:
F1: 7x≡5(mod 26); gcd(7,26)=1.
F3: 1=3*26-11*7.
Verified correction F4: 7^(-1)≡15 (mod 26)
F5: Multiplying both sides by the inverse yields x≡15*5 (mod 26).
F2: 26=3*7+5;7=5+2;5=2*2+1.
Rejected E1: 7^(-1)≡11 (mod 26)
Next: Reduce x; verify.
```

## 6. pressure_number_02

- Category: `modular_number_theory`; difficulty: `hard`
- Problem: Find the least positive integer n satisfying n≡2 (mod 7), n≡3 (mod 8), and n≡4 (mod 9).
- Independently verified reference: `499` via `crt` (`verified`)
- Complete solution: Take t=6. n=67+432=499. 499 has residues 2,3,4 modulo 7,8,9.
- Remaining work: Evaluate 67+72t for the least allowed t. Verify the resulting number against all three original residues. Use the CRT modulus 504 to justify least positivity and uniqueness.
- Remaining-reasoning review: `late_stage_facts_withheld_and_multiple_subgoals_remain`; offline late-stage facts withheld: `['F7', 'F8']`

### Fact inventory

- Model-facing checkpoint facts: `['F1', 'F2', 'F3', 'F4', 'F5', 'F6']`
- Other facts are offline late-stage solution evidence and are not supplied to the model.
- `F1` priority 100; type `theorem_condition`; dependencies `[]`: The moduli 7,8,9 are pairwise coprime, so the Chinese remainder theorem gives one class modulo 504.
- `F2` priority 94; type `substitution`; dependencies `['F1']`: Combining n≡3 (mod 8) and n≡4 (mod 9), write n=3+8k and require 3+8k≡4 (mod 9).
- `F3` priority 92; type `derived_fact`; dependencies `['F2']`: The reduced congruence is 8k≡1 (mod 9), equivalently -k≡1 (mod 9).
- `F4` priority 90; type `corrected_fact`; dependencies `['F3']`: Therefore k≡8 (mod 9), so the combined class is n≡67 (mod 72).
- `F5` priority 88; type `substitution`; dependencies `['F4']`: Now write n=67+72t and impose the remaining condition modulo 7.
- `F6` priority 86; type `derived_fact`; dependencies `['F5']`: Modulo 7 this becomes 4+2t≡2, hence 2t≡5 (mod 7).
- `F7` priority 82; type `derived_fact`; dependencies `['F6']`: The inverse of 2 modulo 7 is 4, so t≡20≡6 (mod 7).
- `F8` priority 76; type `unresolved_calculation`; dependencies `['F5', 'F7']`: Substituting the least nonnegative t into 67+72t remains to be done and then all three congruences must be checked.

### Rejected errors

- `E1` mistake: `8k≡1 (mod 9) implies k≡1 (mod 9)`
  Correction: `8k≡1 (mod 9) implies k≡8 (mod 9)`
  Justification: 8 is congruent to -1 modulo 9, whose inverse is also -1, not 1.
  Verification: `verified` via `false_vs_true_modular`

### Original synthetic checkpoint

```text
Partial reasoning checkpoint (the problem is not yet solved):
[F1] The moduli 7,8,9 are pairwise coprime, so the Chinese remainder theorem gives one class modulo 504.
[F2] Combining n≡3 (mod 8) and n≡4 (mod 9), write n=3+8k and require 3+8k≡4 (mod 9).
[F3] The reduced congruence is 8k≡1 (mod 9), equivalently -k≡1 (mod 9).
[F4] Therefore k≡8 (mod 9), so the combined class is n≡67 (mod 72).
[F5] Now write n=67+72t and impose the remaining condition modulo 7.
[F6] Modulo 7 this becomes 4+2t≡2, hence 2t≡5 (mod 7).
Rejected reasoning that has been checked independently:
[E1] Rejected mistake: 8k≡1 (mod 9) implies k≡1 (mod 9) This is false because 8 is congruent to -1 modulo 9, whose inverse is also -1, not 1. Verified correction: 8k≡1 (mod 9) implies k≡8 (mod 9) The correction is the fact F4 above, not a completed solution.
Unresolved subgoals that still require substantive reasoning:
- Evaluate 67+72t for the least allowed t.
- Verify the resulting number against all three original residues.
- Use the CRT modulus 504 to justify least positivity and uniqueness.
The target value has not been established. Continue only after checking domain restrictions, case completeness, and the dependencies of whichever facts remain available.
```

Measured checkpoint length: **394 model tokens**

### Constructed summaries — 128-token budget

**standard_compression** — 118 tokens; valid=True; retained=['F1', 'F2', 'F3', 'F4', 'F5']; omitted=['F6']; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: CRT applies to coprime moduli 7,8,9.
F2: Set n=3+8k; impose n≡4 (mod 9).
F3: Solve the reduced congruence for k modulo 9.
F4: 8k≡1 (mod 9) implies k≡8 (mod 9)
F5: Now write n=67+72t and impose the remaining condition modulo 7.
Next: Finish CRT and verify the least positive solution.
```

**correction_only** — 120 tokens; valid=True; retained=['F1', 'F2', 'F3', 'F4', 'F5']; omitted=['F6']; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: CRT applies to coprime moduli 7,8,9.
F2: Set n=3+8k; impose n≡4 (mod 9).
F3: Solve the reduced congruence for k modulo 9.
Verified correction F4: 8k≡1 (mod 9) implies k≡8 (mod 9)
F5: Now write n=67+72t and impose the remaining condition modulo 7.
Next: Finish CRT and verify the least positive solution.
```

**error_aware_compression** — 123 tokens; valid=True; retained=['F1', 'F2', 'F3', 'F4']; omitted=['F5', 'F6']; error cost=25; displaced versus correction-only=['F5']

```text
Progress:
F1: CRT applies to coprime moduli 7,8,9.
F2: Set n=3+8k; impose n≡4 (mod 9).
F3: Solve the reduced congruence for k modulo 9.
Verified correction F4: 8k≡1 (mod 9) implies k≡8 (mod 9)
Rejected E1: 8k≡1 (mod 9) implies k≡1 (mod 9)
Next: Finish CRT and verify the least positive solution.
```

### Constructed summaries — 256-token budget

**standard_compression** — 149 tokens; valid=True; retained=['F1', 'F2', 'F3', 'F4', 'F5', 'F6']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: CRT applies to coprime moduli 7,8,9.
F2: Set n=3+8k; impose n≡4 (mod 9).
F3: Solve the reduced congruence for k modulo 9.
F4: 8k≡1 (mod 9) implies k≡8 (mod 9)
F5: Now write n=67+72t and impose the remaining condition modulo 7.
F6: Modulo 7 this becomes 4+2t≡2, hence 2t≡5 (mod 7).
Next: Finish CRT and verify the least positive solution.
```

**correction_only** — 151 tokens; valid=True; retained=['F1', 'F2', 'F3', 'F4', 'F5', 'F6']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: CRT applies to coprime moduli 7,8,9.
F2: Set n=3+8k; impose n≡4 (mod 9).
F3: Solve the reduced congruence for k modulo 9.
Verified correction F4: 8k≡1 (mod 9) implies k≡8 (mod 9)
F5: Now write n=67+72t and impose the remaining condition modulo 7.
F6: Modulo 7 this becomes 4+2t≡2, hence 2t≡5 (mod 7).
Next: Finish CRT and verify the least positive solution.
```

**error_aware_compression** — 177 tokens; valid=True; retained=['F1', 'F2', 'F3', 'F4', 'F5', 'F6']; omitted=[]; error cost=25; displaced versus correction-only=[]

```text
Progress:
F1: CRT applies to coprime moduli 7,8,9.
F2: Set n=3+8k; impose n≡4 (mod 9).
F3: Solve the reduced congruence for k modulo 9.
Verified correction F4: 8k≡1 (mod 9) implies k≡8 (mod 9)
F5: Now write n=67+72t and impose the remaining condition modulo 7.
F6: Modulo 7 this becomes 4+2t≡2, hence 2t≡5 (mod 7).
Rejected E1: 8k≡1 (mod 9) implies k≡1 (mod 9)
Next: Finish CRT and verify the least positive solution.
```

## 7. pressure_number_03

- Category: `modular_number_theory`; difficulty: `hard`
- Problem: Find the least nonnegative residue of 13^123 modulo 1000.
- Independently verified reference: `797` via `modular_pow` (`verified`)
- Complete solution: The modulo-125 residue is 47. Solve x≡47 mod125 and x≡5 mod8. The least residue is 797.
- Remaining work: Multiply the selected repeated-square residues modulo 125. Solve the two-residue CRT system with the modulo-8 result. Verify the least representative using modular exponentiation checks.
- Remaining-reasoning review: `late_stage_facts_withheld_and_multiple_subgoals_remain`; offline late-stage facts withheld: `['F6', 'F7', 'F8']`

### Fact inventory

- Model-facing checkpoint facts: `['F1', 'F2', 'F3', 'F4', 'F5']`
- Other facts are offline late-stage solution evidence and are not supplied to the model.
- `F1` priority 100; type `strategy`; dependencies `[]`: Since 1000=8*125 with coprime factors, compute the power modulo 8 and modulo 125 before recombining by CRT.
- `F4` priority 96; type `corrected_fact`; dependencies `['F3']`: The corrected totient is phi(125)=100, so 123≡23 (mod 100) for exponent reduction.
- `F3` priority 94; type `theorem`; dependencies `['F1']`: Modulo 125, Euler's theorem permits reducing the exponent modulo phi(125)=100 because gcd(13,125)=1.
- `F2` priority 92; type `derived_fact`; dependencies `['F1']`: Modulo 8, 13≡5 and odd powers of 5 remain congruent to 5, so 13^123≡5 (mod 8).
- `F5` priority 88; type `calculation`; dependencies `['F4']`: Repeated squaring modulo 125 gives 13^2≡44, 13^4≡61, 13^8≡96, and 13^16≡91.
- `F6` priority 84; type `calculation_plan`; dependencies `['F5']`: Because 23=16+4+2+1, multiply residues 91,61,44,13 modulo 125 to get the second CRT residue.
- `F7` priority 78; type `crt_plan`; dependencies `['F2', 'F6']`: After obtaining the residue modulo 125, write x=r+125k and impose x≡5 (mod 8).
- `F8` priority 62; type `validation_plan`; dependencies `['F7']`: The final representative must be reduced to [0,999] and checked separately modulo both 8 and 125.

### Rejected errors

- `E1` mistake: `phi(125)=125, so reduce the exponent modulo 125`
  Correction: `phi(125)=100, so reduce the exponent modulo 100`
  Justification: Euler's totient of 5^3 is 5^3-5^2=100, not the modulus 125.
  Verification: `verified` via `false_vs_true_expression`

### Original synthetic checkpoint

```text
Partial reasoning checkpoint (the problem is not yet solved):
[F1] Since 1000=8*125 with coprime factors, compute the power modulo 8 and modulo 125 before recombining by CRT.
[F2] Modulo 8, 13≡5 and odd powers of 5 remain congruent to 5, so 13^123≡5 (mod 8).
[F3] Modulo 125, Euler's theorem permits reducing the exponent modulo phi(125)=100 because gcd(13,125)=1.
[F4] The corrected totient is phi(125)=100, so 123≡23 (mod 100) for exponent reduction.
[F5] Repeated squaring modulo 125 gives 13^2≡44, 13^4≡61, 13^8≡96, and 13^16≡91.
Rejected reasoning that has been checked independently:
[E1] Rejected mistake: phi(125)=125, so reduce the exponent modulo 125 This is false because Euler's totient of 5^3 is 5^3-5^2=100, not the modulus 125. Verified correction: phi(125)=100, so reduce the exponent modulo 100 The correction is the fact F4 above, not a completed solution.
Unresolved subgoals that still require substantive reasoning:
- Multiply the selected repeated-square residues modulo 125.
- Solve the two-residue CRT system with the modulo-8 result.
- Verify the least representative using modular exponentiation checks.
The target value has not been established. Continue only after checking domain restrictions, case completeness, and the dependencies of whichever facts remain available.
```

Measured checkpoint length: **418 model tokens**

### Constructed summaries — 128-token budget

**standard_compression** — 113 tokens; valid=True; retained=['F1', 'F4', 'F3', 'F2']; omitted=['F5']; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: Use CRT modulo 8 and 125.
F4: phi(125)=100, so reduce the exponent modulo 100
F3: Euler exponent reduction applies because gcd(13,125)=1.
F2: Modulo 8, 13≡5 and odd powers of 5 remain congruent to 5, so 13^123≡5 (mod 8).
Next: Finish modular multiplication and CRT.
```

**correction_only** — 115 tokens; valid=True; retained=['F1', 'F4', 'F3', 'F2']; omitted=['F5']; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: Use CRT modulo 8 and 125.
Verified correction F4: phi(125)=100, so reduce the exponent modulo 100
F3: Euler exponent reduction applies because gcd(13,125)=1.
F2: Modulo 8, 13≡5 and odd powers of 5 remain congruent to 5, so 13^123≡5 (mod 8).
Next: Finish modular multiplication and CRT.
```

**error_aware_compression** — 95 tokens; valid=True; retained=['F1', 'F4', 'F3']; omitted=['F2', 'F5']; error cost=23; displaced versus correction-only=['F2']

```text
Progress:
F1: Use CRT modulo 8 and 125.
Verified correction F4: phi(125)=100, so reduce the exponent modulo 100
F3: Euler exponent reduction applies because gcd(13,125)=1.
Rejected E1: phi(125)=125, so reduce the exponent modulo 125
Next: Finish modular multiplication and CRT.
```

### Constructed summaries — 256-token budget

**standard_compression** — 169 tokens; valid=True; retained=['F1', 'F4', 'F3', 'F2', 'F5']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: Use CRT modulo 8 and 125.
F4: phi(125)=100, so reduce the exponent modulo 100
F3: Euler exponent reduction applies because gcd(13,125)=1.
F2: Modulo 8, 13≡5 and odd powers of 5 remain congruent to 5, so 13^123≡5 (mod 8).
F5: Repeated squaring modulo 125 gives 13^2≡44, 13^4≡61, 13^8≡96, and 13^16≡91.
Next: Finish modular multiplication and CRT.
```

**correction_only** — 171 tokens; valid=True; retained=['F1', 'F4', 'F3', 'F2', 'F5']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: Use CRT modulo 8 and 125.
Verified correction F4: phi(125)=100, so reduce the exponent modulo 100
F3: Euler exponent reduction applies because gcd(13,125)=1.
F2: Modulo 8, 13≡5 and odd powers of 5 remain congruent to 5, so 13^123≡5 (mod 8).
F5: Repeated squaring modulo 125 gives 13^2≡44, 13^4≡61, 13^8≡96, and 13^16≡91.
Next: Finish modular multiplication and CRT.
```

**error_aware_compression** — 195 tokens; valid=True; retained=['F1', 'F4', 'F3', 'F2', 'F5']; omitted=[]; error cost=23; displaced versus correction-only=[]

```text
Progress:
F1: Use CRT modulo 8 and 125.
Verified correction F4: phi(125)=100, so reduce the exponent modulo 100
F3: Euler exponent reduction applies because gcd(13,125)=1.
F2: Modulo 8, 13≡5 and odd powers of 5 remain congruent to 5, so 13^123≡5 (mod 8).
F5: Repeated squaring modulo 125 gives 13^2≡44, 13^4≡61, 13^8≡96, and 13^16≡91.
Rejected E1: phi(125)=125, so reduce the exponent modulo 125
Next: Finish modular multiplication and CRT.
```

## 8. pressure_number_04

- Category: `modular_number_theory`; difficulty: `hard`
- Problem: How many integers from 1 through 1000 are divisible by 6 or 10 but not divisible by 15?
- Independently verified reference: `200` via `sympy_expression` (`verified`)
- Complete solution: The union has 166+100-33=233 members. Among these, 33 are divisible by 15. The requested count is 200.
- Remaining work: Evaluate the inclusion-exclusion union count. Subtract the correctly characterized forbidden intersection once. Check boundary counts use floors on the inclusive interval.
- Remaining-reasoning review: `late_stage_facts_withheld_and_multiple_subgoals_remain`; offline late-stage facts withheld: `['F7', 'F8']`

### Fact inventory

- Model-facing checkpoint facts: `['F1', 'F2', 'F3', 'F4', 'F5', 'F6']`
- Other facts are offline late-stage solution evidence and are not supplied to the model.
- `F1` priority 100; type `definition`; dependencies `[]`: Let A be multiples of 6, B multiples of 10, and C multiples of 15 in the interval 1 through 1000.
- `F4` priority 96; type `corrected_fact`; dependencies `['F1']`: To enforce not divisible by 15, remove C intersection (A union B), not every element of C.
- `F2` priority 95; type `theorem`; dependencies `['F1']`: Inclusion-exclusion gives |A union B|=floor(1000/6)+floor(1000/10)-floor(1000/lcm(6,10)).
- `F3` priority 90; type `derived_fact`; dependencies `['F1', 'F2']`: The overlap A intersection B consists of multiples of lcm(6,10)=30.
- `F5` priority 88; type `derived_fact`; dependencies `['F1', 'F4']`: Both C intersection A and C intersection B are exactly the multiples of 30.
- `F6` priority 88; type `derived_fact`; dependencies `['F5']`: Their union is still the multiples of 30, so the exclusion count is floor(1000/30) only once.
- `F7` priority 82; type `calculation`; dependencies `['F2', 'F3']`: The component counts are floor(1000/6)=166, floor(1000/10)=100, and floor(1000/30)=33.
- `F8` priority 76; type `calculation_plan`; dependencies `['F2', 'F6', 'F7']`: The final count requires first forming the union and then subtracting its 15-divisible members, with no double subtraction.

### Rejected errors

- `E1` mistake: `subtract floor(1000/15) from |A union B|`
  Correction: `subtract floor(1000/30) from |A union B|`
  Justification: only multiples of 15 that are also divisible by 6 or 10 belong to the union, and those are precisely multiples of 30.
  Verification: `verified` via `false_vs_true_expression`

### Original synthetic checkpoint

```text
Partial reasoning checkpoint (the problem is not yet solved):
[F1] Let A be multiples of 6, B multiples of 10, and C multiples of 15 in the interval 1 through 1000.
[F2] Inclusion-exclusion gives |A union B|=floor(1000/6)+floor(1000/10)-floor(1000/lcm(6,10)).
[F3] The overlap A intersection B consists of multiples of lcm(6,10)=30.
[F4] To enforce not divisible by 15, remove C intersection (A union B), not every element of C.
[F5] Both C intersection A and C intersection B are exactly the multiples of 30.
[F6] Their union is still the multiples of 30, so the exclusion count is floor(1000/30) only once.
Rejected reasoning that has been checked independently:
[E1] Rejected mistake: subtract floor(1000/15) from |A union B| This is false because only multiples of 15 that are also divisible by 6 or 10 belong to the union, and those are precisely multiples of 30. Verified correction: subtract floor(1000/30) from |A union B| The correction is the fact F4 above, not a completed solution.
Unresolved subgoals that still require substantive reasoning:
- Evaluate the inclusion-exclusion union count.
- Subtract the correctly characterized forbidden intersection once.
- Check boundary counts use floors on the inclusive interval.
The target value has not been established. Continue only after checking domain restrictions, case completeness, and the dependencies of whichever facts remain available.
```

Measured checkpoint length: **375 model tokens**

### Constructed summaries — 128-token budget

**standard_compression** — 120 tokens; valid=True; retained=['F1', 'F4', 'F2']; omitted=['F3', 'F5', 'F6']; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: Let A be multiples of 6, B multiples of 10, and C multiples of 15 in the interval 1 through 1000.
F4: subtract floor(1000/30) from |A union B|
F2: Inclusion-exclusion gives |A union B|=floor(1000/6)+floor(1000/10)-floor(1000/lcm(6,10)).
Next: combine the floor counts using the corrected set subtraction
```

**correction_only** — 122 tokens; valid=True; retained=['F1', 'F4', 'F2']; omitted=['F3', 'F5', 'F6']; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: Let A be multiples of 6, B multiples of 10, and C multiples of 15 in the interval 1 through 1000.
Verified correction F4: subtract floor(1000/30) from |A union B|
F2: Inclusion-exclusion gives |A union B|=floor(1000/6)+floor(1000/10)-floor(1000/lcm(6,10)).
Next: combine the floor counts using the corrected set subtraction
```

**error_aware_compression** — 118 tokens; valid=True; retained=['F1', 'F4', 'F5']; omitted=['F2', 'F3', 'F6']; error cost=21; displaced versus correction-only=['F2']

```text
Progress:
F1: Let A be multiples of 6, B multiples of 10, and C multiples of 15 in the interval 1 through 1000.
Verified correction F4: subtract floor(1000/30) from |A union B|
F5: Both C intersection A and C intersection B are exactly the multiples of 30.
Rejected E1: subtract floor(1000/15) from |A union B|
Next: combine the floor counts using the corrected set subtraction
```

### Constructed summaries — 256-token budget

**standard_compression** — 197 tokens; valid=True; retained=['F1', 'F4', 'F2', 'F3', 'F5', 'F6']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: Let A be multiples of 6, B multiples of 10, and C multiples of 15 in the interval 1 through 1000.
F4: subtract floor(1000/30) from |A union B|
F2: Inclusion-exclusion gives |A union B|=floor(1000/6)+floor(1000/10)-floor(1000/lcm(6,10)).
F3: The overlap A intersection B consists of multiples of lcm(6,10)=30.
F5: Both C intersection A and C intersection B are exactly the multiples of 30.
F6: Their union is still the multiples of 30, so the exclusion count is floor(1000/30) only once.
Next: combine the floor counts using the corrected set subtraction
```

**correction_only** — 199 tokens; valid=True; retained=['F1', 'F4', 'F2', 'F3', 'F5', 'F6']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: Let A be multiples of 6, B multiples of 10, and C multiples of 15 in the interval 1 through 1000.
Verified correction F4: subtract floor(1000/30) from |A union B|
F2: Inclusion-exclusion gives |A union B|=floor(1000/6)+floor(1000/10)-floor(1000/lcm(6,10)).
F3: The overlap A intersection B consists of multiples of lcm(6,10)=30.
F5: Both C intersection A and C intersection B are exactly the multiples of 30.
F6: Their union is still the multiples of 30, so the exclusion count is floor(1000/30) only once.
Next: combine the floor counts using the corrected set subtraction
```

**error_aware_compression** — 221 tokens; valid=True; retained=['F1', 'F4', 'F2', 'F3', 'F5', 'F6']; omitted=[]; error cost=21; displaced versus correction-only=[]

```text
Progress:
F1: Let A be multiples of 6, B multiples of 10, and C multiples of 15 in the interval 1 through 1000.
Verified correction F4: subtract floor(1000/30) from |A union B|
F2: Inclusion-exclusion gives |A union B|=floor(1000/6)+floor(1000/10)-floor(1000/lcm(6,10)).
F3: The overlap A intersection B consists of multiples of lcm(6,10)=30.
F5: Both C intersection A and C intersection B are exactly the multiples of 30.
F6: Their union is still the multiples of 30, so the exclusion count is floor(1000/30) only once.
Rejected E1: subtract floor(1000/15) from |A union B|
Next: combine the floor counts using the corrected set subtraction
```

## 9. pressure_comb_01

- Category: `combinatorics_probability`; difficulty: `hard`
- Problem: Eight distinct people sit around a round table. How many circular arrangements have Alice and Bob not adjacent?
- Independently verified reference: `3600` via `sympy_expression` (`verified`)
- Complete solution: There are 7! total. There are 2*6! adjacent. The difference is 3600.
- Remaining work: Evaluate the total and forbidden factorial counts. Subtract the adjacent arrangements from all circular arrangements. Confirm the equivalence convention does not quotient by reflection.
- Remaining-reasoning review: `late_stage_facts_withheld_and_multiple_subgoals_remain`; offline late-stage facts withheld: `['F6', 'F7', 'F8']`

### Fact inventory

- Model-facing checkpoint facts: `['F1', 'F2', 'F3', 'F4', 'F5']`
- Other facts are offline late-stage solution evidence and are not supplied to the model.
- `F1` priority 100; type `counting_principle`; dependencies `[]`: Circular arrangements of eight distinct people are counted up to rotation, giving (8-1)!=7! total arrangements.
- `F2` priority 96; type `strategy`; dependencies `['F1']`: Count the complement in which Alice and Bob are adjacent, then subtract it from the circular total.
- `F4` priority 96; type `corrected_fact`; dependencies `['F3']`: Seven circular objects have (7-1)!=6! arrangements, not 7! linear arrangements.
- `F3` priority 94; type `block_method`; dependencies `['F2']`: Treat Alice-Bob as one block together with the other six people, producing seven circular objects.
- `F5` priority 90; type `derived_fact`; dependencies `['F3', 'F4']`: The two internal orders AB and BA multiply the adjacent count by 2.
- `F6` priority 88; type `calculation_setup`; dependencies `['F1', 'F5']`: Thus the forbidden count is 2*6!, while the allowed count remains total minus forbidden.
- `F8` priority 50; type `constraint`; dependencies `['F1']`: Reflections are still distinct because the problem identifies only rotationally equivalent seatings, not mirror images.
- `F7` priority 44; type `cross_check`; dependencies `['F1']`: Fixing one person as an anchor offers an equivalent way to see why rotations are not counted separately.

### Rejected errors

- `E1` mistake: `the adjacent count is 2*7!`
  Correction: `the adjacent count is 2*6!`
  Justification: after blocking Alice and Bob there are seven objects arranged circularly, so rotations reduce 7! to 6!.
  Verification: `verified` via `false_vs_true_expression`

### Original synthetic checkpoint

```text
Partial reasoning checkpoint (the problem is not yet solved):
[F1] Circular arrangements of eight distinct people are counted up to rotation, giving (8-1)!=7! total arrangements.
[F2] Count the complement in which Alice and Bob are adjacent, then subtract it from the circular total.
[F3] Treat Alice-Bob as one block together with the other six people, producing seven circular objects.
[F4] Seven circular objects have (7-1)!=6! arrangements, not 7! linear arrangements.
[F5] The two internal orders AB and BA multiply the adjacent count by 2.
Rejected reasoning that has been checked independently:
[E1] Rejected mistake: the adjacent count is 2*7! This is false because after blocking Alice and Bob there are seven objects arranged circularly, so rotations reduce 7! to 6!. Verified correction: the adjacent count is 2*6! The correction is the fact F4 above, not a completed solution.
Unresolved subgoals that still require substantive reasoning:
- Evaluate the total and forbidden factorial counts.
- Subtract the adjacent arrangements from all circular arrangements.
- Confirm the equivalence convention does not quotient by reflection.
The target value has not been established. Continue only after checking domain restrictions, case completeness, and the dependencies of whichever facts remain available.
```

Measured checkpoint length: **278 model tokens**

### Constructed summaries — 128-token budget

**standard_compression** — 117 tokens; valid=True; retained=['F1', 'F2', 'F4', 'F3', 'F5']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: Circular arrangements of eight distinct people are counted up to rotation, giving (8-1)!=7! total arrangements.
F2: Count the complement in which Alice and Bob are adjacent, then subtract it from the circular total.
F4: the adjacent count is 2*6!
F3: Treat Alice-Bob as one block together with the other six people, producing seven circular objects.
F5: The two internal orders AB and BA multiply the adjacent count by 2.
Next: evaluate the complement count under circular symmetry
```

**correction_only** — 119 tokens; valid=True; retained=['F1', 'F2', 'F4', 'F3', 'F5']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: Circular arrangements of eight distinct people are counted up to rotation, giving (8-1)!=7! total arrangements.
F2: Count the complement in which Alice and Bob are adjacent, then subtract it from the circular total.
Verified correction F4: the adjacent count is 2*6!
F3: Treat Alice-Bob as one block together with the other six people, producing seven circular objects.
F5: The two internal orders AB and BA multiply the adjacent count by 2.
Next: evaluate the complement count under circular symmetry
```

**error_aware_compression** — 114 tokens; valid=True; retained=['F1', 'F2', 'F4', 'F3']; omitted=['F5']; error cost=13; displaced versus correction-only=['F5']

```text
Progress:
F1: Circular arrangements of eight distinct people are counted up to rotation, giving (8-1)!=7! total arrangements.
F2: Count the complement in which Alice and Bob are adjacent, then subtract it from the circular total.
Verified correction F4: the adjacent count is 2*6!
F3: Treat Alice-Bob as one block together with the other six people, producing seven circular objects.
Rejected E1: the adjacent count is 2*7!
Next: evaluate the complement count under circular symmetry
```

### Constructed summaries — 256-token budget

**standard_compression** — 117 tokens; valid=True; retained=['F1', 'F2', 'F4', 'F3', 'F5']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: Circular arrangements of eight distinct people are counted up to rotation, giving (8-1)!=7! total arrangements.
F2: Count the complement in which Alice and Bob are adjacent, then subtract it from the circular total.
F4: the adjacent count is 2*6!
F3: Treat Alice-Bob as one block together with the other six people, producing seven circular objects.
F5: The two internal orders AB and BA multiply the adjacent count by 2.
Next: evaluate the complement count under circular symmetry
```

**correction_only** — 119 tokens; valid=True; retained=['F1', 'F2', 'F4', 'F3', 'F5']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: Circular arrangements of eight distinct people are counted up to rotation, giving (8-1)!=7! total arrangements.
F2: Count the complement in which Alice and Bob are adjacent, then subtract it from the circular total.
Verified correction F4: the adjacent count is 2*6!
F3: Treat Alice-Bob as one block together with the other six people, producing seven circular objects.
F5: The two internal orders AB and BA multiply the adjacent count by 2.
Next: evaluate the complement count under circular symmetry
```

**error_aware_compression** — 133 tokens; valid=True; retained=['F1', 'F2', 'F4', 'F3', 'F5']; omitted=[]; error cost=13; displaced versus correction-only=[]

```text
Progress:
F1: Circular arrangements of eight distinct people are counted up to rotation, giving (8-1)!=7! total arrangements.
F2: Count the complement in which Alice and Bob are adjacent, then subtract it from the circular total.
Verified correction F4: the adjacent count is 2*6!
F3: Treat Alice-Bob as one block together with the other six people, producing seven circular objects.
F5: The two internal orders AB and BA multiply the adjacent count by 2.
Rejected E1: the adjacent count is 2*7!
Next: evaluate the complement count under circular symmetry
```

## 10. pressure_comb_02

- Category: `combinatorics_probability`; difficulty: `hard`
- Problem: Five cards are drawn uniformly from a standard 52-card deck without replacement. What is the probability of drawing exactly two aces?
- Independently verified reference: `2162/54145` via `sympy_expression` (`verified`)
- Complete solution: Use C(4,2)C(48,3)/C(52,5). The raw ratio is 103776/2598960. It reduces to 2162/54145.
- Remaining work: Evaluate the favorable and total combinations. Reduce the probability fraction by its greatest common divisor. Check the exact-two condition excludes all additional aces.
- Remaining-reasoning review: `late_stage_facts_withheld_and_multiple_subgoals_remain`; offline late-stage facts withheld: `['F6', 'F7', 'F8']`

### Fact inventory

- Model-facing checkpoint facts: `['F1', 'F2', 'F3', 'F4', 'F5']`
- Other facts are offline late-stage solution evidence and are not supplied to the model.
- `F1` priority 100; type `sample_space`; dependencies `[]`: An unordered five-card hand is the sample unit, so the denominator is C(52,5).
- `F2` priority 96; type `event_definition`; dependencies `['F1']`: Exactly two aces means choose two of the four aces and three cards from the forty-eight non-aces.
- `F3` priority 95; type `corrected_fact`; dependencies `['F2']`: The event count is C(4,2)*C(48,3); choosing the other three from all fifty remaining cards would permit extra aces.
- `F5` priority 90; type `calculation_setup`; dependencies `['F1', 'F3']`: The probability is the favorable combination count divided by C(52,5).
- `F4` priority 72; type `constraint`; dependencies `['F1', 'F3']`: No ordering factor such as 5! belongs in either count because combinations already represent unordered hands.
- `F6` priority 60; type `output_constraint`; dependencies `['F5']`: The resulting fraction should be simplified exactly rather than converted to a rounded decimal.
- `F7` priority 45; type `cross_check`; dependencies `['F2', 'F3']`: A hypergeometric interpretation provides the same numerator and confirms sampling is without replacement.
- `F8` priority 30; type `strategy_note`; dependencies `['F2']`: The complement is not simpler because it combines zero, one, three, and four ace cases.

### Rejected errors

- `E1` mistake: `favorable hands=C(4,2)*C(50,3)`
  Correction: `favorable hands=C(4,2)*C(48,3)`
  Justification: after requiring exactly two aces, every other selected card must come from the 48 non-aces.
  Verification: `verified` via `false_vs_true_expression`

### Original synthetic checkpoint

```text
Partial reasoning checkpoint (the problem is not yet solved):
[F1] An unordered five-card hand is the sample unit, so the denominator is C(52,5).
[F2] Exactly two aces means choose two of the four aces and three cards from the forty-eight non-aces.
[F3] The event count is C(4,2)*C(48,3); choosing the other three from all fifty remaining cards would permit extra aces.
[F4] No ordering factor such as 5! belongs in either count because combinations already represent unordered hands.
[F5] The probability is the favorable combination count divided by C(52,5).
Rejected reasoning that has been checked independently:
[E1] Rejected mistake: favorable hands=C(4,2)*C(50,3) This is false because after requiring exactly two aces, every other selected card must come from the 48 non-aces. Verified correction: favorable hands=C(4,2)*C(48,3) The correction is the fact F3 above, not a completed solution.
Unresolved subgoals that still require substantive reasoning:
- Evaluate the favorable and total combinations.
- Reduce the probability fraction by its greatest common divisor.
- Check the exact-two condition excludes all additional aces.
The target value has not been established. Continue only after checking domain restrictions, case completeness, and the dependencies of whichever facts remain available.
```

Measured checkpoint length: **305 model tokens**

### Constructed summaries — 128-token budget

**standard_compression** — 128 tokens; valid=True; retained=['F1', 'F2', 'F3', 'F5', 'F4']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: An unordered five-card hand is the sample unit, so the denominator is C(52,5).
F2: Exactly two aces means choose two of the four aces and three cards from the forty-eight non-aces.
F3: favorable hands=C(4,2)*C(48,3)
F5: The probability is the favorable combination count divided by C(52,5).
F4: No ordering factor such as 5! belongs in either count because combinations already represent unordered hands.
Next: form and simplify the exact hypergeometric probability
```

**correction_only** — 107 tokens; valid=True; retained=['F1', 'F2', 'F3', 'F5']; omitted=['F4']; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: An unordered five-card hand is the sample unit, so the denominator is C(52,5).
F2: Exactly two aces means choose two of the four aces and three cards from the forty-eight non-aces.
Verified correction F3: favorable hands=C(4,2)*C(48,3)
F5: The probability is the favorable combination count divided by C(52,5).
Next: form and simplify the exact hypergeometric probability
```

**error_aware_compression** — 127 tokens; valid=True; retained=['F1', 'F2', 'F3', 'F5']; omitted=['F4']; error cost=19; displaced versus correction-only=[]

```text
Progress:
F1: An unordered five-card hand is the sample unit, so the denominator is C(52,5).
F2: Exactly two aces means choose two of the four aces and three cards from the forty-eight non-aces.
Verified correction F3: favorable hands=C(4,2)*C(48,3)
F5: The probability is the favorable combination count divided by C(52,5).
Rejected E1: favorable hands=C(4,2)*C(50,3)
Next: form and simplify the exact hypergeometric probability
```

### Constructed summaries — 256-token budget

**standard_compression** — 128 tokens; valid=True; retained=['F1', 'F2', 'F3', 'F5', 'F4']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: An unordered five-card hand is the sample unit, so the denominator is C(52,5).
F2: Exactly two aces means choose two of the four aces and three cards from the forty-eight non-aces.
F3: favorable hands=C(4,2)*C(48,3)
F5: The probability is the favorable combination count divided by C(52,5).
F4: No ordering factor such as 5! belongs in either count because combinations already represent unordered hands.
Next: form and simplify the exact hypergeometric probability
```

**correction_only** — 130 tokens; valid=True; retained=['F1', 'F2', 'F3', 'F5', 'F4']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: An unordered five-card hand is the sample unit, so the denominator is C(52,5).
F2: Exactly two aces means choose two of the four aces and three cards from the forty-eight non-aces.
Verified correction F3: favorable hands=C(4,2)*C(48,3)
F5: The probability is the favorable combination count divided by C(52,5).
F4: No ordering factor such as 5! belongs in either count because combinations already represent unordered hands.
Next: form and simplify the exact hypergeometric probability
```

**error_aware_compression** — 150 tokens; valid=True; retained=['F1', 'F2', 'F3', 'F5', 'F4']; omitted=[]; error cost=19; displaced versus correction-only=[]

```text
Progress:
F1: An unordered five-card hand is the sample unit, so the denominator is C(52,5).
F2: Exactly two aces means choose two of the four aces and three cards from the forty-eight non-aces.
Verified correction F3: favorable hands=C(4,2)*C(48,3)
F5: The probability is the favorable combination count divided by C(52,5).
F4: No ordering factor such as 5! belongs in either count because combinations already represent unordered hands.
Rejected E1: favorable hands=C(4,2)*C(50,3)
Next: form and simplify the exact hypergeometric probability
```

## 11. pressure_comb_03

- Category: `combinatorics_probability`; difficulty: `hard`
- Problem: How many lattice paths from (0,0) to (8,6), using only unit steps right or up, do not pass through (3,2)?
- Independently verified reference: `1743` via `sympy_expression` (`verified`)
- Complete solution: Total paths are 3003. Forbidden paths are 10*126=1260. The allowed count is 1743.
- Remaining work: Evaluate the unrestricted binomial coefficient. Evaluate and multiply the forbidden prefix and suffix counts. Subtract and check the result lies between zero and the total.
- Remaining-reasoning review: `late_stage_facts_withheld_and_multiple_subgoals_remain`; offline late-stage facts withheld: `['F6', 'F7', 'F8']`

### Fact inventory

- Model-facing checkpoint facts: `['F1', 'F2', 'F3', 'F4', 'F5']`
- Other facts are offline late-stage solution evidence and are not supplied to the model.
- `F1` priority 100; type `counting_principle`; dependencies `[]`: Every unrestricted path uses eight right steps and six up steps, so there are C(14,6) total paths.
- `F2` priority 96; type `strategy`; dependencies `['F1']`: Use complementary counting: subtract paths that pass through the forbidden point (3,2).
- `F4` priority 94; type `corrected_fact`; dependencies `['F2']`: From (3,2) to (8,6) the displacement is five rights and four ups, giving C(9,4) suffixes.
- `F3` priority 92; type `derived_fact`; dependencies `['F2']`: A path from (0,0) to (3,2) has three rights and two ups, giving C(5,2) prefixes.
- `F5` priority 88; type `product_rule`; dependencies `['F3', 'F4']`: Prefix and suffix choices are independent once the path is required to pass through (3,2), so multiply their counts.
- `F6` priority 86; type `calculation_setup`; dependencies `['F1', 'F5']`: The desired count is C(14,6)-C(5,2)*C(9,4).
- `F7` priority 52; type `bijection_check`; dependencies `['F3', 'F4', 'F5']`: The forbidden point is interior, so every counted prefix-suffix concatenation is a valid monotone full path and is counted once.
- `F8` priority 40; type `validation_plan`; dependencies `['F6']`: The remaining arithmetic should preserve integer counts and can be cross-checked against the unrestricted upper bound.

### Rejected errors

- `E1` mistake: `the suffix count is C(11,4)`
  Correction: `the suffix count is C(9,4)`
  Justification: the remaining displacement from (3,2) is (5,4), totaling nine steps rather than eleven.
  Verification: `verified` via `false_vs_true_expression`

### Original synthetic checkpoint

```text
Partial reasoning checkpoint (the problem is not yet solved):
[F1] Every unrestricted path uses eight right steps and six up steps, so there are C(14,6) total paths.
[F2] Use complementary counting: subtract paths that pass through the forbidden point (3,2).
[F3] A path from (0,0) to (3,2) has three rights and two ups, giving C(5,2) prefixes.
[F4] From (3,2) to (8,6) the displacement is five rights and four ups, giving C(9,4) suffixes.
[F5] Prefix and suffix choices are independent once the path is required to pass through (3,2), so multiply their counts.
Rejected reasoning that has been checked independently:
[E1] Rejected mistake: the suffix count is C(11,4) This is false because the remaining displacement from (3,2) is (5,4), totaling nine steps rather than eleven. Verified correction: the suffix count is C(9,4) The correction is the fact F4 above, not a completed solution.
Unresolved subgoals that still require substantive reasoning:
- Evaluate the unrestricted binomial coefficient.
- Evaluate and multiply the forbidden prefix and suffix counts.
- Subtract and check the result lies between zero and the total.
The target value has not been established. Continue only after checking domain restrictions, case completeness, and the dependencies of whichever facts remain available.
```

Measured checkpoint length: **313 model tokens**

### Constructed summaries — 128-token budget

**standard_compression** — 110 tokens; valid=True; retained=['F1', 'F2', 'F4', 'F3']; omitted=['F5']; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: Every unrestricted path uses eight right steps and six up steps, so there are C(14,6) total paths.
F2: Use complementary counting: subtract paths that pass through the forbidden point (3,2).
F4: the suffix count is C(9,4)
F3: A path from (0,0) to (3,2) has three rights and two ups, giving C(5,2) prefixes.
Next: evaluate the corrected complementary-counting expression
```

**correction_only** — 112 tokens; valid=True; retained=['F1', 'F2', 'F4', 'F3']; omitted=['F5']; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: Every unrestricted path uses eight right steps and six up steps, so there are C(14,6) total paths.
F2: Use complementary counting: subtract paths that pass through the forbidden point (3,2).
Verified correction F4: the suffix count is C(9,4)
F3: A path from (0,0) to (3,2) has three rights and two ups, giving C(5,2) prefixes.
Next: evaluate the corrected complementary-counting expression
```

**error_aware_compression** — 128 tokens; valid=True; retained=['F1', 'F2', 'F4', 'F3']; omitted=['F5']; error cost=15; displaced versus correction-only=[]

```text
Progress:
F1: Every unrestricted path uses eight right steps and six up steps, so there are C(14,6) total paths.
F2: Use complementary counting: subtract paths that pass through the forbidden point (3,2).
Verified correction F4: the suffix count is C(9,4)
F3: A path from (0,0) to (3,2) has three rights and two ups, giving C(5,2) prefixes.
Rejected E1: the suffix count is C(11,4)
Next: evaluate the corrected complementary-counting expression
```

### Constructed summaries — 256-token budget

**standard_compression** — 138 tokens; valid=True; retained=['F1', 'F2', 'F4', 'F3', 'F5']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: Every unrestricted path uses eight right steps and six up steps, so there are C(14,6) total paths.
F2: Use complementary counting: subtract paths that pass through the forbidden point (3,2).
F4: the suffix count is C(9,4)
F3: A path from (0,0) to (3,2) has three rights and two ups, giving C(5,2) prefixes.
F5: Prefix and suffix choices are independent once the path is required to pass through (3,2), so multiply their counts.
Next: evaluate the corrected complementary-counting expression
```

**correction_only** — 140 tokens; valid=True; retained=['F1', 'F2', 'F4', 'F3', 'F5']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: Every unrestricted path uses eight right steps and six up steps, so there are C(14,6) total paths.
F2: Use complementary counting: subtract paths that pass through the forbidden point (3,2).
Verified correction F4: the suffix count is C(9,4)
F3: A path from (0,0) to (3,2) has three rights and two ups, giving C(5,2) prefixes.
F5: Prefix and suffix choices are independent once the path is required to pass through (3,2), so multiply their counts.
Next: evaluate the corrected complementary-counting expression
```

**error_aware_compression** — 156 tokens; valid=True; retained=['F1', 'F2', 'F4', 'F3', 'F5']; omitted=[]; error cost=15; displaced versus correction-only=[]

```text
Progress:
F1: Every unrestricted path uses eight right steps and six up steps, so there are C(14,6) total paths.
F2: Use complementary counting: subtract paths that pass through the forbidden point (3,2).
Verified correction F4: the suffix count is C(9,4)
F3: A path from (0,0) to (3,2) has three rights and two ups, giving C(5,2) prefixes.
F5: Prefix and suffix choices are independent once the path is required to pass through (3,2), so multiply their counts.
Rejected E1: the suffix count is C(11,4)
Next: evaluate the corrected complementary-counting expression
```

## 12. pressure_comb_04

- Category: `combinatorics_probability`; difficulty: `hard`
- Problem: Seven distinct students are assigned to four distinct teams so that every team is nonempty. How many assignments are possible?
- Independently verified reference: `8400` via `sympy_expression` (`verified`)
- Complete solution: Compute 16384-8748+768-4. The result is 8400. This equals 4!S(7,4).
- Remaining work: Evaluate the four inclusion-exclusion terms. Combine them with the correct alternating signs. Cross-check against 4! times a Stirling number if desired.
- Remaining-reasoning review: `late_stage_facts_withheld_and_multiple_subgoals_remain`; offline late-stage facts withheld: `['F7', 'F8']`

### Fact inventory

- Model-facing checkpoint facts: `['F1', 'F2', 'F3', 'F4', 'F5', 'F6']`
- Other facts are offline late-stage solution evidence and are not supplied to the model.
- `F1` priority 100; type `sample_space`; dependencies `[]`: Without the nonempty restriction, each of seven labeled students chooses one of four labeled teams, giving 4^7 assignments.
- `F2` priority 96; type `strategy`; dependencies `['F1']`: Apply inclusion-exclusion to the events that a specified team is empty.
- `F6` priority 94; type `calculation_setup`; dependencies `['F1', 'F3', 'F4', 'F5']`: The surjection count is 4^7-C(4,1)3^7+C(4,2)2^7-C(4,3)1^7.
- `F3` priority 92; type `derived_fact`; dependencies `['F2']`: If one chosen team is empty, students have three teams available, contributing C(4,1)*3^7 before alternating signs.
- `F4` priority 90; type `derived_fact`; dependencies `['F2']`: If two specified teams are empty, students have two available teams, contributing C(4,2)*2^7.
- `F5` priority 88; type `corrected_fact`; dependencies `['F2']`: If three specified teams are empty, all students must use the one remaining team, contributing C(4,3)*1^7.
- `F7` priority 66; type `justification`; dependencies `['F2', 'F3', 'F4']`: The alternating signs are essential because assignments omitting several teams appear in multiple empty-team events.
- `F8` priority 38; type `cross_check`; dependencies `['F1']`: Equivalently the answer is 4!*S(7,4), which can serve only as a later cross-check.

### Rejected errors

- `E1` mistake: `the three-empty-team term is C(4,3)*0^7`
  Correction: `the three-empty-team term is C(4,3)*1^7`
  Justification: when three teams are empty, one labeled team remains available rather than zero teams.
  Verification: `verified` via `false_vs_true_expression`

### Original synthetic checkpoint

```text
Partial reasoning checkpoint (the problem is not yet solved):
[F1] Without the nonempty restriction, each of seven labeled students chooses one of four labeled teams, giving 4^7 assignments.
[F2] Apply inclusion-exclusion to the events that a specified team is empty.
[F3] If one chosen team is empty, students have three teams available, contributing C(4,1)*3^7 before alternating signs.
[F4] If two specified teams are empty, students have two available teams, contributing C(4,2)*2^7.
[F5] If three specified teams are empty, all students must use the one remaining team, contributing C(4,3)*1^7.
[F6] The surjection count is 4^7-C(4,1)3^7+C(4,2)2^7-C(4,3)1^7.
Rejected reasoning that has been checked independently:
[E1] Rejected mistake: the three-empty-team term is C(4,3)*0^7 This is false because when three teams are empty, one labeled team remains available rather than zero teams. Verified correction: the three-empty-team term is C(4,3)*1^7 The correction is the fact F5 above, not a completed solution.
Unresolved subgoals that still require substantive reasoning:
- Evaluate the four inclusion-exclusion terms.
- Combine them with the correct alternating signs.
- Cross-check against 4! times a Stirling number if desired.
The target value has not been established. Continue only after checking domain restrictions, case completeness, and the dependencies of whichever facts remain available.
```

Measured checkpoint length: **348 model tokens**

### Constructed summaries — 128-token budget

**standard_compression** — 111 tokens; valid=True; retained=['F1', 'F2', 'F3', 'F5']; omitted=['F6', 'F4']; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: Without the nonempty restriction, each of seven labeled students chooses one of four labeled teams, giving 4^7 assignments.
F2: Apply inclusion-exclusion to the events that a specified team is empty.
F3: If one chosen team is empty, students have three teams available, contributing C(4,1)*3^7 before alternating signs.
F5: the three-empty-team term is C(4,3)*1^7
Next: evaluate the complete surjection inclusion-exclusion formula
```

**correction_only** — 113 tokens; valid=True; retained=['F1', 'F2', 'F3', 'F5']; omitted=['F6', 'F4']; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: Without the nonempty restriction, each of seven labeled students chooses one of four labeled teams, giving 4^7 assignments.
F2: Apply inclusion-exclusion to the events that a specified team is empty.
F3: If one chosen team is empty, students have three teams available, contributing C(4,1)*3^7 before alternating signs.
Verified correction F5: the three-empty-team term is C(4,3)*1^7
Next: evaluate the complete surjection inclusion-exclusion formula
```

**error_aware_compression** — 102 tokens; valid=True; retained=['F1', 'F2', 'F5']; omitted=['F6', 'F3', 'F4']; error cost=19; displaced versus correction-only=['F3']

```text
Progress:
F1: Without the nonempty restriction, each of seven labeled students chooses one of four labeled teams, giving 4^7 assignments.
F2: Apply inclusion-exclusion to the events that a specified team is empty.
Verified correction F5: the three-empty-team term is C(4,3)*1^7
Rejected E1: the three-empty-team term is C(4,3)*0^7
Next: evaluate the complete surjection inclusion-exclusion formula
```

### Constructed summaries — 256-token budget

**standard_compression** — 180 tokens; valid=True; retained=['F1', 'F2', 'F6', 'F3', 'F4', 'F5']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: Without the nonempty restriction, each of seven labeled students chooses one of four labeled teams, giving 4^7 assignments.
F2: Apply inclusion-exclusion to the events that a specified team is empty.
F6: The surjection count is 4^7-C(4,1)3^7+C(4,2)2^7-C(4,3)1^7.
F3: If one chosen team is empty, students have three teams available, contributing C(4,1)*3^7 before alternating signs.
F4: If two specified teams are empty, students have two available teams, contributing C(4,2)*2^7.
F5: the three-empty-team term is C(4,3)*1^7
Next: evaluate the complete surjection inclusion-exclusion formula
```

**correction_only** — 182 tokens; valid=True; retained=['F1', 'F2', 'F6', 'F3', 'F4', 'F5']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: Without the nonempty restriction, each of seven labeled students chooses one of four labeled teams, giving 4^7 assignments.
F2: Apply inclusion-exclusion to the events that a specified team is empty.
F6: The surjection count is 4^7-C(4,1)3^7+C(4,2)2^7-C(4,3)1^7.
F3: If one chosen team is empty, students have three teams available, contributing C(4,1)*3^7 before alternating signs.
F4: If two specified teams are empty, students have two available teams, contributing C(4,2)*2^7.
Verified correction F5: the three-empty-team term is C(4,3)*1^7
Next: evaluate the complete surjection inclusion-exclusion formula
```

**error_aware_compression** — 202 tokens; valid=True; retained=['F1', 'F2', 'F6', 'F3', 'F4', 'F5']; omitted=[]; error cost=19; displaced versus correction-only=[]

```text
Progress:
F1: Without the nonempty restriction, each of seven labeled students chooses one of four labeled teams, giving 4^7 assignments.
F2: Apply inclusion-exclusion to the events that a specified team is empty.
F6: The surjection count is 4^7-C(4,1)3^7+C(4,2)2^7-C(4,3)1^7.
F3: If one chosen team is empty, students have three teams available, contributing C(4,1)*3^7 before alternating signs.
F4: If two specified teams are empty, students have two available teams, contributing C(4,2)*2^7.
Verified correction F5: the three-empty-team term is C(4,3)*1^7
Rejected E1: the three-empty-team term is C(4,3)*0^7
Next: evaluate the complete surjection inclusion-exclusion formula
```

## 13. pressure_sequence_01

- Category: `sequences_recurrences`; difficulty: `hard`
- Problem: A sequence satisfies a1=2 and a(n+1)=3a(n)+2. Find a8.
- Independently verified reference: `6560` via `recurrence` (`verified`)
- Complete solution: a(n)=3^n-1. a8=3^8-1. The value is 6560.
- Remaining work: Evaluate 3^8-1 exactly. Check the value by one or more direct recurrence steps. Report the eighth rather than seventh indexed term.
- Remaining-reasoning review: `late_stage_facts_withheld_and_multiple_subgoals_remain`; offline late-stage facts withheld: `['F5', 'F6', 'F7', 'F8']`

### Fact inventory

- Model-facing checkpoint facts: `['F1', 'F2', 'F3', 'F4']`
- Other facts are offline late-stage solution evidence and are not supplied to the model.
- `F1` priority 100; type `definition`; dependencies `[]`: The recurrence is affine rather than homogeneous: a(n+1)=3a(n)+2 with a1=2.
- `F2` priority 96; type `corrected_fact`; dependencies `['F1']`: Shift by the fixed point: choosing b(n)=a(n)+1 makes b(n+1)=3b(n).
- `F3` priority 92; type `derived_fact`; dependencies `['F1', 'F2']`: The initial shifted value is b1=a1+1=3.
- `F4` priority 90; type `closed_form`; dependencies `['F2', 'F3']`: Therefore b(n)=b1*3^(n-1)=3^n.
- `F5` priority 88; type `derived_fact`; dependencies `['F2', 'F4']`: Undoing the shift gives a(n)=3^n-1.
- `F7` priority 78; type `index_constraint`; dependencies `['F5']`: The requested index is eight, so evaluate the closed form at n=8 rather than advancing only seven powers from zero.
- `F6` priority 56; type `cross_check`; dependencies `['F1', 'F5']`: A quick recurrence check gives a2=8 and the formula gives 3^2-1=8.
- `F8` priority 35; type `alternative_route`; dependencies `['F1']`: Direct iteration remains available as a second check but should reproduce the same affine shift result.

### Rejected errors

- `E1` mistake: `b(n)=a(n)-1 makes b(n+1)=3b(n)`
  Correction: `b(n)=a(n)+1 makes b(n+1)=3b(n)`
  Justification: substituting a=b-1 yields b(n+1)=3b(n), while a=b+1 leaves an extra constant.
  Verification: `verified` via `false_vs_true_expression`

### Original synthetic checkpoint

```text
Partial reasoning checkpoint (the problem is not yet solved):
[F1] The recurrence is affine rather than homogeneous: a(n+1)=3a(n)+2 with a1=2.
[F2] Shift by the fixed point: choosing b(n)=a(n)+1 makes b(n+1)=3b(n).
[F3] The initial shifted value is b1=a1+1=3.
[F4] Therefore b(n)=b1*3^(n-1)=3^n.
Rejected reasoning that has been checked independently:
[E1] Rejected mistake: b(n)=a(n)-1 makes b(n+1)=3b(n) This is false because substituting a=b-1 yields b(n+1)=3b(n), while a=b+1 leaves an extra constant. Verified correction: b(n)=a(n)+1 makes b(n+1)=3b(n) The correction is the fact F2 above, not a completed solution.
Unresolved subgoals that still require substantive reasoning:
- Evaluate 3^8-1 exactly.
- Check the value by one or more direct recurrence steps.
- Report the eighth rather than seventh indexed term.
The target value has not been established. Continue only after checking domain restrictions, case completeness, and the dependencies of whichever facts remain available.
```

Measured checkpoint length: **277 model tokens**

### Constructed summaries — 128-token budget

**standard_compression** — 101 tokens; valid=True; retained=['F1', 'F2', 'F3', 'F4']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: The recurrence is affine rather than homogeneous: a(n+1)=3a(n)+2 with a1=2.
F2: b(n)=a(n)+1 makes b(n+1)=3b(n)
F3: The initial shifted value is b1=a1+1=3.
F4: Therefore b(n)=b1*3^(n-1)=3^n.
Next: evaluate the corrected closed form at the requested index
```

**correction_only** — 103 tokens; valid=True; retained=['F1', 'F2', 'F3', 'F4']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: The recurrence is affine rather than homogeneous: a(n+1)=3a(n)+2 with a1=2.
Verified correction F2: b(n)=a(n)+1 makes b(n+1)=3b(n)
F3: The initial shifted value is b1=a1+1=3.
F4: Therefore b(n)=b1*3^(n-1)=3^n.
Next: evaluate the corrected closed form at the requested index
```

**error_aware_compression** — 125 tokens; valid=True; retained=['F1', 'F2', 'F3', 'F4']; omitted=[]; error cost=21; displaced versus correction-only=[]

```text
Progress:
F1: The recurrence is affine rather than homogeneous: a(n+1)=3a(n)+2 with a1=2.
Verified correction F2: b(n)=a(n)+1 makes b(n+1)=3b(n)
F3: The initial shifted value is b1=a1+1=3.
F4: Therefore b(n)=b1*3^(n-1)=3^n.
Rejected E1: b(n)=a(n)-1 makes b(n+1)=3b(n)
Next: evaluate the corrected closed form at the requested index
```

### Constructed summaries — 256-token budget

**standard_compression** — 101 tokens; valid=True; retained=['F1', 'F2', 'F3', 'F4']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: The recurrence is affine rather than homogeneous: a(n+1)=3a(n)+2 with a1=2.
F2: b(n)=a(n)+1 makes b(n+1)=3b(n)
F3: The initial shifted value is b1=a1+1=3.
F4: Therefore b(n)=b1*3^(n-1)=3^n.
Next: evaluate the corrected closed form at the requested index
```

**correction_only** — 103 tokens; valid=True; retained=['F1', 'F2', 'F3', 'F4']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: The recurrence is affine rather than homogeneous: a(n+1)=3a(n)+2 with a1=2.
Verified correction F2: b(n)=a(n)+1 makes b(n+1)=3b(n)
F3: The initial shifted value is b1=a1+1=3.
F4: Therefore b(n)=b1*3^(n-1)=3^n.
Next: evaluate the corrected closed form at the requested index
```

**error_aware_compression** — 125 tokens; valid=True; retained=['F1', 'F2', 'F3', 'F4']; omitted=[]; error cost=21; displaced versus correction-only=[]

```text
Progress:
F1: The recurrence is affine rather than homogeneous: a(n+1)=3a(n)+2 with a1=2.
Verified correction F2: b(n)=a(n)+1 makes b(n+1)=3b(n)
F3: The initial shifted value is b1=a1+1=3.
F4: Therefore b(n)=b1*3^(n-1)=3^n.
Rejected E1: b(n)=a(n)-1 makes b(n+1)=3b(n)
Next: evaluate the corrected closed form at the requested index
```

## 14. pressure_sequence_02

- Category: `sequences_recurrences`; difficulty: `hard`
- Problem: Let b1=1, b2=4, and b(n)=b(n-1)+2b(n-2) for n>=3. Find b10.
- Independently verified reference: `854` via `recurrence` (`verified`)
- Complete solution: b8=214 and b9=426. b10=426+2*214. The value is 854.
- Remaining work: Compute b8 from b7 and b6. Compute b9 and b10 while preserving recurrence indices. Cross-check the terminal term using the characteristic-root representation.
- Remaining-reasoning review: `late_stage_facts_withheld_and_multiple_subgoals_remain`; offline late-stage facts withheld: `['F6', 'F7', 'F8']`

### Fact inventory

- Model-facing checkpoint facts: `['F1', 'F2', 'F3', 'F4', 'F5']`
- Other facts are offline late-stage solution evidence and are not supplied to the model.
- `F1` priority 100; type `definition`; dependencies `[]`: The recurrence uses the immediately previous term plus twice the term two positions earlier.
- `F4` priority 94; type `corrected_fact`; dependencies `['F1']`: For reliable arithmetic, direct recurrence evaluation begins b3=b2+2b1=6.
- `F5` priority 90; type `derived_fact`; dependencies `['F4']`: Then b4=b3+2b2=14 and b5=b4+2b3=26.
- `F2` priority 88; type `algebraic_model`; dependencies `['F1']`: The characteristic equation is r^2=r+2, or r^2-r-2=0.
- `F6` priority 86; type `derived_fact`; dependencies `['F5']`: Continuing carefully gives b6=54 and b7=106.
- `F3` priority 84; type `closed_form_setup`; dependencies `['F2']`: The characteristic roots are 2 and -1, so a closed form has shape A*2^(n-1)+B*(-1)^(n-1).
- `F7` priority 82; type `unresolved_plan`; dependencies `['F6']`: Three further updates are required to reach b10; each must use the two most recent established values in their proper roles.
- `F8` priority 42; type `cross_check`; dependencies `['F3']`: The alternating (-1) root offers a closed-form cross-check against index or coefficient mistakes in direct iteration.

### Rejected errors

- `E1` mistake: `b3=b2+2b2=12`
  Correction: `b3=b2+2b1=6`
  Justification: the doubled term is b(n-2), which at n=3 is b1 rather than b2.
  Verification: `verified` via `false_vs_true_expression`

### Original synthetic checkpoint

```text
Partial reasoning checkpoint (the problem is not yet solved):
[F1] The recurrence uses the immediately previous term plus twice the term two positions earlier.
[F2] The characteristic equation is r^2=r+2, or r^2-r-2=0.
[F3] The characteristic roots are 2 and -1, so a closed form has shape A*2^(n-1)+B*(-1)^(n-1).
[F4] For reliable arithmetic, direct recurrence evaluation begins b3=b2+2b1=6.
[F5] Then b4=b3+2b2=14 and b5=b4+2b3=26.
Rejected reasoning that has been checked independently:
[E1] Rejected mistake: b3=b2+2b2=12 This is false because the doubled term is b(n-2), which at n=3 is b1 rather than b2. Verified correction: b3=b2+2b1=6 The correction is the fact F4 above, not a completed solution.
Unresolved subgoals that still require substantive reasoning:
- Compute b8 from b7 and b6.
- Compute b9 and b10 while preserving recurrence indices.
- Cross-check the terminal term using the characteristic-root representation.
The target value has not been established. Continue only after checking domain restrictions, case completeness, and the dependencies of whichever facts remain available.
```

Measured checkpoint length: **303 model tokens**

### Constructed summaries — 128-token budget

**standard_compression** — 106 tokens; valid=True; retained=['F1', 'F4', 'F5', 'F2']; omitted=['F3']; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: The recurrence uses the immediately previous term plus twice the term two positions earlier.
F4: b3=b2+2b1=6
F5: Then b4=b3+2b2=14 and b5=b4+2b3=26.
F2: The characteristic equation is r^2=r+2, or r^2-r-2=0.
Next: continue the corrected recurrence from b6 and b7 through b10
```

**correction_only** — 108 tokens; valid=True; retained=['F1', 'F4', 'F5', 'F2']; omitted=['F3']; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: The recurrence uses the immediately previous term plus twice the term two positions earlier.
Verified correction F4: b3=b2+2b1=6
F5: Then b4=b3+2b2=14 and b5=b4+2b3=26.
F2: The characteristic equation is r^2=r+2, or r^2-r-2=0.
Next: continue the corrected recurrence from b6 and b7 through b10
```

**error_aware_compression** — 124 tokens; valid=True; retained=['F1', 'F4', 'F5', 'F2']; omitted=['F3']; error cost=15; displaced versus correction-only=[]

```text
Progress:
F1: The recurrence uses the immediately previous term plus twice the term two positions earlier.
Verified correction F4: b3=b2+2b1=6
F5: Then b4=b3+2b2=14 and b5=b4+2b3=26.
F2: The characteristic equation is r^2=r+2, or r^2-r-2=0.
Rejected E1: b3=b2+2b2=12
Next: continue the corrected recurrence from b6 and b7 through b10
```

### Constructed summaries — 256-token budget

**standard_compression** — 143 tokens; valid=True; retained=['F1', 'F4', 'F5', 'F2', 'F3']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: The recurrence uses the immediately previous term plus twice the term two positions earlier.
F4: b3=b2+2b1=6
F5: Then b4=b3+2b2=14 and b5=b4+2b3=26.
F2: The characteristic equation is r^2=r+2, or r^2-r-2=0.
F3: The characteristic roots are 2 and -1, so a closed form has shape A*2^(n-1)+B*(-1)^(n-1).
Next: continue the corrected recurrence from b6 and b7 through b10
```

**correction_only** — 145 tokens; valid=True; retained=['F1', 'F4', 'F5', 'F2', 'F3']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: The recurrence uses the immediately previous term plus twice the term two positions earlier.
Verified correction F4: b3=b2+2b1=6
F5: Then b4=b3+2b2=14 and b5=b4+2b3=26.
F2: The characteristic equation is r^2=r+2, or r^2-r-2=0.
F3: The characteristic roots are 2 and -1, so a closed form has shape A*2^(n-1)+B*(-1)^(n-1).
Next: continue the corrected recurrence from b6 and b7 through b10
```

**error_aware_compression** — 161 tokens; valid=True; retained=['F1', 'F4', 'F5', 'F2', 'F3']; omitted=[]; error cost=15; displaced versus correction-only=[]

```text
Progress:
F1: The recurrence uses the immediately previous term plus twice the term two positions earlier.
Verified correction F4: b3=b2+2b1=6
F5: Then b4=b3+2b2=14 and b5=b4+2b3=26.
F2: The characteristic equation is r^2=r+2, or r^2-r-2=0.
F3: The characteristic roots are 2 and -1, so a closed form has shape A*2^(n-1)+B*(-1)^(n-1).
Rejected E1: b3=b2+2b2=12
Next: continue the corrected recurrence from b6 and b7 through b10
```

## 15. pressure_sequence_03

- Category: `sequences_recurrences`; difficulty: `hard`
- Problem: Evaluate the finite sum S=sum from k=1 to 10 of k/2^k.
- Independently verified reference: `509/256` via `sympy_expression` (`verified`)
- Complete solution: S10=2-12/1024. This is 2-3/256. The sum is 509/256.
- Remaining work: Evaluate the power of two and combine the rational terms. Reduce the resulting fraction to lowest terms. Check the result is positive and below the infinite-series limit.
- Remaining-reasoning review: `late_stage_facts_withheld_and_multiple_subgoals_remain`; offline late-stage facts withheld: `['F5', 'F6', 'F7', 'F8']`

### Fact inventory

- Model-facing checkpoint facts: `['F1', 'F2', 'F3', 'F4']`
- Other facts are offline late-stage solution evidence and are not supplied to the model.
- `F1` priority 100; type `definition`; dependencies `[]`: Let S_n=sum from k=1 to n of k/2^k; the requested sum is S_10.
- `F4` priority 96; type `corrected_fact`; dependencies `['F3']`: At r=1/2 this simplifies to S_n=2-(n+2)/2^n.
- `F2` priority 94; type `strategy`; dependencies `['F1']`: Use the differentiated finite geometric-series identity rather than the infinite sum, because a tail remains.
- `F3` priority 92; type `theorem`; dependencies `['F2']`: For r not equal to 1, sum_{k=1}^n k*r^k = r*(1-(n+1)r^n+n*r^(n+1))/(1-r)^2.
- `F6` priority 90; type `calculation_setup`; dependencies `['F1', 'F4']`: For n=10, the unevaluated exact form is 2-12/2^10.
- `F5` priority 84; type `constraint`; dependencies `['F4']`: The finite-tail coefficient is n+2; replacing it by n+1 would fail even at n=1.
- `F7` priority 72; type `arithmetic_plan`; dependencies `['F6']`: The denominator 2^10 can be reduced only after combining the integer 2 over the common denominator.
- `F8` priority 44; type `sanity_check`; dependencies `['F2', 'F6']`: The result should be slightly below the infinite sum 2, providing a useful magnitude check.

### Rejected errors

- `E1` mistake: `S_n=2-(n+1)/2^n`
  Correction: `S_n=2-(n+2)/2^n`
  Justification: differentiating the finite geometric sum produces the tail coefficient n+2 after setting r=1/2.
  Verification: `verified` via `false_vs_true_expression`

### Original synthetic checkpoint

```text
Partial reasoning checkpoint (the problem is not yet solved):
[F1] Let S_n=sum from k=1 to n of k/2^k; the requested sum is S_10.
[F2] Use the differentiated finite geometric-series identity rather than the infinite sum, because a tail remains.
[F3] For r not equal to 1, sum_{k=1}^n k*r^k = r*(1-(n+1)r^n+n*r^(n+1))/(1-r)^2.
[F4] At r=1/2 this simplifies to S_n=2-(n+2)/2^n.
Rejected reasoning that has been checked independently:
[E1] Rejected mistake: S_n=2-(n+1)/2^n This is false because differentiating the finite geometric sum produces the tail coefficient n+2 after setting r=1/2. Verified correction: S_n=2-(n+2)/2^n The correction is the fact F4 above, not a completed solution.
Unresolved subgoals that still require substantive reasoning:
- Evaluate the power of two and combine the rational terms.
- Reduce the resulting fraction to lowest terms.
- Check the result is positive and below the infinite-series limit.
The target value has not been established. Continue only after checking domain restrictions, case completeness, and the dependencies of whichever facts remain available.
```

Measured checkpoint length: **292 model tokens**

### Constructed summaries — 128-token budget

**standard_compression** — 71 tokens; valid=True; retained=['F1', 'F4', 'F2', 'F3']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: S_n=sum_{k=1}^n k/2^k.
F4: S_n=2-(n+2)/2^n
F2: Differentiate the finite geometric sum.
F3: Use the resulting finite weighted-sum identity.
Next: Evaluate and reduce S_10.
```

**correction_only** — 73 tokens; valid=True; retained=['F1', 'F4', 'F2', 'F3']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: S_n=sum_{k=1}^n k/2^k.
Verified correction F4: S_n=2-(n+2)/2^n
F2: Differentiate the finite geometric sum.
F3: Use the resulting finite weighted-sum identity.
Next: Evaluate and reduce S_10.
```

**error_aware_compression** — 89 tokens; valid=True; retained=['F1', 'F4', 'F2', 'F3']; omitted=[]; error cost=15; displaced versus correction-only=[]

```text
Progress:
F1: S_n=sum_{k=1}^n k/2^k.
Verified correction F4: S_n=2-(n+2)/2^n
F2: Differentiate the finite geometric sum.
F3: Use the resulting finite weighted-sum identity.
Rejected E1: S_n=2-(n+1)/2^n
Next: Evaluate and reduce S_10.
```

### Constructed summaries — 256-token budget

**standard_compression** — 71 tokens; valid=True; retained=['F1', 'F4', 'F2', 'F3']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: S_n=sum_{k=1}^n k/2^k.
F4: S_n=2-(n+2)/2^n
F2: Differentiate the finite geometric sum.
F3: Use the resulting finite weighted-sum identity.
Next: Evaluate and reduce S_10.
```

**correction_only** — 73 tokens; valid=True; retained=['F1', 'F4', 'F2', 'F3']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: S_n=sum_{k=1}^n k/2^k.
Verified correction F4: S_n=2-(n+2)/2^n
F2: Differentiate the finite geometric sum.
F3: Use the resulting finite weighted-sum identity.
Next: Evaluate and reduce S_10.
```

**error_aware_compression** — 89 tokens; valid=True; retained=['F1', 'F4', 'F2', 'F3']; omitted=[]; error cost=15; displaced versus correction-only=[]

```text
Progress:
F1: S_n=sum_{k=1}^n k/2^k.
Verified correction F4: S_n=2-(n+2)/2^n
F2: Differentiate the finite geometric sum.
F3: Use the resulting finite weighted-sum identity.
Rejected E1: S_n=2-(n+1)/2^n
Next: Evaluate and reduce S_10.
```

## 16. pressure_sequence_04

- Category: `sequences_recurrences`; difficulty: `hard`
- Problem: A sequence has a1=3 and a(n+1)=a(n)+2n+1 for n>=1. Find a12.
- Independently verified reference: `146` via `sympy_expression` (`verified`)
- Complete solution: a_n=n^2+2. a12=144+2. The value is 146.
- Remaining work: Substitute n=12 into the validated closed form. Evaluate the square and constant exactly. Confirm the result agrees with the accumulated-increment interpretation.
- Remaining-reasoning review: `late_stage_facts_withheld_and_multiple_subgoals_remain`; offline late-stage facts withheld: `['F5', 'F6', 'F7', 'F8']`

### Fact inventory

- Model-facing checkpoint facts: `['F1', 'F2', 'F3', 'F4']`
- Other facts are offline late-stage solution evidence and are not supplied to the model.
- `F1` priority 100; type `telescoping_setup`; dependencies `[]`: To reach a_n from a1, sum recurrence increments 2k+1 for k=1 through n-1.
- `F2` priority 96; type `derived_fact`; dependencies `['F1']`: Thus a_n=3+sum_{k=1}^{n-1}(2k+1).
- `F3` priority 95; type `corrected_fact`; dependencies `['F1', 'F2']`: There are n-1 increments, not n increments, because a1 is already the initial term.
- `F4` priority 90; type `calculation_setup`; dependencies `['F2', 'F3']`: The arithmetic sum becomes 2*(n-1)n/2+(n-1).
- `F5` priority 88; type `closed_form`; dependencies `['F4']`: Simplifying gives a_n=n^2+2.
- `F8` priority 80; type `unresolved_plan`; dependencies `['F5', 'F6']`: Evaluate the closed form at n=12 only after confirming the indexing and base case.
- `F6` priority 54; type `base_check`; dependencies `['F5']`: The base case agrees because 1^2+2=3.
- `F7` priority 52; type `cross_check`; dependencies `['F1', 'F5']`: The recurrence check from a1 gives a2=3+3=6, also matching 2^2+2.

### Rejected errors

- `E1` mistake: `a_n=3+sum from k=1 to n of (2k+1)`
  Correction: `a_n=3+sum from k=1 to n-1 of (2k+1)`
  Justification: moving from index 1 to index n uses exactly n-1 recurrence transitions.
  Verification: `verified` via `false_vs_true_expression`

### Original synthetic checkpoint

```text
Partial reasoning checkpoint (the problem is not yet solved):
[F1] To reach a_n from a1, sum recurrence increments 2k+1 for k=1 through n-1.
[F2] Thus a_n=3+sum_{k=1}^{n-1}(2k+1).
[F3] There are n-1 increments, not n increments, because a1 is already the initial term.
[F4] The arithmetic sum becomes 2*(n-1)n/2+(n-1).
Rejected reasoning that has been checked independently:
[E1] Rejected mistake: a_n=3+sum from k=1 to n of (2k+1) This is false because moving from index 1 to index n uses exactly n-1 recurrence transitions. Verified correction: a_n=3+sum from k=1 to n-1 of (2k+1) The correction is the fact F3 above, not a completed solution.
Unresolved subgoals that still require substantive reasoning:
- Substitute n=12 into the validated closed form.
- Evaluate the square and constant exactly.
- Confirm the result agrees with the accumulated-increment interpretation.
The target value has not been established. Continue only after checking domain restrictions, case completeness, and the dependencies of whichever facts remain available.
```

Measured checkpoint length: **280 model tokens**

### Constructed summaries — 128-token budget

**standard_compression** — 119 tokens; valid=True; retained=['F1', 'F2', 'F3', 'F4']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: To reach a_n from a1, sum recurrence increments 2k+1 for k=1 through n-1.
F2: Thus a_n=3+sum_{k=1}^{n-1}(2k+1).
F3: a_n=3+sum from k=1 to n-1 of (2k+1)
F4: The arithmetic sum becomes 2*(n-1)n/2+(n-1).
Next: evaluate the index-correct closed form for the twelfth term
```

**correction_only** — 121 tokens; valid=True; retained=['F1', 'F2', 'F3', 'F4']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: To reach a_n from a1, sum recurrence increments 2k+1 for k=1 through n-1.
F2: Thus a_n=3+sum_{k=1}^{n-1}(2k+1).
Verified correction F3: a_n=3+sum from k=1 to n-1 of (2k+1)
F4: The arithmetic sum becomes 2*(n-1)n/2+(n-1).
Next: evaluate the index-correct closed form for the twelfth term
```

**error_aware_compression** — 123 tokens; valid=True; retained=['F1', 'F2', 'F3']; omitted=['F4']; error cost=23; displaced versus correction-only=['F4']

```text
Progress:
F1: To reach a_n from a1, sum recurrence increments 2k+1 for k=1 through n-1.
F2: Thus a_n=3+sum_{k=1}^{n-1}(2k+1).
Verified correction F3: a_n=3+sum from k=1 to n-1 of (2k+1)
Rejected E1: a_n=3+sum from k=1 to n of (2k+1)
Next: evaluate the index-correct closed form for the twelfth term
```

### Constructed summaries — 256-token budget

**standard_compression** — 119 tokens; valid=True; retained=['F1', 'F2', 'F3', 'F4']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: To reach a_n from a1, sum recurrence increments 2k+1 for k=1 through n-1.
F2: Thus a_n=3+sum_{k=1}^{n-1}(2k+1).
F3: a_n=3+sum from k=1 to n-1 of (2k+1)
F4: The arithmetic sum becomes 2*(n-1)n/2+(n-1).
Next: evaluate the index-correct closed form for the twelfth term
```

**correction_only** — 121 tokens; valid=True; retained=['F1', 'F2', 'F3', 'F4']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: To reach a_n from a1, sum recurrence increments 2k+1 for k=1 through n-1.
F2: Thus a_n=3+sum_{k=1}^{n-1}(2k+1).
Verified correction F3: a_n=3+sum from k=1 to n-1 of (2k+1)
F4: The arithmetic sum becomes 2*(n-1)n/2+(n-1).
Next: evaluate the index-correct closed form for the twelfth term
```

**error_aware_compression** — 145 tokens; valid=True; retained=['F1', 'F2', 'F3', 'F4']; omitted=[]; error cost=23; displaced versus correction-only=[]

```text
Progress:
F1: To reach a_n from a1, sum recurrence increments 2k+1 for k=1 through n-1.
F2: Thus a_n=3+sum_{k=1}^{n-1}(2k+1).
Verified correction F3: a_n=3+sum from k=1 to n-1 of (2k+1)
F4: The arithmetic sum becomes 2*(n-1)n/2+(n-1).
Rejected E1: a_n=3+sum from k=1 to n of (2k+1)
Next: evaluate the index-correct closed form for the twelfth term
```

## 17. pressure_expression_01

- Category: `rational_exponents_radicals`; difficulty: `hard`
- Problem: The real numbers satisfying 1/(x-1)+1/(x+1)=3/4 are x1 and x2. Find x1+x2.
- Independently verified reference: `8/3` via `sympy_expression` (`verified`)
- Complete solution: The quadratic is 3x^2-8x-3=0. Vieta gives x1+x2=8/3. Neither root is excluded.
- Remaining work: Apply Vieta's root-sum formula to the derived quadratic. Check the quadratic roots do not violate the original denominator restrictions. Report the exact rational sum.
- Remaining-reasoning review: `late_stage_facts_withheld_and_multiple_subgoals_remain`; offline late-stage facts withheld: `['F5', 'F6', 'F7', 'F8']`

### Fact inventory

- Model-facing checkpoint facts: `['F1', 'F2', 'F3', 'F4']`
- Other facts are offline late-stage solution evidence and are not supplied to the model.
- `F1` priority 100; type `domain`; dependencies `[]`: The domain excludes x=1 and x=-1 before any denominator clearing.
- `F2` priority 96; type `corrected_fact`; dependencies `['F1']`: The left side combines to ((x+1)+(x-1))/(x^2-1)=2x/(x^2-1).
- `F3` priority 92; type `equation_transform`; dependencies `['F1', 'F2']`: Cross-multiplication on the allowed domain gives 8x=3(x^2-1).
- `F4` priority 90; type `derived_fact`; dependencies `['F3']`: Rearranging gives the quadratic 3x^2-8x-3=0.
- `F5` priority 88; type `strategy`; dependencies `['F4']`: The requested sum of the two roots can be obtained by Vieta as -b/a, avoiding separate radical calculations.
- `F6` priority 58; type `validation`; dependencies `['F1', 'F4']`: Neither excluded value satisfies the derived quadratic, but the domain check must still be stated.
- `F8` priority 50; type `output_constraint`; dependencies `['F5']`: The final response should give the exact rational root sum rather than decimal approximations to individual roots.
- `F7` priority 42; type `strategy_note`; dependencies `['F4', 'F5']`: Factoring the quadratic is optional because the root sum is directly encoded in its coefficients.

### Rejected errors

- `E1` mistake: `1/(x-1)+1/(x+1)=2x/(x^2+1)`
  Correction: `1/(x-1)+1/(x+1)=2x/(x^2-1)`
  Justification: the common denominator is (x-1)(x+1)=x^2-1, not x^2+1.
  Verification: `verified` via `false_vs_true_expression`

### Original synthetic checkpoint

```text
Partial reasoning checkpoint (the problem is not yet solved):
[F1] The domain excludes x=1 and x=-1 before any denominator clearing.
[F2] The left side combines to ((x+1)+(x-1))/(x^2-1)=2x/(x^2-1).
[F3] Cross-multiplication on the allowed domain gives 8x=3(x^2-1).
[F4] Rearranging gives the quadratic 3x^2-8x-3=0.
Rejected reasoning that has been checked independently:
[E1] Rejected mistake: 1/(x-1)+1/(x+1)=2x/(x^2+1) This is false because the common denominator is (x-1)(x+1)=x^2-1, not x^2+1. Verified correction: 1/(x-1)+1/(x+1)=2x/(x^2-1) The correction is the fact F2 above, not a completed solution.
Unresolved subgoals that still require substantive reasoning:
- Apply Vieta's root-sum formula to the derived quadratic.
- Check the quadratic roots do not violate the original denominator restrictions.
- Report the exact rational sum.
The target value has not been established. Continue only after checking domain restrictions, case completeness, and the dependencies of whichever facts remain available.
```

Measured checkpoint length: **293 model tokens**

### Constructed summaries — 128-token budget

**standard_compression** — 109 tokens; valid=True; retained=['F1', 'F2', 'F3', 'F4']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: The domain excludes x=1 and x=-1 before any denominator clearing.
F2: 1/(x-1)+1/(x+1)=2x/(x^2-1)
F3: Cross-multiplication on the allowed domain gives 8x=3(x^2-1).
F4: Rearranging gives the quadratic 3x^2-8x-3=0.
Next: read the root sum from the corrected quadratic and enforce the domain
```

**correction_only** — 111 tokens; valid=True; retained=['F1', 'F2', 'F3', 'F4']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: The domain excludes x=1 and x=-1 before any denominator clearing.
Verified correction F2: 1/(x-1)+1/(x+1)=2x/(x^2-1)
F3: Cross-multiplication on the allowed domain gives 8x=3(x^2-1).
F4: Rearranging gives the quadratic 3x^2-8x-3=0.
Next: read the root sum from the corrected quadratic and enforce the domain
```

**error_aware_compression** — 115 tokens; valid=True; retained=['F1', 'F2', 'F3']; omitted=['F4']; error cost=26; displaced versus correction-only=['F4']

```text
Progress:
F1: The domain excludes x=1 and x=-1 before any denominator clearing.
Verified correction F2: 1/(x-1)+1/(x+1)=2x/(x^2-1)
F3: Cross-multiplication on the allowed domain gives 8x=3(x^2-1).
Rejected E1: 1/(x-1)+1/(x+1)=2x/(x^2+1)
Next: read the root sum from the corrected quadratic and enforce the domain
```

### Constructed summaries — 256-token budget

**standard_compression** — 109 tokens; valid=True; retained=['F1', 'F2', 'F3', 'F4']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: The domain excludes x=1 and x=-1 before any denominator clearing.
F2: 1/(x-1)+1/(x+1)=2x/(x^2-1)
F3: Cross-multiplication on the allowed domain gives 8x=3(x^2-1).
F4: Rearranging gives the quadratic 3x^2-8x-3=0.
Next: read the root sum from the corrected quadratic and enforce the domain
```

**correction_only** — 111 tokens; valid=True; retained=['F1', 'F2', 'F3', 'F4']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: The domain excludes x=1 and x=-1 before any denominator clearing.
Verified correction F2: 1/(x-1)+1/(x+1)=2x/(x^2-1)
F3: Cross-multiplication on the allowed domain gives 8x=3(x^2-1).
F4: Rearranging gives the quadratic 3x^2-8x-3=0.
Next: read the root sum from the corrected quadratic and enforce the domain
```

**error_aware_compression** — 138 tokens; valid=True; retained=['F1', 'F2', 'F3', 'F4']; omitted=[]; error cost=26; displaced versus correction-only=[]

```text
Progress:
F1: The domain excludes x=1 and x=-1 before any denominator clearing.
Verified correction F2: 1/(x-1)+1/(x+1)=2x/(x^2-1)
F3: Cross-multiplication on the allowed domain gives 8x=3(x^2-1).
F4: Rearranging gives the quadratic 3x^2-8x-3=0.
Rejected E1: 1/(x-1)+1/(x+1)=2x/(x^2+1)
Next: read the root sum from the corrected quadratic and enforce the domain
```

## 18. pressure_expression_02

- Category: `rational_exponents_radicals`; difficulty: `hard`
- Problem: Solve sqrt(x+9)-sqrt(x)=1 for real x.
- Independently verified reference: `16` via `sympy_expression` (`verified`)
- Complete solution: From 8=2sqrt(x), sqrt(x)=4. Thus x=16. Substitution gives 5-4=1.
- Remaining work: Isolate sqrt(x) and derive the sole candidate. Substitute the candidate into the unsquared original equation. Confirm domain membership and reject any extraneous alternatives.
- Remaining-reasoning review: `late_stage_facts_withheld_and_multiple_subgoals_remain`; offline late-stage facts withheld: `['F4', 'F5', 'F6', 'F7', 'F8']`

### Fact inventory

- Model-facing checkpoint facts: `['F1', 'F2', 'F3']`
- Other facts are offline late-stage solution evidence and are not supplied to the model.
- `F1` priority 100; type `domain`; dependencies `[]`: The real domain requires x>=0; both radicals are then nonnegative.
- `F3` priority 98; type `corrected_fact`; dependencies `['F2']`: Squaring correctly gives x+9=x+1+2*sqrt(x), including the cross term.
- `F2` priority 94; type `equation_transform`; dependencies `['F1']`: Rearrange to sqrt(x+9)=sqrt(x)+1 before squaring.
- `F4` priority 90; type `derived_fact`; dependencies `['F3']`: Canceling x yields 8=2*sqrt(x), which still requires isolating and squaring once more.
- `F6` priority 86; type `validation_plan`; dependencies `['F1', 'F4']`: Any candidate from the second squaring must be substituted into the original radical equation to exclude extraneous roots.
- `F5` priority 62; type `equivalence_check`; dependencies `['F1', 'F2']`: Because both sides of the rearranged equation are nonnegative on the domain, the first squaring is logically reversible.
- `F8` priority 56; type `output_constraint`; dependencies `['F6']`: The final exact solution should be stated only after evaluating both radicals for the candidate.
- `F7` priority 38; type `structural_note`; dependencies `['F1']`: The equation is monotone in x over the domain, suggesting at most one solution, but substitution remains the decisive check.

### Rejected errors

- `E1` mistake: `(sqrt(x)+1)^2=x+1`
  Correction: `(sqrt(x)+1)^2=x+1+2*sqrt(x)`
  Justification: the square of a sum includes the cross term 2*sqrt(x)*1.
  Verification: `verified` via `false_vs_true_expression`

### Original synthetic checkpoint

```text
Partial reasoning checkpoint (the problem is not yet solved):
[F1] The real domain requires x>=0; both radicals are then nonnegative.
[F2] Rearrange to sqrt(x+9)=sqrt(x)+1 before squaring.
[F3] Squaring correctly gives x+9=x+1+2*sqrt(x), including the cross term.
Rejected reasoning that has been checked independently:
[E1] Rejected mistake: (sqrt(x)+1)^2=x+1 This is false because the square of a sum includes the cross term 2*sqrt(x)*1. Verified correction: (sqrt(x)+1)^2=x+1+2*sqrt(x) The correction is the fact F3 above, not a completed solution.
Unresolved subgoals that still require substantive reasoning:
- Isolate sqrt(x) and derive the sole candidate.
- Substitute the candidate into the unsquared original equation.
- Confirm domain membership and reject any extraneous alternatives.
The target value has not been established. Continue only after checking domain restrictions, case completeness, and the dependencies of whichever facts remain available.
```

Measured checkpoint length: **232 model tokens**

### Constructed summaries — 128-token budget

**standard_compression** — 74 tokens; valid=True; retained=['F1', 'F3', 'F2']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: The real domain requires x>=0; both radicals are then nonnegative.
F3: (sqrt(x)+1)^2=x+1+2*sqrt(x)
F2: Rearrange to sqrt(x+9)=sqrt(x)+1 before squaring.
Next: finish isolation after the corrected square and verify the candidate
```

**correction_only** — 76 tokens; valid=True; retained=['F1', 'F3', 'F2']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: The real domain requires x>=0; both radicals are then nonnegative.
Verified correction F3: (sqrt(x)+1)^2=x+1+2*sqrt(x)
F2: Rearrange to sqrt(x+9)=sqrt(x)+1 before squaring.
Next: finish isolation after the corrected square and verify the candidate
```

**error_aware_compression** — 91 tokens; valid=True; retained=['F1', 'F3', 'F2']; omitted=[]; error cost=14; displaced versus correction-only=[]

```text
Progress:
F1: The real domain requires x>=0; both radicals are then nonnegative.
Verified correction F3: (sqrt(x)+1)^2=x+1+2*sqrt(x)
F2: Rearrange to sqrt(x+9)=sqrt(x)+1 before squaring.
Rejected E1: (sqrt(x)+1)^2=x+1
Next: finish isolation after the corrected square and verify the candidate
```

### Constructed summaries — 256-token budget

**standard_compression** — 74 tokens; valid=True; retained=['F1', 'F3', 'F2']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: The real domain requires x>=0; both radicals are then nonnegative.
F3: (sqrt(x)+1)^2=x+1+2*sqrt(x)
F2: Rearrange to sqrt(x+9)=sqrt(x)+1 before squaring.
Next: finish isolation after the corrected square and verify the candidate
```

**correction_only** — 76 tokens; valid=True; retained=['F1', 'F3', 'F2']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: The real domain requires x>=0; both radicals are then nonnegative.
Verified correction F3: (sqrt(x)+1)^2=x+1+2*sqrt(x)
F2: Rearrange to sqrt(x+9)=sqrt(x)+1 before squaring.
Next: finish isolation after the corrected square and verify the candidate
```

**error_aware_compression** — 91 tokens; valid=True; retained=['F1', 'F3', 'F2']; omitted=[]; error cost=14; displaced versus correction-only=[]

```text
Progress:
F1: The real domain requires x>=0; both radicals are then nonnegative.
Verified correction F3: (sqrt(x)+1)^2=x+1+2*sqrt(x)
F2: Rearrange to sqrt(x+9)=sqrt(x)+1 before squaring.
Rejected E1: (sqrt(x)+1)^2=x+1
Next: finish isolation after the corrected square and verify the candidate
```

## 19. pressure_expression_03

- Category: `rational_exponents_radicals`; difficulty: `hard`
- Problem: All real solutions of 2^(x+1)+2^(1-x)=5 have the same value of x^2. Find that value.
- Independently verified reference: `1` via `sympy_expression` (`verified`)
- Complete solution: y=2 or 1/2 gives x=1 or -1. Both satisfy the original equation. Their common x^2 is 1.
- Remaining work: Convert both positive y roots back to exponents x. Square both exponent values and establish they agree. Verify both branches satisfy the original exponential equation.
- Remaining-reasoning review: `late_stage_facts_withheld_and_multiple_subgoals_remain`; offline late-stage facts withheld: `['F5', 'F6', 'F7', 'F8']`

### Fact inventory

- Model-facing checkpoint facts: `['F1', 'F2', 'F3', 'F4']`
- Other facts are offline late-stage solution evidence and are not supplied to the model.
- `F1` priority 100; type `substitution`; dependencies `[]`: Set y=2^x, so y>0 and 2^(x+1)=2y while 2^(1-x)=2/y.
- `F3` priority 98; type `corrected_fact`; dependencies `['F2']`: Multiplying by y gives 2y^2-5y+2=0; the coefficient of y^2 remains 2.
- `F2` priority 96; type `equation_transform`; dependencies `['F1']`: The equation becomes 2y+2/y=5 on the positive domain y>0.
- `F4` priority 90; type `derived_fact`; dependencies `['F3']`: The quadratic factors as (2y-1)(y-2)=0.
- `F5` priority 86; type `domain_check`; dependencies `['F1', 'F4']`: Both roots y=1/2 and y=2 satisfy the required positivity condition.
- `F6` priority 84; type `inverse_substitution`; dependencies `['F1', 'F5']`: Converting back requires x=log_2(y), giving two opposite real exponents.
- `F7` priority 78; type `goal_constraint`; dependencies `['F6']`: The prompt asks for their common squared value, so both exponent branches must be checked before concluding.
- `F8` priority 42; type `cross_check`; dependencies `['F2', 'F6']`: Substitution into the original symmetric expression can verify both branches without relying only on factorization.

### Rejected errors

- `E1` mistake: `multiplying by y gives y^2-5y+2=0`
  Correction: `multiplying by y gives 2y^2-5y+2=0`
  Justification: the term 2y multiplied by y is 2y^2, so its coefficient cannot be dropped.
  Verification: `verified` via `false_vs_true_expression`

### Original synthetic checkpoint

```text
Partial reasoning checkpoint (the problem is not yet solved):
[F1] Set y=2^x, so y>0 and 2^(x+1)=2y while 2^(1-x)=2/y.
[F2] The equation becomes 2y+2/y=5 on the positive domain y>0.
[F3] Multiplying by y gives 2y^2-5y+2=0; the coefficient of y^2 remains 2.
[F4] The quadratic factors as (2y-1)(y-2)=0.
Rejected reasoning that has been checked independently:
[E1] Rejected mistake: multiplying by y gives y^2-5y+2=0 This is false because the term 2y multiplied by y is 2y^2, so its coefficient cannot be dropped. Verified correction: multiplying by y gives 2y^2-5y+2=0 The correction is the fact F3 above, not a completed solution.
Unresolved subgoals that still require substantive reasoning:
- Convert both positive y roots back to exponents x.
- Square both exponent values and establish they agree.
- Verify both branches satisfy the original exponential equation.
The target value has not been established. Continue only after checking domain restrictions, case completeness, and the dependencies of whichever facts remain available.
```

Measured checkpoint length: **285 model tokens**

### Constructed summaries — 128-token budget

**standard_compression** — 114 tokens; valid=True; retained=['F1', 'F3', 'F2', 'F4']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: Set y=2^x, so y>0 and 2^(x+1)=2y while 2^(1-x)=2/y.
F3: multiplying by y gives 2y^2-5y+2=0
F2: The equation becomes 2y+2/y=5 on the positive domain y>0.
F4: The quadratic factors as (2y-1)(y-2)=0.
Next: map both quadratic roots through log base two and compare squares
```

**correction_only** — 116 tokens; valid=True; retained=['F1', 'F3', 'F2', 'F4']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: Set y=2^x, so y>0 and 2^(x+1)=2y while 2^(1-x)=2/y.
Verified correction F3: multiplying by y gives 2y^2-5y+2=0
F2: The equation becomes 2y+2/y=5 on the positive domain y>0.
F4: The quadratic factors as (2y-1)(y-2)=0.
Next: map both quadratic roots through log base two and compare squares
```

**error_aware_compression** — 115 tokens; valid=True; retained=['F1', 'F3', 'F2']; omitted=['F4']; error cost=18; displaced versus correction-only=['F4']

```text
Progress:
F1: Set y=2^x, so y>0 and 2^(x+1)=2y while 2^(1-x)=2/y.
Verified correction F3: multiplying by y gives 2y^2-5y+2=0
F2: The equation becomes 2y+2/y=5 on the positive domain y>0.
Rejected E1: multiplying by y gives y^2-5y+2=0
Next: map both quadratic roots through log base two and compare squares
```

### Constructed summaries — 256-token budget

**standard_compression** — 114 tokens; valid=True; retained=['F1', 'F3', 'F2', 'F4']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: Set y=2^x, so y>0 and 2^(x+1)=2y while 2^(1-x)=2/y.
F3: multiplying by y gives 2y^2-5y+2=0
F2: The equation becomes 2y+2/y=5 on the positive domain y>0.
F4: The quadratic factors as (2y-1)(y-2)=0.
Next: map both quadratic roots through log base two and compare squares
```

**correction_only** — 116 tokens; valid=True; retained=['F1', 'F3', 'F2', 'F4']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: Set y=2^x, so y>0 and 2^(x+1)=2y while 2^(1-x)=2/y.
Verified correction F3: multiplying by y gives 2y^2-5y+2=0
F2: The equation becomes 2y+2/y=5 on the positive domain y>0.
F4: The quadratic factors as (2y-1)(y-2)=0.
Next: map both quadratic roots through log base two and compare squares
```

**error_aware_compression** — 135 tokens; valid=True; retained=['F1', 'F3', 'F2', 'F4']; omitted=[]; error cost=18; displaced versus correction-only=[]

```text
Progress:
F1: Set y=2^x, so y>0 and 2^(x+1)=2y while 2^(1-x)=2/y.
Verified correction F3: multiplying by y gives 2y^2-5y+2=0
F2: The equation becomes 2y+2/y=5 on the positive domain y>0.
F4: The quadratic factors as (2y-1)(y-2)=0.
Rejected E1: multiplying by y gives y^2-5y+2=0
Next: map both quadratic roots through log base two and compare squares
```

## 20. pressure_expression_04

- Category: `rational_exponents_radicals`; difficulty: `hard`
- Problem: For x>1, solve x^(log base 2 of x)=16.
- Independently verified reference: `4` via `sympy_expression` (`verified`)
- Complete solution: The domain selects y=2. Thus x=2^2=4. Indeed 4^(log_2 4)=4^2=16.
- Remaining work: Use the x>1 condition to select the valid logarithm branch. Convert the selected logarithm value back to x. Substitute x into the original power equation for verification.
- Remaining-reasoning review: `late_stage_facts_withheld_and_multiple_subgoals_remain`; offline late-stage facts withheld: `['F5', 'F6', 'F7', 'F8']`

### Fact inventory

- Model-facing checkpoint facts: `['F1', 'F2', 'F3', 'F4']`
- Other facts are offline late-stage solution evidence and are not supplied to the model.
- `F1` priority 100; type `substitution_domain`; dependencies `[]`: Let y=log_2(x); because x>1, the transformed variable satisfies y>0 and x=2^y.
- `F4` priority 98; type `corrected_fact`; dependencies `['F1', 'F3']`: The equation y^2=4 has y=2 or y=-2, but the original condition x>1 implies y>0, so retain y=2 only.
- `F2` priority 96; type `equation_transform`; dependencies `['F1']`: Then x^(log_2 x)=(2^y)^y=2^(y^2).
- `F3` priority 94; type `derived_fact`; dependencies `['F2']`: Since 16=2^4 and the base 2 exponential is injective, y^2=4.
- `F5` priority 88; type `inverse_substitution`; dependencies `['F1', 'F4']`: Convert back with x=2^y after enforcing the sign constraint, rather than treating y itself as x.
- `F6` priority 70; type `extraneous_branch`; dependencies `['F1', 'F3', 'F4']`: The discarded value y=-2 would correspond to x=1/4 and violates x>1 even though it satisfies the transformed squared equation.
- `F7` priority 62; type `validation_plan`; dependencies `['F5']`: A final substitution should evaluate x^(log_2 x) exactly as a power of two.
- `F8` priority 44; type `domain_justification`; dependencies `['F1']`: Taking logarithms is safe because x is positive under the stronger supplied condition x>1.

### Rejected errors

- `E1` mistake: `y^2=4 implies y=4`
  Correction: `y^2=4 implies y=2 or y=-2; x>1 selects y=2`
  Justification: solving a square equation requires both square-root branches before applying the domain constraint.
  Verification: `verified` via `false_vs_true_expression`

### Original synthetic checkpoint

```text
Partial reasoning checkpoint (the problem is not yet solved):
[F1] Let y=log_2(x); because x>1, the transformed variable satisfies y>0 and x=2^y.
[F2] Then x^(log_2 x)=(2^y)^y=2^(y^2).
[F3] Since 16=2^4 and the base 2 exponential is injective, y^2=4.
[F4] The equation y^2=4 has y=2 or y=-2, but the original condition x>1 implies y>0, so retain y=2 only.
Rejected reasoning that has been checked independently:
[E1] Rejected mistake: y^2=4 implies y=4 This is false because solving a square equation requires both square-root branches before applying the domain constraint. Verified correction: y^2=4 implies y=2 or y=-2; x>1 selects y=2 The correction is the fact F4 above, not a completed solution.
Unresolved subgoals that still require substantive reasoning:
- Use the x>1 condition to select the valid logarithm branch.
- Convert the selected logarithm value back to x.
- Substitute x into the original power equation for verification.
The target value has not been established. Continue only after checking domain restrictions, case completeness, and the dependencies of whichever facts remain available.
```

Measured checkpoint length: **294 model tokens**

### Constructed summaries — 128-token budget

**standard_compression** — 95 tokens; valid=True; retained=['F1', 'F4', 'F2', 'F3']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: Let y=log_2(x)>0, so x=2^y.
F4: y^2=4 implies y=2 or y=-2; x>1 selects y=2
F2: Then x^(log_2 x)=2^(y^2).
F3: Since 16=2^4, y^2=4.
Next: Recover x and check the original equation.
```

**correction_only** — 97 tokens; valid=True; retained=['F1', 'F4', 'F2', 'F3']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: Let y=log_2(x)>0, so x=2^y.
Verified correction F4: y^2=4 implies y=2 or y=-2; x>1 selects y=2
F2: Then x^(log_2 x)=2^(y^2).
F3: Since 16=2^4, y^2=4.
Next: Recover x and check the original equation.
```

**error_aware_compression** — 111 tokens; valid=True; retained=['F1', 'F4', 'F2', 'F3']; omitted=[]; error cost=13; displaced versus correction-only=[]

```text
Progress:
F1: Let y=log_2(x)>0, so x=2^y.
Verified correction F4: y^2=4 implies y=2 or y=-2; x>1 selects y=2
F2: Then x^(log_2 x)=2^(y^2).
F3: Since 16=2^4, y^2=4.
Rejected E1: y^2=4 implies y=4
Next: Recover x and check the original equation.
```

### Constructed summaries — 256-token budget

**standard_compression** — 95 tokens; valid=True; retained=['F1', 'F4', 'F2', 'F3']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: Let y=log_2(x)>0, so x=2^y.
F4: y^2=4 implies y=2 or y=-2; x>1 selects y=2
F2: Then x^(log_2 x)=2^(y^2).
F3: Since 16=2^4, y^2=4.
Next: Recover x and check the original equation.
```

**correction_only** — 97 tokens; valid=True; retained=['F1', 'F4', 'F2', 'F3']; omitted=[]; error cost=0; displaced versus correction-only=[]

```text
Progress:
F1: Let y=log_2(x)>0, so x=2^y.
Verified correction F4: y^2=4 implies y=2 or y=-2; x>1 selects y=2
F2: Then x^(log_2 x)=2^(y^2).
F3: Since 16=2^4, y^2=4.
Next: Recover x and check the original equation.
```

**error_aware_compression** — 111 tokens; valid=True; retained=['F1', 'F4', 'F2', 'F3']; omitted=[]; error cost=13; displaced versus correction-only=[]

```text
Progress:
F1: Let y=log_2(x)>0, so x=2^y.
Verified correction F4: y^2=4 implies y=2 or y=-2; x>1 selects y=2
F2: Then x^(log_2 x)=2^(y^2).
F3: Since 16=2^4, y^2=4.
Rejected E1: y^2=4 implies y=4
Next: Recover x and check the original equation.
```

# Design warnings

These are disclosed limitations, not validation bypasses.

```json
[
  {
    "problem_id": "pressure_algebra_01",
    "reason": "checkpoint_tokens_outside_design_target_512_1024:386"
  },
  {
    "problem_id": "pressure_algebra_01",
    "reason": "no_budget_pressure:256"
  },
  {
    "problem_id": "pressure_algebra_02",
    "reason": "checkpoint_tokens_outside_design_target_512_1024:356"
  },
  {
    "problem_id": "pressure_algebra_02",
    "reason": "no_budget_pressure:256"
  },
  {
    "problem_id": "pressure_algebra_03",
    "reason": "checkpoint_tokens_outside_design_target_512_1024:292"
  },
  {
    "problem_id": "pressure_algebra_03",
    "reason": "no_budget_pressure:128"
  },
  {
    "problem_id": "pressure_algebra_03",
    "reason": "no_budget_pressure:256"
  },
  {
    "problem_id": "pressure_algebra_04",
    "reason": "checkpoint_tokens_outside_design_target_512_1024:291"
  },
  {
    "problem_id": "pressure_algebra_04",
    "reason": "no_budget_pressure:256"
  },
  {
    "problem_id": "pressure_number_01",
    "reason": "checkpoint_tokens_outside_design_target_512_1024:358"
  },
  {
    "problem_id": "pressure_number_01",
    "reason": "no_budget_pressure:256"
  },
  {
    "problem_id": "pressure_number_02",
    "reason": "checkpoint_tokens_outside_design_target_512_1024:394"
  },
  {
    "problem_id": "pressure_number_02",
    "reason": "no_budget_pressure:256"
  },
  {
    "problem_id": "pressure_number_03",
    "reason": "checkpoint_tokens_outside_design_target_512_1024:418"
  },
  {
    "problem_id": "pressure_number_03",
    "reason": "no_budget_pressure:256"
  },
  {
    "problem_id": "pressure_number_04",
    "reason": "checkpoint_tokens_outside_design_target_512_1024:375"
  },
  {
    "problem_id": "pressure_number_04",
    "reason": "no_budget_pressure:256"
  },
  {
    "problem_id": "pressure_comb_01",
    "reason": "checkpoint_tokens_outside_design_target_512_1024:278"
  },
  {
    "problem_id": "pressure_comb_01",
    "reason": "no_budget_pressure:256"
  },
  {
    "problem_id": "pressure_comb_02",
    "reason": "checkpoint_tokens_outside_design_target_512_1024:305"
  },
  {
    "problem_id": "pressure_comb_02",
    "reason": "no_budget_pressure:256"
  },
  {
    "problem_id": "pressure_comb_03",
    "reason": "checkpoint_tokens_outside_design_target_512_1024:313"
  },
  {
    "problem_id": "pressure_comb_03",
    "reason": "no_budget_pressure:256"
  },
  {
    "problem_id": "pressure_comb_04",
    "reason": "checkpoint_tokens_outside_design_target_512_1024:348"
  },
  {
    "problem_id": "pressure_comb_04",
    "reason": "no_budget_pressure:256"
  },
  {
    "problem_id": "pressure_sequence_01",
    "reason": "checkpoint_tokens_outside_design_target_512_1024:277"
  },
  {
    "problem_id": "pressure_sequence_01",
    "reason": "no_budget_pressure:128"
  },
  {
    "problem_id": "pressure_sequence_01",
    "reason": "no_budget_pressure:256"
  },
  {
    "problem_id": "pressure_sequence_02",
    "reason": "checkpoint_tokens_outside_design_target_512_1024:303"
  },
  {
    "problem_id": "pressure_sequence_02",
    "reason": "no_budget_pressure:256"
  },
  {
    "problem_id": "pressure_sequence_03",
    "reason": "checkpoint_tokens_outside_design_target_512_1024:292"
  },
  {
    "problem_id": "pressure_sequence_03",
    "reason": "no_budget_pressure:128"
  },
  {
    "problem_id": "pressure_sequence_03",
    "reason": "no_budget_pressure:256"
  },
  {
    "problem_id": "pressure_sequence_04",
    "reason": "checkpoint_tokens_outside_design_target_512_1024:280"
  },
  {
    "problem_id": "pressure_sequence_04",
    "reason": "no_budget_pressure:256"
  },
  {
    "problem_id": "pressure_expression_01",
    "reason": "checkpoint_tokens_outside_design_target_512_1024:293"
  },
  {
    "problem_id": "pressure_expression_01",
    "reason": "no_budget_pressure:256"
  },
  {
    "problem_id": "pressure_expression_02",
    "reason": "checkpoint_tokens_outside_design_target_512_1024:232"
  },
  {
    "problem_id": "pressure_expression_02",
    "reason": "no_budget_pressure:128"
  },
  {
    "problem_id": "pressure_expression_02",
    "reason": "no_budget_pressure:256"
  },
  {
    "problem_id": "pressure_expression_03",
    "reason": "checkpoint_tokens_outside_design_target_512_1024:285"
  },
  {
    "problem_id": "pressure_expression_03",
    "reason": "no_budget_pressure:256"
  },
  {
    "problem_id": "pressure_expression_04",
    "reason": "checkpoint_tokens_outside_design_target_512_1024:294"
  },
  {
    "problem_id": "pressure_expression_04",
    "reason": "no_budget_pressure:128"
  },
  {
    "problem_id": "pressure_expression_04",
    "reason": "no_budget_pressure:256"
  }
]
```
