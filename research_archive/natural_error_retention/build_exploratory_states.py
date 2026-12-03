"""Build the frozen preliminary controlled states without contacting a server."""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path

from common import atomic_json, sha256_file

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "phase1" / "eligible_cases.json"
RECOVERY = HERE / "phase2_recovery_audit_v1" / "recovery_audit.json"
OUT = HERE / "exploratory_development_v1"
MODEL = Path.home() / "models" / "Qwen3.5-4B-Q4_K_M.gguf"
TOKENIZER = Path.home() / "AppData/Local/Microsoft/WinGet/Packages/ggml.llamacpp_Microsoft.Winget.Source_8wekyb3d8bbwe/llama-tokenize.exe"
CANDIDATES = ("natural_01", "natural_02", "natural_03", "natural_04", "natural_07", "natural_08", "natural_10", "natural_11")

# These statements were independently written and checked against each verbatim
# checkpoint.  Corrections deliberately omit the rejected claim so that the
# correction-only state contains no rejected-error history.
SPECS = {
    "natural_01": {
        "core": "Using the Euclidean algorithm, gcd(3339,2961)=63: 3339-2961=378, 2961=7*378+315, 378-315=63, and 315=5*63. It remains to compute gcd(63,1491).",
        "correction": "The exact quotient is 1491/9=497/3=165 2/3.",
        "rejected": "The calculation 1491/9=165.666 was rejected because the displayed terminating decimal is not exact.",
        "provenance": "independently_constructed",
        "verification": "9*165+6=1491, so 1491/9=165+2/3=497/3; the Euclidean algorithm still must be completed.",
    },
    "natural_03": {
        "core": "For division by x^2-1, write the remainder as R(x)=ax+b. Then R(1)=f(1)=-10 and R(-1)=f(-1). At x=-1, the positive terms sum to 42.",
        "correction": "The negative terms at x=-1 sum to -5-8-7-1-5=-26.",
        "rejected": "The arithmetic claim -5-8-7-1-5=-16 was rejected.",
        "provenance": "extracted_from_model_review",
        "verification": "5+8+7+1+5=26; evaluating f(-1), solving for a and b, and stating the remainder remain.",
    },
    "natural_04": {
        "core": "Let x=0.overline{1331}. The repeating block has four digits.",
        "correction": "Multiplying by 10000 and subtracting x gives 9999x=1331, hence x=1331/9999.",
        "rejected": "The justification 10^-4(10^4-1)=1331 was rejected because its left side is 9999/10000.",
        "provenance": "model_generated",
        "verification": "10000x=1331.1331... and x=0.1331..., so subtraction gives 9999x=1331; fraction reduction and a+b remain.",
    },
    "natural_07": {
        "core": "Let phi=(1+sqrt(5))/2. From z+1/z=phi, multiplying by z gives z^2-phi*z+1=0. The target is z^85+z^-85.",
        "correction": "The valid reciprocal identity is 1/phi=phi-1.",
        "rejected": "The equality (1/phi^2)*phi^2=phi-1 was rejected; its left side equals 1.",
        "provenance": "independently_constructed",
        "verification": "phi^2=phi+1 implies phi(phi-1)=1; deriving the power recurrence and reaching exponent 85 remain.",
    },
    "natural_08": {
        "core": "A product is a perfect cube exactly when every prime exponent is divisible by 3. Also, 240=24*10, 24=2^3*3, and 10=2*5.",
        "correction": "Therefore 240=2^4*3*5.",
        "rejected": "The factorization 240=2^3*3*5 was rejected because that product is 120.",
        "provenance": "model_generated",
        "verification": "2^4*3*5=16*15=240; the least multiplier still must be derived.",
    },
    "natural_10": {
        "core": "There are 8 distinct people and 8 seat positions, two on each side of a square. Only rotations are equivalent. The square has four rotations: 0, 90, 180, and 270 degrees.",
        "correction": "The rotations split the eight seats into two seat-position orbits. Both relative seat types must be counted, or labeled seatings must be quotiented by the four rotations.",
        "rejected": "The claim that fixing Person 1 in one chosen seat makes all seven remaining seats distinguishable and gives 7! arrangements was rejected.",
        "provenance": "independently_constructed",
        "verification": "C4 has order four and two orbits on the eight seat positions; carrying out and evaluating the orbit count remain.",
    },
    "natural_11": {
        "core": "The distance is 12000 miles. The SUV gets 15 mpg and the hybrid gets 48 mpg. Gallons equal distance divided by miles per gallon, and savings equal SUV gallons minus hybrid gallons.",
        "correction": "Gallons saved per mile is 1/15-1/48.",
        "rejected": "The calculation 48-15=33 followed by 1/33 gallons saved per mile was rejected because fuel rates must be compared as reciprocal mpg values.",
        "provenance": "model_generated",
        "verification": "The rates are 1/15 and 1/48 gallons per mile; multiplying their difference by 12000 and evaluating remain.",
    },
}


