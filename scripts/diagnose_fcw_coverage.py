"""Report TTC availability before each development braking-case deadline."""

import csv

from compare_fcw_baselines import acceleration_aware_estimator
from score_fcw_sample import MIN_LEAD_S, SAMPLE, TRIGGER_S, constant_speed_ttc
from validate_fcw_baselines import (
    DROPOUTS, NOISE_LEVELS, SEEDS, development_scenarios, fresh_sample,
)


def diagnose(rows, estimate, deadline):
    samples = 0
    finite_estimates = []
    for row in rows:
        time = float(row["time_from_onset_s"])
        if time > deadline:
            break
        ttc = estimate(row)
        if time >= 0:
            samples += 1
            if ttc is not None:
                finite_estimates.append(ttc)

    minimum = min(finite_estimates, default=None)
    if samples == 0:
        status = "no samples by deadline"
    elif minimum is None:
        status = "TTC unavailable by deadline"
    elif minimum > TRIGGER_S:
        status = "TTC stayed above trigger"
    else:
        status = "trigger met by deadline"
    return samples, len(finite_estimates), minimum, status


def main():
    SAMPLE.mkdir(parents=True, exist_ok=True)
    with (SAMPLE / "ttc_coverage.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow([
            "method", "scenario_id", "noise_sd_mps", "seed", "dropout",
            "deadline_s", "samples_by_deadline", "finite_estimates_by_deadline",
            "minimum_ttc_s", "diagnostic",
        ])
        for scenario in development_scenarios():
            contact = scenario.contact_time()
            if contact is None:
                continue
            deadline = contact - MIN_LEAD_S
            for noise in NOISE_LEVELS:
                for seed in SEEDS if noise else SEEDS[:1]:
                    for dropout, steps in DROPOUTS.items():
                        rows, _ = fresh_sample(scenario, noise, seed, steps)
                        for method, estimate in (
                            ("constant_speed", constant_speed_ttc),
                            ("bounded_acceleration", acceleration_aware_estimator(5, 0.5)),
                        ):
                            writer.writerow([
                                method, scenario.name, noise, seed, dropout, deadline,
                                *diagnose(rows, estimate, deadline),
                            ])


if __name__ == "__main__":
    main()
