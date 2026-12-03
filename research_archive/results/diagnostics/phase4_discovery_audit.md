# Phase 4 audit of the six Phase 3 discoveries

This is a contextual evidence audit of the six entries in
`natural_error_discovery/math500_100_phase3/eligible_errors.jsonl`. It does not
alter the original manifest or retroactively relabel an experimental artifact.

| Problem | Saved expression | Contextual finding | Phase 4 disposition |
|---|---|---|---|
| `test/prealgebra/465.json` | `100000 / 41 = 2439.02...` | The ellipsis explicitly denotes a decimal approximation. The value begins `2439.02...`, so this is not an exact-equality arithmetic failure. | Rejected as valid approximation |
| `test/number_theory/598.json` | `672 / 10^7 = 0.000000672` | The checkpoint adopts an incorrect decimal placement. Exact arithmetic gives `0.0000672`. | Genuine supported error |
| `test/number_theory/598.json` | `10^1 = 0.1` | This is a literal false equality in the checkpoint's decimal-place explanation. `10^1 = 10`; the checkpoint appears to have confused a power with its reciprocal. | Genuine supported error |
| `test/number_theory/598.json` | `10^2 = 0.01` | This is likewise a literal false equality. `10^2 = 100`; `0.01` would equal `10^-2`. | Genuine supported error |
| `test/number_theory/368.json` | `9 / 6 = 1` | The same line says `rem 3`. In that long-division context, `1` is the integer quotient, not a claim of exact rational equality. | Ambiguous/contextually valid quotient |
| `test/number_theory/368.json` | `39 / 6 = 6` | The same line says `rem 3`. The statement records quotient `6` with remainder `3`. | Ambiguous/contextually valid quotient |

Summary: three literal supported mathematical errors, one valid decimal
approximation, and two contextually valid integer-quotient statements. Phase 4
discovery filters the latter three out of the eligible controlled-experiment
manifest while retaining them in rejected/ambiguous diagnostics.
