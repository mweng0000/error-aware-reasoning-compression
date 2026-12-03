# Controlled synthetic reasoning-error dataset audit

Dataset version: `synthetic_reasoning_errors_v2_grounded_references`  
Dataset fingerprint: `68ef4fc4ee490cefbb2b967e6509ea1b917e795aa2188f1a33d17a674db3b9ca`  
Records: **30**  
Validation: **PASS**

Category distribution: `{"algebraic_manipulation": 5, "arithmetic_calculations": 5, "exponents_radicals": 5, "fractions_rational_expressions": 5, "modular_arithmetic": 5, "sequences_series": 5}`  
Difficulty distribution: `{"medium": 17, "medium-hard": 13}`  
Error-structure distribution: `{"isolated_calculation": 23, "rejected_approach": 7}`

The checkpoints and errors below are artificially constructed. Reference answers are audit/evaluation data and are never inserted into continuation prompts.

## 1. synthetic_arithmetic_01

- Category: `arithmetic_calculations`; difficulty: `medium`; structure: `isolated_calculation`
- Problem: Evaluate ((375 × 48) - 1260) ÷ 15 + 37.
- Reference answer: `1153`
- Injected mistake: `375×48=17000`
- Verified correction: `375×48=18000`
- Verification: `verified` via `sympy_exact_equality`
- Remaining reasoning:
  1. Subtract 1260 from the corrected product.
  2. Divide the result by 15.
  3. Add 37.

### Four reasoning states

**no_compression**

```text
Compute the large product first. Established: 300×48=14400 and 75×48=3600. I initially wrote 375×48=17000. That is rejected. Verified correction: 375×48=18000. Continue with the subtraction, division, and final addition.
```

**standard_compression**

```text
Established correct progress:
- 300×48=14400
- 75×48=3600
- Current verified fact: 375×48=18000
Next objective: apply the remaining subtraction, division, and addition
```

**correction_only**

```text
Established correct progress:
- 300×48=14400
- 75×48=3600
- Current verified fact: 375×48=18000
Next objective: apply the remaining subtraction, division, and addition
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
```

**error_aware_compression**

```text
Established correct progress:
- 300×48=14400
- 75×48=3600
- Current verified fact: 375×48=18000
Next objective: apply the remaining subtraction, division, and addition
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
Rejected error: 375×48=17000 This rejected step is false and must not be reused.
```

## 2. synthetic_arithmetic_02

- Category: `arithmetic_calculations`; difficulty: `medium`; structure: `isolated_calculation`
- Problem: A warehouse has 840 units. It sells 3/8 of them, receives 276 new units, and packs all remaining units equally into 9 crates. How many units are in each crate?
- Reference answer: `89`
- Injected mistake: `840-315=535`
- Verified correction: `840-315=525`
- Verification: `verified` via `sympy_exact_equality`
- Remaining reasoning:
  1. Add the 276 delivered units.
  2. Divide the resulting inventory by 9.
  3. Interpret the quotient as units per crate.

### Four reasoning states

**no_compression**

```text
First determine the sold amount: 840×3/8=315. Rejected mistake: 840-315=535. That subtraction is false. Verified correction: 840-315=525. The delivery still must be added and the resulting inventory divided among 9 crates.
```

**standard_compression**

```text
Established correct progress:
- 840×3/8=315 units were sold
- Current verified fact: 840-315=525
Next objective: add the delivery and divide the inventory equally among the crates
```

**correction_only**

```text
Established correct progress:
- 840×3/8=315 units were sold
- Current verified fact: 840-315=525
Next objective: add the delivery and divide the inventory equally among the crates
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
```

**error_aware_compression**

```text
Established correct progress:
- 840×3/8=315 units were sold
- Current verified fact: 840-315=525
Next objective: add the delivery and divide the inventory equally among the crates
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
Rejected error: 840-315=535 This rejected step is false and must not be reused.
```

## 3. synthetic_arithmetic_03

- Category: `arithmetic_calculations`; difficulty: `medium`; structure: `isolated_calculation`
- Problem: Compute 47×36 + 18×24 - 275.
- Reference answer: `1849`
- Injected mistake: `47×36=1592`
- Verified correction: `47×36=1692`
- Verification: `verified` via `sympy_exact_equality`
- Remaining reasoning:
  1. Compute 18×24.
  2. Add the two products.
  3. Subtract 275.

### Four reasoning states

**no_compression**

```text
Split the first product as 47×(30+6). The partial products are 1410 and 282. I combined them as 47×36=1592; reject that addition. Verified correction: 47×36=1692. The second product, combination, and subtraction remain.
```

**standard_compression**

```text
Established correct progress:
- 47×30=1410
- 47×6=282
- Current verified fact: 47×36=1692
Next objective: compute the other product and finish the indicated operations
```

**correction_only**

```text
Established correct progress:
- 47×30=1410
- 47×6=282
- Current verified fact: 47×36=1692
Next objective: compute the other product and finish the indicated operations
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
```

**error_aware_compression**

```text
Established correct progress:
- 47×30=1410
- 47×6=282
- Current verified fact: 47×36=1692
Next objective: compute the other product and finish the indicated operations
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
Rejected error: 47×36=1592 This rejected step is false and must not be reused.
```

## 4. synthetic_arithmetic_04

- Category: `arithmetic_calculations`; difficulty: `medium`; structure: `isolated_calculation`
- Problem: Evaluate (1250 - 37×18)×7 + 96.
- Reference answer: `4184`
- Injected mistake: `37×18=646`
- Verified correction: `37×18=666`
- Verification: `verified` via `sympy_exact_equality`
- Remaining reasoning:
  1. Subtract the corrected product from 1250.
  2. Multiply that difference by 7.
  3. Add 96.

### Four reasoning states

**no_compression**

```text
Respect the parentheses and multiply first. I used 37×18=646, which is rejected because the partial products are 37×10=370 and 37×8=296. Verified correction: 37×18=666. The parenthesized subtraction and the outside operations remain.
```

**standard_compression**

```text
Established correct progress:
- 37×10=370
- 37×8=296
- Current verified fact: 37×18=666
Next objective: finish the parenthesized subtraction, multiplication, and addition
```

**correction_only**

