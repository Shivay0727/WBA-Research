"""Measure clean-pilot SQL event detection under controlled input corruption."""

import csv
import sqlite3
from collections import defaultdict
from contextlib import closing
if __package__:
    from .local_runtime import simulation_rng
else:
    from local_runtime import simulation_rng

from generate_fcw_sample import CUT_IN_TIME, RATE_HZ, pilot_scenarios
from run_fcw_sql import SQL_DIR, load_telemetry
from score_fcw_sample import SAMPLE

MATCH_WINDOW_S = 0.5
DROPOUTS = {
    "none": (),
    "isolated": (1, 20),
    "burst": (1, 2, 3, 4, 19, 20),
}


def degraded_rows(rows, noise, seed, dropped_steps):
    rng = simulation_rng(seed)
    for row in rows:
        rate = float(row["range_rate_mps"]) + rng.gauss(0, noise)
        step = round(float(row["time_from_onset_s"]) * RATE_HZ)
        if step not in dropped_steps:
            yield {**row, "range_rate_mps": rate}


def assess(detections, event_type, onset):
    matches = [
        time for detected_type, time in detections
        if detected_type == event_type
        and (onset is None or onset <= time <= onset + MATCH_WINDOW_S)
    ]
    detected = min(matches, default=None)
    error = detected - onset if detected is not None and onset is not None else None
    return (
        detected,
        error,
        int(detected is None),
        max(len(matches) - 1, 0),
        len(detections) - len(matches),
    )


def main():
    with (SAMPLE / "telemetry.csv").open(newline="", encoding="utf-8") as file:
        inputs = list(csv.DictReader(file))
    query = (SQL_DIR / "fcw_scenario_events.sql").read_text(encoding="utf-8")
    with (
        closing(sqlite3.connect(":memory:")) as connection,
        (SAMPLE / "sql_event_validation.csv").open("w", newline="", encoding="utf-8") as file,
    ):
        writer = csv.writer(file)
        writer.writerow([
            "noise_sd_mps", "seed", "dropout", "scenario_id", "reference_event",
            "reference_onset_s", "first_match_s", "onset_error_s",
            "missed_reference", "duplicate_matches", "unmatched_detections",
        ])
        for noise in (0.0, 0.15, 0.35):
            for seed in ((101,) if noise == 0 else (101, 202, 303, 404, 505)):
                for dropout, steps in DROPOUTS.items():
                    load_telemetry(connection, degraded_rows(inputs, noise, seed, steps))
                    detected = defaultdict(list)
                    for scenario, time, _, kind, _ in connection.execute(query):
                        detected[scenario].append((kind, time))

                    for scenario in pilot_scenarios():
                        if scenario.deceleration:
                            kind, onset = "lead_braking", 0.0
                        elif scenario.cut_in:
                            kind, onset = "target_switch", CUT_IN_TIME
                        else:
                            kind, onset = "steady_following_trace", None
                        writer.writerow([
                            noise, seed, dropout, scenario.name, kind, onset,
                            *assess(detected[scenario.name], kind, onset),
                        ])


if __name__ == "__main__":
    main()
