"""Evaluate frozen constant-speed and bounded TTC rules on unseen cases."""

import csv
from dataclasses import dataclass

from compare_fcw_baselines import acceleration_aware_estimator
from generate_fcw_sample import Scenario
from score_fcw_sample import SAMPLE, constant_speed_ttc, replay, score
from validate_fcw_baselines import fresh_sample


@dataclass(frozen=True)
class BrakePulse(Scenario):
    """Lead brakes briefly, then restores its original speed."""

    pulse_s: float = 0.6
    pulse_acceleration: float = 4.0

    def target_state(self, time):
        elapsed = max(0, time)
        duration = self.pulse_s
        acceleration = self.pulse_acceleration
        if elapsed <= duration:
            speed = acceleration * elapsed
            distance = acceleration * elapsed**2 / 2
        else:
            recovery = min(elapsed - duration, duration)
            speed = acceleration * (duration - recovery)
            distance = acceleration * (duration**2 / 2 + duration * recovery - recovery**2 / 2)
        return "lead-1", self.gap - distance, -speed


@dataclass(frozen=True)
class ClosingThenOpening(Scenario):
    """The lead starts slower and accelerates until the gap is opening."""

    def target_state(self, time):
        if time <= 0:
            return "lead-1", self.gap - 3 * time, -3
        if time <= 2:
            return "lead-1", self.gap - 3 * time + time**2, -3 + 2 * time
        return "lead-1", self.gap - 2 + (time - 2), 1


def holdout_cases():
    return (
        Scenario("abrupt_brake", 11, 7),
        Scenario("intermediate_brake", 19, 4),
        Scenario("gradual_brake", 28, 1.5),
        BrakePulse("short_brake_pulse", 10),
        BrakePulse("longer_brake_pulse", 17, pulse_s=0.9, pulse_acceleration=3.5),
        ClosingThenOpening("closing_then_opening", 12),
    )


def main():
    cases = holdout_cases()
    dropout_patterns = {"none": (), "staggered": (3, 6, 7), "early_gap": (1, 2, 3)}
    SAMPLE.mkdir(parents=True, exist_ok=True)
    with (SAMPLE / "ttc_holdout.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow([
            "method", "noise_sd_mps", "seed", "dropout", "scenario_id",
            "warning_time_s", "reference_contact_s", "lead_time_s",
            "result", "pre_onset_warning",
        ])
        for case in cases:
            for noise in (0.0, 0.2, 0.45, 0.7):
                seeds = (601,) if noise == 0 else (601, 702, 803, 904, 1005)
                for seed in seeds:
                    for dropout, steps in dropout_patterns.items():
                        rows, reference = fresh_sample(case, noise, seed, steps)
                        for method, estimate in (
                            ("constant_speed", constant_speed_ttc),
                            ("bounded_acceleration", acceleration_aware_estimator(5, 0.5)),
                        ):
                            warnings, premature = replay(rows, estimate)
                            for result in score(reference, warnings, premature):
                                writer.writerow([method, noise, seed, dropout, *result])


if __name__ == "__main__":
    main()
