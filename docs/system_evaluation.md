# Integrated WBA simulation evaluation

The local entry point is `scripts/run_system.py`. This independent portfolio system exercises a longitudinal synthetic model and prioritizes reproducible analytics.

| Module | Evidence | Interpretation |
|---|---|---|
| Telemetry | 655 timestamped synthetic CAN frames decoded with a project-owned DBC, aligned with an ego-speed channel in an MF4 measurement file, and stored in silver Parquet. Nine gold scorecard rows. | Both inputs share the synthetic trajectory. Alignment tests serialization and units. |
| Risk | 4,000 training sessions, 1,000 held-out sessions, 241 contacts. Logistic Brier score 0.0356 versus 0.0484 for the calibrated physics margin. Calibration bands and session probabilities are saved. | The training and held-out samples share the simulator assumptions. Test sessions are independently generated. |
| Braking | 250 paired seeds. Simulated contact in 160 emergency-only and 122 adaptive runs. Mean residual speed across all runs fell from 4.52 to 2.61 m/s. Mean peak jerk rose from 8.51 to 9.21 m/s³. | Same sampled lead trajectory and noise sequence through the common replay period. The synthetic policy comparison indicates a comfort trade-off. Contact and impact speed are resolved on a 100 ms grid. |
| Friction | Mean absolute error 0.025 in the friction coefficient when estimating from a simulated traction-limited observation before replay. | This favorable assumption grants prior traction evidence per trial. Below the traction limit, the simplified level-road model returns a lower bound. |
| Sensor faults | Detected 125/125 injected persistent rate biases. Two of 250 sessions had a false alarm. | Independent noisy distance and range-rate measurements, one injected fault type. |
| Component health | 250 synthetic pad histories, 132 observed threshold crossings and 118 right-censored assets. Mean absolute crossing-time error on observed events was 4.70 days. | Linear extrapolation from five early inspections estimates the time to a synthetic 3 mm threshold. The error metric excludes censored cases and cannot establish real failure prediction performance. |

The adaptive policy uses a 0.35 simulated probability threshold, saturated braking evidence and a deterministic emergency override. These are experiment settings. Simulation-risk coefficients are bundled as JSON for inference. The reproducible pipeline checks all 1,000 held-out probabilities against that export.

See [public radar validation](external_validation.md) for the separate event study. Fleet performance and measured brake wear remain unverified.
