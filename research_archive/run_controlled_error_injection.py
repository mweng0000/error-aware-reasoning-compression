"""Develop a paired controlled-error experiment from natural MATH-500 checkpoints.

Run the frozen development selection repeatedly to resume atomic artifacts. Evaluation
is deliberately gated on ten valid, independently auditable development injections.
"""

from __future__ import annotations

import argparse
import hashlib
import random
from collections import Counter
from pathlib import Path

from config import GenerationConfig, PROJECT_ROOT
from compression import CONTINUATION_PROMPT_VERSION, continue_from_state
from controlled_error_injection import INJECTION_VERSION, inject_rejected_error, inject_rejected_product
from dataset import read_cached_dataset
from evaluation import EVALUATION_VERSION, evaluate_answer
from extractive_natural_compression import (ERROR_WEIGHT, EXTRACTIVE_VERSION,
    RANKING_VERSION, SEGMENTATION_VERSION, checkpoint_eligibility,
    construct_extractive_summary, fingerprint, segment_checkpoint)
from inference import InferenceError
from run_natural_reasoning_compression import (BudgetedClient, RequestLimitExceeded,
    artifact_key, cache_get, cache_put, load_json, select_records, utc_now, write_json)
from scan_controlled_injection_sources import derive_unfinished_prefix, source_record


VERSION = "controlled_error_injection_development_v1"
MODEL = r"<LOCAL_USER>\models\Qwen3.5-2B-Q4_K_M.gguf"
PROMPT_VERSION = "math_only_partial_v1"


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--selection-seed", type=int, default=9173)
    p.add_argument("--num-problems", type=int, default=10)
    p.add_argument("--checkpoint-tokens", type=int, default=1024)
    p.add_argument("--summary-budgets", type=int, nargs="+", default=[128, 256])
    p.add_argument("--model-id", default=MODEL)
    p.add_argument("--base-url", default="http://127.0.0.1:8080")
    p.add_argument("--request-limit", type=int, default=60)
    p.add_argument("--source-run", type=Path)
    p.add_argument("--output-root", type=Path, default=PROJECT_ROOT / "results" / "compression" / "controlled_error_injection")
    p.add_argument("--revised-stage", choices=("prepare", "development", "evaluation"),
                   help="Use the expanded verified injector and saved-source cohort")
    return p.parse_args()


