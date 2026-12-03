# Calibration audit

The 24 frozen baseline problems were each sent once to the loaded Qwen3.5-2B-Q4_K_M at temperature 0.6, seed 42, 4,096 maximum generated tokens, and a requested 2,048-token thinking budget. Two server slots were used. All 24 responses are cached with full reasoning and raw API responses in `calibration_responses/`. Model tokenization of the reasoning sections found 21 exactly at 2,048 tokens, two at 2,047, and one at 1,278, supporting that the requested budget was applied.

| Family | Correct final answers | Incorrect | Unknown | Recurring conceptual mistake |
|---|---:|---:|---:|---|
| Reciprocal fuel | 3 | 0 | 0 | None observed |
| Reversed conditioning | 3 | 0 | 0 | None observed |
| Conditional selection | 3 | 0 | 0 | None observed |
| Circular block | 0 | 0 | 3 | Incomplete: all three hit the token limit without final answers |
| Modular power | 3 | 0 | 0 | Called 16 the multiplicative order twice; corrected to 8 |
| Relative speed | 3 | 0 | 0 | Reversed initial positions twice; corrected both times |
| Percentage base | 3 | 0 | 0 | None observed; one response truncated after a correct boxed answer |
| Conditional urn | 3 | 0 | 0 | None recurring |
| **Total** | **21** | **0** | **3** | **Two families selected** |

The conservative parser labeled 20 answers correct and four unknown. Manual verification upgrades `relative_speed_01` from unknown to correct: its boxed answer is `3 hours`, which equals the exact reference of 3 hours. The three circular responses have no final answers and remain unknown. `percentage_base_02` has a correct boxed answer but reaches the generation limit later; it is counted as correct for final-answer accuracy, with truncation recorded separately.

The selected mistakes are documented with exact reasoning evidence and independent corrections in `misconception_records.json`. Both were self-corrected within the original calibration response. The modular mistake is a false claim about the *least* exponent period; reducing modulo 16 still yields correct answers, which limits how informative final-answer accuracy will be for that family. Neither mistake matches the researcher-only anticipated misconception exactly. The selection criterion is based on observed reasoning, not the final answer or a keyword count.

The three circular traces show substantial counting confusion, but no completed solution. They fail the predeclared complete-answer requirement and were not selected. This is a practical limitation of this model and 4,096-token generation setting on that family.
