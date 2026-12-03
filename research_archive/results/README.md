# Local result artifacts

This directory holds immutable raw experimental evidence and is excluded from Git by default.

Raw JSON/JSONL files can contain complete model responses, absolute local paths, local model identifiers, server fingerprints, and timing metadata. Do not publish this tree directly. The sanitized, lightweight aggregate tables and figures intended for repository publication are under `analysis/`.

Corrected evaluations and post-hoc classifications must be written outside original run directories. The final audit follows that rule and writes to `analysis/phase6_noncorrect_audit.csv` and `analysis/phase6_recurrence_audit.csv`.