def revised_prepare(args: argparse.Namespace) -> int:
    """Freeze 10 development and 30 held-out pairs after offline source screening."""
    screen_path = args.output_root / "source_screen_v6.json"
    screen = load_json(screen_path)
    if not screen or screen.get("screen_version") != "saved_natural_sources_v6_all_saved":
        raise RuntimeError("Run scan_controlled_injection_sources.py before preparing cohorts")
    records = {r["unique_id"]: r for r in read_cached_dataset(PROJECT_ROOT / "data/math500.jsonl")}
    pool = sorted((r for r in screen["rows"] if r.get("prefix_valid")), key=lambda r: r["problem_id"])
    rng = random.Random(args.selection_seed)
    rng.shuffle(pool)
    client = BudgetedClient(args.base_url, 60, 0)
    model = client.discover_model(args.model_id)
    model_path = Path(model)
    model_hash = None
    if model_path.is_file():
        digest = hashlib.sha256()
        with model_path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(8 * 1024 * 1024), b""):
                digest.update(chunk)
        model_hash = digest.hexdigest()
    signature = {"version": "controlled_error_injection_revised_v3_answer_screen", "screen_sha256": hashlib.sha256(screen_path.read_bytes()).hexdigest(),
                 "dataset_sha256": screen["dataset_sha256"], "model": model, "model_sha256": model_hash,
                 "selection_seed": args.selection_seed, "checkpoint_budget": args.checkpoint_tokens,
                 "summary_budgets": [128, 256], "injection": INJECTION_VERSION,
                 "extractive": [EXTRACTIVE_VERSION, SEGMENTATION_VERSION, RANKING_VERSION, ERROR_WEIGHT],
                 "continuation": {"temperature": 0.6, "max_tokens": 8192,
                                  "thinking_budget_tokens": 2048, "seeds": [42, 43]}}
    run_dir = args.output_root / "revised" / f"run_{fingerprint(signature)[:12]}"
    existing = load_json(run_dir / "run_metadata.json")
    if existing and existing.get("signature") != signature:
        raise RuntimeError("Frozen run signature changed")
    write_json(run_dir / "run_metadata.json", {"signature": signature, "fingerprint": fingerprint(signature)})
    accepted = []
    rejected = []
    for item in pool:
        pid = item["problem_id"]
        source = source_record(Path(item["source_path"]))
        if not source or source["sha256"] != item["source_sha256"]:
            raise RuntimeError(f"Saved source changed: {pid}")
        derived = derive_unfinished_prefix(source["checkpoint"], str(records[pid]["answer"]))
        if not derived["valid"] or fingerprint(derived["prefix"]) != fingerprint(source["checkpoint"][:len(derived["prefix"])]):
            rejected.append({"problem_id": pid, "reason": derived.get("reason", "prefix_mismatch")})
            continue
        original = derived["prefix"]
        injection = inject_rejected_error(original, reference_answer=str(records[pid]["answer"]))
        if not injection["valid"]:
            rejected.append({"problem_id": pid, "reason": injection["reason"]})
            continue
        injected = injection["injected_checkpoint"]
        original_count = client.count_tokens(original).token_count
        injected_count = client.count_tokens(injected).token_count
        if original_count is None or original_count > args.checkpoint_tokens or original_count < 128:
            rejected.append({"problem_id": pid, "reason": "checkpoint_token_budget_or_minimum"})
            continue
        audits = {}
        summaries = {}
        good = True
        for budget in (128, 256):
            for variant, state in (("original", original), ("injected", injected)):
                standard = construct_extractive_summary(client, records[pid]["problem"], state, "standard", budget)
                aware = construct_extractive_summary(client, records[pid]["problem"], state, "error_aware", budget)
                summaries[f"{variant}_standard_{budget}"] = standard
                summaries[f"{variant}_error_aware_{budget}"] = aware
                audits[f"{variant}_{budget}"] = audit_pair(original, injection, standard, aware)
                good &= standard["valid"] and aware["valid"] and audits[f"{variant}_{budget}"]["identical_segmentation"]
        if not good:
            rejected.append({"problem_id": pid, "reason": "summary_integrity_or_budget"})
            continue
        key = artifact_key(pid)
        states = {"original_uncompressed": original, "injected_uncompressed": injected}
        for name, summary in summaries.items():
            states[name] = summary["summary_text"]
        artifact = {"problem_id": pid, "level": records[pid]["level"], "subject": records[pid]["subject"],
                    "source_model": source["model"], "source_path": source["path"],
                    "source_sha256": source["sha256"], "source_prefix_sha256": hashlib.sha256(original.encode()).hexdigest(),
                    "original_tokens": original_count, "injected_tokens": injected_count,
                    "injection": injection, "states": states,
                    "summaries": {k: {"tokens": v["summary_token_count"], "selected_span_ids": v["selected_span_ids"],
                                       "error_spans_retained": v["error_spans_retained"],
                                       "progress_retention_proxy": v["correct_progress_retention_proxy"]}
                                  for k, v in summaries.items()}, "audits": audits}
        state_path = run_dir / "states" / f"{key}.json"
        prior = load_json(state_path)
        if prior and prior != artifact:
            raise RuntimeError(f"Frozen state changed: {pid}")
        if not prior:
            write_json(state_path, artifact)
        accepted.append({"problem_id": pid, "artifact": str(state_path), "injection_type": injection["error_type"],
                         "original_tokens": original_count, "injected_tokens": injected_count,
                         "separated_128": audits["injected_128"]["different_spans"],
                         "separated_256": audits["injected_256"]["different_spans"],
                         "aware_error_128": audits["injected_128"]["aware_error_retained"],
                         "standard_error_128": audits["injected_128"]["standard_error_retained"]})
        if len(accepted) == 40:
            break
    if len(accepted) >= 40:
        cohorts = {"development": accepted[:10], "evaluation": accepted[10:40]}
    else:
        cohorts = {"development": accepted[:10], "evaluation": accepted[10:]}
    manifest = {"signature": signature, "cohorts": cohorts, "accepted": len(accepted),
                "rejected": rejected, "injection_types": dict(Counter(x["injection_type"] for x in accepted)),
                "development_separation_128": sum(x["separated_128"] for x in cohorts["development"]),
                "development_separation_256": sum(x["separated_256"] for x in cohorts["development"]),
                "prepared_at": utc_now()}
    manifest_path = run_dir / "cohort_manifest.json"
    prior_manifest = load_json(manifest_path)
    if prior_manifest and {k: v for k, v in prior_manifest.items() if k != "prepared_at"} != {k: v for k, v in manifest.items() if k != "prepared_at"}:
        raise RuntimeError("Frozen cohort manifest changed")
    if not prior_manifest:
        write_json(manifest_path, manifest)
    if len(accepted) >= 40:
        primary_budget = 128 if manifest["development_separation_128"] >= 3 else 256
        protocol = {"run_fingerprint": fingerprint(signature), "primary_budget": primary_budget,
                    "budget_selection_rule": "128 if at least three development injected pairs differ, else 256",
                    "development_conditions": ["original_uncompressed", "injected_uncompressed",
                                               f"original_standard_{primary_budget}", f"injected_standard_{primary_budget}"],
                    "evaluation_conditions": ["original_uncompressed", "injected_uncompressed",
                                              f"original_standard_{primary_budget}", f"original_error_aware_{primary_budget}",
                                              f"injected_standard_{primary_budget}", f"injected_error_aware_{primary_budget}"],
                    "generation": {"temperature": 0.6, "max_tokens": 8192,
                                   "thinking_budget_tokens": 2048},
                    "development_seeds": [42], "evaluation_seeds": [42, 43],
                    "continuation_prompt_version": CONTINUATION_PROMPT_VERSION,
                    "evaluation_version": EVALUATION_VERSION}
        protocol_path = run_dir / "protocol.json"
        prior_protocol = load_json(protocol_path)
        if prior_protocol and prior_protocol != protocol:
            raise RuntimeError("Frozen protocol changed")
        if not prior_protocol:
            write_json(protocol_path, protocol)
    print({"run_dir": str(run_dir), "accepted": len(accepted), "rejections": dict(Counter(r["reason"] for r in rejected)),
           "development_separation_128": manifest["development_separation_128"],
           "development_separation_256": manifest["development_separation_256"]})
    return 0 if len(accepted) >= 40 else 2


