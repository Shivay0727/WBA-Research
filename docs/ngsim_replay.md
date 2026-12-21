# NGSIM freeway replay • 2026-12-21

Source: [US DOT ITS DataHub, NGSIM Vehicle Trajectories](https://doi.org/10.21949/1504477), portal 8ect-6jqj. [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). Changes include filtering, deduplication, joining, conversion and scoring. Keep attribution and the same licence with adapted data. Local data and outputs are ignored by Git.

Run `.venv/release/bin/python -m scripts.replay_ngsim` at repository root. Add `--download` to refresh the two 60-second CSV windows and metadata. See data/ngsim/report.json for exact time bounds, queries, file hashes, source version and frozen model hash. Row order can vary on refresh.

| Count | US-101 | I-80 |
|---|---:|---:|
| Raw | 221332 | 116751 |
| Exact duplicates removed | 110666 | 0 |
| Same-lane valid pairs | 106468 | 111460 |
| Scored observations | 104678 | 109264 |
| With three seconds of continuous follow-up | 92838 | 94522 |
| First eligible observation per ego | 272 | 284 |
| Model score ≥ 0.35 at first observation | 47 | 82 |
| TTC ≤ 3 s at first observation | 7 | 10 |

Match by site, millisecond timestamp and preceding ID. Check frame, lane, positive bumper gap and front spacing consistency within an exploratory 0.5 m tolerance. Convert feet to metres. Estimate lead acceleration from speed change over the previous 400 ms. Published trajectories may already be smoothed. TTC is gap divided by positive ego minus lead speed, otherwise infinity. A change of lane, lead or a missing tick ends the segment. Future minimum gap uses only the next 30 samples. Requiring positive gaps and uninterrupted tracking selects stable following and can omit critical events, including contact. Never use this subset for estimating crash rates.

Of 556 first observations, 110/358 below 8 m/s and 19/198 at higher speeds crossed the model threshold. All 17 TTC flags also crossed it. The remaining 112 disagreements require review. The model assumes constant ego speed while real drivers can brake. The two thresholds are descriptive screens with different assumptions. Neither provides ground truth. Traffic is correlated within each short recording, so these counts cannot establish population performance. Next sample disjoint times and inspect disagreements, target switches and lost follow-up before proposing any retraining.

## Disagreement review • 2026-12-21

Run `.venv/release/bin/python -m scripts.ngsim_disagreements` after the original replay. Use --download on first run for two more 60-second windows starting five minutes after each original start. Same US DOT attribution and licence as above. Local data/ngsim/later contains report.json, cases.csv and summary.csv. No site and ego identifier recurred across periods. These are nearby traffic samples, not independent validation sites.

| Period | Eligible | ML only below 8 m/s | ML only at least 8 m/s | Both | TTC only | Neither |
|---|---:|---:|---:|---:|---:|---:|
| Initial | 556 | 93/358 | 19/198 | 17 | 0 | 427 |
| Later | 567 | 71/269 | 20/298 | 8 | 1 | 467 |

Among ML-only cases, 22/112 and 19/91 were initially steady or opening. Ego speed ended lower after three seconds in 84/112 and 60/91. Median minimum future gaps were 5.18 and 4.62 m versus 11.86 and 12.07 m for neither. Different initial gaps confound that comparison. No brake commands or collision labels were inferred.

Holding other inputs fixed and setting lead acceleration to zero moves 32/112 and 27/91 ML-only scores below 0.35. Conversely, later I-80 ego 298 following 292 at 1113437752100 ms has TTC 2.08 s and a 0.0416 score with estimated acceleration +5.90 m/s², versus 0.8565 at zero acceleration. The acceleration exceeds the synthetic generator's nominal initial range before noise. This perturbation diagnoses sensitivity only. Inspect trajectory consistency and past-only estimation windows before changing the model.

## Acceleration sensitivity and feature shift • 2026-12-21

Run `PYTHONPATH=.:scripts .venv/release/bin/python -m scripts.ngsim_signal_review` after the disagreement review. Output under data/ngsim/signal_review inherits the attribution above. Acceleration is the lead speed difference divided by elapsed seconds, with no future samples used. Scores retain the same model and 0.35 screen. The replay verifies all 0.4 s scores against the baseline.

At the original decision for ego 298, lead 292 had 0.2, 0.4 and 0.8 s estimates of +7.09, +5.90 and −0.77 m/s². The longer interval includes a speed dip and recovery before and during ego observation. Only 491/1123 original points have 0.8 s of continuous same-lane lead history. Such history may predate the pair. The dataset acceleration field at the decision was +3.41 m/s², a different estimate from the same recording, not independent truth.

For a matched comparison, select the first instant per ego with 0.8 s of uninterrupted pair history and 3 s follow-up. Times may differ from the original review. Of 1118 eligible vehicles, 0.2 vs 0.4 s turned 19 flags off and 12 on. At 0.8 vs 0.4 s, 30 turned off and 25 on. At the first matched instant for 298, 0.4 s later, the gap was opening and all scores were below 0.002. No estimator ranking follows from threshold crossings.

Recreated 4000 training inputs from seeds 10000–13999. Median gap was 30.23 m in training versus 11.45 m for the original recorded sample, median ego speed 18.78 vs 7.29 m/s. Of 1123 recorded inputs, 94 lead acceleration estimates fell outside the training 1st–99th percentile interval. Synthetic acceleration uses changes in closing speed under constant ego speed. Replay uses lead speed directly. Both feature construction and driving conditions may contribute to shift.

## Scenario mining • 2026-12-21

Run `.venv/release/bin/python -m scripts.ngsim_events` on the four downloaded windows. Local data/ngsim/events contains CSV and Parquet event records, input/model hashes and the SQLite summary from sql/ngsim_events.sql. Same US DOT attribution and licence as above. The following exploratory settings are for selecting traces only.

| Candidate | Total | Both | ML only | TTC only | Neither | Insufficient history |
|---|---:|---:|---:|---:|---:|---:|
| Close approach |909|449|415|1|1|43|
| Lead deceleration |279|105|120|1|53|0|
| Restart |347|6|41|0|300|0|
| Cut-in |184|5|25|0|147|7|
| Other lead change |216|4|6|0|191|15|

Each uninterrupted same-lane pair uses 100 ms steps. A close approach requires bumper gap ≤5 m and closing speed ≥1 m/s. Lead deceleration requires two consecutive 0.5 s drops of at least 1.5 m/s each. Merge positive ticks up to 400 ms apart for each detector. Restart marks the first ego speed ≥3 m/s after ≤0.5 m/s within that pair. Compare screens at detection. Deceleration detection includes a second of history and does not establish warning timeliness.

Lead changes require consecutive valid pairs with the same ego and lane. A cut-in candidate requires the new lead in an adjacent numbered lane at the preceding tick. 176/184 had that lane throughout the preceding five ticks and the ego lane from entry through 0.5 s afterward. This retrospective check uses future lane data only for review. Lane numbering alone may misrepresent ramps. For switches compare screens at +400 ms only if the new pair persists. All comparisons retain score ≥0.35 and TTC ≤3 s. Missing scores are excluded from comparisons.

Rows can overlap and repeat within vehicles. Selection shares features with both screens. These counts cannot measure accuracy, causal braking response or actual near crashes. Prioritize reviewing the 120 ML-only and one TTC-only deceleration cases with pre-event and post-event gap and speed traces.
