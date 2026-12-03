# Research limitations

- A final two-model pilot using Qwen3.5-4B as summarizer for Qwen3.5-2B checkpoints failed its preregistered semantic-reliability gate (2/5 usable summaries per policy), so it did not proceed to treatment evaluation.
- Deterministic extractive compression solved source-faithfulness but not natural-error scarcity: only three fresh development checkpoints were unfinished, and their standard/error-aware extracts were identical at both budgets.
- Event-based selection also failed the prespecified feasibility gate: contextual
  screening retained 9 of 26 lexical candidates from 540 saved natural trace records,
  below the 25 needed for separate development and evaluation cohorts.

- Restart-based continuation is not KV-cache continuation and is only an operational approximation to context resumption.
- Qwen3.5-4B Q4_K_M and one llama.cpp configuration limit external validity.
- Deterministic verification covers only a subset of mathematical errors; conceptual and notation-heavy cases often remain unknown.
- Natural errors were scarce after contextual audit, so the controlled natural evidence is a case study rather than a population estimate.
- Synthetic checkpoints improve control but may not reproduce the distribution of model-generated failures.
- Phase 5 has a complete accuracy ceiling. Phase 6 has only 20 independent problems, and all noncorrect outcomes occur on one problem.
- At 256 tokens Phase 6 had no fact displacement, so that budget does not directly test the intended allocation tradeoff.
- The recurrence matcher leaves 357/420 Phase 6 trials unknown after the narrow post-hoc audit. Unknown must not be interpreted as avoidance.
- Summary wording and retained-fact selection can affect performance independently of error history.
- Token counts measure context and generation, not VRAM, energy, or wall-clock cost under controlled hardware scheduling.
- Bootstrap intervals are exploratory with few independent problems and do not justify a statistical-significance claim.
- Post-hoc subgroup and outlier analyses are descriptive and were not preregistered.
