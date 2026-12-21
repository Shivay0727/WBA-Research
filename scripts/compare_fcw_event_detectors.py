"""Compare event detectors and join to independently scored FCW outcomes."""

import csv
import sqlite3
from collections import defaultdict
from contextlib import closing
from dataclasses import dataclass
if __package__:
    from .local_runtime import simulation_rng
else:
    from local_runtime import simulation_rng
from statistics import mean

from evaluate_fcw_event_mining import DROPOUTS, assess, degraded_rows
from generate_fcw_sample import CUT_IN_TIME, EGO_SPEED, HORIZON, RATE_HZ, Scenario, pilot_scenarios
from run_fcw_sql import SQL_DIR, load_telemetry
from score_fcw_sample import SAMPLE, replay, score

METHODS = {
    "baseline": "fcw_scenario_events.sql",
    "windowed": "fcw_scenario_events_robust.sql",
}


@dataclass(frozen=True)
class SwitchScenario(Scenario):
    switch_time: float = 2.5
    new_gap: float = 32
    closing_speed: float = 1.6

    def target_state(self, time):
        if time < self.switch_time:
            return "lead-1", self.gap, 0
        return "lead-2", self.new_gap - self.closing_speed * (time - self.switch_time), -self.closing_speed


def configurations():
    development = tuple(pilot_scenarios())
    unseen = (
        Scenario("brake_tight", 10, 5.5),
        Scenario("brake_medium", 22, 3.2),
        Scenario("brake_long", 35, 1.8),
        Scenario("steady_tight", 11),
        Scenario("steady_medium", 24),
        Scenario("steady_long", 35),
        SwitchScenario("switch_early", 45, cut_in=True, switch_time=1.5),
        SwitchScenario("switch_late", 50, cut_in=True, switch_time=3.5, new_gap=25),
    )
    yield "development", development, (0, 0.15, 0.35), (101, 202, 303, 404, 505), DROPOUTS
    yield "unseen", unseen, (0, 0.2, 0.45), (611, 722, 833, 944, 1055), {
        "none": (),
        "isolated": (2, 15, 35),
        "burst": (1, 2, 3, 14, 15, 34, 35),
    }


def clean_rows(cases):
    for case in cases:
        contact = case.contact_time()
        for step in range(-RATE_HZ, HORIZON * RATE_HZ + 1):
            time = step / RATE_HZ
            if contact is not None and time >= contact:
                break
            target, gap, rate = case.target_state(time)
            yield {
                "scenario_id": case.name, "time_from_onset_s": time, "target_id": target,
                "in_path": "1", "ego_speed_mps": EGO_SPEED, "gap_m": gap, "range_rate_mps": rate,
            }


def reference_event(case):
    if case.deceleration:
        return "lead_braking", 0.0
    if case.cut_in:
        return "target_switch", getattr(case, "switch_time", CUT_IN_TIME)
    return "steady_following_trace", None


def trial_rows(connection, queries, suite, cases, noise, seed, dropout, samples):
    load_telemetry(connection, samples)
    by_scenario = defaultdict(list)
    for row in samples:
        by_scenario[row["scenario_id"]].append(row)
    references = [
        {"scenario_id": case.name, "reference_contact_s": case.contact_time()}
        for case in cases
    ]
    connection.execute("DELETE FROM trial_reference")
    connection.execute("DELETE FROM trial_detection")
    cases_by_id = {case.name: case for case in cases}
    for scenario, warning, contact, lead_time, warning_result, premature in score(
        references, *replay(samples)
    ):
        case = cases_by_id[scenario]
        kind, onset = reference_event(case)
        connection.execute(
            "INSERT INTO trial_reference VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (scenario, kind, onset, case.gap, case.deceleration,
             len(by_scenario[scenario]), warning, contact, lead_time, warning_result, premature),
        )

    for method, query in queries.items():
        detections = defaultdict(list)
        for scenario, time, _, kind, _ in connection.execute(query):
            detections[scenario].append((kind, time))
        for case in cases:
            kind, onset = reference_event(case)
            observed = detections[case.name]
            definite = [item for item in observed if item[0] != "uncertain_target_switch"]
            connection.execute(
                "INSERT INTO trial_detection VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (case.name, method, *assess(definite, kind, onset), len(observed) - len(definite)),
            )

    # One row per reference trace and detector, even when nothing was mined.
    joined = connection.execute("""
        SELECT r.scenario_id, m.method, r.kind, r.onset, r.initial_gap,
            r.deceleration, r.samples, d.first_match, d.onset_error,
            COALESCE(d.missed, 1), COALESCE(d.duplicates, 0),
            COALESCE(d.unmatched, 0), COALESCE(d.uncertain, 0),
            r.warning, r.contact, r.lead_time, r.warning_result, r.premature
        FROM trial_reference AS r
        CROSS JOIN (SELECT 'baseline' AS method UNION ALL SELECT 'windowed') AS m
        LEFT JOIN trial_detection AS d ON d.scenario_id = r.scenario_id AND d.method = m.method
        ORDER BY m.method, r.scenario_id
    """)
    for result in joined:
        yield suite, noise, seed, dropout, *result


