# Phase 5 v3 memory validation — AI-assisted review

**Status:** Three families recommended for evaluation; explicit user approval pending. No evaluation inference has run. This review is AI-assisted and does not claim human verification.

The reviewed memory texts are frozen in `memory_audit_proposed_v3.json` (canonical SHA-256 `57772642d93f4ef849cf2031b5d54308ccb9397582841bff86231ad03685f750`). The completed AI-assisted findings are in `memory_manual_review_proposed_v3.json` (canonical SHA-256 `79a77ecab30ba7d3d60417a9ff147c1e7c358f7f0f011ea954c78bf4cebd69f5`). The full text of every condition is in `memory_review_report_proposed_v3.md`.

## Qualification and mathematical checks

| Family | Applied recurring error | Independently checked calibration corrections | Direct held-out opportunities |
|---|---|---|---:|
| Conditional probability | Treating test rates conditional on disease as rates conditional on community in problems 01, 02, and 03; each has an incorrect final answer | 11/34, 15/29, 306/803; worked correction on calibration problem 04 is 14/31 | 10 |
| Rate problems | Reporting the second-stage duration as total elapsed time in problems 02 and 18; both have incorrect finals | 186/35 and 737/120 hours from the start | 4 |
| Combinatorics | Failing to reserve the selected P/Q committee slot in problems 05 and 17; problem 17 has an incorrect final, while 05 truncates without a settled answer | 420 and 1050 committees, checked by exact binomial counts and exhaustive enumeration | 6 |

Verbatim excerpts were found in their saved calibration responses, and causal wrong-final claims agree with binary regrade v2. The Bayes 14/31 calculation, rate total-time correction, and combinatorics scope note are labeled as independently reconstructed, separate from verbatim model reasoning. The combinatorics exactly-one rule does not solve every at-least-one case.

## Feedback, leakage, and compression

All seven conditions are retained. Error-only memory identifies the earlier mistake without supplying a replacement formula or solution method (level 1). Conceptual feedback gives general guidance without an explicit method (level 2). Correction-only and error-aware memories give a transferable method (level 3); neither contains a partially worked held-out solution or a held-out answer (levels 4–5). Correction-only may implicitly discourage the mistaken approach; error-aware explicitly records the rejected reasoning.

The full error-aware text has the identical correct-information prefix as full correction-only; the compressed error-aware text has the identical correct-information prefix as compressed correction-only. Compressed statements are grounded in their respective full sources. No exact frozen evaluation question or held-out answer string longer than three characters appears in a memory. This string check cannot guarantee the absence of semantic leakage; AI-assisted inspection found no target-specific calculation or answer. The explicit Bayes correction supplies the general solution method and may materially help on related problems.

| Family | Full correction | Compressed correction | Reduction | Full error-aware | Compressed error-aware | Reduction | Error-only | Conceptual |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Conditional probability | 475 | 50 | 89.47% | 561 | 91 | 83.78% | 25 | 26 |
| Rate problems | 907 | 47 | 94.82% | 983 | 69 | 92.98% | 26 | 22 |
| Combinatorics | 340 | 52 | 84.71% | 424 | 81 | 80.90% | 24 | 28 |

These are actual Qwen3.5-2B tokenizer counts. Every compressed memory is under 256 tokens and shorter than its corresponding full source. Memory lengths differ across conditions, so information content and prompt length are not separately identified. Compression is manually curated, not learned.

## Execution readiness and analysis plan

The frozen evaluation has 30 independent problems across the three families. Report binary PASS/FAIL accuracy on all 30, and conceptual-error recurrence separately on the 20 direct analogues (10 Bayes, 4 rate, 6 combinatorics). Seven conditions and two matched seeds yield 420 planned requests. Seeds are repeated trials, not independent problems.

Read-only server preflight found Qwen3.5-2B-Q4_K_M, two slots of 8,192 context tokens each, and a longest evaluation prompt of 1,092 tokens. The runner's 4,096-token generation limit plus 64-token margin totals 5,252 tokens at that longest prompt, within each slot's capacity. The request specifies temperature 0.6, seeds 42 and 43, and a 2,048-token thinking budget; actual server enforcement of that thinking budget remains unverified until measured. No inference request was sent during this validation.

The proposed-review record is complete as an AI-assisted assessment. `memory_user_approval_v3.json`, official qualification, official memory audit, and approved memories are absent. Promotion is blocked until explicit user approval is recorded against the exact audit and review hashes above. Evaluation inference requires a further explicit user instruction.