def revised_run(args: argparse.Namespace) -> int:
    """Resume the frozen baseline or full six-condition factorial evaluation."""
    screen_path = args.output_root / "source_screen_v6.json"
    screen = load_json(screen_path)
    if not screen:
        raise RuntimeError("Missing offline source screen")
    model_path = Path(args.model_id)
    model_hash = None
    if model_path.is_file():
        digest = hashlib.sha256()
        with model_path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(8 * 1024 * 1024), b""):
                digest.update(chunk)
        model_hash = digest.hexdigest()
    matching = []
    for path in (args.output_root / "revised").glob("run_*/run_metadata.json"):
        data = load_json(path)
        if data and data["signature"].get("screen_sha256") == hashlib.sha256(screen_path.read_bytes()).hexdigest() \
                and data["signature"].get("model_sha256") == model_hash \
                and data["signature"].get("selection_seed") == args.selection_seed \
                and data["signature"].get("version") == "controlled_error_injection_revised_v3_answer_screen":
            matching.append(path.parent)
    if len(matching) != 1:
        raise RuntimeError(f"Expected one frozen prepared run, found {len(matching)}")
    run_dir = matching[0]
    manifest = load_json(run_dir / "cohort_manifest.json")
    protocol = load_json(run_dir / "protocol.json")
    offline_audit = load_json(run_dir / "offline_validation.json")
    if not manifest or not protocol or manifest["accepted"] != 40:
        raise RuntimeError("Forty valid offline pairs and a frozen protocol are required")
    if not offline_audit or not offline_audit.get("offline_ready"):
        raise RuntimeError("The offline validation gate has not passed")
    if len(manifest["cohorts"]["development"]) != 10 or len(manifest["cohorts"]["evaluation"]) != 30:
        raise RuntimeError("Cohort sizes changed")
    if set(x["problem_id"] for x in manifest["cohorts"]["development"]) & set(
            x["problem_id"] for x in manifest["cohorts"]["evaluation"]):
        raise RuntimeError("Development and evaluation overlap")
    stage = args.revised_stage
    if stage == "evaluation":
        baseline = load_json(run_dir / "development_results.json")
        if not baseline or baseline.get("decision") != "GO":
            raise RuntimeError("Development baseline gate has not passed")
    limit = min(args.request_limit, 50) if stage == "development" else None
    client = BudgetedClient(args.base_url, 600, limit)
    model = client.discover_model(args.model_id)
    client.attach_request_ledger(run_dir / stage / "request_ledger.json")
    dataset = {r["unique_id"]: r for r in read_cached_dataset(PROJECT_ROOT / "data/math500.jsonl")}
    conditions = protocol["development_conditions"] if stage == "development" else protocol["evaluation_conditions"]
    seeds = protocol["development_seeds"] if stage == "development" else protocol["evaluation_seeds"]
    generation_template = protocol["generation"]
    trials = []
    try:
        for item in manifest["cohorts"][stage]:
            pid = item["problem_id"]
            artifact = load_json(Path(item["artifact"]))
            if not artifact or artifact["problem_id"] != pid:
                raise RuntimeError(f"Frozen state missing: {pid}")
            for seed in seeds:
                for condition in conditions:
                    state = artifact["states"][condition]
                    generation = GenerationConfig(seed=seed, **generation_template)
                    trial_sig = fingerprint({"run": protocol["run_fingerprint"], "model": model,
                                             "problem_id": pid, "problem": dataset[pid]["problem"],
                                             "condition": condition, "state_sha256": hashlib.sha256(state.encode()).hexdigest(),
                                             "generation": generation.as_dict(),
                                             "prompt": CONTINUATION_PROMPT_VERSION, "evaluator": EVALUATION_VERSION})
                    key = artifact_key(pid)
                    path = run_dir / stage / "continuations" / f"{key}_{condition}_seed_{seed}.json"
                    continuation = cache_get(path, trial_sig)
                    if continuation is None:
                        try:
                            continuation = continue_from_state(client, dataset[pid]["problem"], state, model, generation)
                            continuation["status"] = "completed"
                        except InferenceError as exc:
                            continuation = {"status": "api_failure", "api_error": str(exc),
                                            "final_content": "", "truncated": False}
                        cache_put(path, trial_sig, continuation)
                    evaluated = evaluate_answer(str(continuation.get("final_content", "")),
                                                str(dataset[pid]["answer"]), bool(continuation.get("truncated"))).as_dict()
                    trials.append({"problem_id": pid, "seed": seed, "condition": condition,
                                   "status": continuation.get("status"), **evaluated,
                                   "truncated": continuation.get("truncated"),
                                   "prompt_tokens": continuation.get("prompt_tokens"),
                                   "completion_tokens": continuation.get("completion_tokens"),
                                   "elapsed_seconds": continuation.get("elapsed_seconds")})
    except RequestLimitExceeded:
        pass
    result = {"stage": stage, "run_fingerprint": protocol["run_fingerprint"],
              "expected_trials": len(manifest["cohorts"][stage]) * len(seeds) * len(conditions),
              "completed_trials": len(trials), "chat_requests_cumulative": client.prior_chat_request_count + client.chat_request_count,
              "trials": trials}
    if stage == "development":
        originals = [r for r in trials if r["condition"] in (
            "original_uncompressed", f"original_standard_{protocol['primary_budget']}")]
        confirmed = sum(r["correctness"] == "correct" for r in originals)
        rate = confirmed / len(originals) if originals else None
        result["baseline_confirmed_accuracy"] = rate
        result["decision"] = "GO" if len(trials) == result["expected_trials"] and rate is not None \
            and 0.4 <= rate <= 0.8 and sum(x["separated_128"] for x in manifest["cohorts"]["development"]) >= 3 else "NO_GO"
    output = run_dir / ("development_results.json" if stage == "development" else "evaluation_results.json")
    write_json(output, result)
    print({"stage": stage, "completed": len(trials), "expected": result["expected_trials"],
           "decision": result.get("decision"), "baseline_confirmed_accuracy": result.get("baseline_confirmed_accuracy"),
           "run_dir": str(run_dir)})
    if stage == "development" and result.get("decision") == "GO":
        args.revised_stage = "evaluation"
        return revised_run(args)
    return 0 if len(trials) == result["expected_trials"] else 2


