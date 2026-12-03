# Consequential errors v1

This experiment tests whether retaining a naturally generated mathematical error, explicitly rejected alongside its correction, changes error recurrence on related problems. It is separate from the original pilot.

The 40-request calibration and frozen 36-request transfer evaluation are complete. One family qualified. See `calibration_report.md` for calibration, `results_report.md` for transfer outcomes, `recurrence_audit.json` for all response-level labels, and `representative_traces.md` for complete observed example traces.

## Frozen cohort

`build_dataset.py` generates ten families with four calibration and six transfer problems each. It verifies each exact reference answer by two mathematical routes, including exhaustive orbit enumeration for the necklace family. `calibration.json` and `evaluation.json` are frozen before inference; their SHA-256 values are in `dataset_manifest.json`. Researcher metadata and reference answers are never included in solving prompts.

Run `python -m unittest cross_problem_memory.consequential_errors_v1.test_dataset -v` to check references, split isolation, and hashes. Running the dataset builder again verifies that the frozen files match; it refuses changed content.

## Calibration

From the repository root, with the user-managed Qwen3.5-2B-Q4_K_M llama.cpp server already available on port 8080:

```powershell
python -m cross_problem_memory.consequential_errors_v1.run_calibration --base-url http://127.0.0.1:8080 --workers 2
python -m cross_problem_memory.consequential_errors_v1.audit_settings
```

The runner checks the loaded model and server slot count before inference. It uses temperature 0.6, seed 42, maximum generation 4096, requested thinking budget 2048, and at most two workers. Each response is atomically cached. Re-running skips compatible cached requests and rejects an incompatible cache. The thinking-budget audit measures actual reasoning lengths with the server tokenizer; the server preflight alone does not establish enforcement.

## Transfer protocol

Only families satisfying the predeclared calibration criteria are selected. Memories are manually curated from actual calibration errors and their verified corrections. Correction-only and error-aware share identical correct text; only error-aware adds a rejected mistake. Both are checked with the model tokenizer and must fit within 256 tokens. Six frozen evaluation problems per selected family are independently run under three memory conditions and two seeds. The independent comparison unit is a problem, with seeds retained as within-problem replicates.

The transfer runner used for the completed evaluation is:

```powershell
python -m cross_problem_memory.consequential_errors_v1.run_evaluation --base-url http://127.0.0.1:8080 --workers 2
```

Transfer was run only after calibration and fixed memory construction.
