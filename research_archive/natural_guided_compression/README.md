# Natural guided compression (isolated experiment)

This directory contains an independently removable pilot for LLM-guided extractive compression and natural-error discovery. It imports existing repository utilities but does not modify the parent experiments.

## Status

- Original Phase 1 artifacts and conclusions are preserved in `phase1/` and `PHASE1_REPORT.md`.
- The ranked Phase 1 revision is in `phase1_ranked/`.
- The 40-checkpoint natural-error screen is in `phase2/`.
- The combined result is a **NO-GO** for continuation evaluation. See `REVISION_REPORT.md`.

## Reproduce from cache

```powershell
python natural_guided_compression/phase1_ranked.py
python natural_guided_compression/phase2_discovery.py
python natural_guided_compression/audit_revision.py
python -m unittest discover -s natural_guided_compression -p "test_*.py"
```

The two inference runners require the manually managed Qwen3.5-9B-Q4_K_M server at `http://127.0.0.1:8080`. With the saved artifacts present, they perform validation and make no new inference requests.
