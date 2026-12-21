"""Regression checks for FCW replay and scenario scoring."""

import unittest

from compare_fcw_baselines import acceleration_aware_estimator
from evaluate_fcw_delivery import chronological_delivery, delivered_rows
from score_fcw_sample import replay, score, ttc_input_state
from validate_fcw_baselines import fresh_sample
from generate_fcw_sample import Scenario


def telemetry(time, target="lead-1", range_rate=-5):
    return {
        "scenario_id": "example",
        "target_id": target,
        "time_from_onset_s": time,
        "gap_m": 10,
        "range_rate_mps": range_rate,
        "in_path": "1",
    }


class ReplayTests(unittest.TestCase):
    def test_invalid_input_is_distinct_from_opening_gap(self):
        self.assertEqual(ttc_input_state(telemetry(0, range_rate=2))[0], "steady or opening")
        for invalid in ("", "NaN", "inf"):
            self.assertEqual(
                ttc_input_state(telemetry(0, range_rate=invalid)),
                ("unavailable", None, None),
            )

    def test_warning_events_capture_onset_and_target_switch(self):
        rows = [telemetry(0), telemetry(0.1), telemetry(0.2, "lead-2")]
        events = []

        def record(row, time, ttc):
            events.append((row["target_id"], time, ttc))

        warning, _ = replay(rows, on_warning=record)
        self.assertEqual(warning, {"example": 0.0})
        self.assertEqual(events, [("lead-1", 0.0, 2.0), ("lead-2", 0.2, 2.0)])

    def test_pre_onset_warning_is_separate_from_scored_warning(self):
        warnings, premature = replay([telemetry(-0.1), telemetry(0.5)])
        self.assertEqual(warnings, {"example": 0.5})
        self.assertEqual(premature, {"example"})

    def test_delivery_time_consumes_warning_lead_time(self):
        rows = [{"scenario_id": "example", "reference_contact_s": "2"}]
        warning, premature = replay(delivered_rows([telemetry(0.5)], 0.1))
        result, = score(rows, warning, premature)
        self.assertEqual(warning["example"], 0.6)
        self.assertAlmostEqual(result[3], 1.4)
        self.assertEqual(result[4], "late")

    def test_late_old_target_is_discarded_after_switch(self):
        old, current, newer = (
            next(delivered_rows([telemetry(1.9, "lead-1")], 0.22)),
            next(delivered_rows([telemetry(2.0, "lead-2")], 0.02)),
            next(delivered_rows([telemetry(2.1, "lead-2")], 0.04)),
        )
        discarded = []
        delivered = list(chronological_delivery([old, current, newer], discarded.append))
        self.assertEqual(delivered, [current, newer])
        self.assertEqual(discarded, [old])

    def test_switch_discards_target_history(self):
        estimate = acceleration_aware_estimator(5)
        for step in range(4):
            self.assertIsNone(estimate(telemetry(step / 10, range_rate=0)))

        # Using earlier readings would imply acceleration and a smaller TTC.
        self.assertEqual(estimate(telemetry(0.4, "lead-2", -2)), 5)

    def test_sampling_gap_discards_acceleration_history(self):
        estimate = acceleration_aware_estimator()
        estimate(telemetry(0, range_rate=0))
        self.assertEqual(estimate(telemetry(0.3, range_rate=-2)), 5)

    def test_warning_at_contact_is_missed(self):
        rows = [{"scenario_id": "example", "reference_contact_s": "2"}]
        result, = score(rows, {"example": 2}, set())
        self.assertEqual(result, ("example", None, 2.0, None, "missed", False))

    def test_minimum_lead_time_is_inclusive(self):
        rows = [{"scenario_id": "example", "reference_contact_s": "2"}]
        result, = score(rows, {"example": 0.5}, set())
        self.assertEqual(result, ("example", 0.5, 2.0, 1.5, "timely", False))

    def test_dropout_does_not_change_surviving_noise_or_reference(self):
        scenario = Scenario("example", 10, 5.5)
        complete, reference = fresh_sample(scenario, 0.35, 101, ())
        dropped, same_reference = fresh_sample(scenario, 0.35, 101, (1, 2))
        self.assertEqual(reference, same_reference)
        self.assertEqual(
            dropped,
            [row for row in complete if row["time_from_onset_s"] not in (0.1, 0.2)],
        )


if __name__ == "__main__":
    unittest.main()
