# Methodology summary

The project asks whether a fixed context budget is better spent retaining an explicitly rejected, deterministically verified reasoning error and its correction than retaining ordinary correct progress or the correction alone.

## Conditions

1. **No compression:** restart-based continuation from the full saved checkpoint.
2. **Standard compression:** correct progress without rejected-error history.
3. **Correction-only:** correct progress plus an explicitly identified verified correction, but not the rejected step.
4. **Error-aware:** the correction-only state plus the rejected step, paid for from the same summary budget.

Continuation is restart-based; it does not restore the transformer KV cache. Reference answers are used only for evaluation, never in checkpoint, summary, error-discovery, or continuation prompts.

## Research phases

1. Initial pilot established data loading, llama.cpp inference, evaluation, and resumable artifacts.
2. Automated natural-error compression exposed auxiliary-thinking, grounding, parsing, and summary-validity failures; runs without verified errors do not test the hypothesis.
3. Controlled natural-error case studies reused saved checkpoints and independently verified errors. The final contextual audit yielded only two eligible natural problems.
4. Expanded MATH-500 discovery scanned saved checkpoints. Automated arithmetic verification yielded 22 preliminary errors in 17 problems, but contextual eligibility review retained only two.
5. Controlled synthetic evaluation used 30 frozen problems and deterministic summaries. All 600 trials were correct, producing a ceiling effect.
6. Context-budget pressure used 20 harder frozen problems, 128/256-token budgets, and deterministic dependency-aware fact selection. No-compression trials were run once per problem/seed and reused analytically, yielding 420 unique continuations.

Repeated seeds are repeated measurements. Independent problems are the primary statistical unit. All corrected or post-hoc analyses are stored outside original result directories.
