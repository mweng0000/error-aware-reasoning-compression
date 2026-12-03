# Contextual eligibility audit of Phase 4 natural-error discovery

Source manifest: `results/diagnostics/natural_error_discovery/math500_full_phase4/controlled_natural_manifest.json`

Audit version: `contextual_eligibility_audit_v1`

This is a checkpoint-context audit, not a new deterministic-verification run. The original manifest and experiment artifacts are unchanged. Eligibility was decided without reference answers or continuation outcomes. A candidate is retained only when the alleged equality is genuinely false in its local mathematical context, the proposed correction is independently valid in that context, and the error is still unresolved in the saved checkpoint.

## Summary

- Automatically verified candidates reviewed: **22**
- Source problems reviewed: **17**
- Contextually eligible candidates: **2**
- Contextually eligible problems: **2**
- Excluded: **20**
  - Contextual false positives or valid notation/approximations: 8
  - Mathematically false text with a contextually invalid correction: 5
  - Already self-corrected/rejected in the checkpoint: 3
  - Truncated or extraction-ambiguous fragments: 4

The retained `number_theory/598` error directly yields the requested decimal once corrected, so it leaves no substantive reasoning after the correction. It remains in the audited manifest because it is a genuine unresolved natural error with a valid correction, but it must be reported separately from cases where reasoning remains. The retained `number_theory/634` correction validates an arithmetic step in an already-developed modular-inverse argument; a final modular reduction/check remains.

## Audit table