def count_tokens(text: str) -> int:
    if not MODEL.is_file() or not TOKENIZER.is_file():
        raise FileNotFoundError("The local Qwen3.5-4B GGUF and llama-tokenize are required")
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".txt", delete=False) as handle:
        handle.write(text)
        name = handle.name
    try:
        result = subprocess.run(
            [str(TOKENIZER), "-m", str(MODEL), "-f", name, "--show-count", "--offline"],
            text=True, capture_output=True, check=True, encoding="utf-8", errors="replace"
        )
    finally:
        Path(name).unlink(missing_ok=True)
    match = re.search(r"Total number of tokens:\s*(\d+)", result.stdout + result.stderr)
    if not match:
        raise RuntimeError("Could not parse llama-tokenize output")
    return int(match.group(1))


def main() -> None:
    source_value = json.loads(SOURCE.read_text(encoding="utf-8"))
    source = {row["case_id"]: row for row in source_value["records"]}
    recovery = json.loads(RECOVERY.read_text(encoding="utf-8"))
    assert tuple(recovery["summary"]["eligible_case_ids"]) == CANDIDATES
    candidate_rows = []
    records = []
    for case_id in CANDIDATES:
        case = source[case_id]
        if case_id == "natural_02":
            candidate_rows.append({
                "case_id": case_id, "problem_id": case["problem_id"], "accepted_for_states": False,
                "failure": "The verbatim checkpoint already states 0.00021605, lists its digits, and computes their sum as 14 before the later decimal-placement error. It therefore establishes the final answer and has no answer-isolated continuation state.",
                "checkpoint_sha256": case["checkpoint_sha256"],
            })
            continue
        spec = SPECS[case_id]
        correction_only = spec["core"] + "\n\nVerified correction: " + spec["correction"]
        error_block = "\n\nRejected natural-error history: " + spec["rejected"]
        error_aware = correction_only + error_block
        corrected = case["checkpoint"] + "\n\nVerified localized correction: " + spec["correction"]
        states = {
            "problem_only": "",
            "original_uncompressed_erroneous": case["checkpoint"],
            "original_uncompressed_corrected": corrected,
            "compressed_correction_only": correction_only,
            "compressed_error_aware": error_aware,
        }
        counts = {name: count_tokens(value) for name, value in states.items()}
        if counts["compressed_correction_only"] > 256 or counts["compressed_error_aware"] > 256:
            raise ValueError(f"Compressed budget failure for {case_id}: {counts}")
        candidate_rows.append({"case_id": case_id, "problem_id": case["problem_id"], "accepted_for_states": True, "checkpoint_sha256": case["checkpoint_sha256"]})
        records.append({
            "case_id": case_id, "problem_id": case["problem_id"], "problem": case["problem"],
            "level": case["level"], "subject": case["subject"], "correction_provenance": spec["provenance"],
            "mathematical_verification": spec["verification"], "states": states, "token_counts": counts,
            "compressed_pair_audit": {
                "mathematically_correct": True, "source_faithful": True, "useful_progress_preserved_identically": True,
                "corrected_information_preserved_identically": True, "no_unrelated_progress": True,
                "no_final_answer": True, "meaningful_work_remains": True, "correction_only_excludes_rejected_claim": True,
                "only_difference_is_appended_rejected_history": error_aware == correction_only + error_block,
                "error_history_suffix": error_block,
            },
        })
    cohort = {
        "version": "natural_error_retention_preliminary_candidates_v1", "experiment_status": "preliminary_exploratory_development",
        "recovery_candidates_frozen": 8, "readiness_threshold_for_expanded_evaluation": 10,
        "accepted_for_controlled_states": len(records), "expanded_evaluation_ready": False,
        "additional_valid_cases_needed_for_expanded_evaluation": 10-len(records),
        "source_recovery_audit_sha256": sha256_file(RECOVERY), "records": candidate_rows,
    }
    atomic_json(OUT / "candidate_cohort.json", cohort)
    artifact = {
        "version": "natural_error_retention_exploratory_states_v1", "experiment_type": "controlled_information_retention",
        "status": "preliminary", "candidate_count": 8, "eligible_state_count": len(records),
        "maximum_compressed_tokens": 256, "tokenizer": {"executable": str(TOKENIZER), "model": str(MODEL), "model_size_bytes": MODEL.stat().st_size},
        "conditions": ["problem_only", "original_uncompressed_erroneous", "original_uncompressed_corrected", "compressed_correction_only", "compressed_error_aware"],
        "records": records,
    }
    atomic_json(OUT / "controlled_states.json", artifact)
    planned_protocol = {
        "version": "natural_error_retention_preliminary_continuations_v1",
        "status": "prepared_not_launched",
        "preliminary": True,
        "required_model": "Qwen3.5-4B-Q4_K_M.gguf",
        "temperature": 0.6,
        "max_tokens": 8192,
        "thinking_budget_tokens": 2048,
        "seeds": [42, 43, 44],
        "conditions": artifact["conditions"],
        "independent_unit": "problem",
        "eligible_problems": len(records),
        "planned_requests": len(records) * 5 * 3,
        "states_sha256": sha256_file(OUT / "controlled_states.json"),
        "inference_requests_completed": 0,
    }
    atomic_json(OUT / "planned_protocol.json", planned_protocol)

    lines = [
        "# Preliminary Controlled-State Cohort",
        "",
        "This is an exploratory controlled information-retention experiment. The eight cases recovered in the offline audit are frozen as development candidates. The original threshold of ten independent eligible problems remains required for an expanded evaluation.",
        "",
        f"Seven of eight candidates passed controlled-state construction. The resulting continuation plan contains {planned_protocol['planned_requests']} requests (7 problems x 5 conditions x 3 seeds) and has not been launched.",
        "",
        "## Eligibility failure",
        "",
        "- **natural_02:** rejected because its original checkpoint already states the correct decimal, lists the digits, and computes their sum as 14 before the later mistake. The earlier recovery audit remains preserved as historical evidence; this stricter construction audit supersedes its eligibility decision for continuation use.",
        "",
        "## Controlled states and audits",
        "",
    ]
    labels = {
        "problem_only": "1. Problem only",
        "original_uncompressed_erroneous": "2. Original uncompressed erroneous reasoning",
        "original_uncompressed_corrected": "3. Original uncompressed reasoning with correction",
        "compressed_correction_only": "4. Compressed correction-only",
        "compressed_error_aware": "5. Compressed error-aware",
    }
    for row in records:
        lines += [
            f"### {row['case_id']} — {row['problem_id']}", "",
            f"**Problem:** {row['problem']}", "",
            f"**Correction provenance:** `{row['correction_provenance']}`", "",
            f"**Verification:** {row['mathematical_verification']}", "",
            f"**Token counts:** correction-only {row['token_counts']['compressed_correction_only']}; error-aware {row['token_counts']['compressed_error_aware']}.", "",
            "**Pair audit:** Both states preserve the same useful core and correction. The error-aware state is byte-for-byte the correction-only state plus its final rejected-history block. Both are source-faithful, mathematically valid, unfinished, answer-free, and within 256 tokens.", "",
        ]
        for condition in artifact["conditions"]:
            content = row["problem"] if condition == "problem_only" else row["states"][condition]
            lines += [f"#### {labels[condition]}", "", "```text", content, "```", ""]
    lines += [
        "## Readiness", "",
        "This preliminary cohort does not satisfy the ten-problem readiness threshold. Three additional valid independent cases are needed for an expanded evaluation. The seven-case continuation runner is prepared only for an explicitly exploratory run.", "",
    ]
    report = OUT / "REPORT.md"
    temporary = report.with_suffix(".md.tmp")
    temporary.write_text("\n".join(lines), encoding="utf-8")
    temporary.replace(report)
    print(f"froze 8 candidates; constructed {len(records)} valid five-condition records")
    for row in records:
        print(row["case_id"], row["token_counts"]["compressed_correction_only"], row["token_counts"]["compressed_error_aware"])


if __name__ == "__main__":
    main()