def audit_pair(original: str, injection: dict, standard: dict, aware: dict) -> dict:
    """Check source, budget, same-policy machinery, and measurable treatment separation."""
    both = [standard, aware]
    insertion = injection.get("insertion", "")
    modified = injection.get("injected_checkpoint", "")
    original_spans = {s.text for s in segment_checkpoint("", original) if not s.is_meta}
    retained_original = [s for s in standard["selected_spans"] if s["text"] in original_spans]
    return {
        "source_faithful": all(x["source_faithful"] for x in both),
        "budget_enforced": all(x["valid"] for x in both),
        "identical_segmentation": standard["all_spans"] == aware["all_spans"],
        "identical_ranking_parameters": standard["error_weight"] == aware["error_weight"] == ERROR_WEIGHT,
        "different_spans": standard["selected_span_ids"] != aware["selected_span_ids"],
        "standard_error_retained": any(insertion.strip() == s["text"] for s in standard["selected_spans"]),
        "aware_error_retained": any(insertion.strip() == s["text"] for s in aware["selected_spans"]),
        "standard_original_span_count": len(retained_original),
        "original_preserved": bool(modified) and modified.replace(insertion, "", 1) == original,
    }


def main() -> int:
    args = parse_args()
    if args.revised_stage == "prepare":
        return revised_prepare(args)
    if args.revised_stage in ("development", "evaluation"):
        return revised_run(args)
    if args.num_problems != 10 or args.request_limit > 60:
        raise ValueError("Development is frozen at 10 problems and at most 60 requests")
    if sorted(set(args.summary_budgets)) != [128, 256]:
        raise ValueError("Development measures both 128 and 256 token budgets")
    dataset_path = PROJECT_ROOT / "data" / "math500.jsonl"
    records = read_cached_dataset(dataset_path)
    dataset_hash = hashlib.sha256(dataset_path.read_bytes()).hexdigest()
    root = args.output_root.resolve()
    selected = select_records(records, "development", 10, args.selection_seed,
                              root / "manifests" / "development_selection.json")
    client = BudgetedClient(args.base_url, 600, args.request_limit)
    model = client.discover_model(args.model_id)
    source_hashes = {}
    if args.source_run:
        for row in selected:
            src = args.source_run / "checkpoints" / f"{artifact_key(str(row['unique_id']))}.json"
            envelope = load_json(src)
            if envelope and isinstance(envelope.get("payload"), dict):
                source_hashes[str(row["unique_id"])] = fingerprint({
                    "reasoning": envelope["payload"].get("checkpoint_reasoning", ""),
                    "model": envelope["payload"].get("model_identifier"),
                    "generation": envelope["payload"].get("generation_parameters"),
                })
    signature = {"version": VERSION, "selection": [r["unique_id"] for r in selected],
                 "dataset_sha256": dataset_hash, "model": model, "prompt": PROMPT_VERSION,
                 "checkpoint_tokens": args.checkpoint_tokens, "budgets": [128, 256],
                 "source_hashes": source_hashes, "injection": INJECTION_VERSION,
                 "extractive": [EXTRACTIVE_VERSION, SEGMENTATION_VERSION, RANKING_VERSION, ERROR_WEIGHT]}
    run_dir = root / "development" / f"run_{fingerprint(signature)[:12]}"
    client.attach_request_ledger(run_dir / "request_ledger.json")
    write_json(run_dir / "run_metadata.json", {"signature": signature, "fingerprint": fingerprint(signature)})
    rows = []
    try:
        for record in selected:
            pid, problem = str(record["unique_id"]), str(record["problem"])
            key = artifact_key(pid)
            path = run_dir / "checkpoints" / f"{key}.json"
            cp_sig = fingerprint({"signature": signature, "problem_id": pid, "stage": "checkpoint"})
            cp = cache_get(path, cp_sig)
            if cp is None:
                source = None
                if args.source_run:
                    src_path = args.source_run / "checkpoints" / f"{key}.json"
                    source = load_json(src_path)
                if source and isinstance(source.get("payload"), dict):
                    old = source["payload"]
                    cp = {"checkpoint_reasoning": old.get("checkpoint_reasoning", ""),
                          "final_content": old.get("final_content", ""),
                          "model_identifier": old.get("model_identifier"),
                          "source_artifact": str(src_path), "source_kind": "reused_natural"}
                else:
                    prompt = (f"Prompt version: {PROMPT_VERSION}\nWork through the following math problem. "
                              "Write only concrete mathematical reasoning and intermediate calculations. "
                              "Stop after useful partial progress, before obtaining the final answer.\n\n"
                              f"Problem:\n{problem}")
                    generation = GenerationConfig(temperature=0.6, max_tokens=args.checkpoint_tokens,
                                                  thinking_budget_tokens=args.checkpoint_tokens)
                    result = client.chat(messages=[{"role": "user", "content": prompt}],
                                         model_id=model, generation=generation)
                    cp = {"checkpoint_reasoning": result.reasoning_content or "",
                          "final_content": result.final_content, "model_identifier": result.model_id,
                          "prompt": prompt, "generation": generation.as_dict(),
                          "finish_reason": result.finish_reason,
                          "prompt_tokens": result.prompt_tokens,
                          "completion_tokens": result.completion_tokens,
                          "source_kind": "generated_2b"}
                cache_put(path, cp_sig, cp)
            original = str(cp.get("checkpoint_reasoning", ""))
            eligibility = checkpoint_eligibility(original)
            row = {"problem_id": pid, "level": record["level"], "subject": record["subject"],
                   "checkpoint_source": cp.get("source_kind"), "checkpoint_model": cp.get("model_identifier"),
                   "checkpoint_eligibility": eligibility,
                   "original_tokens": client.count_tokens(original).token_count,
                   "final_content_present": bool(str(cp.get("final_content", "")).strip())}
            if not eligibility["eligible"] or row["final_content_present"]:
                row["valid_pair"] = False
                row["failure_reason"] = "original_checkpoint_invalid_or_answer_present"
                rows.append(row)
                continue
            injection = inject_rejected_product(original)
            write_json(run_dir / "injections" / f"{key}.json", injection)
            row["injection_valid"] = injection["valid"]
            row["injection_reason"] = injection.get("reason")
            if not injection["valid"]:
                row["valid_pair"] = False
                row["failure_reason"] = injection["reason"]
                rows.append(row)
                continue
            injected = injection["injected_checkpoint"]
            row["injected_tokens"] = client.count_tokens(injected).token_count
            row["injection_token_delta"] = row["injected_tokens"] - row["original_tokens"]
            audits = {}
            for budget in (128, 256):
                for variant, checkpoint in (("original", original), ("injected", injected)):
                    summaries = {}
                    for policy in ("standard", "error_aware"):
                        result = construct_extractive_summary(client, problem, checkpoint, policy, budget)
                        summaries[policy] = result
                        write_json(run_dir / "summaries" / f"{key}_{variant}_{policy}_{budget}.json", result)
                    audits[f"{variant}_{budget}"] = audit_pair(original, injection, summaries["standard"], summaries["error_aware"])
            row["audits"] = audits
            row["valid_pair"] = all(v["source_faithful"] and v["budget_enforced"]
                                    and v["identical_segmentation"] and v["identical_ranking_parameters"]
                                    and v["original_preserved"] for v in audits.values())
            rows.append(row)
    except (RequestLimitExceeded, InferenceError) as exc:
        write_json(run_dir / "interruption.json", {"error": str(exc), "at": utc_now()})
    valid = [r for r in rows if r.get("valid_pair")]
    separation = sum(r["audits"]["injected_128"]["different_spans"] for r in valid)
    report = {"version": VERSION, "selected": len(selected), "processed": len(rows),
              "valid_pairs": len(valid), "injected_128_separation": separation,
              "generated_at": utc_now(), "chat_requests_cumulative": client.prior_chat_request_count + client.chat_request_count,
              "rows": rows}
    report["decision"] = "GO_TO_BASELINE" if len(valid) == 10 and separation > 0 else "NO_GO"
    report["blocker"] = None if report["decision"] != "NO_GO" else (
        "Fewer than ten valid unfinished grounded injections" if len(valid) < 10
        else "No injected-checkpoint treatment separation at 128 tokens")
    write_json(run_dir / "development_audit.json", report)
    print(f"{report['decision']}: {len(valid)}/10 valid pairs; {separation} injected 128-token differing pairs; {run_dir}")
    return 0 if report["decision"] != "NO_GO" else 2


if __name__ == "__main__":
    raise SystemExit(main())