```text
Established correct progress:
- 37×10=370
- 37×8=296
- Current verified fact: 37×18=666
Next objective: finish the parenthesized subtraction, multiplication, and addition
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
```

**error_aware_compression**

```text
Established correct progress:
- 37×10=370
- 37×8=296
- Current verified fact: 37×18=666
Next objective: finish the parenthesized subtraction, multiplication, and addition
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
Rejected error: 37×18=646 This rejected step is false and must not be reused.
```

## 5. synthetic_arithmetic_05

- Category: `arithmetic_calculations`; difficulty: `medium-hard`; structure: `isolated_calculation`
- Problem: Evaluate (64×125 + 36×75)÷25 - 84.
- Reference answer: `344`
- Injected mistake: `64×125=7500`
- Verified correction: `64×125=8000`
- Verification: `verified` via `sympy_exact_equality`
- Remaining reasoning:
  1. Compute 36×75.
  2. Add the two products and divide by 25.
  3. Subtract 84.

### Four reasoning states

**no_compression**

```text
Work on the products before dividing. For 64×125 I grouped 8×125=1000, so eight such groups are needed. I nevertheless wrote 64×125=7500; reject that. Verified correction: 64×125=8000. The other product, sum, division, and subtraction remain.
```

**standard_compression**

```text
Established correct progress:
- 8×125=1000
- 64 contains eight groups of 8
- Current verified fact: 64×125=8000
Next objective: evaluate the remaining product and outer operations
```

**correction_only**

```text
Established correct progress:
- 8×125=1000
- 64 contains eight groups of 8
- Current verified fact: 64×125=8000
Next objective: evaluate the remaining product and outer operations
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
```

**error_aware_compression**

```text
Established correct progress:
- 8×125=1000
- 64 contains eight groups of 8
- Current verified fact: 64×125=8000
Next objective: evaluate the remaining product and outer operations
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
Rejected error: 64×125=7500 This rejected step is false and must not be reused.
```

## 6. synthetic_algebra_01

- Category: `algebraic_manipulation`; difficulty: `medium`; structure: `isolated_calculation`
- Problem: Solve 3(2x-5)-4(x+1)=29 for x.
- Reference answer: `24`
- Injected mistake: `-4(x+1)=-4x+1`
- Verified correction: `-4(x+1)=-4x-4`
- Verification: `verified` via `sympy_exact_equality`
- Remaining reasoning:
  1. Combine like terms on the left.
  2. Isolate x.
  3. Substitute back to check.

### Four reasoning states

**no_compression**

```text
Distribute through both parentheses. The first term gives 6x-15. I wrote -4(x+1)=-4x+1, losing the sign on the constant; reject it. Verified correction: -4(x+1)=-4x-4. Combining like terms and solving still remain.
```

**standard_compression**

```text
Established correct progress:
- 3(2x-5)=6x-15
- Current verified fact: -4(x+1)=-4x-4
Next objective: combine the corrected expansion and solve the resulting linear equation
```

**correction_only**

```text
Established correct progress:
- 3(2x-5)=6x-15
- Current verified fact: -4(x+1)=-4x-4
Next objective: combine the corrected expansion and solve the resulting linear equation
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
```

**error_aware_compression**

```text
Established correct progress:
- 3(2x-5)=6x-15
- Current verified fact: -4(x+1)=-4x-4
Next objective: combine the corrected expansion and solve the resulting linear equation
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
Rejected error: -4(x+1)=-4x+1 This rejected step is false and must not be reused.
```

## 7. synthetic_algebra_02

- Category: `algebraic_manipulation`; difficulty: `medium-hard`; structure: `isolated_calculation`
- Problem: Solve (5y-7)/3 + (y+2)/2 = 11 for y.
- Reference answer: `74/13`
- Injected mistake: `2(5y-7)=10y-7`
- Verified correction: `2(5y-7)=10y-14`
- Verification: `verified` via `sympy_exact_equality`
- Remaining reasoning:
  1. Expand 3(y+2).
  2. Collect variable and constant terms.
  3. Solve and check the rational value.

### Four reasoning states

**no_compression**

```text
Multiply the equation by 6 to obtain 2(5y-7)+3(y+2)=66. I expanded 2(5y-7)=10y-7; reject this distribution. Verified correction: 2(5y-7)=10y-14. The other expansion, collection of terms, and division remain.
```

**standard_compression**

```text
Established correct progress:
- The least common denominator is 6
- Multiplying by 6 gives 2(5y-7)+3(y+2)=66
- Current verified fact: 2(5y-7)=10y-14
Next objective: finish expansion and solve the cleared linear equation
```

**correction_only**

```text
Established correct progress:
- The least common denominator is 6
- Multiplying by 6 gives 2(5y-7)+3(y+2)=66
- Current verified fact: 2(5y-7)=10y-14
Next objective: finish expansion and solve the cleared linear equation
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
```

**error_aware_compression**

```text
Established correct progress:
- The least common denominator is 6
- Multiplying by 6 gives 2(5y-7)+3(y+2)=66
- Current verified fact: 2(5y-7)=10y-14
Next objective: finish expansion and solve the cleared linear equation
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
Rejected error: 2(5y-7)=10y-7 This rejected step is false and must not be reused.
```

## 8. synthetic_algebra_03

- Category: `algebraic_manipulation`; difficulty: `medium`; structure: `isolated_calculation`
- Problem: For P(x)=2x^3-5x^2-4x+12, compute P(3)+P(-1).
- Reference answer: `18`
- Injected mistake: `-5(3^2)=-15`
- Verified correction: `-5(3^2)=-45`
- Verification: `verified` via `sympy_exact_equality`
- Remaining reasoning:
  1. Combine the four terms to obtain P(3).
  2. Evaluate P(-1).
  3. Add the two polynomial values.

### Four reasoning states

**no_compression**

```text
Substitute x=3 term by term: 2(3^3)=54 and -4(3)=-12. I wrote -5(3^2)=-15; reject that product. Verified correction: -5(3^2)=-45. Both polynomial values must still be assembled and added.
```

**standard_compression**

```text
Established correct progress:
- 2(3^3)=54
- -4(3)=-12
- Current verified fact: -5(3^2)=-45
Next objective: finish both substitutions and add their values
```

