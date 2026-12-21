"""Compare fixed-trigger TTC methods on pilot and synthetic stress cases."""

import csv
from collections import deque
from math import hypot, sqrt
if __package__:
    from .local_runtime import simulation_rng
else:
    from local_runtime import simulation_rng

from generate_fcw_sample import HORIZON, RATE_HZ, Scenario
from score_fcw_sample import SAMPLE, constant_speed_ttc, replay, score, ttc_input_state


def acceleration_aware_estimator(window_samples=2, projection_s=None, report_method=None):
    history = {}

    def reported(method, ttc):
        if report_method is not None:
            report_method(method if ttc is not None else "unavailable")
        return ttc

    def estimate(row):
        scenario = row["scenario_id"]
        fallback = constant_speed_ttc(row)
        _, gap, closing_speed = ttc_input_state(row)
        if gap is None:
            history.pop(scenario, None)
            return reported("unavailable", None)

        target = row["target_id"]
        time = float(row["time_from_onset_s"])
        samples = history.setdefault(scenario, deque(maxlen=window_samples))
        if samples:
            last_target, last_time, _ = samples[-1]
            if target != last_target or not 0 < time - last_time <= 0.15:
                samples.clear()
        samples.append((target, time, closing_speed))
        if len(samples) < window_samples:
            return reported("constant_speed_fallback", fallback)

        mean_time = sum(sample[1] for sample in samples) / window_samples
        mean_speed = sum(sample[2] for sample in samples) / window_samples
        covariance = sum(
            (sample_time - mean_time) * (speed - mean_speed)
            for _, sample_time, speed in samples
        )
        time_variation = sum(
            (sample_time - mean_time)**2 for _, sample_time, _ in samples
        )
        closing_acceleration = covariance / time_variation
        if closing_acceleration <= 0:
            return reported("constant_speed_fallback", fallback)

        # Solve gap = closing_speed*t + closing_acceleration*t**2/2.
        # Use equivalent forms to avoid subtraction of nearly equal values.
        root = hypot(closing_speed, sqrt(2 * closing_acceleration * gap))
        if closing_speed >= 0:
            contact = 2 * gap / (root + closing_speed)
        else:
            contact = (root - closing_speed) / closing_acceleration
        if projection_s is None or contact <= projection_s:
            return reported("acceleration_aware", contact)

        # After the projection period, hold the projected closing speed fixed.
        projected_speed = closing_speed + closing_acceleration * projection_s
        if projected_speed <= 0:
            return reported("unavailable", None)
        remaining_gap = gap - (closing_speed + projected_speed) * projection_s / 2
        return reported("bounded_acceleration", projection_s + remaining_gap / projected_speed)

    return estimate


def stress_sample():
    rng = simulation_rng(42)
    scenarios = [
        Scenario("noisy_hard_brake", 14, 5),
        Scenario("noisy_steady", 14),
        Scenario("noisy_cut_in", 40, cut_in=True),
    ]
    rows, outcomes = [], []
    for scenario in scenarios:
        contact = scenario.contact_time()
        outcomes.append({
            "scenario_id": scenario.name,
            "reference_contact_s": "" if contact is None else str(contact),
        })
        for step in range(-RATE_HZ, HORIZON * RATE_HZ + 1):
            time = step / RATE_HZ
            if contact is not None and time >= contact:
                break
            target, gap, range_rate = scenario.target_state(time)
            rows.append({
                "scenario_id": scenario.name,
                "time_from_onset_s": time,
                "target_id": target,
                "gap_m": gap,
                "range_rate_mps": range_rate + rng.gauss(0, 0.25),
                "in_path": "1",
            })
    return rows, outcomes


def main():
    with (SAMPLE / "telemetry.csv").open(newline="", encoding="utf-8") as file:
        pilot_rows = list(csv.DictReader(file))
    with (SAMPLE / "reference_outcomes.csv").open(newline="", encoding="utf-8") as file:
        pilot_outcomes = list(csv.DictReader(file))

    with (SAMPLE / "ttc_comparison.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow([
            "suite", "method", "scenario_id", "warning_time_s",
            "reference_contact_s", "lead_time_s", "result", "pre_onset_warning",
        ])
        for suite, (rows, outcomes) in (
            ("pilot", (pilot_rows, pilot_outcomes)),
            ("stress", stress_sample()),
        ):
            for method, estimate in (
                ("constant_speed", constant_speed_ttc),
                ("acceleration_aware", acceleration_aware_estimator()),
                ("windowed_acceleration", acceleration_aware_estimator(5)),
            ):
                warnings, premature = replay(rows, estimate)
                for result in score(outcomes, warnings, premature):
                    writer.writerow([suite, method, *result])


if __name__ == "__main__":
    main()
