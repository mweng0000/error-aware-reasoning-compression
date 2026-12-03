# Error history under reasoning compression: presentation brief

**Research question.** When mathematical reasoning must be compressed to a fixed token budget, does retaining a verified, explicitly rejected mistake and its correction improve later answer accuracy or efficiency? The original hypothesis predicted fewer repeated mistakes and better continuation than ordinary compression or a correction alone.

**Conclusion.** The completed studies demonstrate a real allocation tradeoff: error-aware summaries retain rejected steps, and tight budgets can displace mathematical progress. They do **not** demonstrate an accuracy or token-efficiency benefit from doing so. In the held-out natural-checkpoint cohort, problem-only solving matched full-checkpoint accuracy, so the study has not shown that the supplied reasoning was necessary for aggregate performance.

## Methods and study status

| Study | Material and design | Status |
| --- | --- | --- |
| Controlled synthetic | 30 independent problems, five seeds, four conditions | Completed, 600 continuations; ceiling |
| Context pressure | 20 independent problems, three seeds, full checkpoint and three summary policies at 128/256 tokens; full checkpoint shared across budgets | Completed, 420 unique continuations |
| Controlled injection | 30 held-out level 4–5 MATH-500 problems, two seeds, original/injected checkpoint × full/standard/error-aware at a frozen 128-token summary budget | Completed, 360 continuations |
| Reasoning dependency | Same held-out problems and seeds, problem-only prompt with matched continuation settings and evaluator | Completed, 60 continuations |
| Natural-error discovery, generative summaries, initial narrow injector | Scarcity, faithfulness, and eligibility screens | Feasibility studies; no general treatment estimate |

All continuations restart from text; they do not restore model hidden state. Reference answers were isolated from model prompts. Context-pressure and synthetic evaluations used Qwen3.5-4B Q4_K_M; the held-out injection and dependency continuations used Qwen3.5-2B Q4_K_M. The held-out cohort used temperature 0.6, seeds 42/43, an 8192-token completion cap, a 2048-token thinking budget, and the same mathematical answer evaluator. The injection added a verified false step and an explicit rejection before a correction already present in the original text. Checkpoints, summaries, settings, and cohort were frozen before held-out continuation outcomes.

## Primary results

Confirmed accuracy counts unknown answers in the denominator. Evaluable accuracy excludes unknown answers. Truncation is a separate, overlapping flag. The rows below come from the saved trial records and [verification script](../analysis/build_presentation_package.py).

| Held-out condition | Correct / 60 | Evaluable | Incorrect | Unknown | Truncated | Mean prompt | Mean completion |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Problem only | 37 (61.7%) | 37/39 | 2 | 21 | 20 | 138 | 4,349 |
| Original full | 37 (61.7%) | 37/40 | 3 | 20 | 15 | 756 | 3,879 |
| Injected full | 36 (60.0%) | 36/42 | 6 | 18 | 15 | 788 | 4,033 |
| Original standard 128 | 36 (60.0%) | 36/39 | 3 | 21 | 18 | 318 | 4,204 |
| Original error-aware 128 | 35 (58.3%) | 35/39 | 4 | 21 | 18 | 318 | 4,205 |
| Injected standard 128 | 36 (60.0%) | 36/39 | 3 | 21 | 18 | 319 | 4,220 |
| Injected error-aware 128 | 37 (61.7%) | 37/39 | 2 | 21 | 23 | 319 | 4,674 |

| Context-pressure condition | Correct / 60 | Mean summary tokens |
| --- | ---: | ---: |
| Full checkpoint | 58 | 318.5 |
| Standard 128 / correction-only 128 / error-aware 128 | 59 / 60 / 60 | 107.3 / 108.2 / 113.8 |
| Standard 256 / correction-only 256 / error-aware 256 | 59 / 58 / 59 | 124.0 / 126.0 / 145.5 |

The context-pressure total was **413/420 correct**, six incorrect, one unknown. Every noncorrect outcome belonged to one problem. At 128 tokens, error-aware and correction-only both achieved 60/60; the paired problem-level accuracy difference was zero (20 ties). Valid-fact displacement occurred in 11/20 problems at that budget, with no accuracy difference in that subgroup. At 256 tokens, no valid facts were displaced. Synthetic evaluation was 600/600 correct and therefore could not discriminate policies.

