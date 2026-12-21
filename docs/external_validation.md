# WBA warning and public radar evaluation · 2026-12-22

## Release decision

Keep the experimental rules offline. Balanced reduced false warnings against persistent confirmation in the matched simulation. It did not establish equal or better timing across delays. Constant-speed TTC remains the reference service and still misses one pilot deadline. No road-safety or deployment claim follows from these results.

## Paired warning experiment

[Balanced estimator](../scripts/deadline_acceleration.py) retains immediate baseline warnings. It fits a trailing five-sample closing-speed slope, checks integrated range change against measured gap change (0.35 m tolerance), and projects a trend capped at 6 m/s². A trend can advance a warning when repeated acceleration evidence agrees or when closing speed reaches 3.5 m/s. The projection horizon includes the 1.5 s timing target, one 0.1 s sample interval and observed delivery delay. Thresholds are experimental.

Development included the earlier holdout, stress, randomized and exploratory runs. These informed method selection. After freezing the rule, [the confirmation run](../scripts/release_trials.py) paired sustained and transient braking for 2,500 new seeds, 27000–29499. Each method received identical measurements within the trial. Distributions match the randomized generator. This measures performance on new seeds under known assumptions. The simulator stops at modeled contact. Transient scenarios recover without contact. False warnings below are counted on those simulated controls only.

| Rule | Timely / 2,500 sustained | False / 2,500 transient |
|---|---:|---:|
| Constant speed | 1,073 | 435 |
| Corroborated | 1,819 | 978 |
| Persistent | 1,426 | 665 |
| Balanced | 1,453 | 630 |

Against persistent, balanced removed 111 false warnings and added 76. The rate difference was −1.40 percentage points (95% paired bootstrap −2.48 to −0.36). It gained 206 timely warnings and lost 179, a change of +1.08 points (−0.44 to +2.60). Resample seed-level differences with replacement, 5,000 draws, RNG seed 20261222. No noninferiority margin was defined.

| Delay | Persistent timely | Balanced timely | Persistent false | Balanced false |
|---|---:|---:|---:|---:|
| 0 ms | 619 | 580 | 210 | 173 |
| 100 ms | 486 | 476 | 229 | 222 |
| 200 ms | 321 | 397 | 226 | 235 |

On the fixed pilot, balanced was timely for 4/4 cases and clean for 4/4 controls without delay. The hardest case had exactly 1.50 s warning lead, falling to 1.40 s at 100 ms. On the earlier stress suite, false warnings dropped from 91 to 77 while timely warnings dropped from 237 to 228.

## Independent event labels

The [100-Car Naturalistic Driving Study](https://doi.org/10.15787/VTT1/CEU6RB) supplies human-reviewed video event classifications and radar readings. Downloaded the public files from [Yiru Jiao's research mirror](https://github.com/Yiru-Jiao/Reconstruct100CarNDSData/tree/a9db69192bbc2c9c743b7a8a2d7687671159c0e4/RawData). The mirror identifies the raw study data as CC0. Reviewed the time-series v1.2 and video reduction v1.3 dictionaries. The importer checks the pinned source files with SHA-256. Raw data and event-level outputs stay out of Git.

Of 828 reviewed events, 384 met both lead-vehicle conflict and rear-end striking criteria. The review label never enters prediction. Restrict each trace to the three seconds strictly before the annotated start of the precipitating event. That timestamp is not an impact timestamp. Select the nearest forward return in a ±1.5 m lateral corridor from seven radar slots. Track by ID, reset after discontinuities, convert feet and ft/s by 0.3048 and mph by 0.44704. Positive range rate means opening. The model uses radar range as a proxy for bumper gap, negative range rate for closing, and change in estimated lead speed over roughly 400 ms for acceleration. The selected radar target may differ from the conflict vehicle.

| Event type | Total | Any eligible radar | Model scored | Any baseline warning | Any balanced warning |
|---|---:|---:|---:|---:|---:|
| Crash | 14 | 8 | 6 | 2 | 2 |
| Near-crash | 370 | 288 | 245 | 54 | 54 |

Among radar-observed events the two rules agreed on whether any warning occurred. No real-world false-warning reduction is established. Near-crashes can warrant warnings. There are no representative normal controls here.

Peak pre-event ML score ranked crashes above near-crashes with ROC AUC 0.711 among 251 scorable events from 61 vehicle IDs. Approximate vehicle-cluster bootstrap 95% interval 0.554–0.833, excluding five draws missing a class. Results at ±1.0 and ±2.0 m were 0.728 and 0.703. Only six crashes contributed. Peak scores depend on coverage. This exploratory endpoint differs from the simulator's three-second constant-ego contact target. Probability calibration, exact warning lead to impact and fleet precision remain unidentified.

## Reproduction

From the repository root use the project Python environment and run
`python -m scripts.run_project --external --download` for uncached inputs, or
`python -m scripts.run_project --external` with cached files. Source downloads use curl.
See artifacts/100car/acceptance.json, artifacts/100car/events.csv, data/fcw_sample/release_trials.csv and artifacts/evidence/verification.json. In Dashboard V2 choose ML performance for the study and Braking analysis → confirmation for the paired trial.