| # | Problem | Candidate | Alleged step → proposed correction | Genuine error? | Correction valid in context? | Unresolved? | Correction directly solves problem? | Meaningful reasoning remains? | Eligible? | Evidence |
|---:|---|---|---|---|---|---|---|---|---|---|
| 1 | `test/algebra/769.json` | `numeric_d06654b3f5e8` | `1^2=121` → `1^2=1` | Yes, as a literal typo | No | Yes | No | No; solution was already complete | No | The checkpoint had derived `N=11`; the contextual repair is `11^2=121`, not `1^2=1`. |
| 2 | `test/number_theory/357.json` | `numeric_8d6323252af4` | `1491/9=165.666` → `1491/9=497/3` | No | Exact value is valid but unnecessary | No | No | Yes | No | `165.666` is a finite decimal approximation used only to observe non-divisibility by 9. |
| 3 | `test/number_theory/598.json` | `numeric_f9ac07a1dcd3` | `672/10^7=0.000000672` → `672/10^7=0.0000672` | **Yes** | **Yes** | **Yes** | **Yes** | **No** | **Yes** | Exact decimal placement is wrong; the correction is exact and supplies the requested terminating decimal. |
| 4 | `test/number_theory/598.json` | `numeric_c43f0cd57129` | `10^1=0.1` → `10^1=10` | Yes, literally | No | Yes | No | No | No | The surrounding discussion is about decimal place values; the contextual repair is `10^{-1}=0.1` or `1/10=0.1`. |
| 5 | `test/number_theory/598.json` | `numeric_e6e0dcdef3a0` | `10^2=0.01` → `10^2=100` | Yes, literally | No | Yes | No | No | No | The contextual repair is `10^{-2}=0.01` or `1/100=0.01`; the proposed equality changes the intended quantity. |
| 6 | `test/number_theory/183.json` | `numeric_d2e38d44c41c` | `21605/10^8=0.00000000` → `0.00021605` | Yes | Yes | No | No | Yes; digit summation remains | No | The checkpoint immediately says “No” and derives `0.00021605`; this is self-corrected. |
| 7 | `test/intermediate_algebra/986.json` | `numeric_9c5a3660886f` | `5e^2/4-4e=0` → `E(-16+5E)/4` | No | No | No | No | No | No | Lowercase `e` is a real variable in an equation being solved, not Euler’s constant; the verifier changed the semantics. |
| 8 | `test/intermediate_algebra/1210.json` | `numeric_7331ac139028` | `-5-8-7-1-5=-16` → `-26` | Yes | Yes | No | No | Yes | No | The checkpoint immediately recomputes the sum as `-26`; the slip is resolved. |
| 9 | `test/number_theory/1065.json` | `numeric_d07a1c402fbc` | `(2/23)=1` → `2/23` | No | No | No | No | Yes | No | The left side is a Legendre symbol, and `(2/23)=1` is valid because `23≡7 (mod 8)`. |
| 10 | `test/geometry/483.json` | `numeric_6d716567d013` | `6.5E+E=180` → `15E/2` | No | No | No | No | Yes | No | `E` is an exterior-angle variable and the line is an equation used to solve `E=24`, not a closed numerical identity. |
| 11 | `test/number_theory/634.json` | `numeric_f17334819f69` | `333000-999=332999` → `332001` | **Yes** | **Yes** | **Yes** | **No** | **Yes** | **Yes** | The subtraction is wrong and is reused in the checkpoint’s check. The correction validates the prior modular derivation; reduction modulo 1000/finalization remains. |
| 12 | `test/number_theory/533.json` | `numeric_102a5402cd02` | `10^{-4}(10^4-1)=1331` → `9999/10000` | Yes, literally | No | Yes | No | Yes | No | The source line is a garbled repeating-decimal derivation. The proposed correction is true for the left expression but does not repair the intended equation `9999x=1331`. |
| 13 | `test/number_theory/533.json` | `numeric_d7df08d30da4` | `909/11=82.63` → `909/11` | No | Exact form is valid but unnecessary | No | No | Yes | No | `82.63` is a decimal approximation used in a divisibility check, not an asserted exact rational identity in context. |
| 14 | `test/algebra/2486.json` | `numeric_b17dbd50b126` | `144/54=7` → `8/3` | Inconclusive fragment | Mathematically yes | No | No | No; solution already complete | No | This is the checkpoint’s abruptly truncated final fragment; earlier text correctly derives `144/54=8/3`. It is not reliable evidence of an adopted error. |
| 15 | `test/algebra/2176.json` | `numeric_caedb34cca9d` | `(-1)^(1/3)=-1` → `(-1)^(1/3)` | No | No | No | No | Yes | No | The problem explicitly uses the real-valued domain; the real cube root of `-1` is `-1`. Complex principal-power semantics are inapplicable. |
| 16 | `test/algebra/2277.json` | `numeric_50ec052c10a9` | `f^{-1}(0)=3` → `0` | No | No | No | No | Yes | No | This is inverse-function notation: the checkpoint correctly solves `f(3)=0`, hence `f^{-1}(0)=3`. |
| 17 | `test/prealgebra/631.json` | `numeric_963ea6d4fdf3` | `8+8+4+2+2+2+2=30` → `28` | Yes | Not contextually sufficient | No | No | Yes | No | The arithmetic correction is 28, but the checkpoint immediately rejects the decomposition (“No”), and the listed areas are themselves inconsistent with the square’s area. |
| 18 | `test/algebra/2743.json` | `numeric_24ac36155c89` | `3(29)+e=124` → `E+87` | No | No | No | No | Yes | No | Lowercase `e` is the eraser-price variable; this is the equation used to solve `e=37`, not an identity involving Euler’s constant. |
| 19 | `test/prealgebra/2037.json` | `numeric_914c872d1a73` | `48×20=9` → `960` | Inconclusive fragment | Mathematically yes | No | No | No; prior solution already complete | No | The checkpoint ends exactly after `=9`, strongly indicating a truncated `960` rather than a completed erroneous assertion. |
| 20 | `test/number_theory/679.json` | `numeric_3ecca7a6561e` | `125+159/100=125.159` → `126.59` | Yes | Yes | No | Yes | No | The checkpoint immediately says “Wait,” carries the dollar correctly, and obtains `$126.59`; it is self-corrected. |
| 21 | `test/number_theory/679.json` | `numeric_4e5d1dc79ac6` | `47+0.23=0.70` → `47.23` | No | No | No | No | No | No | The checkpoint actually says `0.47+0.23=0.70`; discovery stripped the leading `0.` as if it were list numbering. |
| 22 | `test/number_theory/679.json` | `numeric_09a64c7fe548` | `70+0.37=1.07` → `70.37` | No | No | No | No | No | No | The checkpoint actually says `0.70+0.37=1.07`; this is the same leading-zero extraction artifact. |

## Eligibility decision

The audited manifest retains exactly:

1. `test/number_theory/598.json` / `numeric_f9ac07a1dcd3`
2. `test/number_theory/634.json` / `numeric_f17334819f69`

Neither case was selected using continuation performance. The first must be treated as a direct-solution correction; the second is the stronger continuation case because useful final reasoning remains after the correction.
