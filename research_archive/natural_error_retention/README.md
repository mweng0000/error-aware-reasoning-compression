# Natural Error Retention

Isolated, removable experiment for testing whether retaining a naturally occurring rejected mistake adds value beyond retaining its correction under a fixed reasoning budget.

## Current status

- Offline discovery complete: 166 complete traces across 144 problems screened first.
- Eligible natural-error checkpoints: 11 independent problems, including six level 4–5 problems.
- Verified 9B localized corrections: 1 reused; 10 pending.
- Target: 20; exploratory minimum: 10.
- Inference performed in this directory: 0 requests.
- Continuation evaluation: not started.

See [OFFLINE_DISCOVERY_REPORT.md](OFFLINE_DISCOVERY_REPORT.md) and the machine-readable `phase1/` artifacts.

## Workflow

1. `discover_existing.py` rebuilds the trace inventory and frozen verbatim prefixes offline.
2. `review_corrections.py` requests localized 9B corrections using only the problem and prefix.
3. `generate_complete_traces.py` is the fallback 2B complete-solution collector if existing evidence remains insufficient.
4. `build_controlled_states.py` creates a manual template, validates audited shared-core states, and enforces the 256-token maximum with the 4B tokenizer.
5. `run_continuations.py` runs five conditions with seeds 42, 43, and 44 after states are frozen.

The two compressed conditions share the exact same manually authored useful core and correction. The error-aware condition adds the rejected mistake. No LLM summarization, ranking, or keyword scoring is used.

## Commands

```powershell
python natural_error_retention/discover_existing.py
python -m unittest natural_error_retention.test_experiment -v
python natural_error_retention/review_corrections.py --limit 10
```

Each model-specific runner checks the model loaded at `http://127.0.0.1:8080` and exits before inference if it does not match.
