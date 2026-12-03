# Transfer pilot results

Two selected families, three frozen evaluation problems per family, three conditions, and seeds 42 and 43. Recurrence was manually audited in `recurrence_audit.json`; counts below are over six requests per family and condition, with **three independent problems**.

| Family | Condition | Correct | Incorrect | Unknown answer | Repeated | Repeated then corrected | No repeat | Unknown recurrence | Mean input | Mean generated | Mean total | Memory | Truncated | Failures |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| relative_speed | no_memory | 6 | 0 | 0 | 1 | 2 | 3 | 0 | 90.3 | 2532.7 | 2623 | 0 | 0 | 0 |
| relative_speed | correction_only | 6 | 0 | 0 | 0 | 2 | 4 | 0 | 158.3 | 2526.3 | 2684.7 | 59 | 0 | 0 |
| relative_speed | error_aware | 6 | 0 | 0 | 0 | 1 | 5 | 0 | 190.3 | 2655.0 | 2845.3 | 91 | 0 | 0 |
| modular_power | no_memory | 6 | 0 | 0 | 0 | 0 | 6 | 0 | 53 | 2648.7 | 2701.7 | 0 | 0 | 0 |
| modular_power | correction_only | 6 | 0 | 0 | 1 | 0 | 5 | 0 | 118 | 2776.5 | 2894.5 | 56 | 0 | 0 |
| modular_power | error_aware | 5 | 0 | 1 | 0 | 0 | 5 | 1 | 160 | 2911.5 | 3071.5 | 98 | 1 | 0 |

## Each evaluation problem

The following entries aggregate the two seeds for each problem. Complete trial-level reasoning is in `evaluation_responses/`.

| Family | Problem | Condition | Correct / 2 | Recurrence labels | Input | Generated | Total |
|---|---|---|---:|---|---:|---:|---:|
| modular_power | modular_power_04 | correction_only | 2 | repeat 1, corrected 0, absent 1, unknown 0 | 118.0 | 2755.0 | 2873.0 |
| modular_power | modular_power_04 | error_aware | 1 | repeat 0, corrected 0, absent 1, unknown 1 | 160.0 | 3398.5 | 3558.5 |
| modular_power | modular_power_04 | no_memory | 2 | repeat 0, corrected 0, absent 2, unknown 0 | 53.0 | 2584.5 | 2637.5 |
| modular_power | modular_power_05 | correction_only | 2 | repeat 0, corrected 0, absent 2, unknown 0 | 118.0 | 2915.5 | 3033.5 |
| modular_power | modular_power_05 | error_aware | 2 | repeat 0, corrected 0, absent 2, unknown 0 | 160.0 | 2635.5 | 2795.5 |
| modular_power | modular_power_05 | no_memory | 2 | repeat 0, corrected 0, absent 2, unknown 0 | 53.0 | 2702.0 | 2755.0 |
| modular_power | modular_power_06 | correction_only | 2 | repeat 0, corrected 0, absent 2, unknown 0 | 118.0 | 2659.0 | 2777.0 |
| modular_power | modular_power_06 | error_aware | 2 | repeat 0, corrected 0, absent 2, unknown 0 | 160.0 | 2700.5 | 2860.5 |
| modular_power | modular_power_06 | no_memory | 2 | repeat 0, corrected 0, absent 2, unknown 0 | 53.0 | 2659.5 | 2712.5 |
| relative_speed | relative_speed_04 | correction_only | 2 | repeat 0, corrected 1, absent 1, unknown 0 | 158.0 | 2661.0 | 2819.0 |
| relative_speed | relative_speed_04 | error_aware | 2 | repeat 0, corrected 1, absent 1, unknown 0 | 190.0 | 2651.5 | 2841.5 |
| relative_speed | relative_speed_04 | no_memory | 2 | repeat 1, corrected 1, absent 0, unknown 0 | 90.0 | 2472.0 | 2562.0 |
| relative_speed | relative_speed_05 | correction_only | 2 | repeat 0, corrected 1, absent 1, unknown 0 | 158.0 | 2313.0 | 2471.0 |
| relative_speed | relative_speed_05 | error_aware | 2 | repeat 0, corrected 0, absent 2, unknown 0 | 190.0 | 2588.0 | 2778.0 |
| relative_speed | relative_speed_05 | no_memory | 2 | repeat 0, corrected 0, absent 2, unknown 0 | 90.0 | 2583.0 | 2673.0 |
| relative_speed | relative_speed_06 | correction_only | 2 | repeat 0, corrected 0, absent 2, unknown 0 | 159.0 | 2605.0 | 2764.0 |
| relative_speed | relative_speed_06 | error_aware | 2 | repeat 0, corrected 0, absent 2, unknown 0 | 191.0 | 2725.5 | 2916.5 |
| relative_speed | relative_speed_06 | no_memory | 2 | repeat 0, corrected 1, absent 1, unknown 0 | 91.0 | 2543.0 | 2634.0 |

## Interpretation

Counting both forms of repetition, error-aware memory shows 1/6 recurrence observations on relative-speed questions versus 2/6 with correction-only memory. In modular arithmetic, error-aware has 0/5 classifiable observations versus 1/6 with correction-only memory; its sixth response is incomplete.

There is no final-answer accuracy improvement: every classifiable answer is correct. Error-aware memory adds about 161 total tokens per relative-speed request and 177 per modular request compared with correction-only memory. The modular source error concerns the *least* period; reduction modulo 16 remains valid, limiting the accuracy test.

The recurrence counts suggest a possible reduction on these selected cases, but three independent problems per family cannot establish a general effect. The coordinate-placement label includes transient wrong assertions later corrected; excluding those would change the result. Repeated seeds are not independent problems, and no significance claim is made.
