# Poster-ready copy

## Title

Does retaining rejected mistakes help compressed mathematical reasoning?

## Motivation and hypothesis

An assistant that remembers a rejected step may avoid repeating it, but a fixed summary budget forces that history to compete with useful mathematical progress. We hypothesized that explicit rejected-error history would improve continuation accuracy and reduce error recurrence.

## Method

We studied deterministic, source-faithful compression and matched continuations. A completed context-pressure evaluation tested 20 independent problems under 128- and 256-token budgets. A separate held-out MATH-500 evaluation paired original natural checkpoints with versions containing a verified, explicitly rejected mistake, then compared full reasoning, standard compression, and error-aware compression on 30 problems with two seeds. A problem-only diagnostic solved those same 30 problems without supplied reasoning. Independent problems, rather than seeds, were the unit for uncertainty analysis.

## Key findings

- Context pressure: 413/420 answers confirmed correct. Error-aware and correction-only were tied at 60/60 under 128 tokens; error history displaced valid facts on 11/20 problems.
- Controlled injection: error-aware retained the injected history in 30/30 summaries versus 5/30 standard summaries, but displaced at least one original source span in 25/30 cases.
- Injected error-aware versus standard: 37/60 versus 36/60 confirmed; paired effect +1.7 points, exploratory 95% interval −10.0 to +13.3 points.
- Problem only and full original reasoning each confirmed 37/60. Their paired difference was 0.0 points, interval −11.7 to +11.7 points.
- Injected error-aware used 454 more continuation tokens on average than injected standard, despite nearly identical prompt length.

## Takeaway

Error-aware compression reliably preserved rejected steps but did not establish an accuracy or efficiency benefit. Because problem-only solving matched full-reasoning accuracy, this cohort does not show meaningful aggregate dependence on supplied reasoning. The result is a caution about measuring information retention separately from downstream utility.

## Limitations and next step

Only 30 independent held-out problems, many unknown or truncated outcomes, injection-related wording and length changes, mixed checkpoint provenance, and no reliable injected-error recurrence classifier. Future work should use tasks with verified checkpoint dependence, more independent problems, and a stronger method for grading error adoption while keeping the compression policy frozen.
