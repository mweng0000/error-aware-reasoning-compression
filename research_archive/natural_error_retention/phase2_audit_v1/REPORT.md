# Phase 2 localized-correction audit

This is a strict offline audit. No inference, tokenizer call, state construction, or server switch was performed.

**Accepted: 3/11. Readiness: NO-GO.** At least ten were required before controlled-state construction.

| Case | Decision | Evidence |
| --- | --- | --- |
| natural_01 | REJECT: correction_not_valid_or_unavailable, does_not_address_original_mistake, correction_or_review_reveals_final_answer, no_meaningful_work_remains_after_correction, unrelated_downstream_progress_introduced | 1491/9=497/3, so the checkpoint is wrong. The review reaches the reference result 21 and contains the contradictory claims remainder 32 and 1491-1449=42. |
| natural_02 | REJECT: correction_or_review_reveals_final_answer, no_meaningful_work_remains_after_correction, unrelated_downstream_progress_introduced | 21605/10^8=0.00021605. The review then sums its digits to 14, which is the requested final answer. |
| natural_03 | REJECT: correction_or_review_reveals_final_answer, no_meaningful_work_remains_after_correction, unrelated_downstream_progress_introduced | -5-8-7-1-5=-26. After giving that correction, the review computes f(-1), solves for both coefficients, and states the final remainder -13x+3. |
| natural_04 | ACCEPT | 10^-4(10^4-1)=9999/10000, not 1331. The review replaces the false justification with 10000x-x=1331; fraction reduction and a+b remain. |
| natural_05 | REJECT: correction_or_review_reveals_final_answer, unrelated_downstream_progress_introduced | 8+8+4+2+2+2+2=28, not 30. The review replaces the whole area model, lists all piece areas, and explicitly supplies area 2, the reference value, before identifying the gray piece. |
| natural_06 | REJECT: correction_or_review_reveals_final_answer, no_meaningful_work_remains_after_correction, unrelated_downstream_progress_introduced | 125+159/100=126.59. The review continues to the bill conversion and states that 59 cents remain, which is the requested final answer. |
| natural_07 | REJECT: correction_not_valid_or_unavailable, does_not_address_original_mistake | The checkpoint identity is false because (1/phi^2)phi^2=1 while phi-1=1/phi. The malformed response was lost before caching, so no correction is available to verify. |
| natural_08 | ACCEPT | 2^3*3*5=120, not 240. Combining the missing factor 2 gives 240=2^4*3*5; determining the minimum cube multiplier remains. |
| natural_09 | REJECT: does_not_address_original_mistake, no_meaningful_work_remains_after_correction, unrelated_downstream_progress_introduced | 672/10^7=0.0000672, not 0.000000672. The review discusses the earlier denominator-balancing step and never corrects the decimal. A correct replacement would directly state the problem's final answer. |
| natural_10 | REJECT: correction_not_valid_or_unavailable | The square permits four rotations, not eight. The action on distinct seatings is free, so the count is 8!/4=10080. The review incorrectly repeats the 7! method. |
| natural_11 | ACCEPT | Fuel use per mile must be compared as 1/15-1/48=11/240, which differs from 1/33. Multiplication by 12000 and evaluation remain undone. |

## Accepted cases

- **natural_04** (`test/number_theory/533.json`): 10^-4(10^4-1)=9999/10000, not 1331. The review replaces the false justification with 10000x-x=1331; fraction reduction and a+b remain.
- **natural_08** (`test/number_theory/89.json`): 2^3*3*5=120, not 240. Combining the missing factor 2 gives 240=2^4*3*5; determining the minimum cube multiplier remains.
- **natural_11** (`test/prealgebra/2037.json`): Fuel use per mile must be compared as 1/15-1/48=11/240, which differs from 1/33. Multiplication by 12000 and evaluation remain undone.

## Decimal-placement decision

`natural_09` is ineligible. The checkpoint's displayed decimal is false, but the 9B review corrected a different denominator-balancing statement. Moreover, the required correction `672/10^7 = 0.0000672` is exactly the answer requested by that problem, leaving no meaningful reasoning work.

## Controlled-state decision

Controlled states were not constructed. Token counts and compressed-pair audits are therefore not applicable. Creating states from only three survivors would violate the predeclared ten-problem readiness rule.

