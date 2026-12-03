"""Staged, single-model Phase 5 experiment. No stage advances automatically."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests

from . import dataset
from cross_problem_memory.run_calibration import PROMPT, atomic_json, preflight, run_one
from config import GenerationConfig
from inference import InferenceError, LlamaCppClient
from evaluation import evaluate_answer
from .binary_grade import VERSION as BINARY_VERSION, grade_response

HERE = Path(__file__).resolve().parent
CONDITIONS = ("no_memory", "full_correction_only", "full_error_aware",
              "compressed_correction_only", "compressed_error_aware",
              "compressed_error_only", "compressed_conceptual")
SEEDS = (42, 43)
MODEL_REQUIRED = "Qwen3.5-2B-Q4_K_M"
GENERATION = {seed: GenerationConfig(temperature=0.6, max_tokens=4096,
                                     seed=seed, thinking_budget_tokens=2048).as_dict() for seed in SEEDS}
EVALUATION_PROMPT_VERSION = "phase5_evaluation_prompt_v2_clear_final_answer"
EVALUATION_PROMPT = ("Solve this mathematics problem. Show complete reasoning. "
                     "After reasoning, give one clearly identifiable final answer on a line "
                     "beginning 'Final answer:'.\n\nProblem:\n{question}")


def evaluation_prompt_for(question: str, memory: str) -> str:
    prompt = EVALUATION_PROMPT.format(question=question)
    if memory:
        prompt += "\n\nMemory from a previous related problem:\n" + memory
    return prompt


def evaluation_trial(row: dict, condition: str, seed: int, memory: str, memory_tokens: int,
                     model: str, base_url: str, timeout: float, fingerprint: str) -> tuple[str, dict]:
    """Phase 5 only; old pilot prompts and response caches stay untouched."""
    client = LlamaCppClient(base_url, timeout)
    generation = GenerationConfig(temperature=0.6, max_tokens=4096, seed=seed,
                                  thinking_budget_tokens=2048)
    prompt = evaluation_prompt_for(row["question"], memory)
    key = f"{row['id']}__{condition}__seed_{seed}"
    base = {"key": key, "id": row["id"], "family": row["family"], "condition": condition,
            "seed": seed, "model": model, "dataset_fingerprint": fingerprint,
            "memory_fingerprint": hashlib.sha256(memory.encode("utf-8")).hexdigest(),
            "memory": memory, "memory_tokens": memory_tokens, "generation": generation.as_dict(),
            "prompt_version": EVALUATION_PROMPT_VERSION, "prompt": prompt}
    try:
        response = client.chat([{"role": "user", "content": prompt}], model, generation,
                               extra_body={"chat_template_kwargs": {"enable_thinking": True}})
        raw = response.as_dict()
        legacy = evaluate_answer(response.final_content, row["answer"], response.truncated).as_dict()
        return key, {**base, "response": raw, "answer_evaluation": legacy,
                     "binary_answer_evaluation": grade_response(raw, row["answer"], row["question"]),
                     "binary_evaluation_version": BINARY_VERSION}
    except InferenceError as exc:
        return key, {**base, "request_failure": str(exc), "raw_error": exc.raw_response,
                     "binary_answer_evaluation": grade_response(None, row["answer"], row["question"]),
                     "binary_evaluation_version": BINARY_VERSION}


def read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha(data: object) -> str:
    return hashlib.sha256(dataset.canonical(data)).hexdigest()


def existing_or_write(path: Path, obj: object) -> None:
    if path.exists():
        if read(path) != obj:
            raise ValueError(f"Frozen artifact differs: {path}")
    else:
        atomic_json(path, obj)


def save_template(path: Path, obj: object) -> None:
    if not path.exists():
        atomic_json(path, obj)


def checked_run(run: Path) -> tuple[dict, list[dict], list[dict]]:
    manifest = dataset.validate(run)
    return manifest, read(run / "calibration.json"), read(run / "evaluation.json")


def server(base_url: str, timeout: float, workers: int, prompts):
    client = LlamaCppClient(base_url, timeout)
    model, props = preflight(base_url, client)
    if MODEL_REQUIRED.casefold() not in model.casefold():
        raise ValueError("Only Qwen3.5-2B-Q4_K_M is allowed")
    if not 1 <= workers <= min(2, props["slots"]):
        raise ValueError("Worker count exceeds two or available slots")
    max_prompt_tokens = 0
    for prompt in set(prompts):
        counted = client.count_tokens(prompt)
        if not counted.available or counted.token_count is None:
            raise ValueError(f"Tokenizer unavailable: {counted.error}")
        max_prompt_tokens = max(max_prompt_tokens, counted.token_count)
    slots_response = requests.get(base_url.rstrip("/") + "/slots", timeout=10)
    slots_response.raise_for_status()
    slots = slots_response.json()
    if not isinstance(slots, list) or len(slots) < workers:
        raise ValueError("Cannot verify active slot count")
    capacities = [int(x["n_ctx"]) for x in slots[:workers]]
    if any(n < max_prompt_tokens + 4096 + 64 for n in capacities):
        raise ValueError("Slot context is too small for complete prompt plus 4096 generation tokens")
    return client, model, {**props, "slot_contexts": capacities,
                            "longest_prompt_tokens": max_prompt_tokens,
                            "generation": GENERATION[42],
                            "thinking_budget_enforcement": "unverified unless server reports a measured cap; request asks for 2048"}


def candidate_sources(run: Path):
    # Read only. Existing results are never modified.
    yield HERE.parent / "consequential_errors_v1" / "calibration_responses"
    yield HERE.parent / "calibration_responses"
    for root in sorted((HERE / "runs").glob("*/calibration_responses")):
        if root != run / "calibration_responses":
            yield root


def compatible(saved: dict, row: dict, model: str) -> bool:
    return (saved.get("model") == model and saved.get("generation") == GENERATION[42]
            and saved.get("prompt") == PROMPT.format(question=row["question"])
            and saved.get("response") is not None)


def calibrate(run: Path, args) -> None:
    manifest, rows, _ = checked_run(run)
    prompts = [PROMPT.format(question=r["question"]) for r in rows]
    _, model, props = server(args.base_url, args.timeout, args.workers, prompts)
    existing_or_write(run / "calibration_protocol.json", {"model": model, "server": props,
                      "dataset_fingerprint": manifest["fingerprint"], "requests": len(rows),
                      "inference_seed": 42, "reuse_rule": "exact model, prompt, generation, and reference answer"})
    out = run / "calibration_responses"
    out.mkdir(exist_ok=True)
    pending = []
    for row in rows:
        target = out / (row["id"] + ".json")
        if target.exists():
            if not compatible(read(target), row, model):
                raise ValueError(f"Incompatible cache {target}")
            continue
        found = None
        for source in candidate_sources(run):
            source_id = row.get("legacy_calibration_id") or row["id"]
            path = source / (source_id + ".json")
            if path.exists():
                old = read(path)
                if compatible(old, row, model) and old.get("answer_evaluation") is not None:
                    # Reference answer must match the evaluator's saved answer.
                    from evaluation import evaluate_answer
                    response = old["response"]
                    visible = (response.get("reasoning_content") or "") + "\n" + (response.get("final_content") or "")
                    grade = evaluate_answer(response.get("final_content") or "", row["answer"], response.get("truncated", False)).as_dict()
                    if grade["correctness"] == "unknown" and "\\boxed{" in visible:
                        grade = evaluate_answer(visible, row["answer"], response.get("truncated", False)).as_dict()
                    found = {**old, "id": row["id"], "family": row["family"],
                             "dataset_fingerprint": manifest["fingerprint"],
                             "answer_evaluation": grade, "reused_from": str(path)}
                    break
        if found:
            atomic_json(target, found)
        else:
            pending.append(row)
    print(f"Calibration: {len(rows)} total; {len(pending)} new requests", flush=True)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(run_one, row, model, args.base_url, args.timeout,
                               manifest["fingerprint"]): row for row in pending}
        for future in as_completed(futures):
            key, result = future.result()
            atomic_json(out / (key + ".json"), result)
            print(key, result.get("answer_evaluation", {}).get("correctness", "request_failure"), flush=True)


def discover(run: Path) -> None:
    _, rows, _ = checked_run(run)
    regrade = read(run / "calibration_regrade_v3.json")
    if regrade.get("dataset_fingerprint") != read(run / "manifest.json")["fingerprint"]:
        raise ValueError("Regrade and dataset fingerprints disagree")
    grades = {x["id"]: x["regraded"] for x in regrade["records"]}
    if set(grades) != {r["id"] for r in rows}:
        raise ValueError("Offline regrade must cover every calibration response")
    for item in regrade["records"]:
        path = run / "calibration_responses" / (item["id"] + ".json")
        if hashlib.sha256(path.read_bytes()).hexdigest() != item["response_sha256"]:
            raise ValueError(f"Raw response changed after offline regrade: {path}")
    if any(not (run / "calibration_responses" / (r["id"] + ".json")).exists() for r in rows):
        raise ValueError("Calibration is incomplete")
    responses = {r["id"]: read(run / "calibration_responses" / (r["id"] + ".json")) for r in rows}
    template = {"dataset_fingerprint": read(run / "manifest.json")["fingerprint"],
                "regrade_sha256": sha(regrade), "reviews": [
        {"id": r["id"], "misconception_id": "", "recurrence": "unknown",
         "caused_incorrect_final": False, "evidence": "", "verified_correction": "",
         "correction_derivation": "", "reviewer": ""} for r in rows]}
    save_template(run / "calibration_review.json", template)
    if not (run / "calibration_review.json").exists():
        return
    review = read(run / "calibration_review.json")
    if review.get("dataset_fingerprint") != read(run / "manifest.json")["fingerprint"]:
        raise ValueError("Review dataset fingerprint mismatch")
    if review.get("regrade_sha256") not in (None, sha(regrade)):
        raise ValueError("Review uses a stale offline regrade")
    items = review.get("reviews", [])
    if {x["id"] for x in items} != set(responses) or len(items) != len(responses):
        raise ValueError("Exactly one review required per calibration response")
    if any(not x.get("reviewer") or (x.get("recurrence", "").startswith("repeated") and not x.get("evidence")) for x in items):
        print("Review template created; complete all evidence and reviewer fields before discovery")
        return
    by_id = {r["id"]: r for r in rows}
    grouped = {}
    for item in items:
        if item["recurrence"] not in {"repeated_uncorrected", "repeated_then_corrected", "not_repeated", "unknown"}:
            raise ValueError("Invalid recurrence label")
        rid = item["id"]
        response = responses[rid]
        reasoning = (response.get("response") or {}).get("reasoning_content") or ""
        final = (response.get("response") or {}).get("final_content") or ""
        if item["evidence"] and item["evidence"] not in reasoning + "\n" + final:
            raise ValueError(f"Evidence is not in actual response: {rid}")
        if item["caused_incorrect_final"]:
            if item["recurrence"] != "repeated_uncorrected" or grades[rid]["correctness"] != "incorrect":
                raise ValueError(f"Causality claim inconsistent with final answer: {rid}")
        if item["recurrence"].startswith("repeated"):
            if not item["misconception_id"] or not item["verified_correction"] or not item["correction_derivation"]:
                raise ValueError("Mistake requires an identified and independently verified correction")
            key = (by_id[rid]["family"], item["misconception_id"])
            grouped.setdefault(key, []).append(item)
    qualified = {}
    family_counts = {}
    for family in dataset.FAMILIES:
        candidates = []
        for (fam, mistake), evidence in grouped.items():
            if fam != family: continue
            caused = [x for x in evidence if x["caused_incorrect_final"]]
            if len({x["id"] for x in evidence}) >= 2 and caused:
                candidates.append({"misconception_id": mistake, "evidence_ids": [x["id"] for x in evidence],
                                   "causal_ids": [x["id"] for x in caused],
                                   "verified_corrections": [x["verified_correction"] for x in evidence],
                                   "derivations": [x["correction_derivation"] for x in evidence]})
        family_counts[family] = {"calibration_problems": sum(r["family"] == family for r in rows),
                                 "recurring_misconceptions": len([1 for (fam, _), v in grouped.items() if fam == family and len(v) >= 2]),
                                 "qualifying_misconceptions": len(candidates)}
        if candidates:
            qualified[family] = candidates[0]  # Deterministic calibration-only selection.
    existing_or_write(run / "qualification.json", {"dataset_fingerprint": review["dataset_fingerprint"],
                      "regrade_sha256": sha(regrade),
                      "review_sha256": sha(review), "families": family_counts,
                      "qualified": qualified, "qualification_rate": f"{len(qualified)}/10"})
    print(f"Qualified families: {len(qualified)}/10")


def memory_template(run: Path) -> None:
    checked_run(run)
    qualification = read(run / "qualification.json")
    if not qualification["qualified"]:
        raise ValueError("No family qualified; stop before memory and evaluation stages")
    template = {"dataset_fingerprint": qualification["dataset_fingerprint"],
                "qualification_sha256": sha(qualification), "families": {family: {
                    "correct_source": [{"calibration_id": "", "excerpt": ""}],
                    "rejected_source": [{"calibration_id": "", "excerpt": ""}],
                    "verified_correction": "", "rejected_mistake": "",
                    "compressed_correction": "", "compressed_rejected": "",
                    "compressed_error_only": "", "compressed_conceptual": "",
                    "removed_correction": "", "removed_error_aware": "",
                    "trivial_substitution_risk": ""} for family in qualification["qualified"]}}
    save_template(run / "memory_drafts.json", template)
    print("Memory draft template ready; use only verified calibration reasoning and correction")


def memory_texts(spec: dict) -> dict[str, str]:
    correct = "Verbatim calibration reasoning (verified excerpt):\n" + "\n".join(x["excerpt"] for x in spec["correct_source"])
    if spec.get("reconstructed_correction"):
        correct += "\nReconstructed correction (independently verified; not verbatim model reasoning):\n" + spec["reconstructed_correction"]
    correct += "\nVerified transferable correction:\n" + spec["verified_correction"]
    rejected = "\nRejected previous reasoning:\n" + "\n".join(x["excerpt"] for x in spec["rejected_source"])
    rejected += "\nWhy rejected:\n" + spec["rejected_mistake"]
    compact = spec["compressed_correction"]
    return {"no_memory": "", "full_correction_only": correct,
            "full_error_aware": correct + rejected,
            "compressed_correction_only": compact,
            "compressed_error_aware": compact + "\n" + spec["compressed_rejected"],
            "compressed_error_only": spec["compressed_error_only"],
            "compressed_conceptual": spec["compressed_conceptual"]}


def audit_memories(run: Path, args) -> None:
    _, calibration, evaluation = checked_run(run)
    qualification = read(run / "qualification.json")
    drafts = read(run / "memory_drafts.json")
    if drafts.get("qualification_sha256") != sha(qualification) or set(drafts["families"]) != set(qualification["qualified"]):
        raise ValueError("Drafts and calibration-only qualification disagree")
    responses = {r["id"]: read(run / "calibration_responses" / (r["id"] + ".json")) for r in calibration}
    by_id = {r["id"]: r for r in calibration}
    client = LlamaCppClient(args.base_url, args.timeout)
    model, _ = preflight(args.base_url, client)
    if MODEL_REQUIRED.casefold() not in model.casefold(): raise ValueError("Wrong model tokenizer")
    entries = {}
    for family, spec in drafts["families"].items():
        used = qualification["qualified"][family]["evidence_ids"]
        for name in ("correct_source", "rejected_source"):
            if not spec[name]: raise ValueError(f"Missing {name} for {family}")
            for source in spec[name]:
                rid, excerpt = source["calibration_id"], source["excerpt"]
                allowed = used if name == "rejected_source" else {r["id"] for r in calibration if r["family"] == family}
                if rid not in allowed or by_id[rid]["family"] != family or not excerpt.strip():
                    raise ValueError(f"Ungrounded source {family} {name}")
                response = responses[rid].get("response") or {}
                actual = (response.get("reasoning_content") or "") + "\n" + (response.get("final_content") or "")
                if excerpt not in actual: raise ValueError("Excerpt is not verbatim calibration reasoning")
        for field in ("verified_correction", "rejected_mistake", "compressed_correction",
                      "compressed_rejected", "compressed_error_only", "compressed_conceptual",
                      "removed_correction", "removed_error_aware", "trivial_substitution_risk"):
            if not spec[field].strip(): raise ValueError(f"Missing {field} in {family}")
        if spec["verified_correction"] not in qualification["qualified"][family]["verified_corrections"]:
            raise ValueError("Correction differs from calibration review")
        texts = memory_texts(spec)
        if any(row["family"] == family and row["question"] in memory
               for row in evaluation for memory in texts.values()):
            raise ValueError("A frozen evaluation question appears in a memory")
        counts = {}
        for condition, memory in texts.items():
            if condition == "no_memory":
                counts[condition] = 0
                continue
            result = client.count_tokens(memory)
            if not result.available or result.token_count is None: raise ValueError("Tokenizer unavailable")
            counts[condition] = result.token_count
        over_budget = {c: counts[c] for c in CONDITIONS if c.startswith("compressed") and counts[c] > 256}
        if over_budget:
            atomic_json(run / "memory_infeasible.json", {"family": family, "token_counts": over_budget,
                        "budget": 256, "drafts_sha256": sha(drafts),
                        "decision": "infeasible; no information removed automatically"})
            raise ValueError(f"Compressed memory exceeds 256 tokens: {family}; see memory_infeasible.json")
        for policy in ("correction_only", "error_aware"):
            if counts["compressed_"+policy] >= counts["full_"+policy]:
                raise ValueError(f"Not genuine compression: {family} {policy}")
        if not texts["compressed_error_aware"].startswith(texts["compressed_correction_only"]):
            raise ValueError("Correct compact information differs")
        if not texts["full_error_aware"].startswith(texts["full_correction_only"]):
            raise ValueError("Correct full information differs")
        entries[family] = {"texts": texts, "token_counts": counts,
                           "compressed_budget": 256,
                           "budget_binding": {c: counts[c] == 256 for c in CONDITIONS if c.startswith("compressed")},
                           "feedback_levels": {"no_memory": 0, "full_correction_only": 3,
                                               "full_error_aware": 3, "compressed_correction_only": 3,
                                               "compressed_error_aware": 3, "compressed_error_only": 1,
                                               "compressed_conceptual": 2},
                           "sources": {k: spec[k] for k in ("correct_source", "rejected_source")},
                           "removed_information": {"correction_only": spec["removed_correction"],
                                                   "error_aware": spec["removed_error_aware"]},
                           "trivial_substitution_risk": spec["trivial_substitution_risk"]}
    audited = {"model": model, "dataset_fingerprint": qualification["dataset_fingerprint"],
               "drafts_sha256": sha(drafts), "family_memories": entries,
               "automatic_checks": "token limits, provenance excerpts, paired correct prefixes, frozen source hashes; semantic claims require manual review"}
    audit_path = run / "memory_audit.json"
    if audit_path.exists() and read(audit_path) != audited:
        if (run / "approved_memories.json").exists():
            raise ValueError("Approved memory is frozen; create a separate experiment for a revision")
        old = read(audit_path)
        existing_or_write(run / "memory_audit_revisions" / (sha(old) + ".json"), old)
        atomic_json(audit_path, audited)
    else:
        existing_or_write(audit_path, audited)
    template = {"memory_audit_sha256": sha(audited), "reviews": [{"family": family,
                "reviewer": "", "mathematically_correct": False, "feedback_specificity_correct": False,
                "source_grounded": False, "no_evaluation_answer_leakage": False,
                "no_level_4_or_5_feedback": False, "useful_information_matched": False,
                "compression_no_new_claims": False, "evaluation_opportunity_verified": False,
                "trivial_substitution_risk_review": "", "notes": ""} for family in entries]}
    review_path = run / "memory_manual_review.json"
    if review_path.exists() and read(review_path).get("memory_audit_sha256") != sha(audited):
        old = read(review_path)
        existing_or_write(run / "memory_review_revisions" / (sha(old) + ".json"), old)
        atomic_json(review_path, template)
    else:
        save_template(review_path, template)
    print("Automatic audit complete; manual memory review is required")


def approve(run: Path) -> None:
    _, _, evaluation = checked_run(run)
    audited = read(run / "memory_audit.json")
    review = read(run / "memory_manual_review.json")
    if review.get("memory_audit_sha256") != sha(audited): raise ValueError("Manual review uses stale memories")
    if {x["family"] for x in review["reviews"]} != set(audited["family_memories"]) or len(review["reviews"]) != len(audited["family_memories"]):
        raise ValueError("Review each qualified family once")
    fields = ("mathematically_correct", "feedback_specificity_correct", "source_grounded",
              "no_evaluation_answer_leakage", "no_level_4_or_5_feedback", "useful_information_matched",
              "compression_no_new_claims", "evaluation_opportunity_verified")
    for item in review["reviews"]:
        if not item.get("reviewer") or not item.get("trivial_substitution_risk_review") or any(item.get(f) is not True for f in fields):
            raise ValueError(f"Manual approval incomplete: {item['family']}")
    existing_or_write(run / "approved_memories.json", {"memory_audit_sha256": sha(audited),
                      "manual_review_sha256": sha(review), "evaluation_sha256": hashlib.sha256((run/"evaluation.json").read_bytes()).hexdigest(),
                      "model": audited["model"], "family_memories": audited["family_memories"],
                      "status": "approved_and_frozen"})
    print(f"Approved {len(audited['family_memories'])} families; {len(evaluation)} evaluation problems remain frozen")


def evaluate(run: Path, args) -> None:
    manifest, _, evaluation = checked_run(run)
    approved = read(run / "approved_memories.json")
    audited = read(run / "memory_audit.json")
    review = read(run / "memory_manual_review.json")
    if approved["memory_audit_sha256"] != sha(audited) or approved["manual_review_sha256"] != sha(review):
        raise ValueError("Approval is stale")
    if approved["evaluation_sha256"] != hashlib.sha256((run/"evaluation.json").read_bytes()).hexdigest():
        raise ValueError("Evaluation data changed")
    families = approved["family_memories"]
    trials = [(row, seed, condition) for row in evaluation if row["family"] in families
              for seed in SEEDS for condition in CONDITIONS]
    if len(trials) != 140*len(families): raise ValueError("Evaluation trial count mismatch")
    prompts = [evaluation_prompt_for(r["question"],families[r["family"]]["texts"][c])
               for r,s,c in trials]
    _, model, props = server(args.base_url,args.timeout,args.workers,prompts)
    if model != approved["model"]: raise ValueError("Approved memory tokenizer model differs")
    for family, entry in families.items():
        client = LlamaCppClient(args.base_url,args.timeout)
        for condition, memory in entry["texts"].items():
            if condition == "no_memory":
                if entry["token_counts"][condition] != 0: raise ValueError("No-memory token count is not zero")
                continue
            count = client.count_tokens(memory)
            if not count.available or count.token_count != entry["token_counts"][condition]:
                raise ValueError("Actual memory token count changed")
    existing_or_write(run / "evaluation_protocol.json", {"dataset_fingerprint":manifest["fingerprint"],
                      "approved_memories_sha256": sha(approved), "model":model, "server":props,
                      "prompt_version": EVALUATION_PROMPT_VERSION,
                      "families":list(families),"seeds":list(SEEDS),"conditions":list(CONDITIONS),
                      "planned_requests":len(trials),"independent_unit":"evaluation problem"})
    out = run / "evaluation_responses"; out.mkdir(exist_ok=True)
    pending = []
    for row,seed,condition in trials:
        key = f"{row['id']}__{condition}__seed_{seed}"
        path=out/(key+".json")
        memory=families[row["family"]]["texts"][condition]
        if path.exists():
            saved=read(path)
            if (saved.get("model")!=model or saved.get("prompt")!=evaluation_prompt_for(row["question"],memory)
                or saved.get("generation")!=GENERATION[seed] or saved.get("dataset_fingerprint")!=manifest["fingerprint"]
                or saved.get("memory")!=memory or saved.get("prompt_version")!=EVALUATION_PROMPT_VERSION):
                raise ValueError(f"Incompatible evaluation cache: {path}")
        else:
            pending.append((row,seed,condition,memory,families[row["family"]]["token_counts"][condition]))
    print(f"Evaluation: {len(pending)} new of {len(trials)} planned requests",flush=True)
    # Keep matched problem/seed groups together; never carry model conversation state.
    for row in evaluation:
        if row["family"] not in families: continue
        for seed in SEEDS:
            group=[x for x in pending if x[0]["id"]==row["id"] and x[1]==seed]
            with ThreadPoolExecutor(max_workers=args.workers) as pool:
                futures={pool.submit(evaluation_trial,r,c,s,m,n,model,args.base_url,args.timeout,
                                     manifest["fingerprint"]):c for r,s,c,m,n in group}
                for future in as_completed(futures):
                    key,result=future.result(); atomic_json(out/(key+".json"),result)
                    print(key,result.get("answer_evaluation",{}).get("correctness","request_failure"),flush=True)


def main() -> None:
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage",choices=("dataset","validate","calibrate","regrade","binary-regrade","discover","memories","audit","approve","evaluate","report"))
    p.add_argument("--run",type=Path)
    p.add_argument("--expand-families",nargs="*",default=[])
    p.add_argument("--base-url",default="http://127.0.0.1:8080")
    p.add_argument("--timeout",type=float,default=600)
    p.add_argument("--workers",type=int,default=2)
    a=p.parse_args()
    if a.stage=="dataset":
        run=dataset.build(20 if a.expand_families else 10,tuple(a.expand_families))
        dataset.validate(run); print(run.resolve()); return
    if a.run is None: p.error("--run is required after dataset construction")
    run=a.run.resolve()
    if not run.is_relative_to((HERE/"runs").resolve()): raise ValueError("Run must be inside phase5/runs")
    if a.stage=="validate": dataset.validate(run); print("Dataset independently verified"); return
    if a.stage=="calibrate": calibrate(run,a)
    elif a.stage=="regrade":
        from .regrade import regrade
        regrade(run)
    elif a.stage=="binary-regrade":
        from .binary_regrade import regrade_binary
        regrade_binary(run)
    elif a.stage=="discover": discover(run)
    elif a.stage=="memories": memory_template(run)
    elif a.stage=="audit": audit_memories(run,a)
    elif a.stage=="approve": approve(run)
    elif a.stage=="evaluate": evaluate(run,a)
    elif a.stage=="report":
        from .report import report
        report(run)


if __name__=="__main__":
    main()
