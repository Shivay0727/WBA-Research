# WBA — Intelligent Braking and Predictive Safety System

[Public crash validation and paired warning results](docs/external_validation.md) · Include this review with `python -m scripts.run_project --external` after downloading the inputs with `--external --download`.

Independent automotive data science portfolio project inspired by Warning, Braking and Alert systems. Focus: vehicle telemetry, driving scenario mining, collision risk, road friction, simulated emergency/adaptive braking, comfort, sensor faults, predictive maintenance and statistical evaluation.

**Status** — Local research prototype. Synthetic experiments and four recorded NGSIM windows run together. The constant-speed warning baseline missed one approved pilot timing target. No production or certification claim. Independent of Bentley.

[Security and privacy](SECURITY.md)

## How to use WBA

**[Open the four-page user guide (PDF)](output/pdf/WBA-User-Guide.pdf)**

- **Review the findings without installing anything.** Read page 3 or the [validation report](docs/external_validation.md) to compare warning timing and false alarms.
- **Explore recorded traffic.** Follow the setup below, then use the replay to see how the gap changes when the vehicle ahead slows.
- **Test a simulated input.** Use the API example below or follow page 4 of the guide. No vehicle hardware or cloud account is required.

### First run on macOS or Linux

With repository access, choose **Code → Download ZIP** on GitHub and extract the archive. Open a terminal in the extracted folder containing README.md. Alternatively, clone using the HTTPS URL from **Code**. Install Git, curl and Python 3.11. Run these commands in a terminal.

```sh
python3.11 -m venv .venv/release
source .venv/release/bin/activate
python -m pip install -r training/system-requirements.txt -r reports/requirements-v2.txt
python -m scripts.run_project --external --download
sh scripts/dashboard_v2.sh
```

The first build downloads public datasets and generates local reports. Wait for a successful build before starting the dashboard. On later visits, just run `sh scripts/dashboard_v2.sh`. To rebuild from cached data, run `.venv/release/bin/python -m scripts.run_project --external` and restart the dashboard.

1. Open [Driving Lab](http://127.0.0.1:8501) on the computer running the server. The reference build shows 279 lead decelerations in **Overview**.
2. Open the TTC-only case and drag the **Vehicle replay** slider back before detection. In **Signal analysis**, check whether the gap shrinks while the following vehicle is faster.
3. Choose **Braking analysis** for the simulated confirmation trial or **ML performance** for the public 100-Car study. Near-crashes can warrant warnings, so they cannot serve as ordinary driving controls.
4. Stop the server with Ctrl+C. For a static view, open `artifacts/evidence/dashboard.html` after the build.

### Try a warning request

From the repository root in a second terminal, run `.venv/release/bin/python -m uvicorn service.app:app --host 127.0.0.1 --port 8080`. Open [API docs](http://127.0.0.1:8080/docs), select **POST /v1/simulation/fcw**, choose **Try it out**, enter the following body and click **Execute**.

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

## Optional Docker API

Use a current Docker installation. Bind only to loopback because the research API has no authentication.

```sh
docker build -t wba-sim .
docker run --rm -p 127.0.0.1:8080:8080 wba-sim
```

Visit [the local API](http://127.0.0.1:8080/docs) and try the example above.
Do not connect this software to physical vehicle controls.