## Paired estimates and allocation cost

Each seed pair is averaged *within* its problem; the independent unit is the problem. Intervals are exploratory 95% percentile bootstrap intervals over problems, not proof of equivalence.

| Contrast | Difference in confirmed accuracy | Problem wins / losses / ties | Exploratory 95% interval |
| --- | ---: | ---: | ---: |
| Injected aware − injected standard | +1.7 percentage points | 3 / 2 / 25 | −10.0 to +13.3 points |
| Factorial interaction: injected policy effect − original policy effect | +3.3 points | — | −8.3 to +15.0 points |
| Original full − problem only | 0.0 points | 4 / 4 / 22 | −11.7 to +11.7 points |
| Original standard − problem only | −1.7 points | 3 / 3 / 24 | −11.7 to +8.3 points |

At 128 tokens, rejected-error history was retained in **30/30** injected error-aware summaries and **5/30** injected standard summaries. The policies therefore separated, but error-aware selection displaced at least one standard-selected original source span in **25/30** problems. It retained 4.23 original spans on average versus 4.93 for standard; a relevance-weighted non-error-source proxy fell from 0.352 to 0.279. These are selection proxies, not proof that each omitted span was mathematically valid.

The injected error-aware and standard prompts averaged essentially the same length (319 tokens), while error-aware completions averaged **4,674 versus 4,220 tokens**: 454 more tokens. Original full checkpoints averaged 471 fewer completion tokens than problem-only, but 147 more *total* prompt-plus-completion tokens; the paired exploratory intervals for both differences included zero. Thus neither accuracy nor total-token efficiency improved reliably. Error recurrence in the injected cohort could not be classified reliably and remains **unknown**. In context pressure, a post-hoc conservative recurrence audit left **359/420 unknown**; unknown is not successful avoidance.

## Interpretation, limitations, and contribution

The +1.7-point injected contrast is one answer among 60 continuations, with 30 independent problems and a wide interval. It is not evidence of an established benefit. Problem-only and original full both achieved 37/60; this limits claims about the value of either supplied progress or rejected-error history. Some individual problems changed consistently across seeds, but unknown and truncated outputs complicate interpretation. Strong problem-only performance may reflect familiarity, memorization, or independent mathematical reasoning; this experiment does not distinguish them and does not prove benchmark contamination.

The controlled injection changes wording and length as well as error content; original and injected checkpoints averaged 570.4 and 603.0 model tokens. Source checkpoints were predominantly generated by a 4B model while held-out continuations used 2B. Prompt framing differs between problem-only solving and checkpoint continuation. The 30-problem held-out sample and high unknown/truncation counts limit precision. Context-pressure failures concentrated in one problem, and 256 tokens did not create allocation pressure. Token counts are computational usage, not direct energy or memory measurements.

The contribution is a reproducible, paired research design that verifies rejected mistakes, checks source-faithful budgeted extraction, measures information displacement, and adds a problem-only dependency control. Its principal finding is a **measurement limit**: successful retention does not itself imply better reasoning, especially when the model performs similarly without the checkpoint.

## Future research

First select tasks where a checkpoint demonstrably improves solving over a matched problem-only baseline. Then freeze the compression rule, increase the number of independent problems, and use more reliable grading for final answers and adopted errors. Compare retention and displaced progress jointly, and separate the effects of extra injected wording from the mathematical content it conveys.

## Figures and evidence

- [Held-out accuracy](figures/heldout_accuracy.pdf) · [PNG](figures/heldout_accuracy.png)
- [Prompt and continuation tokens](figures/heldout_tokens.pdf) · [PNG](figures/heldout_tokens.png)
- [Context-pressure accuracy](figures/context_pressure_accuracy.pdf) · [PNG](figures/context_pressure_accuracy.png)
- [Poster text](poster_text.md) · [Defense questions](defense_qa.md)
- [Artifact hashes and verified aggregates](verified_results.json) · [Detailed audit](../analysis/final_research_audit.md)

Rebuild these figures and verify saved records offline with `python analysis/build_presentation_package.py`. No inference is involved. Raw response caches under `results/` contain local paths and model metadata and should not be published without sanitization.
