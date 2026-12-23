# WBA — Intelligent Braking and Predictive Safety System

[![WBA synthetic system CI](https://github.com/Shivay0727/WBA-Research/actions/workflows/wba.yml/badge.svg?branch=main)](https://github.com/Shivay0727/WBA-Research/actions/workflows/wba.yml)

**Can a forward collision warning react earlier to sustained braking without alerting every time a driver briefly slows down?**

In the tightest pilot case, the lead vehicle braked at 6 m/s² with a 12 m gap. Constant-speed time to collision (TTC) gave 1.30 seconds of warning against a 1.50-second target. An acceleration-aware rule reached 1.50 seconds, but adding 100 ms of delivery delay put it below target again.

**Release decision** — Keep constant-speed TTC as the simulation API reference. Evaluate acceleration-aware rules offline until their timing is more consistent across delays. This independent research prototype has no vehicle control or safety certification.

[User guide (PDF)](output/pdf/WBA-User-Guide.pdf) · [Evaluation report](docs/external_validation.md) · [Security](SECURITY.md) · [Usage rights](LICENSE)

## Replay a warning disagreement

On I-80, the following vehicle was closing a gap of **11.82 m** at **4.14 m/s**. At detection, the constant-speed rule flagged the pair at **2.85 s** to collision. The model scored the same moment **0.167**, below its 0.35 threshold.

![I-80 event 33. A five-second replay follows the two vehicles and plots speed, bumper gap, ML score and time to collision.](docs/media/replay.gif)

The replay slows down and pauses at detection (0 s). The gap then reached a minimum of 11.72 m over the next three seconds. The vehicles changed speed, so the constant-speed projection no longer held. This observation alone cannot tell us whether a warning was warranted.

[Still frame at detection](docs/media/ttc-review.png) · [Follow-up method](docs/evidence_review.md)

The numbers beside the cars are public study track IDs. The replay, still frame and scenario table adapt [US DOT NGSIM trajectories](https://doi.org/10.21949/1504477) under [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). Tracks were filtered, paired, converted to SI units, scored and visualized.

## Results on held-out simulation seeds

Each of 2,500 seeds generated two matched cases. The lead vehicle either continued braking or recovered after a short slowdown. Higher timely counts and lower false counts are preferable.

| Warning rule | Timely / 2,500 sustained | False / 2,500 transient |
| --- | ---: | ---: |
| Constant speed | 1,073 | 435 |
| Corroborated acceleration | 1,819 | 978 |
| Persistent confirmation | 1,426 | 665 |
| Balanced acceleration | 1,453 | 630 |

Balanced produced 35 fewer false warnings than persistent confirmation. The paired change was −1.40 percentage points (95% bootstrap interval −2.48 to −0.36). Its 27 additional timely warnings conceal a reversal. It gained 76 at 200 ms but lost 49 across the two shorter delays. Against constant speed, it still produced 195 more false warnings.

## What the recordings establish

- **Traffic replay.** Four one-minute [NGSIM windows](docs/ngsim_replay.md) support inspection of 279 lead decelerations. Only 233 have complete three-second follow-up. Recorded gaps alone cannot establish crash prevention.
- **Independent event labels.** The [100-Car review](docs/external_validation.md) compares crashes and near-crashes using radar strictly before incident onset. Only six crashes had enough history for model scoring. Near-crashes can justify warnings, so the study cannot estimate a normal-driving false-alarm rate.

## Dashboard screenshots

<details>
<summary>Recorded traffic · Compare model and TTC warnings across five scenarios</summary>

![Scenario table showing 105 of 279 lead-braking events flagged by both screens and one flagged by TTC alone.](docs/media/scenario-screens.png)

Event categories can overlap. Agreement between screens does not establish ground truth.

</details>

<details>
<summary>Simulated braking · Compare adaptive and emergency-only policies</summary>

![Paired simulation of 250 cases. Contact fell from 64.0% to 48.8% with adaptive braking.](docs/media/simulated-braking.png)

This separate policy experiment uses 250 matched pairs. The contact rate fell by 15.2 percentage points in simulation. The interval for the change in peak jerk includes zero, so the effect on comfort remains uncertain.

</details>

## System architecture

![Three offline workflows compare simulated warning rules, replay NGSIM traffic and score public radar events. The local API retains the constant-speed warning rule.](docs/media/architecture.svg)

[Full-size diagram](docs/media/architecture.svg) · [Pipeline entry point](scripts/run_project.py) · [Study sources](docs/research_sources.md)

## Review the implementation

| Question | Code and evidence |
| --- | --- |
| How is the closing-speed trend estimated? | [Estimator](scripts/deadline_acceleration.py) and [paired trials](scripts/release_trials.py) |
| Does the model use future measurements? | [Radar evaluation](scripts/validate_100car.py) and [time-boundary tests](integration_tests/test_external.py) |
| Which observations qualify for follow-up? | [SQL analysis](sql/deceleration_followup.sql) and [review](docs/evidence_review.md) |
| What runs in the API? | [FastAPI routes](service/app.py) and [integration tests](integration_tests/test_system.py) |

## How to use WBA

**[Open the four-page user guide (PDF)](output/pdf/WBA-User-Guide.pdf)**

- **Review the findings without installing anything.** Read page 3 or the [validation report](docs/external_validation.md) to compare warning timing and false alarms.
- **Explore recorded traffic.** Follow the setup below, then use the replay to see how the gap changes when the vehicle ahead slows.
- **Test a simulated input.** Use the API example below or follow page 4 of the guide. No vehicle hardware or cloud account is required.

### First run on macOS or Linux

With repository access, choose **Code → Download ZIP** on GitHub and extract the archive. Open a terminal in the extracted folder containing README.md. Alternatively, clone using the HTTPS URL from **Code**. Install Git, curl and Python 3.11. The dashboard temporarily builds [a patched Pillow revision](SECURITY.md#dashboard-dependency) from source. On macOS install Xcode Command Line Tools. On Linux install a C compiler, Python 3.11 development headers and zlib development files.

Run these commands from the repository root. If upgrading an existing release environment, skip the first line. Stop any older dashboard process before relaunching.

```sh
python3.11 -m venv .venv/release
source .venv/release/bin/activate
python -m pip install --upgrade "pip>=24"
python -m pip install -r training/system-requirements.txt -r reports/requirements-v2.txt
python scripts/check_pillow.py
python -m scripts.run_project --external --download
sh scripts/dashboard_v2.sh
```

The first build downloads public datasets and generates local reports. Wait for a successful build before starting the dashboard. On later visits, just run `sh scripts/dashboard_v2.sh`. To rebuild from cached data, run `.venv/release/bin/python -m scripts.run_project --external` and restart the dashboard.

1. Open [Driving Lab](http://127.0.0.1:8501) on the computer running the server. The reference build shows 279 lead decelerations in **Overview**.
2. Open the TTC-only case and drag the **Vehicle replay** slider back before detection. In **Signal analysis**, check whether the gap shrinks while the following vehicle is faster.
3. Choose **Braking analysis** for the simulated confirmation trial or **ML performance** for the public 100-Car study. Near-crashes can warrant warnings, so they cannot serve as ordinary driving controls.
4. Stop the server with Ctrl+C. For a static view, open `artifacts/evidence/dashboard.html` after the build.

### Try a warning request

From the repository root in a second terminal, run `.venv/release/bin/python -m uvicorn service.app:app --host 127.0.0.1 --port 8080 --no-proxy-headers --no-access-log`. Open [API docs](http://127.0.0.1:8080/docs), select **POST /v1/simulation/fcw**, choose **Try it out**, enter the following body and click **Execute**.

```json
{"target_id":"demo-01","in_path":true,"gap_m":12,"range_rate_mps":-4}
```

The gap closes at 4 m/s. Expect `ttc_s` of 3 and `warning` of true. Change the rate to 4 to simulate an opening gap. Expect a null TTC and no warning.

## Reproduce the local review

For the core review without 100-Car data, use the release environment above. Run from the project root.

```sh
# First run without local data only, fetch the public US DOT windows
.venv/release/bin/python -m scripts.run_project --download
# Subsequent runs with cached CSVs
.venv/release/bin/python -m scripts.run_project
```

Open `artifacts/evidence/dashboard.html` locally. Select a screen, site, time period and follow-up status. Expand observations to check chart values. The same folder contains the paired estimates, deceleration CSV, SQL follow-up slices, provenance hashes and separate software and pilot results in `verification.json`. Only trust a completed run. Each run retrains the synthetic model and refreshes derived files. Raw NGSIM data and the generated dashboard remain local.

## Technical references

- [Pilot requirements](docs/requirements.md) and [sources](docs/research_sources.md)
- [Traffic replay and US DOT attribution](docs/ngsim_replay.md)
- [Warning evaluation](docs/evidence_review.md) and [event mining](docs/fcw_event_mining_review.md)
- [Integrated simulation](docs/system_evaluation.md) and [public radar results](docs/external_validation.md)

## Local verification

After the full build, run the dashboard checks from the repository root.

```sh
PYTHONPATH=. .venv/release/bin/python dashboard/check.py
node dashboard/replay_check.js
```

The second check requires Node.js. To run only the simulation and its tests, use
`.venv/release/bin/python scripts/run_system.py`. The system writes local MLflow
runs in `mlruns/` and telemetry layers in `data/lake/`.

## Isolated Docker check

Run from the repository root on a machine with Docker and Python 3. The
container has only its own loopback interface. For interactive browser use,
follow the native API instructions above.

```sh
docker build -t wba-simulation .
sh scripts/scan_image.sh
docker run -d --name wba-local --network none --read-only --cap-drop ALL --security-opt no-new-privileges wba-simulation
docker exec -i wba-local python - < scripts/api_smoke.py
docker stop wba-local
docker rm wba-local
```

Wait for Uvicorn startup before running the smoke test. Trivy downloads its
public vulnerability database and reads a temporary image archive locally.
Do not connect this software to physical vehicle controls.

## Usage rights

All rights reserved for original work. Public access permits review and GitHub forking under GitHub’s terms. No additional reuse license is granted. See the [rights notice and third-party exceptions](LICENSE) for the NGSIM media and source terms.
