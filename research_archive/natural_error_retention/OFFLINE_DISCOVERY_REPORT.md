# Natural Error Retention: Offline Discovery Report

## Scope

This is a **controlled information-retention experiment**. It does not evaluate an autonomous compression algorithm. The proposed primary comparison holds useful progress and corrected information fixed, then adds the explicitly rejected natural mistake.

No inference was run in this phase. Existing results outside this directory were read but not modified.

## Existing evidence screened

The repository contains 166 distinct complete, untruncated reasoning traces for 144 MATH-500 problems. Of these, 49 traces are level 4 or 5. The sources were 137 complete attempts in the 500-problem checkpoint collection and 29 additional complete baseline traces.

Exact offline checking found three closed numeric candidates in complete traces. One was a notation-parser artifact. The other two occurred after the model had established the answer. Manual review also found additional errors after an answer was established. These were excluded from retroactive checkpoint construction.

Saved unfinished natural checkpoints and previously audited natural-error evidence yielded 11 eligible independent problems. Six are level 4 or 5. One already has a verified Qwen3.5-9B localized correction; ten still require the frozen 9B review step. The exploratory minimum of 10 discovery cases is met, while the target of 20 is not.

## Representative verified cases

### Fuel-use rate, level 4

Verbatim prefix ending:

> Efficiency difference: $48 - 15 = 33$ mpg.  
> Gallons saved per mile: $1/33$ gallons.  
> Total saved: $12,000 \times (1/33)$.

The mistake treats a difference in miles per gallon as though its reciprocal were a difference in gallons per mile. Exact rates give

\[
\frac1{15}-\frac1{48}=\frac{11}{240}\ne\frac1{33}.
\]

The prior 9B review localized this correction without finishing the problem.

### Square-table symmetry, level 4

The reasoning asserts that after fixing one person in a particular seat, all seven remaining seats are distinguishable and $7!$ arrangements suffice. A square table with two seats per side has only four rotational symmetries. The eight seat positions form two position orbits under those rotations. With distinct people, Burnside's lemma gives $8!/4$, so fixing one chosen seat omits the other position orbit. The checkpoint ends before a numerical answer is established.

### Decimal placement, level 3

The trace states

\[
\frac{672}{10^7}=0.000000672.
\]

Exact arithmetic gives $0.0000672$; the displayed decimal equals $672/10^9$. The required digit-sum work remains.

### Prime factorization, level 3

The trace combines correct component factorizations into the false statement

\[
240=(2^3\cdot3)(2\cdot5)=2^3\cdot3\cdot5.
\]

The factor of 2 from 10 was dropped. The verified correction is $240=2^4\cdot3\cdot5$. The cutoff precedes the later candidate answer.

## Error coverage

The 11 cases cover arithmetic addition, decimal place value, finite-decimal equality, factorization, algebraic identity, invalid algebraic justification, reciprocal-rate reasoning, and rotational symmetry. Every prefix is a byte-for-byte prefix of its saved source trace and ends at the identified mistake. No subsequent correction or final answer is included.

## Exclusions

- Answer already established: seven problem traces, including the integer-root recheck and amicable-number recheck.
- Parser or notation artifact: six candidates.
- Correct or merely imprecise statement: seven candidates.
- Truncation or duplicate-detection artifact: two candidates.
- Harmless approximation: one candidate.

The complete exclusion lists and evidence are in `phase1/offline_audit.json`.

## Status and next command

The discovery minimum is met, but only one of 11 localized corrections has completed independent review. No controlled states or continuations should run yet.

When Qwen3.5-9B-Q4_K_M is loaded, run:

```powershell
python natural_error_retention/review_corrections.py --limit 10
```

The runner verifies the model identifier before any request, reuses the verified fuel review, and sends at most ten new requests. If fewer than ten corrections survive independent audit, switch manually to Qwen3.5-2B-Q4_K_M and collect additional complete traces with:

```powershell
python natural_error_retention/generate_complete_traces.py --limit 10
```

No server switch or inference was performed during offline discovery.
