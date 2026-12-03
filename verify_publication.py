"""Offline integrity, privacy, and result check for the published Phase 5 copy."""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path

from cross_problem_memory.phase5.final_analysis import build
from cross_problem_memory.phase5.workflow import CONDITIONS, read, sha

ROOT = Path(__file__).resolve().parent
RUN = ROOT / "cross_problem_memory/phase5/runs/bb1ef360cee1e9fa"
EXPECTED_PASS = {
    "no_memory": 21,
    "full_correction_only": 14,
    "full_error_aware": 18,
    "compressed_correction_only": 26,
    "compressed_error_aware": 22,
    "compressed_error_only": 22,
    "compressed_conceptual": 19,
}
PRIVATE_PATTERNS = {
    "personal_home": re.compile(r"(?i)(?:[A-Z]:\\+(?:Users|Documents and Settings)\\+[^\\]+|/" + "Users" + r"/[^/]+/)"),
    "source_username": re.compile(r"(?i)\b" + "mar" + "vi" + r"\b|" + "One" + "Drive"),
    "credential": re.compile(r"(?:sk-[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,}|Bearer\s+[A-Za-z0-9._-]{20,})"),
}


def main() -> None:
    assert len(list((RUN / "calibration_responses").glob("*.json"))) == 120
    assert len(list((RUN / "evaluation_responses").glob("*.json"))) == 420
    assert read(RUN / "manifest.json")["fingerprint"] == (
        "bb1ef360cee1e9faf7a790b36b7fcba4e94c304d16c99179d28bc243dd81c657")
    assert read(RUN / "evaluation_protocol.json")["approved_memories_sha256"] == sha(
        read(RUN / "approved_memories.json"))

    metrics, report = build(RUN)  # Read-only: validates every cached evaluation request.
    assert metrics == read(RUN / "final_analysis_metrics_v2.json")
    assert report == (RUN / "final_phase5_report_v2.md").read_text(encoding="utf-8")
    counts = metrics["by_family_condition"]
    by_condition = Counter()
    for key, row in counts.items():
        by_condition[key.split("/")[1]] += row.get("PASS", 0)
    assert dict(by_condition) == EXPECTED_PASS
    assert sum(by_condition.values()) == 142
    assert sum(row.get("truncated", 0) for row in counts.values()) == 282
    assert sum(row.get("request_failure", 0) for row in counts.values()) == 0
    comparisons = metrics["paired"]["All three families"]
    assert abs(comparisons["Compression: correction-only"]["difference"] - .2) < 1e-12
    assert abs(comparisons["Compression: error-aware"]["difference"] - 1 / 15) < 1e-12
    assert abs(comparisons["Added error: compressed"]["difference"] + 1 / 15) < 1e-12

    provenance = read(ROOT / "publication_provenance.json")
    for item in provenance["changed_files"]:
        path = ROOT / item["file"]
        assert path.is_file()
        assert hashlib.sha256(path.read_bytes()).hexdigest() == item["public_sha256"]
    assert provenance["changed_file_count"] == len(provenance["changed_files"])

    files = [p for p in ROOT.rglob("*") if p.is_file() and not any(
        x in p.parts for x in ("__pycache__", ".venv", ".git"))]
    issues = []
    for path in files:
        data = path.read_bytes()
        if b"\x00" in data:
            issues.append(f"unexpected binary: {path.relative_to(ROOT)}")
            continue
        content = data.decode("utf-8")
        for label, pattern in PRIVATE_PATTERNS.items():
            if pattern.search(content):
                issues.append(f"{label}: {path.relative_to(ROOT)}")
    assert not issues, "Privacy audit failed:\n" + "\n".join(issues)
    large = [(str(p.relative_to(ROOT)), p.stat().st_size) for p in files if p.stat().st_size > 5_000_000]
    print(f"PASS: 120 calibration + 420 evaluation responses; 142/420 PASS; {len(files)} text files")
    print("Condition PASS counts:", ", ".join(f"{c}={by_condition[c]}" for c in CONDITIONS))
    print("Primary paired differences: +20.0, +6.7, -6.7 percentage points")
    print(f"Sanitized metadata files: {provenance['changed_file_count']}; privacy scan: clear")
    print("Files above 5 MB:", large if large else "none")


if __name__ == "__main__":
    main()
