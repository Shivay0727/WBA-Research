import csv
import unittest

from confirmed_acceleration import corroborated_estimator
from generate_fcw_sample import Scenario
from score_fcw_sample import SAMPLE, constant_speed_ttc, replay
from validate_fcw_baselines import fresh_sample


class ConfirmationTests(unittest.TestCase):
    def setUp(self):
        rows, _ = fresh_sample(Scenario("hard", 12, 6), 0, 1, ())
        self.rows = rows[10:15]

    def test_earlier_warning(self):
        self.assertEqual(replay(self.rows, corroborated_estimator())[0], {"hard": .4})
        self.assertEqual(replay(self.rows)[0], {})

    def test_resets(self):
        for replacement in [dict(target_id="new"), dict(in_path="0"),
                            dict(time_from_onset_s=.7), dict(gap_m=float("nan"))]:
            est = corroborated_estimator()
            for row in self.rows[:-1]:
                est(row)
            row = dict(self.rows[-1], **replacement)
            self.assertEqual(est(row), constant_speed_ttc(row))

    def test_unconfirmed_rate_and_obsolete(self):
        est = corroborated_estimator()
        for row in self.rows:
            fixed = dict(row, gap_m=12)
            self.assertEqual(est(fixed), constant_speed_ttc(fixed))
        self.assertIsNone(est(self.rows[0]))

    def test_paired_regression(self):
        path = SAMPLE/"acceleration_review.csv"
        if not path.exists():
            self.skipTest("Run scripts/benchmark_acceleration.py for paired results")
        with path.open() as file:
            rows = list(csv.DictReader(file))
        self.assertEqual(len(rows), 4536)
        for base, bounded, new in zip(rows[::3], rows[1::3], rows[2::3]):
            for key in ("suite","rate_sd_mps","gap_sd_m","seed","dropout","delay_s","scenario_id"):
                self.assertEqual(base[key], new[key])
                self.assertEqual(base[key], bounded[key])
            if base["warning_time_s"]:
                self.assertLessEqual(float(new["warning_time_s"]),float(base["warning_time_s"]))
        with (SAMPLE/"ttc_holdout.csv").open() as f:
            previous = list(csv.DictReader(f))
        actual = [r for r in rows if r["suite"]=="prior_holdout" and r["method"]!="corroborated"]
        for field in ("scenario_id","result","warning_time_s","pre_onset_warning"):
            self.assertEqual([r[field] for r in previous], [r[field] for r in actual])
