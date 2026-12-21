"""Evaluate fixed FCW rules on fresh, paired synthetic scenario variants."""

import argparse
import csv
if __package__:
    from .local_runtime import simulation_rng
else:
    from local_runtime import simulation_rng

from compare_fcw_baselines import acceleration_aware_estimator
from generate_fcw_sample import HORIZON, RATE_HZ, Scenario
from score_fcw_sample import SAMPLE, TRIGGER_S, constant_speed_ttc, replay, score

NOISE_LEVELS = (0.0, 0.15, 0.35, 0.60)
SEEDS = (101, 202, 303, 404, 505)
DROPOUTS = {
    "none": (),
    "isolated": (2, 7),
    "onset_burst": (1, 2, 3, 4),
}


def benign_speed_change(time):
    """Lead slows for one second, then recovers its original speed."""
    if time <= 0:
        return "lead-1", 13, 0
    if time <= 1:
        return "lead-1", 13 - time**2, -2 * time
    if time <= 2:
        recovery = time - 1
        return "lead-1", 12 - 2 * recovery + recovery**2, -2 + 2 * recovery
    return "lead-1", 11, 0


def fresh_sample(scenario, noise, seed, dropped_steps):
    rng = simulation_rng(seed)
    contact = scenario.contact_time()
    rows = []
    for step in range(-RATE_HZ, HORIZON * RATE_HZ + 1):
        time = step / RATE_HZ
        if contact is not None and time >= contact:
            break

        target, gap, range_rate = (
            benign_speed_change(time)
            if scenario.name == "benign_speed_change"
            else scenario.target_state(time)
        )
        error = rng.gauss(0, noise)
        if step not in dropped_steps:
            rows.append({
                "scenario_id": scenario.name,
                "time_from_onset_s": time,
                "target_id": target,
                "gap_m": gap,
                "range_rate_mps": range_rate + error,
                "in_path": "1",
            })

    return rows, [{
        "scenario_id": scenario.name,
        "reference_contact_s": "" if contact is None else str(contact),
    }]


def confirmed_estimator():
    estimate = acceleration_aware_estimator(5)
    previous = {}

    def confirm(row):
        scenario = row["scenario_id"]
        target = row["target_id"]
        time = float(row["time_from_onset_s"])
        ttc = estimate(row)
        if ttc is None or ttc > TRIGGER_S:
            previous.pop(scenario, None)
            return None
        last = previous.get(scenario)
        previous[scenario] = (target, time)
        if last is not None and target == last[0] and 0 < time - last[1] <= 0.15:
            return ttc
        return None

    return confirm


def development_scenarios():
    return (
        Scenario("short_gap_brake", 10, 5.5),
        Scenario("medium_gap_brake", 24, 3),
        Scenario("long_gap_brake", 36, 4.5),
        Scenario("benign_speed_change", 13),
        Scenario("steady_following", 17),
        Scenario("benign_cut_in", 38, cut_in=True),
    )


def main(safeguards=False):
    scenarios = development_scenarios()
    SAMPLE.mkdir(parents=True, exist_ok=True)
    filename = "ttc_safeguards.csv" if safeguards else "ttc_fresh_validation.csv"
    with (SAMPLE / filename).open(
        "w", newline="", encoding="utf-8"
    ) as file:
        writer = csv.writer(file)
        writer.writerow([
            "method", "noise_sd_mps", "seed", "dropout", "scenario_id",
            "warning_time_s", "reference_contact_s", "lead_time_s",
            "result", "pre_onset_warning",
        ])
        for scenario in scenarios:
            for noise in NOISE_LEVELS:
                seeds = SEEDS if noise else SEEDS[:1]
                for seed in seeds:
                    for dropout, steps in DROPOUTS.items():
                        rows, outcome = fresh_sample(scenario, noise, seed, steps)
                        methods = (
                            ("constant_speed", constant_speed_ttc),
                            ("acceleration_aware", acceleration_aware_estimator()),
                            ("windowed_acceleration", acceleration_aware_estimator(5)),
                        )
                        if safeguards:
                            methods = (
                                ("windowed_acceleration", acceleration_aware_estimator(5)),
                                ("bounded_acceleration", acceleration_aware_estimator(5, 0.5)),
                                ("confirmed_warning", confirmed_estimator()),
                            )
                        for method, estimate in methods:
                            warnings, premature = replay(rows, estimate)
                            for result in score(outcome, warnings, premature):
                                writer.writerow([method, noise, seed, dropout, *result])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--safeguards", action="store_true")
    main(parser.parse_args().safeguards)
