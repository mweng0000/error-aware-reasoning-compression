# Error-Aware Reasoning Compression

**Presentation package:** [verified research brief](presentation/README.md), [poster text](presentation/poster_text.md), [defense questions](presentation/defense_qa.md), and [publication-quality figures](presentation/figures/). Rebuild figures and recheck saved trial records without inference using `python analysis/build_presentation_package.py`.

The final result is inconclusive for an error-history benefit: the held-out injected error-aware and standard conditions confirmed 37/60 and 36/60 answers, respectively (+1.7 percentage points; exploratory problem-level 95% interval −10.0 to +13.3). Problem-only solving and full original reasoning each confirmed 37/60, so this cohort has not demonstrated aggregate dependence on supplied reasoning. See the package for the completed context-pressure, controlled injection, and dependency results together. Earlier feasibility studies are documented separately; they are not pooled with completed evaluations.

This repository contains a controlled research project on reasoning-context compression for small mathematical language models. It asks:

> Under a fixed summary-token budget, does preserving a deterministically verified rejected reasoning error, in addition to its correction, improve later mathematical reasoning compared with ordinary compression or correction-only context?

The original hypothesis was that explicit rejected-error history may reduce recurrence. The completed experiments do **not** establish a general benefit. Natural verified errors were scarce, Phase 5 reached a complete accuracy ceiling, and Phase 6 differences were concentrated in one of 20 independent problems. The primary error-aware versus correction-only comparison was tied at the tighter 128-token budget.

## Experimental design

All continuations use the same original problem, checkpoint, sampling settings, and output budget within a comparison. Reference answers are withheld from model prompts and used only for evaluation.

- **No compression:** the complete saved reasoning checkpoint.
- **Standard compression:** established correct progress without rejected-error history.
- **Correction-only:** correct progress plus an explicitly identified verified correction, without the rejected step.
- **Error-aware compression:** the same correction information plus the explicitly rejected step; this information consumes the same fixed summary budget.

Continuation is restart-based. It does not restore a transformer KV cache and should not be described as exact hidden-state resumption.

## Completed phases

1. Baseline and initial synthetic proof of concept.
2. Automated MATH-500 natural-error detection and LLM-generated compression.
3. Controlled natural-error case studies using saved checkpoints.
4. Expanded MATH-500 checkpoint discovery and contextual eligibility audit.
5. Controlled synthetic evaluation: 30 problems, five seeds, four conditions (600 trials).
6. Context-budget pressure evaluation: 20 harder problems, three seeds, 128/256-token budgets, with no-compression reused across budgets (420 unique trials).

The final follow-up experiment is intentionally separate from these frozen phases. It uses fresh, naturally generated partial reasoning from Qwen3.5-2B and compares unrestricted LLM compression with an otherwise matched error-prioritizing compression prompt. It does not inject mistakes or corrections.

Methodologies are intentionally reported separately. See [methodology_summary.md](analysis/methodology_summary.md) and [research_limitations.md](analysis/research_limitations.md).

## Main findings

- Phase 5 produced 600/600 correct continuations. This ceiling effect prevents treatment discrimination.
- Phase 6 produced 413/420 correct, six incorrect, and one unknown. All seven noncorrect outcomes occurred on `pressure_comb_02` and reflected downstream fraction arithmetic; one also terminated at the token limit before an extractable answer.
- At 128 tokens, error-aware and correction-only accuracy were identical. Error-aware context displaced at least one valid fact on 11/20 problems, but this subgroup also showed no accuracy difference.
- At 256 tokens, all summaries fit without valid-fact displacement, so that budget was a nonbinding comparison rather than a direct allocation-pressure test.
- The Phase 6 recurrence matcher originally returned 378/420 unknown classifications. This was caused by unsupported mathematical notation and equality isolation, not missing reasoning. A separate conservative post-hoc audit resolves 19 cases; 359 remain unknown and are not counted as successful avoidance.
- Expanded automatic discovery found 22 preliminary errors in 17 MATH-500 problems, but contextual audit retained only two eligible natural-error problems. Natural evidence therefore remains a case study.
- Apparent Phase 6 continuation-token savings at 128 tokens were concentrated in two outlier problems and reversed after excluding them. Token counts are not VRAM or energy measurements.

The complete offline audit is [final_research_audit.md](analysis/final_research_audit.md). Machine-readable summaries are [final_research_results.json](analysis/final_research_results.json) and [final_research_results.csv](analysis/final_research_results.csv).

## Model and server

The reported runs used Qwen3.5-4B Q4_K_M through llama.cpp's OpenAI-compatible API, a 16,384-token server context, temperature 0.6, and llama.cpp reasoning output. Replace the model path with your own:

```powershell
llama-server -m "$env:USERPROFILE\models\Qwen3.5-4B-Q4_K_M.gguf" -ngl 99 -c 16384 --jinja --reasoning on --reasoning-format deepseek --host 127.0.0.1 --port 8080
```

The client never launches or manages the server.

## Installation

Python 3.10 or newer is recommended.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip install -r requirements-analysis.txt
```

`math-verify` is intentionally excluded on Windows because its multiprocessing timeout implementation produced invalid-handle warnings; the project uses conservative SymPy fallbacks there.

## Reproduction

### Tests

```powershell
python -m unittest discover -s tests -v
```

### Stage 1 baseline

This downloads/caches MATH-500 on first use and contacts the local model server:

```powershell
python run_baseline.py --num-problems 20 --seed 42 --max-tokens 16384
```

### Phase 5 controlled synthetic experiment

Validate and freeze the authored dataset offline:

```powershell
python build_synthetic_reasoning_errors.py --validate --freeze
```

Run the 600-trial configuration:

```powershell
python run_controlled_synthetic_compression.py --continuation-seeds 42 43 44 45 46 --summary-tokens 256 --continuation-tokens 8192 --thinking-tokens 2048
```

### Phase 6 context-pressure experiment

Validate/freeze offline, then measure states with llama.cpp's tokenization endpoint (no completion generation):

```powershell
python build_context_pressure_dataset.py --validate --freeze --summary-budgets 128 256
python build_context_pressure_dataset.py --preflight --summary-budgets 128 256 --base-url http://127.0.0.1:8080
```

Run the 420 unique continuations:

```powershell
python run_context_pressure_compression.py --summary-budgets 128 256 --continuation-seeds 42 43 44 --continuation-tokens 8192 --thinking-tokens 2048 --temperature 0.6
```

### Final offline analysis

This reads saved artifacts only and never contacts llama.cpp:

```powershell
python analysis\generate_final_analysis.py
```

### Final natural-reasoning experiment (Qwen3.5-2B)

Start llama.cpp separately with the 2B model and the same 16,384-token context. Development uses ten reproducibly selected MATH-500 level 4–5 problems, a 1,024-token partial-reasoning checkpoint, a measured 128-token summary budget, and one continuation seed. The runner enforces a 60-chat-request ceiling and resumes matching artifacts atomically:

```powershell
python run_natural_reasoning_compression.py --phase development --num-problems 10 --selection-seed 7301 --checkpoint-tokens 1024 --summary-tokens 128 --continuation-seeds 42 --request-limit 60 --model-id "$env:USERPROFILE\models\Qwen3.5-2B-Q4_K_M.gguf"
```

If development passes both the preregistered 40–80% baseline-difficulty check and summary-reliability checks, freeze and prepare 30 disjoint evaluation problems without running continuations:

```powershell
python run_natural_reasoning_compression.py --phase evaluation --num-problems 30 --selection-seed 7301 --checkpoint-tokens 1024 --summary-tokens 128 --continuation-seeds 42 43 --prepare-only --model-id "$env:USERPROFILE\models\Qwen3.5-2B-Q4_K_M.gguf"
```

Remove `--prepare-only` to launch or resume the treatment evaluation. Each compressed policy sees the identical problem and checkpoint. One policy is unrestricted; the other only adds an instruction to prioritize source-grounded mistakes, rejected approaches, and corrections when present. Summary generation uses non-thinking mode, actual llama.cpp token counts, and at most one retry. Reference answers are used only after continuation for grading.

### Final two-model pilot outcome

The final development attempt reused five 2B checkpoints and generated 256-token summaries with Qwen3.5-4B. Only 2/5 standard and 2/5 error-aware summaries were genuinely usable after mandatory semantic review, below the preregistered 80% threshold for each policy. The full evaluation was therefore not run. The failure was source-faithfulness and task-compliance—not auxiliary thinking overhead—and no treatment-accuracy conclusion can be drawn.

The stage-aware runner fingerprints checkpoint, summary, and continuation models separately. Its resumable commands are retained for artifact inspection, but the NO-GO decision is final for this experiment:

```powershell
python run_natural_reasoning_compression.py --phase development --num-problems 10 --selection-seed 7301 --checkpoint-tokens 1024 --summary-tokens 256 --summary-generation-tokens 256 --continuation-seeds 42 --pilot-count 5 --error-aware-summary-subset 5 --checkpoint-source-run results/compression/natural_reasoning_final/development/run_33d8f1c49da1 --execution-stage summaries --request-limit 20 --checkpoint-model-id "$env:USERPROFILE\models\Qwen3.5-2B-Q4_K_M.gguf" --summary-model-id "$env:USERPROFILE\models\Qwen3.5-4B-Q4_K_M.gguf" --continuation-model-id "$env:USERPROFILE\models\Qwen3.5-2B-Q4_K_M.gguf"
```

### Final extractive natural-compression outcome

The final attempt replaced generated summaries with deterministic verbatim-span extraction. Both policies shared segmentation, relevance ranking, dependency closure, chronological restoration, and measured-token enforcement; error-aware added only a fixed contextual error-history bonus. Fresh 2B checkpoints produced a 66.7% confirmed baseline on the three checkpoints that remained eligible after strict answer screening. None contained contextual error information, however, so standard and error-aware extracts were identical at both budgets. The treatment-separation gate failed and the full evaluation was not run.

Reconstruct the final offline extracts without inference:

```powershell
python run_extractive_natural_compression.py --phase development --num-problems 10 --selection-seed 7301 --checkpoint-tokens 1024 --summary-budgets 128 256 --continuation-seeds 42 --checkpoint-source-run results/compression/extractive_natural_final/development/run_dff8655fc388 --offline-only --model-id "$env:USERPROFILE\models\Qwen3.5-2B-Q4_K_M.gguf"
```

### Event-based checkpoint feasibility outcome

The final event-based screen searched 540 saved natural trace records for prefixes
ending immediately after a substantive self-correction. It found 26 lexical candidates,
but contextual review retained only 9 independent unfinished checkpoints. This failed
the preregistered requirement of 5 development plus 20 held-out evaluation problems.
No tokenizer, development continuation, or treatment-evaluation requests were made.
The retained events are model-identified revisions, not automatically verified errors.

Reproduce the offline screen:

```powershell
python discover_event_checkpoints.py
```

The detailed local audit is stored under
`results/diagnostics/event_checkpoint_discovery_v5/`. This feasibility failure ends
the event-based expansion; it is not a comparison of standard and error-aware compression.

### Controlled error-history injection development (NO-GO)

A separate development screen selected ten independent level 4–5 MATH-500 problems and generated new partial checkpoints with Qwen3.5-2B Q4_K_M. The conservative injector accepts only an already present, arithmetically verified integer product and inserts a plausible rejected product immediately before that correction. The original trace is recovered exactly by removing the recorded insertion. Both compression policies call the same existing deterministic extractor with its frozen error weight of 4.0; 128- and 256-token states use the llama.cpp tokenizer.

The ten checkpoints required ten chat requests. Nine had no suitable verified product; the tenth failed the unfinished-answer screen. Thus **0/10 valid pairs** were prepared and **no baseline or treatment continuations** were run. This is a narrow feasibility failure of the exact-product injection protocol, not a result about error-aware compression. The example under `results/compression/controlled_error_injection/illustrative_example.json` is a separate prior 2B checkpoint and is not part of the selected development cohort. It shows the six states for each budget, source evidence, and token counts; at both budgets the policies selected the same spans within each checkpoint variant.

Launch or resume the exact frozen development screen (saved artifacts are reused):

```powershell
python run_controlled_error_injection.py --selection-seed 9173 --num-problems 10 --checkpoint-tokens 1024 --summary-budgets 128 256 --request-limit 60 --model-id "$env:USERPROFILE\models\Qwen3.5-2B-Q4_K_M.gguf"
```

The isolated local audit is `results/compression/controlled_error_injection/development/run_b9c2c0348703/development_audit.json`. See the [consolidated audit](analysis/final_research_audit.md) for limitations. No evaluation cohort was frozen or run because the development readiness gate failed.

### Controlled injection revision

The exact-product-only NO-GO above is preserved as prior development evidence. The revision screens saved natural checkpoints before any new generation and verifies additional error types with exact SymPy arithmetic or symbolic identities: addition, subtraction and sign, multiplication, division, fractions, integer powers, polynomial expansion and factorization, and equivalent single-variable equation transformations. Ambiguous expressions and variable-denominator cancellations are skipped conservatively. Every injection is explicitly rejected, followed by its source correction, and removable byte for byte.

The saved-source screen covered 496 checkpoint files and 410 distinct problems, including 2B and 4B checkpoint provenance. It found 211 level 4–5 problems, 137 mechanically eligible checkpoints, and 82 initially usable unfinished source prefixes. The subsequent strict reference-answer screen removed an unboxed solved checkpoint, and actual 2B tokenizer checks removed over-budget prefixes. Forty matched pairs were frozen: ten development and thirty held-out evaluation problems. All four compressed states per pair at each budget are source-faithful and within their measured 128/256-token limits. At 128 tokens, nine of ten development injected pairs produce different standard and error-aware extracts; error-aware retains the injected error in ten, standard in one. The 128-token budget was frozen as primary before any continuation outcome was observed. Saved source traces include both 2B and 4B reasoning; all continuations use the 2B model.

The offline audit and exact per-span ranking trace are under `results/compression/controlled_error_injection/revised/run_bcb523aa393c/`. [The representative pair](analysis/controlled_error_injection_example.md) records both complete checkpoints, all ten frozen states, exact verification, and ranking scores. Development completed 40 requests, within the remaining 50-request allowance. The original-checkpoint baseline achieved 45% confirmed accuracy (9/20 across uncompressed and standard compression), so the frozen gate was **GO**. All 360 held-out continuations completed. At 128 tokens, injected error-aware compression confirmed 37/60 answers versus 36/60 for injected standard; the paired problem-level difference was +1.7 percentage points (3 wins, 2 losses, 25 ties), with an exploratory 95% interval from −10.0 to +13.3 points. Error-aware retained injected error history in 30/30 cases versus 5/30 for standard, while using about 454 more continuation tokens per trial. See the [consolidated audit](analysis/final_research_audit.md), [results JSON](analysis/controlled_error_injection_results.json), and [figure](analysis/controlled_error_injection_accuracy.png). The exact command to resume the frozen held-out evaluation with the existing server is:

```powershell
python run_controlled_error_injection.py --revised-stage evaluation --selection-seed 9173 --checkpoint-tokens 1024 --summary-budgets 128 256 --request-limit 50 --model-id "$env:USERPROFILE\models\Qwen3.5-2B-Q4_K_M.gguf"
```

The source screen and state preparation use saved text and tokenizer calls only; they do not generate model completions. The generated-state manifest fingerprints source text, dataset, model file, budgets, ranking versions, and protocol. The detailed analysis remains separate from all earlier experiments.

### Reasoning dependency diagnostic

A separate problem-only baseline reused the exact 30 held-out problems and seeds 42 and 43, with the same Qwen3.5-2B model, temperature, generation budgets, boxed-answer format, and evaluator. All 60 additional requests completed. Problem-only confirmed 37/60 answers (61.7%), exactly matching the original full-checkpoint condition; the paired problem-level difference for full reasoning was 0.0 percentage points (exploratory 95% interval −11.7 to +11.7). None of the six reasoning-assisted conditions demonstrated a clear aggregate accuracy advantage over problem-only solving. Original full reasoning averaged 471 fewer completion tokens but 147 more total inference tokens per trial; injected error-aware averaged 505 more total tokens than problem-only. The [diagnostic report](analysis/reasoning_dependency_report.md), [results JSON](analysis/reasoning_dependency_results.json), [per-problem CSV](analysis/reasoning_dependency_per_problem.csv), [accuracy figure](analysis/reasoning_dependency_accuracy.png), and [token figure](analysis/reasoning_dependency_tokens.png) provide the complete comparisons.

To replay or resume the cached problem-only baseline with the existing 2B server:

```powershell
python run_reasoning_dependency_baseline.py --model-id "$env:USERPROFILE\models\Qwen3.5-2B-Q4_K_M.gguf"
```

## Repository structure

```text
analysis/       Final audit, aggregate tables, figures, and analysis generator
data/           Frozen synthetic datasets and audits; local MATH-500 cache is excluded
tests/          Regression and experimental-integrity tests
results/        Local raw artifacts (excluded from Git; never overwritten by corrections)
*.py            Active runners, validators, inference, evaluation, and legacy phase utilities
```

Earlier phase scripts remain at the root because reported artifacts depend on their exact behavior. They are catalogued in [repository_inventory.md](analysis/repository_inventory.md) instead of being moved after the experiments.

## Data and artifact policy

- Commit the frozen synthetic Phase 5/6 datasets, metadata, audits, source code, tests, and lightweight files in `analysis/`.
- Do not commit raw `results/`: they contain thousands of responses, absolute local paths, model identifiers, and machine metadata. Keep them as immutable local research evidence or publish a separately sanitized archival release.
- Do not commit `data/math500.jsonl` or selection caches. The current Hugging Face MATH-500 card identifies the source but does not declare a license in its active metadata; an open proposal adds MIT. Upstream MATH materials state MIT, but redistribution of competition problem text deserves a separate rights review. The loader can reconstruct the cache from the configured dataset source.
- No project license is supplied in this repository. Add one only after the project owner chooses its terms; until then, public availability does not grant reuse rights.

## Limitations

The study uses one quantized 4B model, restart-based continuation, a limited deterministic error verifier, few independently eligible natural errors, synthetic checkpoints, and small independent-problem samples. Summary construction can influence results independently of error preservation. Repeated seeds are repeated measurements, not additional independent problems. Exploratory bootstrap intervals and post-hoc subgroup analyses are not claims of statistical significance.

## Citation and publication status

No publication status, academic affiliation, author identity, or citation metadata is asserted here. Add those details only when they are known and approved.
