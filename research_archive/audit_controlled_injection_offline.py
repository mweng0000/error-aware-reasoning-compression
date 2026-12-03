"""Recheck frozen controlled-injection states before any continuation requests."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from statistics import mean

from controlled_error_injection import inject_rejected_error
from dataset import read_cached_dataset
from evaluation import extract_boxed_answer
from extractive_natural_compression import construct_extractive_summary, segment_checkpoint
from inference import LlamaCppClient
from run_natural_reasoning_compression import load_json, write_json
from scan_controlled_injection_sources import final_answer_leaked


ROOT = Path(__file__).resolve().parent


def audit(run_dir: Path) -> dict:
    manifest = load_json(run_dir / "cohort_manifest.json")
    protocol = load_json(run_dir / "protocol.json")
    assert manifest and protocol
    dataset = {r["unique_id"]: r for r in read_cached_dataset(ROOT / "data/math500.jsonl")}
    client = LlamaCppClient("http://127.0.0.1:8080", 60)
    rows = []
    for cohort in ("development", "evaluation"):
        for item in manifest["cohorts"][cohort]:
            pid = item["problem_id"]
            artifact = load_json(Path(item["artifact"]))
            assert artifact and artifact["problem_id"] == pid
            states = artifact["states"]
            original, injected = states["original_uncompressed"], states["injected_uncompressed"]
            injection = artifact["injection"]
            reconstructed = inject_rejected_error(original, reference_answer=str(dataset[pid]["answer"]))
            checks = {
                "byte_exact_preservation": injected.replace(injection["insertion"], "", 1) == original,
                "reverified_injection": reconstructed["valid"] and reconstructed["rejected_mistake"] == injection["rejected_mistake"],
                "correction_grounded": injection["correction"] in original,
                "rejected_identity_false": injection["verification_evidence"]["rejected_identity_holds"] is False,
                "no_boxed_answer": extract_boxed_answer(original) is None and extract_boxed_answer(injected) is None,
                "no_reference_answer_leak": not final_answer_leaked(original, str(dataset[pid]["answer"]))
                    and not final_answer_leaked(injected, str(dataset[pid]["answer"])),
            }
            original_spans = {s.text for s in segment_checkpoint(dataset[pid]["problem"], original) if not s.is_meta}
            for budget in (128, 256):
                for variant, checkpoint in (("original", original), ("injected", injected)):
                    for policy in ("standard", "error_aware"):
                        key = f"{variant}_{policy}_{budget}"
                        summary = construct_extractive_summary(client, dataset[pid]["problem"], checkpoint, policy, budget)
                        checks[f"{key}_faithful_budgeted"] = (summary["valid"] and summary["summary_text"] == states[key]
                            and summary["summary_token_count"] == artifact["summaries"][key]["tokens"])
            base = {}
            for policy in ("standard", "error_aware"):
                key = f"injected_{policy}_{protocol['primary_budget']}"
                summary = construct_extractive_summary(client, dataset[pid]["problem"], injected, policy,
                                                        protocol["primary_budget"])
                original_selected = {s["text"] for s in summary["selected_spans"] if s["text"] in original_spans}
                base[policy] = {"original_source_spans_retained": len(original_selected),
                                "selected_original_texts": original_selected,
                                "error_retained": artifact["audits"][f"injected_{protocol['primary_budget']}"][f"{ 'aware' if policy == 'error_aware' else 'standard'}_error_retained"]}
            rows.append({"problem_id": pid, "cohort": cohort, "source_model": artifact["source_model"],
                         "error_type": injection["error_type"], "original_tokens": artifact["original_tokens"],
                         "injected_tokens": artifact["injected_tokens"], "checks": checks,
                         "separated_128": item["separated_128"], "separated_256": item["separated_256"],
                         "standard_error_retained": base["standard"]["error_retained"],
                         "aware_error_retained": base["error_aware"]["error_retained"],
                         "correct_progress_displaced": len(base["standard"]["selected_original_texts"]
                            - base["error_aware"]["selected_original_texts"]),
                         "standard_original_spans": base["standard"]["original_source_spans_retained"],
                         "aware_original_spans": base["error_aware"]["original_source_spans_retained"]})
    dev = [r for r in rows if r["cohort"] == "development"]
    report = {"run_dir": str(run_dir), "problems": len(rows), "development": len(dev),
              "evaluation": len(rows) - len(dev), "all_checks_pass": all(all(r["checks"].values()) for r in rows),
              "failed_checks": [{"problem_id": r["problem_id"], "checks": [k for k, v in r["checks"].items() if not v]}
                                for r in rows if not all(r["checks"].values())],
              "source_models": dict(Counter("2B" if "2B" in r["source_model"] else "4B" for r in rows)),
              "error_types": dict(Counter(r["error_type"] for r in rows)),
              "mean_original_tokens": mean(r["original_tokens"] for r in rows),
              "mean_injected_tokens": mean(r["injected_tokens"] for r in rows),
              "development_separation_128": sum(r["separated_128"] for r in dev),
              "development_separation_256": sum(r["separated_256"] for r in dev),
              "development_standard_error_retained": sum(r["standard_error_retained"] for r in dev),
              "development_aware_error_retained": sum(r["aware_error_retained"] for r in dev),
              "development_progress_displacement_cases": sum(r["correct_progress_displaced"] > 0 for r in dev),
              "rows": [{k: v for k, v in r.items() if k != "checks"} for r in rows]}
    report["offline_ready"] = report["all_checks_pass"] and len(dev) == 10 and report["evaluation"] == 30 \
        and report["development_separation_128"] >= 3
    write_json(run_dir / "offline_validation.json", report)
    return report


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("run_dir", type=Path)
    args = parser.parse_args()
    result = audit(args.run_dir)
    print({k: result[k] for k in ("problems", "all_checks_pass", "offline_ready",
                                    "development_separation_128", "development_progress_displacement_cases",
                                    "failed_checks")})