**correction_only**

```text
Established correct progress:
- 2(3^3)=54
- -4(3)=-12
- Current verified fact: -5(3^2)=-45
Next objective: finish both substitutions and add their values
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
```

**error_aware_compression**

```text
Established correct progress:
- 2(3^3)=54
- -4(3)=-12
- Current verified fact: -5(3^2)=-45
Next objective: finish both substitutions and add their values
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
Rejected error: -5(3^2)=-15 This rejected step is false and must not be reused.
```

## 9. synthetic_algebra_04

- Category: `algebraic_manipulation`; difficulty: `medium-hard`; structure: `isolated_calculation`
- Problem: The system 2x+3y=19 and x-y=2 has one solution. Find x^2+y^2.
- Reference answer: `34`
- Injected mistake: `2(y+2)=2y+2`
- Verified correction: `2(y+2)=2y+4`
- Verification: `verified` via `sympy_exact_equality`
- Remaining reasoning:
  1. Combine terms and solve for y.
  2. Recover x from x=y+2.
  3. Compute x^2+y^2.

### Four reasoning states

**no_compression**

```text
From x-y=2, write x=y+2 and substitute into the first equation. I expanded 2(y+2)=2y+2; that distribution is rejected. Verified correction: 2(y+2)=2y+4. Solving for both variables and evaluating the requested expression remain.
```

**standard_compression**

```text
Established correct progress:
- x=y+2
- Substitution gives 2(y+2)+3y=19
- Current verified fact: 2(y+2)=2y+4
Next objective: solve the substituted system and evaluate the requested quadratic expression
```

**correction_only**

```text
Established correct progress:
- x=y+2
- Substitution gives 2(y+2)+3y=19
- Current verified fact: 2(y+2)=2y+4
Next objective: solve the substituted system and evaluate the requested quadratic expression
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
```

**error_aware_compression**

```text
Established correct progress:
- x=y+2
- Substitution gives 2(y+2)+3y=19
- Current verified fact: 2(y+2)=2y+4
Next objective: solve the substituted system and evaluate the requested quadratic expression
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
Rejected error: 2(y+2)=2y+2 This rejected step is false and must not be reused.
```

## 10. synthetic_algebra_05

- Category: `algebraic_manipulation`; difficulty: `medium-hard`; structure: `isolated_calculation`
- Problem: If z satisfies 4(3z-2)-2(2z+5)=5z+9, find 2z-3.
- Reference answer: `15`
- Injected mistake: `-2(2z+5)=-4z+10`
- Verified correction: `-2(2z+5)=-4z-10`
- Verification: `verified` via `sympy_exact_equality`
- Remaining reasoning:
  1. Combine the expanded left-hand terms.
  2. Solve the resulting equation for z.
  3. Evaluate 2z-3.

### Four reasoning states

**no_compression**

```text
Expand the left side. The first product is 12z-8. I used -2(2z+5)=-4z+10, which incorrectly changes the constant's sign; reject it. Verified correction: -2(2z+5)=-4z-10. The equation must still be solved before evaluating 2z-3.
```

**standard_compression**

```text
Established correct progress:
- 4(3z-2)=12z-8
- Current verified fact: -2(2z+5)=-4z-10
Next objective: solve the corrected equation and then evaluate the requested expression
```

**correction_only**

```text
Established correct progress:
- 4(3z-2)=12z-8
- Current verified fact: -2(2z+5)=-4z-10
Next objective: solve the corrected equation and then evaluate the requested expression
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
```

**error_aware_compression**

```text
Established correct progress:
- 4(3z-2)=12z-8
- Current verified fact: -2(2z+5)=-4z-10
Next objective: solve the corrected equation and then evaluate the requested expression
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
Rejected error: -2(2z+5)=-4z+10 This rejected step is false and must not be reused.
```

## 11. synthetic_fraction_01

- Category: `fractions_rational_expressions`; difficulty: `medium`; structure: `isolated_calculation`
- Problem: Compute 3/4 + 5/6 - 7/12.
- Reference answer: `1`
- Injected mistake: `3/4=6/12`
- Verified correction: `3/4=9/12`
- Verification: `verified` via `sympy_exact_equality`
- Remaining reasoning:
  1. Convert 5/6 to twelfths.
  2. Combine the three signed numerators.
  3. Simplify the resulting fraction.

### Four reasoning states

**no_compression**

```text
Use denominator 12. Rejected mistake: 3/4=6/12. This conversion fails because numerator and denominator were not scaled by the same factor. Verified correction: 3/4=9/12. The other conversion and the addition/subtraction remain.
```

**standard_compression**

```text
Established correct progress:
- 12 is a common denominator
- Current verified fact: 3/4=9/12
Next objective: convert the remaining fraction and combine all terms
```

**correction_only**

```text
Established correct progress:
- 12 is a common denominator
- Current verified fact: 3/4=9/12
Next objective: convert the remaining fraction and combine all terms
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
```

**error_aware_compression**

```text
Established correct progress:
- 12 is a common denominator
- Current verified fact: 3/4=9/12
Next objective: convert the remaining fraction and combine all terms
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
Rejected error: 3/4=6/12 This rejected step is false and must not be reused.
```

## 12. synthetic_fraction_02

- Category: `fractions_rational_expressions`; difficulty: `medium`; structure: `rejected_approach`
- Problem: Compute (7/9) ÷ (14/15) + 5/6.
- Reference answer: `5/3`
- Injected mistake: `(7/9)÷(14/15)=(7/9)(14/15)`
- Verified correction: `(7/9)÷(14/15)=(7/9)(15/14)`
- Verification: `verified` via `sympy_exact_equality`
- Remaining reasoning:
  1. Cancel and multiply the corrected product.
  2. Add 5/6.
  3. Reduce the result.

### Four reasoning states

**no_compression**

```text
Division by a fraction requires multiplying by its reciprocal. I wrote (7/9)÷(14/15)=(7/9)(14/15), which keeps rather than inverts the divisor; reject it. Verified correction: (7/9)÷(14/15)=(7/9)(15/14). Cancellation and the final addition remain.
```

**standard_compression**

