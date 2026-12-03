# Repository inventory and publication plan

## Reproducibility-critical active code

- Core: `config.py`, `dataset.py`, `inference.py`, `evaluation.py`, `compression.py`, `error_detection.py`, `summary_validation.py`.
- Stage 1/2: `run_baseline.py`, `run_compression.py`.
- Controlled natural experiments: `controlled_natural_compression.py`, `run_controlled_natural_compression.py`, `run_natural_error_case_study.py`.
- Phase 5: `synthetic_reasoning_errors.py`, `build_synthetic_reasoning_errors.py`, `run_controlled_synthetic_compression.py`.
- Phase 6: `context_pressure_reasoning_errors.py`, `build_context_pressure_dataset.py`, `run_context_pressure_compression.py`.
- Offline natural-error tools: `discover_natural_errors.py`, `generate_missing_checkpoints.py`, `redetect_saved_checkpoints.py`, `reverify_error_reports.py`, `regrade_natural_error_case_study.py`.
- Final analysis: `analysis/generate_final_analysis.py`.

All tests under `tests/` are retained.

## Historical utilities retained in place

`controlled_errors.py` and `test_auxiliary.py` represent earlier controlled fixtures and auxiliary-response diagnostics. They are relevant to the reported development history, so they have not been deleted or moved after experiment completion. Moving root modules now could break imports or make old commands irreproducible.

## Public data

Recommended for Git:

- `data/synthetic_reasoning_errors.jsonl` and its metadata/audit.
- `data/context_pressure_reasoning_errors.jsonl` and its metadata/audit.
- Source code, tests, documentation, and lightweight `analysis/` outputs.

Excluded pending separate review:

- `data/math500.jsonl` and deterministic selection caches: downloaded third-party content that can be reconstructed; MATH-500 redistribution should receive a rights review.
- `results/**` except `results/README.md`: about 87 MB across roughly 3,000 files, including raw responses and machine-specific metadata.
- `.venv/`, Python caches, temporary directories, logs, model weights, credentials, and private configuration.

## Sensitive and machine-specific findings

- Public-facing source contained one hard-coded personal Windows model path in the old README; it has been replaced by `$env:USERPROFILE`.
- Raw result artifacts contain the local username/path, model path, absolute artifact paths, server fingerprints, and timing data. They remain unmodified local evidence and are Git-ignored.
- No API key, password, or credential was found by the workspace text scan outside ignored/environment directories.
- The inaccessible temporary directory `tmpsx95s9t5/` should be removed manually after confirming it contains no unique evidence; it is ignored by `tmp*/`.
- No `.git` directory was present. Consequently, tracked-file state and Git history could not be audited, and no history rewrite was attempted.

## Proposed public structure

```text
README.md
requirements.txt
requirements-analysis.txt
analysis/
  final_research_audit.md
  final_research_results.{json,csv}
  methodology_summary.md
  research_limitations.md
  repository_inventory.md
  figures/
data/
  synthetic_reasoning_errors.*
  context_pressure_reasoning_errors.*
results/
  README.md
tests/
*.py
```

Before publication, initialize or restore the intended Git repository, inspect staged files with `git status`/`git diff --cached`, scan the actual history for secrets and personal paths, choose a project license, and decide whether raw artifacts will be deposited separately in a sanitized research archive.
