# FCW event mining review

2026-12-06. The purpose was to check whether a detector built on clean telemetry could select trustworthy cases for the warning analysis.

## 1. Inspect representative failures

| Failure | Trace evidence | Explanation |
|---|---|---|
| False braking in a steady control | At 0.15 m/s noise and seed 101, measured range rate fell from +0.185 to −0.019 m/s between −0.80 and −0.70 s. The query estimated −2.04 m/s² lead acceleration. | The 0.10 s difference amplified a fluctuation enough to cross the −1.5 m/s² threshold. The simulated lead was steady. |
| Duplicate braking onset | The same noisy stream produced braking detections at 0.20 and 0.50 s for the 12 m mild-braking case. Simulator onset was 0.00 s. | A noisy acceleration flag switched off and back on during one sustained maneuver. |
| Missed target switch | Removing the 2.00 s frame left the old lead at 1.90 s and the new lead at 2.10 s. | The 0.20 s gap exceeded the baseline association limit of 0.15 s. A target change is visible, but its exact timing inside the gap is uncertain. |

## 2. Candidate detector

The [experimental SQL query](../sql/fcw_scenario_events_robust.sql) fits a trailing least-squares slope using at least four valid same-target readings across at least 0.29 s within a 0.41 s window. Braking flags separated by 0.40 s or less within the same track segment are grouped. A target switch across a gap over 0.15 s through 0.65 s is reported as uncertain. An offline steady-following label uses absolute range-rate tolerances and at least ten frames. These values are experiment settings, and the steady label is trace-level rather than a real-time prediction.

## 3. Compare on development and unseen data

The development comparison reproduced the existing detector's totals. The unseen suite used eight distinct synthetic configurations, new noise levels and seeds, and new dropout patterns. Settings were fixed for both runs. Onsets match when their type is correct and detection is within 0.50 s after the reference onset. The allowance is an exploratory scoring choice. Uncertain switch candidates are reported separately and do not count as definite matches.

| Unseen result | Original | Windowed |
|---|---:|---:|
| Braking events matched | 91 / 99 | 58 / 99 |
| Extra in-window braking matches | 56 | 0 |
| Median onset error among matched braking events | 0.10 s | 0.30 s |
| Definite target switches matched | 22 / 66 | 22 / 66 |
| Uncertain switch candidates | 0 | 44 |
| Steady traces matched | 3 / 99 | 85 / 99 |
| Unmatched detections on steady traces | 2,333 | 402 |

## 4. Join events to warning outcomes

Build from the reference cases, pairing each with both detectors. The SQLite join uses scenario ID and detector inside each trial. The output's unique key adds suite, noise level, seed, and dropout pattern. It includes initial gap, braking magnitude, received sample counts, event results, and independently calculated warning scores. Empty detector results stay in the table. Verified 561 trace variants, 1,122 unique detector rows, identical score inputs per pair, and preserved controls and misses.

## 5. Explore failure slices

- The burst dropout accounted for 32 of 41 windowed braking misses, versus 8 of 8 baseline misses. The windowed method also missed five braking variants with complete streams and four with isolated losses.
- Windowed misses were spread across the tight, medium and long braking setups (14, 13 and 14 of 33 each). Initial gap, braking strength and scenario configuration vary together here. These counts cannot isolate a causal effect of any one parameter.
- In the unseen braking suite, the fixed warning rule was timely in 66 of 99 cases regardless of the mining method. Scoring only the cases found by the windowed detector would instead yield 39 of 58. The changed denominator illustrates selection bias.
- Both methods counted zero definite switches for the dropout patterns that removed the switch-adjacent sample. The windowed method retained all 44 as uncertain candidates for review. Those candidates cannot establish physical lane crossing.

## 6. Paired differences and uncertainty

On unseen braking traces, windowed mining added 33 misses in aggregate and removed all 56 duplicate matches. The miss-rate difference was +33.3 percentage points. A descriptive cluster bootstrap that resamples the three reference braking configurations together with their variants yielded a 2.5th–97.5th percentile range of +27.3 to +36.4 points. The range reflects sensitivity to these few configurations. It cannot establish a population interval or a fleet error rate. The onset medians above are conditional on detection and describe different matched subsets.

Keep the baseline and candidate as exploratory methods. The windowed method is better at reducing duplicates and identifying steady traces, but its loss of braking coverage makes it unsuitable as the sole gate for warning evaluation. Preserve reference-derived denominators where reference labels are available.

Run `python3 scripts/compare_fcw_event_detectors.py` from the project root. Outputs are `data/fcw_sample/sql_event_analysis.csv`, `sql_event_slices.csv`, and `sql_event_paired.csv`. All three reproduced byte-for-byte. The ten existing regression checks passed.
