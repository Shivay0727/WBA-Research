import unittest

from generate_fcw_sample import Scenario
from persistent_acceleration import persistent_estimator
from score_fcw_sample import replay
from validate_fcw_baselines import fresh_sample


class PersistenceTests(unittest.TestCase):
    def setUp(self):
        self.rows, _ = fresh_sample(Scenario("case", 12, 6),0,42,())

    def test_first_confirmation(self):
        self.assertEqual(replay(self.rows, persistent_estimator())[0]["case"], .5)

    def test_switch_and_missing_frame(self):
        for key, value in [("target_id","changed"), ("time_from_onset_s",.6)]:
            rows = self.rows[:15]+[dict(self.rows[15], **{key:value})]
            self.assertFalse(replay(rows,persistent_estimator())[0])

    def test_immediate_constant_speed(self):
        urgent = dict(self.rows[10], gap_m=6, range_rate_mps=-3)
        self.assertEqual(persistent_estimator()(urgent), 2)
