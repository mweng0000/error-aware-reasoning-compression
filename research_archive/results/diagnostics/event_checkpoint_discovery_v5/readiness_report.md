# Event-based checkpoint feasibility audit

Status: **NO-GO**. No tokenizer or continuation requests were made.

The offline screen inspected 540 saved natural trace records: 500 checkpoint-catalog
records and 40 uncompressed Stage 1 reasoning traces. Treatment continuations were
excluded because their prompts can contain experimental summaries or supplied error
information. Selection never used recorded answer correctness.

The lexical screen found 26 independent candidate events. Contextual review retained
9 checkpoints with a substantive self-correction and meaningful work remaining, and
rejected 17 false eligibility hits. The required gate was 5 development plus 20
held-out evaluation problems (25 total), so the available evidence is insufficient.

## Eligible problem IDs

- `test/algebra/892.json`
- `test/geometry/172.json`
- `test/geometry/229.json`
- `test/intermediate_algebra/1350.json`
- `test/intermediate_algebra/1408.json`
- `test/intermediate_algebra/90.json`
- `test/number_theory/820.json`
- `test/number_theory/89.json`
- `test/prealgebra/1646.json`

These are model-identified revisions, not independently verified mathematical errors.
The manifest preserves the exact source prefix, source artifact, model, prompt version,
event span, correction span, and remaining-span count.

## Contextual rejection reasons

| Reason | Count |
|---|---:|
| Solution already established | 4 |
| Answer already established | 2 |
| Final classification already established | 1 |
| Solution established and no actual error | 1 |
| Clarification rather than a substantive error | 1 |
| Method choice rather than a mistake | 1 |
| Wording-only revision | 1 |
| Rejected parse after solution establishment | 1 |
| Recognized mistake without a coherent correction | 1 |
| Abandoned question without a coherent correction | 1 |
| Notation hesitation without a correction | 1 |
| Unresolved software-notation hesitation | 1 |
| Incomplete data reading without a correction | 1 |

## Representative event

For `test/algebra/892.json`, the source prefix ends verbatim after:

> So the range $R_1$ is $(-\infty, 0] \cup \{a^3\}$. Actually, since $a^3 < 0$, the range is $(-\infty, 0]$.

This is a substantive model-identified correction with later mathematical spans still
present in the source trace. Extracted 128/256-token treatment states were not built,
because the protocol requires the cohort-size gate to pass before tokenizer validation.

## Reproduction

```powershell
python discover_event_checkpoints.py
python -m unittest tests.test_event_checkpoint_discovery -v
```

The audited manifest fingerprint is
`bddf0082ef695465a3d5b94f718828e01f1e521daabb0db253d2c6e616200a6c`.

