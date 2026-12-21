"""Generate a deterministic synthetic FCW sample with Python's standard library."""

import argparse
import csv
from dataclasses import dataclass
from math import sqrt
from pathlib import Path

EGO_SPEED = 50 / 3.6
HORIZON = 8
RATE_HZ = 10
CUT_IN_TIME = 2


@dataclass(frozen=True)
class Scenario:
    name: str
    gap: float
    deceleration: float = 0
    cut_in: bool = False

    def contact_time(self):
        if not self.deceleration:
            return None
        stop_time = EGO_SPEED / self.deceleration
        contact_while_moving = sqrt(2 * self.gap / self.deceleration)
        if contact_while_moving <= stop_time:
            return contact_while_moving
        return (self.gap + EGO_SPEED * stop_time / 2) / EGO_SPEED

    def target_state(self, time):
        if self.cut_in and time >= CUT_IN_TIME:
            return "lead-2", 30 - 2 * (time - CUT_IN_TIME), -2
        if time <= 0 or not self.deceleration:
            return "lead-1", self.gap, 0
        moving_time = min(time, EGO_SPEED / self.deceleration)
        lead_distance = (
            EGO_SPEED * moving_time - self.deceleration * moving_time**2 / 2
        )
        return (
            "lead-1",
            self.gap + lead_distance - EGO_SPEED * time,
            -self.deceleration * moving_time,
        )


def pilot_scenarios():
    for gap in (12, 40):
        for deceleration in (2, 6):
            yield Scenario(f"brake_{gap}m_{deceleration}", gap, deceleration)
            yield Scenario(f"steady_{gap}m_control_for_{deceleration}", gap)
    yield Scenario("cut_in", 40, cut_in=True)


def write_sample(output_dir):
    output_dir.mkdir(parents=True, exist_ok=True)
    with (
        (output_dir / "telemetry.csv").open("w", newline="", encoding="utf-8") as inputs,
        (output_dir / "reference_outcomes.csv").open(
            "w", newline="", encoding="utf-8"
        ) as outcomes,
    ):
        telemetry = csv.writer(inputs)
        reference = csv.writer(outcomes)
        telemetry.writerow([
            "scenario_id", "time_from_onset_s", "ego_speed_mps", "target_id",
            "in_path", "gap_m", "range_rate_mps", "signal_source",
        ])
        reference.writerow(["scenario_id", "reference_contact_s"])
        for scenario in pilot_scenarios():
            contact = scenario.contact_time()
            reference.writerow([scenario.name, "" if contact is None else contact])
            for step in range(-RATE_HZ, HORIZON * RATE_HZ + 1):
                time = step / RATE_HZ
                if contact is not None and time >= contact:
                    break
                target_id, gap, range_rate = scenario.target_state(time)
                telemetry.writerow([
                    scenario.name, time, EGO_SPEED, target_id, 1, gap,
                    range_rate, "simulated",
                ])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-dir", type=Path, default=Path("data/fcw_sample"),
        help="Directory for the two generated CSV files.",
    )
    write_sample(parser.parse_args().output_dir)
