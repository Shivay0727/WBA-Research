# WBA evidence review • 2026-12-21

## Decision

Keep the service as a research baseline. The served constant-speed screen misses the approved timing target in one of four braking cases. Retain the acceleration comparison for further experiments. Independent outcome labels and deployment evidence are outstanding.

## Synthetic warning timing

Lead time equals reference contact time minus first warning time. Passing requires all four lead times ≥1.5 s and zero false warnings in four steady controls. The separate cut-in is excluded.

| Gap and lead acceleration | Constant speed (s) | Windowed acceleration (s) |
|---|---:|---:|
| 12 m, −2 m/s² | 1.864 | 2.964 |
| 12 m, −6 m/s² | 1.300 | 1.800 |
| 40 m, −2 m/s² | 2.325 | 2.925 |
| 40 m, −6 m/s² | 2.237 | 3.337 |

Neither method warned on the four controls. The acceleration method passes these idealized cases. A fixed four-case pilot cannot establish population performance. See [timing requirements](requirements.md) and [noise and latency work](external_validation.md).

## Recorded observations

For each lead deceleration detection, keep up to two seconds of earlier same-pair history and the next 30 ticks. Compute the minimum observed bumper gap at +0.1 through +3.0 s and the change in ego speed from detection to +3.0 s. A break in the pair or end of recording makes both outcomes missing. Incomplete observations remain in the coverage denominator. Screen inputs use history through detection only. See [event definitions and attribution](ngsim_replay.md).

| Screen | Events | Complete | Median minimum gap (m) | Median ego speed change (m/s) |
|---|---:|---:|---:|---:|
| ML only |120|103|6.86|−1.47|
| TTC only |1|1|11.72|+1.41|
| Both |105|87|3.13|−3.50|
| Neither |53|42|15.68|−0.14|

The sole TTC-only deceleration is I-80 ego 1958 following 1962 at 1113437415500 ms. TTC was 2.85 s. Lead speed increased by 8.11 m/s over the next three seconds. The gap stayed above 11.71 m in the recorded samples. This is a different event from ego 298 in the first-observation study.

The 121 disagreement rows include 17 incomplete histories. Drivers adapted their speed, events may overlap, and short gaps are selected by the screens. No unobserved constant-ego-speed contact outcome can be inferred from these trajectories. Real precision, recall, calibration, preventable collisions and false braking remain unknown. A separate adjudication study would require a predeclared observable target, independent evidence, blinded review, agreement checks and unseen recording groups. Keep unobservable outcomes unknown.

## Paired simulation

For seed i subtract emergency-only from adaptive, then average the differences. Resample the pairs 5,000 times with NumPy seed 20261221. The 2.5th and 97.5th percentiles form descriptive 95% intervals. Small differences from the original 2,000-draw run reflect Monte Carlo variation. These intervals condition on the simulator. Friction slices are exploratory.

| Friction | Pairs | Contact change (percentage points) | Mean impact speed change (m/s) |
|---|---:|---:|---:|
| All |250|−15.2 [−19.6, −10.8]|−1.91|
| 0.25 |87|0.0 [0.0, 0.0]|−1.45|
| 0.55 |80|−20.0 [−28.8, −11.3]|−2.13|
| 0.85 |83|−26.5 [−36.1, −18.1]|−2.16|

A zero-width interval means all sampled pair differences were zero in that slice. It cannot rule out effects in new scenarios. Mean peak jerk changed by +0.70 m/s³ [−0.61, +2.06] overall and +4.62 [1.07, 8.20] at friction 0.85. Impact speed is zero for no contact. [Module details](system_evaluation.md) describe friction assumptions, sensors and censored maintenance data.
