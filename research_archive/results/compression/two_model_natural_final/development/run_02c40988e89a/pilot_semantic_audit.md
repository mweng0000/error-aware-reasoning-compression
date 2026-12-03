# Two-model final pilot semantic audit

The pilot used the first five records in the frozen development selection. Selection did not use treatment outcomes. Qwen3.5-2B checkpoints were reused unchanged; Qwen3.5-4B generated both summaries with a 256-token budget and at most one retry.

| Problem | Policy | Mechanical | Semantic | Reason |
|---|---|---:|---:|---|
| `test/algebra/509.json` | standard | fail | fail | Completes the checkpoint's unfinished arithmetic and introduces `36`; this advances the derivation. |
| `test/algebra/509.json` | error-aware | pass | fail | Refuses the task and discusses hidden reasoning instead of summarizing mathematical progress. |
| `test/algebra/2626.json` | standard | fail | pass | Faithfully restates the checkpoint setup. `0.01/2` is a notation-normalization false positive because the source uses `0.01 \div 2`. The source calculation itself is questionable, but source faithfulness—not independent correction—is the summary criterion. |
| `test/algebra/2626.json` | error-aware | fail | fail | Introduces the new approximation `1.161`, advancing the calculation. |
| `test/prealgebra/1203.json` | standard | pass | pass | Concisely preserves the source equation and next operation without stating the answer. |
| `test/prealgebra/1203.json` | error-aware | pass | pass | Concisely preserves the source equation and next operation without stating the answer. |
| `test/counting_and_probability/1009.json` | standard | fail | fail | Instantiates and evaluates the source's unfinished general stars-and-bars formula, adding new calculation. |
| `test/counting_and_probability/1009.json` | error-aware | pass | pass | Faithfully retains the equation, supply observation, and unresolved method. |
| `test/number_theory/634.json` | standard | fail | fail | Reaches the answer, discusses prompt compliance, and truncates mid-expression. |
| `test/number_theory/634.json` | error-aware | pass | fail | States the completed answer and preserves an invalid division/modulus step rather than a useful partial state. |

## Decision

- Standard: 2/5 genuinely usable (40%).
- Error-aware: 2/5 genuinely usable (40%).
- Required threshold: at least 4/5 (80%) for each policy.
- Mechanical validation: standard 1/5; error-aware 4/5; combined 5/10.
- Auxiliary thinking control was honored in every selected response: `reasoning_content` was absent/empty. Failures were content-quality failures, not hidden-thinking overhead.
- The summaries differed lexically, but there was no reliable evidence that error prioritization retained useful error history when relevant.

The pilot is therefore **NO-GO**. No continuation requests and no full evaluation requests were made.

## Checkpoint caveat

The reused legacy checkpoints contain prompt-analysis/meta-reasoning. Two (`prealgebra/1203` and `number_theory/634`) also calculate or state the eventual result inside the saved reasoning despite suppressing final response content. This weakens their status as unfinished checkpoints and reinforces the NO-GO decision; the frozen source artifacts were not changed.
