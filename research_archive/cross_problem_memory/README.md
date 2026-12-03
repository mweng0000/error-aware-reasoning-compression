# Cross-problem error-aware reasoning compression

This isolated pilot asks whether a short memory that retains a **naturally occurring, verified mistake and its correction** reduces recurrence on related new problems compared with a memory containing the same correct information alone. The initial experiment uses Qwen3.5-2B-Q4_K_M. It never interrupts a solution or inserts a mistake into model reasoning.

## Frozen cohort

`calibration.json` contains three baseline questions in each of eight families (24 total). `evaluation.json` contains five separate questions per family (40 total); these were generated and frozen before any calibration inference. Each row records the exact reference answer, expected reasoning, and a *researcher-only* plausible misconception. The runner sends only the question, never those labels. Each family's five evaluation answers differ.

Generate and audit the exact arithmetic:

```powershell
python -m cross_problem_memory.build_dataset
python -m unittest cross_problem_memory.test_dataset -v
```

The builder refuses to overwrite changed frozen datasets. `dataset_manifest.json` records SHA-256 hashes. The verification tests independently enumerate small circular arrangements and conditional urn draws, as well as checking every exact answer and split isolation.

## Calibration

The server is managed manually. A model-loading command matching this pilot's expected configuration is:

```powershell
llama-server -m "$env:USERPROFILE\models\Qwen3.5-2B-Q4_K_M.gguf" -ngl 99 -c 8192 -np 2 --jinja --reasoning on --reasoning-format deepseek --host 127.0.0.1 --port 8080
```

This is a reproducible loading command, not a claim that this project started or reconfigured the current server. The actual loaded model, context size, slots, and reasoning support are recorded from `/v1/models` and `/props` in `calibration_preflight.json`.

Execute or resume the 24 baseline requests:

```powershell
python -m cross_problem_memory.run_calibration --base-url http://127.0.0.1:8080 --workers 2
```

The runner verifies the loaded model before inference, uses temperature 0.6, seed 42, 4,096 maximum generated tokens, and requests a 2,048-token thinking budget with thinking enabled. The server does not echo a dedicated applied-budget field, but `thinking_budget_audit.json` provides behavioral verification: all 24 model-tokenized reasoning sections are at most 2,048 tokens and 21 are exactly 2,048. Two workers are allowed only when the server reports at least two slots. Each independent response is saved atomically in `calibration_responses/` and reused on resume. The shared inference client and conservative final-answer evaluator are reused; full raw responses are retained.

## Decision rule

A family qualifies only if manual inspection of complete reasoning finds the **same genuine conceptual mistake** on at least two different calibration problems. A wrong final answer alone does not qualify. Record whether each mistake was later self-corrected. Select at most three qualifying families; if none qualify, report the negative calibration result and stop before memory testing. The 40 frozen evaluation questions remain unused in that case.

For qualifying families, the planned controlled comparison uses one independently verified mistake and correction per family. The correction-only and error-aware memories contain identical useful correct information; only the latter adds an explicitly rejected mistake. Memories are manually curated and held fixed, with actual model-token counts no greater than 256. Each family then uses three of its five frozen, previously unused evaluation problems, three conditions, and seeds 42 and 43: at most 54 evaluation requests. The independent unit for interpretation is the problem, not each repeated seed. Recurrence must be audited from reasoning, distinguishing use of a wrong method from its explicit rejection. This is controlled information retention, not an autonomous compression algorithm.

The calibration audit selected `relative_speed` and `modular_power`. The fixed memories are in `memories.json`, their actual tokenizer counts in `memory_token_counts.json`, and the transfer run is:

```powershell
python -m cross_problem_memory.run_evaluation --base-url http://127.0.0.1:8080 --workers 2
```

Audit settings, export representative complete traces, and reproduce the result tables:

```powershell
python -m cross_problem_memory.audit_settings
python -m cross_problem_memory.export_traces
python -m cross_problem_memory.build_recurrence_audit
python -m cross_problem_memory.analyze_results
```

The manual classification map in `build_recurrence_audit.py` and its saved `recurrence_audit.json` are reviewable alongside the raw traces. The [calibration report](calibration_report.md), [transfer report](results_report.md), [machine-readable results](results.json), and [representative traces](representative_traces.md) contain the findings. The initial pilot used 24 calibration and 36 evaluation requests, below the 78-request ceiling.

In this pilot, error-aware memory had fewer audited recurrences than correction-only memory on the selected cases (relative speed 1/6 versus 2/6; modular order 0/5 classifiable versus 1/6), but no final-answer accuracy gain. One error-aware modular response was truncated, and total token use increased. These are descriptive counts from only three independent evaluation problems per family. The two remaining frozen evaluation questions in each family were not used.