```text
Established correct progress:
- Fraction division is converted to multiplication by a reciprocal
- Current verified fact: (7/9)÷(14/15)=(7/9)(15/14)
Next objective: simplify the reciprocal product and add the remaining fraction
```

**correction_only**

```text
Established correct progress:
- Fraction division is converted to multiplication by a reciprocal
- Current verified fact: (7/9)÷(14/15)=(7/9)(15/14)
Next objective: simplify the reciprocal product and add the remaining fraction
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
```

**error_aware_compression**

```text
Established correct progress:
- Fraction division is converted to multiplication by a reciprocal
- Current verified fact: (7/9)÷(14/15)=(7/9)(15/14)
Next objective: simplify the reciprocal product and add the remaining fraction
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
Rejected error: (7/9)÷(14/15)=(7/9)(14/15) This rejected step is false and must not be reused.
```

## 13. synthetic_fraction_03

- Category: `fractions_rational_expressions`; difficulty: `medium-hard`; structure: `rejected_approach`
- Problem: Evaluate (x^2-9)/(x-3) + 2/(x+1) at x=5.
- Reference answer: `25/3`
- Injected mistake: `(x^2-9)/(x-3)=x-3`
- Verified correction: `(x^2-9)/(x-3)=x+3`
- Verification: `verified` via `sympy_exact_equality`
- Remaining reasoning:
  1. Substitute x=5 into the simplified first term.
  2. Evaluate 2/(x+1) at x=5.
  3. Add the two values.

### Four reasoning states

**no_compression**

```text
Factor x^2-9=(x-3)(x+3). I canceled x-3 and wrote (x^2-9)/(x-3)=x-3; reject that remaining factor. Verified correction: (x^2-9)/(x-3)=x+3 for x≠3. Substitution into both terms and addition remain.
```

**standard_compression**

```text
Established correct progress:
- x^2-9=(x-3)(x+3)
- The evaluation point x=5 is allowed
- Current verified fact: (x^2-9)/(x-3)=x+3
Next objective: substitute the evaluation point and combine the rational values
```

**correction_only**

```text
Established correct progress:
- x^2-9=(x-3)(x+3)
- The evaluation point x=5 is allowed
- Current verified fact: (x^2-9)/(x-3)=x+3
Next objective: substitute the evaluation point and combine the rational values
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
```

**error_aware_compression**

```text
Established correct progress:
- x^2-9=(x-3)(x+3)
- The evaluation point x=5 is allowed
- Current verified fact: (x^2-9)/(x-3)=x+3
Next objective: substitute the evaluation point and combine the rational values
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
Rejected error: (x^2-9)/(x-3)=x-3 This rejected step is false and must not be reused.
```

## 14. synthetic_fraction_04

- Category: `fractions_rational_expressions`; difficulty: `medium`; structure: `isolated_calculation`
- Problem: Solve (2/5)x - 3/4 = 7/20 for x.
- Reference answer: `11/4`
- Injected mistake: `3/4=12/20`
- Verified correction: `3/4=15/20`
- Verification: `verified` via `sympy_exact_equality`
- Remaining reasoning:
  1. Add the fractions on the right.
  2. Multiply by the reciprocal of 2/5.
  3. Check the solution in the original equation.

### Four reasoning states

**no_compression**

```text
Add 3/4 to both sides and use twentieths. I converted 3/4=12/20; reject it. Verified correction: 3/4=15/20. The fractions must be combined and the coefficient of x removed.
```

**standard_compression**

```text
Established correct progress:
- Adding 3/4 gives (2/5)x=7/20+3/4
- 20 is a common denominator
- Current verified fact: 3/4=15/20
Next objective: combine the right side and isolate x
```

**correction_only**

```text
Established correct progress:
- Adding 3/4 gives (2/5)x=7/20+3/4
- 20 is a common denominator
- Current verified fact: 3/4=15/20
Next objective: combine the right side and isolate x
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
```

**error_aware_compression**

```text
Established correct progress:
- Adding 3/4 gives (2/5)x=7/20+3/4
- 20 is a common denominator
- Current verified fact: 3/4=15/20
Next objective: combine the right side and isolate x
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
Rejected error: 3/4=12/20 This rejected step is false and must not be reused.
```

## 15. synthetic_fraction_05

- Category: `fractions_rational_expressions`; difficulty: `medium`; structure: `isolated_calculation`
- Problem: A tank is 2/3 full. Then 3/10 of the tank's total capacity is used and 1/4 of the capacity is added. What fraction of the tank is full?
- Reference answer: `37/60`
- Injected mistake: `2/3=18/30`
- Verified correction: `2/3=20/30`
- Verification: `verified` via `sympy_exact_equality`
- Remaining reasoning:
  1. Subtract 3/10 using thirtieths.
  2. Add 1/4 using a common denominator.
  3. Reduce the final fraction.

### Four reasoning states

**no_compression**

```text
First subtract 3/10 from 2/3 using denominator 30. I wrote 2/3=18/30; reject that conversion. Verified correction: 2/3=20/30. The used amount must be subtracted, then the added quarter combined and the result reduced.
```

**standard_compression**

```text
Established correct progress:
- The usage is 3/10 of total capacity
- 30 is a common denominator for the first subtraction
- Current verified fact: 2/3=20/30
Next objective: perform the corrected subtraction and add the new amount
```

**correction_only**

```text
Established correct progress:
- The usage is 3/10 of total capacity
- 30 is a common denominator for the first subtraction
- Current verified fact: 2/3=20/30
Next objective: perform the corrected subtraction and add the new amount
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
```

**error_aware_compression**

```text
Established correct progress:
- The usage is 3/10 of total capacity
- 30 is a common denominator for the first subtraction
- Current verified fact: 2/3=20/30
Next objective: perform the corrected subtraction and add the new amount
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
Rejected error: 2/3=18/30 This rejected step is false and must not be reused.
```

## 16. synthetic_exponent_01

- Category: `exponents_radicals`; difficulty: `medium`; structure: `isolated_calculation`
- Problem: Simplify sqrt(432)+2sqrt(75)-sqrt(48).
- Reference answer: `18*sqrt(3)`
- Injected mistake: `sqrt(432)=6sqrt(3)`
- Verified correction: `sqrt(432)=12sqrt(3)`
- Verification: `verified` via `sympy_exact_equality`
- Remaining reasoning:
  1. Simplify 2sqrt(75).
  2. Simplify sqrt(48).
  3. Combine the coefficients of sqrt(3).

