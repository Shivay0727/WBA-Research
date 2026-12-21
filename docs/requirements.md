# Requirements — initial draft
Scope and pilot acceptance criteria for offline evaluation.

| ID | Functional requirement | Evidence |
|---|---|---|
| F01 | Ingest public and simulated telemetry with provenance | ingestion tests and source register |
| F02 | Decode representative CAN/MDF data and align signals | documented units, timestamps, quality checks |
| F03 | Mine driving scenarios and analyze telemetry with SQL | reproducible queries and event definitions |
| F04 | Predict collision risk under explicit horizon/reference behaviour | held-out evaluation and calibration |
| F05 | Estimate road friction and simulated braking demand | regression evaluation and uncertainty |
| F06 | Compare emergency/adaptive braking and comfort in simulation | scenario replay and physical constraints |
| F07 | Detect faults and investigate component degradation | suitable labels, false alarms and reliability metrics |
| F08 | Compare versions statistically | paired scenarios, intervals and failure slices |
| F09 | Serve and monitor predictions | tested API, deployment and logs |

Nonfunctional: reproducibility, no real vehicle control, no proprietary data, licensing, data security, cost controls, readable/testable code. Measure latency, false/missed interventions, simulated collision rate, residual speed, jerk, warning lead time, PR-AUC/calibration and MAE/RMSE as appropriate. Set quantitative thresholds before testing; none approved yet. Do not conflate labels and features, counterfactual outcomes and observed outcomes, or simulated and real-world performance. Detailed requirements include units, input availability, operating scenarios, target definition, failure modes and acceptance tests.

## Phase 1.1 — Forward collision warning baseline

Approved 2026-12-05. The ego vehicle carries the simulated warning system. Begin with a straight-road, same-lane braking lead. Use four protocol-derived cases with both vehicles starting at 50 km/h, initial gaps of 12 or 40 m, and lead decelerations of −2 or −6 m/s². Include a matched steady-following control and a cut-in to test track changes. See the [source register](research_sources.md#phase-11-evidence).

| ID | Requirement | Verification |
|---|---|---|
| FCW-01 | Evaluate timestamped target ID, in-path status, bumper-to-bumper gap in metres, and signed range rate in m/s. Negative range rate indicates closing. Record whether each signal is measured, derived from trajectories, or simulated. | Verify target association, units, and provenance against a known replay. |
| FCW-02 | Report finite constant-speed TTC for a valid, in-path, closing target. Report no projected collision under the baseline for a valid steady or opening gap. Report unavailable for missing or invalid inputs. | Exercise closing, steady, opening, missing, and stale inputs. |
| FCW-03 | Estimate change in closing speed only from time-ordered readings of the same valid target. After a target switch, report unavailable until the new track has sufficient history. | Replay a cut-in and verify that no estimate spans target IDs. |
| FCW-04 | Log every simulated warning onset with scenario ID, target ID, and inputs available at that instant. Generate reference contact outcomes separately by holding ego speed at its pre-event value while the lead follows its scenario trajectory. | Replay the four braking cases and the steady-following control. Verify future inputs and reference outcomes are inaccessible to warning logic. |
| FCW-05 | Count one outcome per scenario. For reference contact within the evaluation window, report timely, late, and missed warnings. For scenarios without reference contact in that window, report false warnings. Measure warning lead time from first warning to reference contact. | Reconcile counts against scenario timelines and freeze the window, minimum lead time, and acceptable error rates before held-out evaluation. |

Pending operational decisions include population error-rate limits, signal freshness, and minimum valid track history. These cases define a simulation baseline. Observed driving records may inform later scenario coverage once access, permitted use, and signal feasibility are established.

### Approved FCW pilot evaluation criteria

- Evaluate the four rear-braking cases and matched steady-following controls from scenario onset through 8.0 s or first reference contact, whichever comes first. Use lead-braking onset as time zero for positive cases and the same replay timestamp for controls. Check for premature warnings in the available pre-onset segment separately.
- Count a warning as timely at a lead time of at least 1.5 s. Count a first warning less than 1.5 s before contact as late. Count no warning before contact as missed. For a no-contact control, count any warning during the evaluation window as a false warning.
- Pilot pass criteria: 4 of 4 braking cases timely, zero missed or late warnings, and zero false warnings across the matched controls. Report counts with denominators and per-case lead time. Report any failed case as evidence for investigating the warning method. This small suite checks fixed scenarios. Population error-rate limits require a separate representative evaluation and approval.
- The 8.0 s window covers idealized reference contacts of 2.00–6.32 s. These are analytical planning values for immediate constant lead deceleration until rest and constant ego speed, with no actuator ramp or measurement delays. The 12 m gap and −6 m/s² case leaves only 0.50 s from braking onset to a warning with 1.5 s lead time. The lead-time value is an approved WBA pilot scoring criterion informed by the [Euro NCAP assisted driving protocol](https://cdn.euroncap.com/cars/assets/euro_ncap_protocol_assisted_driving_v11_a6bfe1b5f2.pdf#page=31).

### Approved FCW timing diagnostics

For each contact case, report the warning deadline, telemetry sample count, finite TTC estimate count, and minimum finite TTC observed from onset through the deadline. Distinguish no telemetry samples, samples without a finite TTC, finite TTC that stayed above the trigger, and a trigger met by the deadline. A trace without a timely warning still counts against the end-to-end warning requirement. A missing finite TTC can be a valid outcome for an opening or steady gap as well as a consequence of missing observations. Use the trace to distinguish these causes.

### Approved FCW telemetry timing requirements

| ID | Proposed requirement | Verification |
|---|---|---|
| FCW-T01 | Record measurement time and the time a sample becomes available to the warning logic in a common clock domain. Replay only samples available by the decision instant. Score warning time at emission. | Inject delivery delay and verify it consumes warning lead time even when measurement timestamps remain unchanged. |
| FCW-T02 | Distinguish an opening or steady gap from an unavailable estimate due to invalid inputs or insufficient same-target history. Clear acceleration history after invalid association, track switch, or a sample gap exceeding the configured limit. Use the constant-speed fallback only when the current measurement supports it. | Replay an opening target, missing samples, out-of-order timestamps, and a cut-in. Verify state, reset, and fallback independently of the warning score. |
| FCW-T03 | Report sample availability and which estimator supplied the warning. Keep unavailable and fallback cases in the end-to-end timing denominator. | Audit a short-gap full-stream replay and matching isolated-loss and onset-burst variants. Check received samples, estimator state and timing classification. |

The short-gap development case has a 0.407 s warning deadline after braking starts. Five samples at 10 Hz span 0.400 s before allowing for measurement delivery or computation. Pre-onset history may support an earlier estimate when it remains valid. After a reset, rebuilding the window near onset leaves almost no timing margin. The 10 Hz sample cadence and 0.15 s history gap in the experimental replay are settings, not approved sensor requirements. Instrumentation latency limits and availability targets require separate evidence and approval.
