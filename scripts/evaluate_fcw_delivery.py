"""Replay the pilot with delayed delivery and score warnings at emission."""

import csv

from compare_fcw_baselines import acceleration_aware_estimator
from score_fcw_sample import SAMPLE, constant_speed_ttc, replay, score


def delivered_rows(rows, delay_s):
    for row in rows:
        yield {
            **row,
            "available_time_s": round(float(row["time_from_onset_s"]) + delay_s, 9),
        }


def chronological_delivery(rows, on_discard):
    """Process by arrival time and discard obsolete measurements per scenario."""
    last_measured = {}
    for row in sorted(rows, key=lambda sample: sample["available_time_s"]):
        scenario = row["scenario_id"]
        measured = float(row["time_from_onset_s"])
        if scenario in last_measured and measured <= last_measured[scenario]:
            on_discard(row)
            continue
        last_measured[scenario] = measured
        yield row


def main():
    with (SAMPLE / "telemetry.csv").open(newline="", encoding="utf-8") as file:
        inputs = list(csv.DictReader(file))
    with (SAMPLE / "reference_outcomes.csv").open(newline="", encoding="utf-8") as file:
        references = list(csv.DictReader(file))

    with (SAMPLE / "ttc_delivery.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow([
            "method", "delivery_delay_s", "scenario_id", "warning_time_s",
            "reference_contact_s", "lead_time_s", "result", "pre_onset_warning",
            "warning_measurement_time_s", "warning_estimator",
        ])
        for delay in (0.0, 0.1, 0.2, 0.3):
            for method in ("constant_speed", "bounded_acceleration"):
                estimator_trace = []
                estimate = (
                    constant_speed_ttc if method == "constant_speed"
                    else acceleration_aware_estimator(5, 0.5, estimator_trace.append)
                )
                measurement_log = {}

                def track(row):
                    ttc = estimate(row)
                    if ttc is not None:
                        estimator = estimator_trace[-1] if estimator_trace else method
                        key = row["scenario_id"], row["available_time_s"]
                        measurement_log[key] = row["time_from_onset_s"], estimator
                    return ttc

                warnings, premature = replay(delivered_rows(inputs, delay), track)
                for result in score(references, warnings, premature):
                    source = measurement_log.get((result[0], result[1]), ("", ""))
                    writer.writerow([method, delay, *result, *source])


if __name__ == "__main__":
    main()