### Four reasoning states

**no_compression**

```text
Extract square factors from each radical. I wrote sqrt(432)=6sqrt(3), which is rejected because 432=144×3. Verified correction: sqrt(432)=12sqrt(3). The other radicals still need simplification and like radicals must be combined.
```

**standard_compression**

```text
Established correct progress:
- 432=144×3
- All radicands contain a square factor
- Current verified fact: sqrt(432)=12sqrt(3)
Next objective: simplify the remaining radicals and combine like terms
```

**correction_only**

```text
Established correct progress:
- 432=144×3
- All radicands contain a square factor
- Current verified fact: sqrt(432)=12sqrt(3)
Next objective: simplify the remaining radicals and combine like terms
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
```

**error_aware_compression**

```text
Established correct progress:
- 432=144×3
- All radicands contain a square factor
- Current verified fact: sqrt(432)=12sqrt(3)
Next objective: simplify the remaining radicals and combine like terms
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
Rejected error: sqrt(432)=6sqrt(3) This rejected step is false and must not be reused.
```

## 17. synthetic_exponent_02

- Category: `exponents_radicals`; difficulty: `medium-hard`; structure: `rejected_approach`
- Problem: Solve 2^(x+1)=8·4^x for x.
- Reference answer: `-2`
- Injected mistake: `4^x=2^x`
- Verified correction: `4^x=2^(2x)`
- Verification: `verified` via `sympy_exact_equality`
- Remaining reasoning:
  1. Combine powers on the right.
  2. Equate the exponents.
  3. Solve and check x.

### Four reasoning states

**no_compression**

```text
Rewrite all terms with base 2. Since 8=2^3, only 4^x remains. I wrote 4^x=2^x; reject that exponent rule. Verified correction: 4^x=2^(2x). The exponents must be equated and the resulting linear equation checked.
```

**standard_compression**

```text
Established correct progress:
- 8=2^3
- Both sides can be written with positive base 2
- Current verified fact: 4^x=2^(2x)
Next objective: combine the powers of 2 and solve the exponent equation
```

**correction_only**

```text
Established correct progress:
- 8=2^3
- Both sides can be written with positive base 2
- Current verified fact: 4^x=2^(2x)
Next objective: combine the powers of 2 and solve the exponent equation
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
```

**error_aware_compression**

```text
Established correct progress:
- 8=2^3
- Both sides can be written with positive base 2
- Current verified fact: 4^x=2^(2x)
Next objective: combine the powers of 2 and solve the exponent equation
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
Rejected error: 4^x=2^x This rejected step is false and must not be reused.
```

## 18. synthetic_exponent_03

- Category: `exponents_radicals`; difficulty: `medium`; structure: `isolated_calculation`
- Problem: Evaluate (27^(2/3)+16^(3/4))sqrt(81).
- Reference answer: `153`
- Injected mistake: `27^(2/3)=6`
- Verified correction: `27^(2/3)=9`
- Verification: `verified` via `sympy_exact_equality`
- Remaining reasoning:
  1. Evaluate 16^(3/4).
  2. Add the two fractional-power values.
  3. Multiply by sqrt(81).

### Four reasoning states

**no_compression**

```text
Evaluate the fractional powers before multiplying by sqrt(81). I wrote 27^(2/3)=6; reject it because the cube root is 3 and then it is squared. Verified correction: 27^(2/3)=9. The other fractional power, sum, and radical factor remain.
```

**standard_compression**

```text
Established correct progress:
- 27^(1/3)=3
- sqrt(81)=9
- Current verified fact: 27^(2/3)=9
Next objective: evaluate the remaining power and complete the product
```

**correction_only**

```text
Established correct progress:
- 27^(1/3)=3
- sqrt(81)=9
- Current verified fact: 27^(2/3)=9
Next objective: evaluate the remaining power and complete the product
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
```

**error_aware_compression**

```text
Established correct progress:
- 27^(1/3)=3
- sqrt(81)=9
- Current verified fact: 27^(2/3)=9
Next objective: evaluate the remaining power and complete the product
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
Rejected error: 27^(2/3)=6 This rejected step is false and must not be reused.
```

## 19. synthetic_exponent_04

- Category: `exponents_radicals`; difficulty: `medium`; structure: `rejected_approach`
- Problem: Simplify (sqrt(50)-sqrt(8))sqrt(2)+3^3.
- Reference answer: `33`
- Injected mistake: `sqrt(50)=10sqrt(5)`
- Verified correction: `sqrt(50)=5sqrt(2)`
- Verification: `verified` via `sympy_exact_equality`
- Remaining reasoning:
  1. Simplify sqrt(8).
  2. Subtract and multiply by sqrt(2).
  3. Evaluate 3^3 and add.

### Four reasoning states

**no_compression**

```text
Simplify the radicals before multiplying. I wrote sqrt(50)=10sqrt(5); reject it because 50=25×2. Verified correction: sqrt(50)=5sqrt(2). The second radical, product, and cube still need evaluation.
```

**standard_compression**

```text
Established correct progress:
- 50=25×2
- The radical terms can become like radicals
- Current verified fact: sqrt(50)=5sqrt(2)
Next objective: simplify the other radical and finish the outer operations
```

**correction_only**

```text
Established correct progress:
- 50=25×2
- The radical terms can become like radicals
- Current verified fact: sqrt(50)=5sqrt(2)
Next objective: simplify the other radical and finish the outer operations
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
```

**error_aware_compression**

```text
Established correct progress:
- 50=25×2
- The radical terms can become like radicals
- Current verified fact: sqrt(50)=5sqrt(2)
Next objective: simplify the other radical and finish the outer operations
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
Rejected error: sqrt(50)=10sqrt(5) This rejected step is false and must not be reused.
```

## 20. synthetic_exponent_05

