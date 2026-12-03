# Offline correction-recovery audit

This audit is separate from the original Phase 2 model-review audit. The original success rate remains **3/11**. Recovery measures whether a defensible localized correction can be isolated or independently constructed for controlled human-authored states.

**Eligible after recovery: 8/11. Newly recovered: 5. Controlled-state readiness: NO-GO.** Two additional independent natural-error checkpoints are required to reach ten.

No inference, tokenizer call, model switch, controlled-state construction, or continuation evaluation occurred.

| Case | Original review | Recovery | Provenance | Localized correction / decision |
| --- | --- | --- | --- | --- |
| natural_01 | rejected | eligible | independently_constructed | The exact quotient is 1491/9 = 497/3 = 165 2/3, not the terminating decimal 165.666. |
| natural_02 | rejected | eligible | extracted_from_model_review | 21605/10^8 = 0.00021605. |
| natural_03 | rejected | eligible | extracted_from_model_review | The negative terms sum to -5-8-7-1-5 = -26. |
| natural_04 | accepted | eligible | model_generated | For x=0.overline{1331}, multiplying by 10000 and subtracting x gives 9999x=1331, hence x=1331/9999. |
| natural_05 | rejected | rejected | independently_constructed | The displayed arithmetic sum 8+8+4+2+2+2+2 equals 28, not 30. |
| natural_06 | rejected | rejected | extracted_from_model_review | 125 + 159/100 = 126.59. |
| natural_07 | rejected | eligible | independently_constructed | Since (1/phi^2)phi^2=1, it is not equal to phi-1. The valid identity is 1/phi = phi-1. |
| natural_08 | accepted | eligible | model_generated | The prime factorization is 240=2^4*3*5 because (2^3*3)(2*5)=2^(3+1)*3*5. |
| natural_09 | rejected | rejected | independently_constructed | 672/10^7 = 0.0000672. |
| natural_10 | rejected | eligible | independently_constructed | Fixing Person 1 in one chosen seat is insufficient: the square's four rotations split the eight seats into two seat-position orbits. Both relative seat types must be counted, or labeled seatings must be quotiented by the four rotations. |
| natural_11 | accepted | eligible | model_generated | Gallons saved per mile must use 1/15 - 1/48, rather than 1/(48-15). |

## Rejected after recovery

- **natural_05**: This local arithmetic correction is true, but it leaves the checkpoint's piece-area model totaling 28 despite the given square area 16. Repairing that model requires replacing multiple area assumptions; the model review also supplies area 2, the reference value.
- **natural_06**: The arithmetic is valid, but the cents component .59 directly supplies the requested number of cents remaining after conversion to bills.
- **natural_09**: The equality is exact, but 0.0000672 is itself the problem's requested final decimal. The model review corrected a different earlier step.

## Readiness

Eight cases are eligible. Controlled states were not constructed because the predeclared threshold is ten. Two additional independently verified natural-error checkpoints with non-answer-revealing corrections are needed.