def family_bootstrap(paired, field, repetitions=2000):
    """Resample entire reference configurations, keeping their variants together."""
    by_case = defaultdict(list)
    for baseline, windowed in paired:
        by_case[baseline["scenario_id"]].append(int(windowed[field]) - int(baseline[field]))
    differences = list(by_case.values())
    rng = simulation_rng(88)
    draws = []
    for _ in range(repetitions):
        clusters = rng.choices(differences, k=len(differences))
        draws.append(mean(value for cluster in clusters for value in cluster))
    draws.sort()
    estimate = mean(value for cluster in differences for value in cluster)
    return estimate, draws[int(0.025 * repetitions)], draws[int(0.975 * repetitions)]


def write_summary(rows):
    fields = ("suite", "method", "reference_event", "noise_sd_mps", "dropout")
    grouped = defaultdict(list)
    for row in rows:
        grouped[tuple(row[key] for key in fields)].append(row)
    with (SAMPLE / "sql_event_slices.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow([*fields, "traces", "misses", "duplicates", "unmatched", "uncertain",
                         "mean_matched_onset_error_s", "timely_warnings", "false_warnings"])
        for key, group in sorted(grouped.items()):
            errors = [row["onset_error_s"] for row in group if row["onset_error_s"] is not None]
            writer.writerow([
                *key, len(group), *(sum(row[field] for row in group) for field in (
                    "missed_reference", "duplicate_matches", "unmatched_detections", "uncertain_switches",
                )),
                mean(errors) if errors else None,
                sum(row["warning_result"] == "timely" for row in group),
                sum(row["warning_result"] == "false warning" for row in group),
            ])

    keys = ("suite", "noise_sd_mps", "seed", "dropout", "scenario_id")
    baseline = {tuple(row[k] for k in keys): row for row in rows if row["method"] == "baseline"}
    windowed = {tuple(row[k] for k in keys): row for row in rows if row["method"] == "windowed"}
    if baseline.keys() != windowed.keys() or len(rows) != 2 * len(baseline):
        raise ValueError("Expected exactly one result per detector and trace")
    with (SAMPLE / "sql_event_paired.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["suite", "reference_event", "metric", "pairs", "reference_configurations",
                         "windowed_minus_baseline", "cluster_p025", "cluster_p975"])
        for suite in ("development", "unseen"):
            for kind in ("lead_braking", "target_switch", "steady_following_trace"):
                pairs = [(row, windowed[key]) for key, row in baseline.items()
                         if key[0] == suite and row["reference_event"] == kind]
                for field in ("missed_reference", "duplicate_matches", "unmatched_detections"):
                    writer.writerow([suite, kind, field, len(pairs),
                                     len({row["scenario_id"] for row, _ in pairs}),
                                     *family_bootstrap(pairs, field)])


def main():
    fields = (
        "suite", "noise_sd_mps", "seed", "dropout", "scenario_id", "method",
        "reference_event", "reference_onset_s", "initial_gap_m", "lead_deceleration_mps2",
        "observed_samples", "first_match_s", "onset_error_s", "missed_reference",
        "duplicate_matches", "unmatched_detections", "uncertain_switches", "warning_time_s",
        "reference_contact_s", "warning_lead_time_s", "warning_result", "pre_onset_warning",
    )
    queries = {method: (SQL_DIR / file).read_text(encoding="utf-8") for method, file in METHODS.items()}
    rows = []
    with closing(sqlite3.connect(":memory:")) as connection:
        connection.executescript("""
            CREATE TABLE trial_reference (
                scenario_id TEXT PRIMARY KEY, kind TEXT, onset REAL, initial_gap REAL,
                deceleration REAL, samples INTEGER, warning REAL, contact REAL,
                lead_time REAL, warning_result TEXT, premature INTEGER
            );
            CREATE TABLE trial_detection (
                scenario_id TEXT, method TEXT, first_match REAL, onset_error REAL,
                missed INTEGER, duplicates INTEGER, unmatched INTEGER, uncertain INTEGER,
                PRIMARY KEY (scenario_id, method)
            );
        """)
        for suite, cases, noise_levels, seeds, dropouts in configurations():
            inputs = list(clean_rows(cases))
            for noise in noise_levels:
                for seed in seeds if noise else seeds[:1]:
                    for dropout, dropped in dropouts.items():
                        samples = list(degraded_rows(inputs, noise, seed, dropped))
                        for result in trial_rows(connection, queries, suite, cases, noise, seed, dropout, samples):
                            rows.append(dict(zip(fields, result)))
    with (SAMPLE / "sql_event_analysis.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fields)
        writer.writeheader()
        writer.writerows(rows)
    write_summary(rows)


if __name__ == "__main__":
    main()