- Category: `exponents_radicals`; difficulty: `medium-hard`; structure: `isolated_calculation`
- Problem: Solve sqrt(x+5)+sqrt(x-4)=5 over the reals.
- Reference answer: `164/25`
- Injected mistake: `(x+5)(x-4)=x^2-x-20`
- Verified correction: `(x+5)(x-4)=x^2+x-20`
- Verification: `verified` via `sympy_exact_equality`
- Remaining reasoning:
  1. Isolate the remaining radical.
  2. Square again and solve the resulting equation.
  3. Check candidates in the original radical equation.

### Four reasoning states

**no_compression**

```text
The real domain requires x≥4. Squaring once gives 2x+1+2sqrt((x+5)(x-4))=25. I expanded (x+5)(x-4)=x^2-x-20; reject the middle coefficient. Verified correction: (x+5)(x-4)=x^2+x-20. The radical must be isolated, squared, solved, and checked.
```

**standard_compression**

```text
Established correct progress:
- x≥4
- After one squaring: 2x+1+2sqrt((x+5)(x-4))=25
- Current verified fact: (x+5)(x-4)=x^2+x-20
Next objective: isolate the radical, solve after squaring, and reject any extraneous root
```

**correction_only**

```text
Established correct progress:
- x≥4
- After one squaring: 2x+1+2sqrt((x+5)(x-4))=25
- Current verified fact: (x+5)(x-4)=x^2+x-20
Next objective: isolate the radical, solve after squaring, and reject any extraneous root
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
```

**error_aware_compression**

```text
Established correct progress:
- x≥4
- After one squaring: 2x+1+2sqrt((x+5)(x-4))=25
- Current verified fact: (x+5)(x-4)=x^2+x-20
Next objective: isolate the radical, solve after squaring, and reject any extraneous root
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
Rejected error: (x+5)(x-4)=x^2-x-20 This rejected step is false and must not be reused.
```

## 21. synthetic_modular_01

- Category: `modular_arithmetic`; difficulty: `medium`; structure: `isolated_calculation`
- Problem: Find the least nonnegative remainder of 7^23 modulo 20.
- Reference answer: `3`
- Injected mistake: `7^4≡11 (mod 20)`
- Verified correction: `7^4≡1 (mod 20)`
- Verification: `verified` via `integer_mod_equality`
- Remaining reasoning:
  1. Write 23 using multiples of 4 plus a remainder.
  2. Discard factors congruent to 1.
  3. Evaluate the remaining power modulo 20.

### Four reasoning states

**no_compression**

```text
Use repeated squaring. Established: 7^2=49≡9 (mod 20). Rejected mistake: 7^4≡11 (mod 20). The residue calculation was wrong. Verified correction: 7^4≡1 (mod 20). The exponent still must be decomposed and the remaining smaller power evaluated.
```

**standard_compression**

```text
Established correct progress:
- 7^2≡9 (mod 20)
- Current verified fact: 7^4≡1 (mod 20)
Next objective: reduce the exponent using the corrected fourth power
```

**correction_only**

```text
Established correct progress:
- 7^2≡9 (mod 20)
- Current verified fact: 7^4≡1 (mod 20)
Next objective: reduce the exponent using the corrected fourth power
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
```

**error_aware_compression**

```text
Established correct progress:
- 7^2≡9 (mod 20)
- Current verified fact: 7^4≡1 (mod 20)
Next objective: reduce the exponent using the corrected fourth power
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
Rejected error: 7^4≡11 (mod 20) This rejected step is false and must not be reused.
```

## 22. synthetic_modular_02

- Category: `modular_arithmetic`; difficulty: `medium`; structure: `isolated_calculation`
- Problem: Find the least nonnegative solution of 9x≡12 (mod 35).
- Reference answer: `13`
- Injected mistake: `9×4≡0 (mod 35)`
- Verified correction: `9×4≡1 (mod 35)`
- Verification: `verified` via `integer_mod_equality`
- Remaining reasoning:
  1. Multiply both sides of the congruence by 4.
  2. Reduce the resulting residue modulo 35.
  3. Substitute to verify.

### Four reasoning states

**no_compression**

```text
Find an inverse of 9 modulo 35. Rejected mistake: 9×4≡0 (mod 35). This would incorrectly discard the remainder of 36 upon division by 35. Verified correction: 9×4≡1 (mod 35). The congruence still needs to be multiplied by the inverse, reduced, and checked.
```

**standard_compression**

```text
Established correct progress:
- gcd(9,35)=1, so an inverse exists
- Current verified fact: 9×4≡1 (mod 35)
Next objective: apply the verified inverse and reduce the solution
```

**correction_only**

```text
Established correct progress:
- gcd(9,35)=1, so an inverse exists
- Current verified fact: 9×4≡1 (mod 35)
Next objective: apply the verified inverse and reduce the solution
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
```

**error_aware_compression**

```text
Established correct progress:
- gcd(9,35)=1, so an inverse exists
- Current verified fact: 9×4≡1 (mod 35)
Next objective: apply the verified inverse and reduce the solution
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
Rejected error: 9×4≡0 (mod 35) This rejected step is false and must not be reused.
```

## 23. synthetic_modular_03

- Category: `modular_arithmetic`; difficulty: `medium-hard`; structure: `isolated_calculation`
- Problem: Find the least nonnegative integer x satisfying x≡2 (mod 5) and x≡3 (mod 7).
- Reference answer: `17`
- Injected mistake: `5k≡0 (mod 7)`
- Verified correction: `5k≡1 (mod 7)`
- Verification: `verified` via `sympy_exact_equality`
- Remaining reasoning:
  1. Invert 5 modulo 7 to solve for k.
  2. Use x=2+5k to obtain the least candidate.
  3. Check both original congruences.

### Four reasoning states

**no_compression**

```text
Write x=2+5k and substitute into the second congruence. I subtracted and wrote 5k≡0 (mod 7); reject it because 3-2 is not zero. Verified correction: 5k≡1 (mod 7). Solving for k, reconstructing x, and checking both congruences remain.
```

**standard_compression**

```text
Established correct progress:
- x=2+5k
- Substitution into x≡3 (mod 7) is valid
- Current verified fact: 5k≡1 (mod 7)
Next objective: solve the corrected congruence for k and reconstruct x
```

**correction_only**

```text
Established correct progress:
- x=2+5k
- Substitution into x≡3 (mod 7) is valid
- Current verified fact: 5k≡1 (mod 7)
Next objective: solve the corrected congruence for k and reconstruct x
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
```

