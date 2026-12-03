# Offline Natural-Error Case-Study Regrade

- Source case: `<LOCAL_USER>\OneDrive\Desktop\error-aware-reasoning\results\compression\natural_case_studies\case_e319e28e751a`
- Evaluation version: `answer_evaluation_v2_leading_zero_decimals`
- Summary validation version: `summary_policy_v7_embedded_decimal_results`
- No inference was performed and no source artifact was modified.

## Corrected condition counts

| Condition | Saved | Eligible | Correct | Incorrect | Unknown | Summary valid |
|---|---:|---:|---:|---:|---:|---|
| no_compression | 5 | 5 | 4 | 1 | 0 | None |
| standard_compression | 5 | 0 | 0 | 0 | 0 | False |
| error_aware_compression | 5 | 5 | 5 | 0 | 0 | True |
| correction_only | 5 | 5 | 5 | 0 | 0 | True |

Trials whose compressed summary fails the corrected policy remain in the raw regraded counts but are excluded from the eligible comparison. Generated text is never repaired or replaced.
