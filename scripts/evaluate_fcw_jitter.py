"""Exercise FCW replay with variable delays and obsolete target samples."""

import csv
from collections import Counter
if __package__:
    from .local_runtime import simulation_rng
else:
    from local_runtime import simulation_rng

from compare_fcw_baselines import acceleration_aware_estimator
from evaluate_fcw_delivery import chronological_delivery
from score_fcw_sample import SAMPLE, constant_speed_ttc, replay, score


def shuffled_delivery(rows, seed):
    rng = simulation_rng(seed)
    for row in rows:
        measured = float(row["time_from_onset_s"])
        delay = rng.choice((0.02, 0.05, 0.12, 0.22))
        if row["scenario_id"] == "cut_in":
            # Force the last old-target measurement to arrive after the switch.
            if measured == 1.9:
                delay = 0.22
            elif measured == 2.0:
                delay = 0.02
        yield {**row, "available_time_s": round(measured + delay, 9)}


def main():
    with (SAMPLE / "telemetry.csv").open(newline="", encoding="utf-8") as file:
        inputs = list(csv.DictReader(file))
    with (SAMPLE / "reference_outcomes.csv").open(newline="", encoding="utf-8") as file:
        references = list(csv.DictReader(file))

    with (SAMPLE / "ttc_jitter.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow([
            "seed", "method", "scenario_id", "warning_time_s",
            "reference_contact_s", "lead_time_s", "result", "pre_onset_warning",
            "obsolete_samples_discarded",
        ])
        for seed in (11, 22, 33, 44, 55):
            discarded = Counter()

            def count_discard(row):
                discarded[row["scenario_id"]] += 1

            delivered = list(chronological_delivery(shuffled_delivery(inputs, seed), count_discard))
            for method, estimator in (
                ("constant_speed", constant_speed_ttc),
                ("bounded_acceleration", acceleration_aware_estimator(5, 0.5)),
            ):
                warnings, premature = replay(delivered, estimator)
                for result in score(references, warnings, premature):
                    writer.writerow([seed, method, *result, discarded[result[0]]])


if __name__ == "__main__":
    main()
