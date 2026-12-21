"""Replay the synthetic telemetry with a fixed TTC trigger and score the pilot."""

import csv
from math import isfinite
from pathlib import Path

SAMPLE = Path(__file__).resolve().parents[1] / "data" / "fcw_sample"
TRIGGER_S = 3.0
MIN_LEAD_S = 1.5
WINDOW_S = 8.0


def ttc_input_state(row):
    try:
        gap = float(row["gap_m"])
        closing_speed = -float(row["range_rate_mps"])
    except (KeyError, TypeError, ValueError):
        return "unavailable", None, None

    in_path = row.get("in_path")
    if not (isfinite(gap) and isfinite(closing_speed) and gap > 0):
        return "unavailable", None, None
    if in_path == "0":
        return "out of path", None, None
    if in_path != "1" or not row.get("target_id"):
        return "unavailable", None, None
    state = "closing" if closing_speed > 0 else "steady or opening"
    return state, gap, closing_speed


def constant_speed_ttc(row):
    state, gap, closing_speed = ttc_input_state(row)
    if state == "closing":
        ttc = gap / closing_speed
        if isfinite(ttc):
            return ttc
    return None


def replay(rows, estimate_ttc=constant_speed_ttc, on_warning=None):
    first_warning = {}
    premature = set()
    active_targets = {}
    for row in rows:
        scenario = row["scenario_id"]
        ttc = estimate_ttc(row)
        if ttc is None or ttc > TRIGGER_S:
            active_targets.pop(scenario, None)
            continue

        time = float(row.get("available_time_s", row["time_from_onset_s"]))
        if time > WINDOW_S:
            continue
        target = row.get("target_id")
        if on_warning is not None and active_targets.get(scenario) != target:
            on_warning(row, time, ttc)
        active_targets[scenario] = target
        if time < 0:
            premature.add(scenario)
        else:
            first_warning[scenario] = min(time, first_warning.get(scenario, time))
    return first_warning, premature


def score(rows, first_warning, premature):
    for row in rows:
        scenario = row["scenario_id"]
        warning = first_warning.get(scenario)
        contact = float(row["reference_contact_s"]) if row["reference_contact_s"] else None
        if contact is not None and contact > WINDOW_S:
            contact = None
        if contact is not None and warning is not None and warning >= contact:
            warning = None

        lead_time = None
        if scenario == "cut_in":
            result = "separate check"
        elif contact is None:
            result = "false warning" if warning is not None else "no false warning"
        elif warning is None:
            result = "missed"
        else:
            lead_time = contact - warning
            result = "timely" if lead_time >= MIN_LEAD_S else "late"

        yield scenario, warning, contact, lead_time, result, scenario in premature


def main():
    with (
        (SAMPLE / "telemetry.csv").open(newline="", encoding="utf-8") as telemetry,
        (SAMPLE / "warning_events.csv").open("w", newline="", encoding="utf-8") as events,
        (SAMPLE / "input_states.csv").open("w", newline="", encoding="utf-8") as states,
    ):
        reader = csv.DictReader(telemetry)
        warning_writer = csv.DictWriter(
            events, [*reader.fieldnames, "warning_time_s", "ttc_s"]
        )
        warning_writer.writeheader()
        state_writer = csv.writer(states)
        state_writer.writerow(["scenario_id", "time_from_onset_s", "target_id", "input_state"])

        def record_warning(row, time, ttc):
            warning_writer.writerow({**row, "warning_time_s": time, "ttc_s": ttc})

        def audit_input(row):
            state, _, _ = ttc_input_state(row)
            state_writer.writerow([
                row["scenario_id"], row["time_from_onset_s"], row["target_id"], state
            ])
            return constant_speed_ttc(row)

        first_warning, premature = replay(reader, audit_input, record_warning)

    with (
        (SAMPLE / "reference_outcomes.csv").open(newline="", encoding="utf-8") as reference,
        (SAMPLE / "scorecard.csv").open("w", newline="", encoding="utf-8") as output,
    ):
        writer = csv.writer(output)
        writer.writerow([
            "scenario_id", "warning_time_s", "reference_contact_s",
            "lead_time_s", "result", "pre_onset_warning",
        ])
        writer.writerows(score(csv.DictReader(reference), first_warning, premature))


if __name__ == "__main__":
    main()