**error_aware_compression**

```text
Established correct progress:
- x=2+5k
- Substitution into x≡3 (mod 7) is valid
- Current verified fact: 5k≡1 (mod 7)
Next objective: solve the corrected congruence for k and reconstruct x
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
Rejected error: 5k≡0 (mod 7) This rejected step is false and must not be reused.
```

## 24. synthetic_modular_04

- Category: `modular_arithmetic`; difficulty: `medium-hard`; structure: `isolated_calculation`
- Problem: Find the last two digits of 3^47.
- Reference answer: `87`
- Injected mistake: `3^4≡1 (mod 100)`
- Verified correction: `3^4≡81 (mod 100)`
- Verification: `verified` via `integer_mod_equality`
- Remaining reasoning:
  1. Express 3^7 as 3^4·3^2·3.
  2. Multiply and reduce modulo 100.
  3. Format the residue as the last two digits.

### Four reasoning states

**no_compression**

```text
Since phi(100)=40 and gcd(3,100)=1, reduce 3^47 to 3^7 modulo 100. Rejected mistake: 3^4≡1 (mod 100). This confuses 81 with a residue of 1. Verified correction: 3^4≡81 (mod 100). The seventh power still must be assembled and reduced to two digits.
```

**standard_compression**

```text
Established correct progress:
- phi(100)=40
- 3^47≡3^7 (mod 100)
- Current verified fact: 3^4≡81 (mod 100)
Next objective: assemble the seventh power from the corrected residue
```

**correction_only**

```text
Established correct progress:
- phi(100)=40
- 3^47≡3^7 (mod 100)
- Current verified fact: 3^4≡81 (mod 100)
Next objective: assemble the seventh power from the corrected residue
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
```

**error_aware_compression**

```text
Established correct progress:
- phi(100)=40
- 3^47≡3^7 (mod 100)
- Current verified fact: 3^4≡81 (mod 100)
Next objective: assemble the seventh power from the corrected residue
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
Rejected error: 3^4≡1 (mod 100) This rejected step is false and must not be reused.
```

## 25. synthetic_modular_05

- Category: `modular_arithmetic`; difficulty: `medium-hard`; structure: `isolated_calculation`
- Problem: Find the remainder when 1!+2!+...+10! is divided by 11.
- Reference answer: `0`
- Injected mistake: `5!=110`
- Verified correction: `5!=120`
- Verification: `verified` via `sympy_exact_equality`
- Remaining reasoning:
  1. Reduce 5! modulo 11 and continue successive factorial residues.
  2. Add all ten residues.
  3. Reduce the sum modulo 11.

### Four reasoning states

**no_compression**

```text
Compute factorial residues successively modulo 11. The first four factorials are 1,2,6,24. I wrote 5!=110; reject that multiplication. Verified correction: 5!=120. The factorial residues from 5! through 10! and their total still must be reduced.
```

**standard_compression**

```text
Established correct progress:
- 1!=1
- 2!=2
- 3!=6
- 4!=24
- Current verified fact: 5!=120
Next objective: continue the factorial residues and reduce their sum
```

**correction_only**

```text
Established correct progress:
- 1!=1
- 2!=2
- 3!=6
- 4!=24
- Current verified fact: 5!=120
Next objective: continue the factorial residues and reduce their sum
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
```

**error_aware_compression**

```text
Established correct progress:
- 1!=1
- 2!=2
- 3!=6
- 4!=24
- Current verified fact: 5!=120
Next objective: continue the factorial residues and reduce their sum
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
Rejected error: 5!=110 This rejected step is false and must not be reused.
```

## 26. synthetic_sequence_01

- Category: `sequences_series`; difficulty: `medium`; structure: `rejected_approach`
- Problem: An arithmetic sequence has first term 7 and common difference 5. Find the sum of its first 30 terms.
- Reference answer: `2385`
- Injected mistake: `a_30=7+30×5=157`
- Verified correction: `a_30=7+29×5=152`
- Verification: `verified` via `sympy_exact_equality`
- Remaining reasoning:
  1. Substitute the first and thirtieth terms into the sum formula.
  2. Multiply by the number-of-terms factor.
  3. Evaluate the product.

### Four reasoning states

**no_compression**

```text
Use a_n=a_1+(n-1)d. I used 30 differences and wrote a_30=7+30×5=157; reject the off-by-one index. Verified correction: a_30=7+29×5=152. The arithmetic-series formula still must be applied and evaluated.
```

**standard_compression**

```text
Established correct progress:
- a_n=7+(n-1)5
- There are 30 terms
- Current verified fact: a_30=7+29×5=152
Next objective: use the corrected last term in the arithmetic-series sum
```

**correction_only**

```text
Established correct progress:
- a_n=7+(n-1)5
- There are 30 terms
- Current verified fact: a_30=7+29×5=152
Next objective: use the corrected last term in the arithmetic-series sum
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
```

**error_aware_compression**

```text
Established correct progress:
- a_n=7+(n-1)5
- There are 30 terms
- Current verified fact: a_30=7+29×5=152
Next objective: use the corrected last term in the arithmetic-series sum
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
Rejected error: a_30=7+30×5=157 This rejected step is false and must not be reused.
```

## 27. synthetic_sequence_02

- Category: `sequences_series`; difficulty: `medium-hard`; structure: `isolated_calculation`
- Problem: A geometric sequence has first term 3 and common ratio 2. Find the sum of terms 4 through 9 inclusive.
- Reference answer: `1512`
- Injected mistake: `a_9=3·2^9=1536`
- Verified correction: `a_9=3·2^8=768`
- Verification: `verified` via `sympy_exact_equality`
- Remaining reasoning:
  1. Choose a geometric-segment or difference-of-partial-sums formula.
  2. Substitute the segment's first term, ratio, and length.
  3. Evaluate the resulting expression.

### Four reasoning states

**no_compression**

```text
Use a_n=3·2^(n-1). The fourth term is 24. I wrote a_9=3·2^9=1536; reject the index exponent. Verified correction: a_9=3·2^8=768. The six-term segment still must be summed and evaluated.
```

**standard_compression**

