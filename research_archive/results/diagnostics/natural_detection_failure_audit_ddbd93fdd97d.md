# Natural-error detection failure audit (`ddbd93fdd97d`)

This read-only audit covers all 35 records reported as detection failures in the
100-problem exact-grounding diagnostic. The source diagnostic and experiment
artifacts were not modified.

## Causes

| Saved classification | Count | Actual cause |
|---|---:|---|
| `malformed_structured_output` | 22 | Both requests returned parseable JSON with the required fields, but copied checkpoint text was not literal. These are candidate-grounding failures, not request or JSON-schema failures. |
| `truncation` | 7 | At least one attempt reached 2,048 tokens after copying a very long checkpoint passage. Three records had both attempts truncated; four also had a completed structured attempt whose candidate failed grounding. |
| `invalid_or_missing_saved_checkpoint` | 6 | Detection was correctly skipped because the saved checkpoint was invalid or empty. No retry can repair these without regenerating checkpoints. |

Across the 58 actual requests made for the 29 non-checkpoint failures, 48 ended
normally and 10 reached the token limit. The normally completed failures were
grounding-policy failures, not JSON parse failures. The long truncated responses
were dominated by a `source_excerpt` containing much or all of the checkpoint.

## All affected problem IDs

### Completed structured responses with failed exact grounding (22)

- `test/intermediate_algebra/1232.json`
- `test/intermediate_algebra/1102.json`
- `test/prealgebra/1512.json`
- `test/prealgebra/1733.json`
- `test/geometry/711.json`
- `test/intermediate_algebra/190.json`
- `test/geometry/477.json`
- `test/counting_and_probability/159.json`
- `test/algebra/853.json`
- `test/intermediate_algebra/2196.json`
- `test/algebra/1082.json`
- `test/number_theory/598.json`
- `test/number_theory/203.json`
- `test/algebra/1837.json`
- `test/geometry/686.json`
- `test/intermediate_algebra/964.json`
- `test/prealgebra/954.json`
- `test/precalculus/96.json`
- `test/intermediate_algebra/1279.json`
- `test/precalculus/323.json`
- `test/number_theory/978.json`
- `test/number_theory/914.json`

### At least one truncated attempt (7)

- Both attempts truncated:
  - `test/intermediate_algebra/1779.json`
  - `test/intermediate_algebra/1350.json`
  - `test/geometry/702.json`
- One truncated attempt plus one completed but ungrounded structured response:
  - `test/prealgebra/465.json`
  - `test/intermediate_algebra/1354.json`
  - `test/intermediate_algebra/2046.json`
  - `test/intermediate_algebra/2022.json`

### Invalid or empty saved checkpoints (6)

- `test/geometry/248.json`
- `test/prealgebra/2057.json`
- `test/number_theory/572.json`
- `test/prealgebra/1388.json`
- `test/prealgebra/1924.json`
- `test/algebra/988.json`

## Repair policy

The revised pipeline separates structured-response validity from candidate
grounding. An ungrounded candidate is retained and deterministically rejected; it
does not turn a valid API response into a detection failure. A copied excerpt may
be repaired only when the alleged equation occurs exactly once, character for
character, in the checkpoint. The replacement excerpt is copied directly from
that location and the repair is logged. No fuzzy or semantic grounding is used.

The schema now limits responses to three candidates and bounds each string field,
which prevents full-checkpoint copying. The existing second non-thinking request
remains the only retry. Completed structured attempts are retained even if the
other attempt truncates.