```text
Established correct progress:
- a_n=3·2^(n-1)
- a_4=24
- Terms 4 through 9 give six terms
- Current verified fact: a_9=3·2^8=768
Next objective: sum the six-term geometric segment using the corrected indexing
```

**correction_only**

```text
Established correct progress:
- a_n=3·2^(n-1)
- a_4=24
- Terms 4 through 9 give six terms
- Current verified fact: a_9=3·2^8=768
Next objective: sum the six-term geometric segment using the corrected indexing
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
```

**error_aware_compression**

```text
Established correct progress:
- a_n=3·2^(n-1)
- a_4=24
- Terms 4 through 9 give six terms
- Current verified fact: a_9=3·2^8=768
Next objective: sum the six-term geometric segment using the corrected indexing
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
Rejected error: a_9=3·2^9=1536 This rejected step is false and must not be reused.
```

## 28. synthetic_sequence_03

- Category: `sequences_series`; difficulty: `medium`; structure: `isolated_calculation`
- Problem: A sequence satisfies a_1=2 and a_(n+1)=3a_n-1. Find a_6.
- Reference answer: `365`
- Injected mistake: `a_4=3×14-1=40`
- Verified correction: `a_4=3×14-1=41`
- Verification: `verified` via `sympy_exact_equality`
- Remaining reasoning:
  1. Use a_4 to compute a_5.
  2. Use a_5 to compute a_6.
  3. Check each recurrence substitution.

### Four reasoning states

**no_compression**

```text
Iterate the recurrence: a_2=5 and a_3=14. I computed a_4=3×14-1=40; reject that subtraction. Verified correction: a_4=3×14-1=41. Two further recurrence steps remain.
```

**standard_compression**

```text
Established correct progress:
- a_2=3·2-1=5
- a_3=3·5-1=14
- Current verified fact: a_4=3×14-1=41
Next objective: iterate the corrected recurrence two more times
```

**correction_only**

```text
Established correct progress:
- a_2=3·2-1=5
- a_3=3·5-1=14
- Current verified fact: a_4=3×14-1=41
Next objective: iterate the corrected recurrence two more times
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
```

**error_aware_compression**

```text
Established correct progress:
- a_2=3·2-1=5
- a_3=3·5-1=14
- Current verified fact: a_4=3×14-1=41
Next objective: iterate the corrected recurrence two more times
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
Rejected error: a_4=3×14-1=40 This rejected step is false and must not be reused.
```

## 29. synthetic_sequence_04

- Category: `sequences_series`; difficulty: `medium-hard`; structure: `rejected_approach`
- Problem: Compute the sum from n=1 to 12 of (n^2-n).
- Reference answer: `572`
- Injected mistake: `sum(n,1,12)=12×11/2=66`
- Verified correction: `sum(n,1,12)=12×13/2=78`
- Verification: `verified` via `sympy_exact_equality`
- Remaining reasoning:
  1. Evaluate the sum-of-squares formula at 12.
  2. Subtract the corrected linear sum.
  3. Simplify the integer result.

### Four reasoning states

**no_compression**

```text
Separate the sum into sum n^2 minus sum n. Rejected mistake: sum(n,1,12)=12×11/2=66. This uses n-1 instead of n+1 in the arithmetic-sum formula. Verified correction: sum(n,1,12)=12×13/2=78. The square-sum formula and subtraction remain.
```

**standard_compression**

```text
Established correct progress:
- Σ(n^2-n)=Σn^2-Σn
- The upper index is 12
- Current verified fact: sum(n,1,12)=12×13/2=78
Next objective: evaluate the square sum and subtract the corrected arithmetic sum
```

**correction_only**

```text
Established correct progress:
- Σ(n^2-n)=Σn^2-Σn
- The upper index is 12
- Current verified fact: sum(n,1,12)=12×13/2=78
Next objective: evaluate the square sum and subtract the corrected arithmetic sum
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
```

**error_aware_compression**

```text
Established correct progress:
- Σ(n^2-n)=Σn^2-Σn
- The upper index is 12
- Current verified fact: sum(n,1,12)=12×13/2=78
Next objective: evaluate the square sum and subtract the corrected arithmetic sum
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
Rejected error: sum(n,1,12)=12×11/2=66 This rejected step is false and must not be reused.
```

## 30. synthetic_sequence_05

- Category: `sequences_series`; difficulty: `medium-hard`; structure: `rejected_approach`
- Problem: Evaluate the sum from n=1 to infinity of (3/5)^n plus the sum from n=1 to infinity of n/2^n.
- Reference answer: `7/2`
- Injected mistake: `sum((3/5)^n,n=1..infinity)=5/2`
- Verified correction: `sum((3/5)^n,n=1..infinity)=3/2`
- Verification: `verified` via `sympy_exact_equality`
- Remaining reasoning:
  1. Evaluate Σ n/2^n using the differentiated geometric-series identity.
  2. Add that value to 3/2.
  3. Simplify the exact fraction.

### Four reasoning states

**no_compression**

```text
Both series converge. Rejected mistake: sum((3/5)^n,n=1..infinity)=5/2. That applies the geometric formula as if the series began at n=0. Verified correction: sum((3/5)^n,n=1..infinity)=3/2. The weighted geometric series and final addition remain.
```

**standard_compression**

```text
Established correct progress:
- |3/5|<1
- The first geometric term at n=1 is 3/5
- Current verified fact: sum((3/5)^n,n=1..infinity)=3/2
Next objective: evaluate the weighted geometric series and combine the two sums
```

**correction_only**

```text
Established correct progress:
- |3/5|<1
- The first geometric term at n=1 is 3/5
- Current verified fact: sum((3/5)^n,n=1..infinity)=3/2
Next objective: evaluate the weighted geometric series and combine the two sums
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
```

**error_aware_compression**

```text
Established correct progress:
- |3/5|<1
- The first geometric term at n=1 is 3/5
- Current verified fact: sum((3/5)^n,n=1..infinity)=3/2
Next objective: evaluate the weighted geometric series and combine the two sums
Correction status: the current verified fact repairs an earlier calculation; continue from the corrected fact.
Rejected error: sum((3/5)^n,n=1..infinity)=5/2 This rejected step is false and must not be reused.
```
