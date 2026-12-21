"""Small fixtures only. No real data required on hosted runners."""
import unittest

import pandas as pd

from scripts.validate_100car import assess, radar
from deadline_acceleration import balanced_estimator
from generate_fcw_sample import pilot_scenarios
from score_fcw_sample import replay, score
from validate_fcw_baselines import fresh_sample


def track():
    rows = []
    for tick in range(8):
        slot = [5, 30-tick, -10, 0]
        blank = [0]*4
        slots = slot + blank if tick%2 else blank + slot
        rows.append([4,tick,tick/10,25,*slots,*blank*5])
    return pd.DataFrame(rows,columns=["trip_id","sync","time","mph"]+list(range(28)))


class ExternalTests(unittest.TestCase):
    def test_slot_migration_and_units(self):
        target = radar([2,5,-10,.9, 3,30,-5,0]+[0]*20,1.)
        self.assertEqual(target[1],3)
        self.assertAlmostEqual(target[0],9.144)
        self.assertAlmostEqual(target[2],-1.524)
        self.assertEqual(assess(track(),6,1.5)["model_ticks"],2)

    def test_ignores_event_and_following_measurements(self):
        d = track()
        before = assess(d,6,1.5)
        d.iloc[6:,3:] = 0
        self.assertEqual(before,assess(d,6,1.5))
        self.assertEqual(assess(d,88,1.5)["reason"],"missing anchor")

    def test_missing_tick_prevents_history(self):
        self.assertEqual(assess(track().drop(2),6,1.5)["model_ticks"],0)

    def test_pilot(self):
        counts = []
        for case in pilot_scenarios():
            rows, ref = fresh_sample(case,0,0,())
            result, = score(ref,*replay(rows,balanced_estimator()))
            counts.append(result[4])
            if case.name == "brake_12m_6":
                self.assertAlmostEqual(result[3],1.5)
        self.assertEqual(counts.count("timely"),4)
        self.assertEqual(counts.count("no false warning"),4)

    def test_no_baseline_suppression(self):
        estimator = balanced_estimator()
        rows,_ = fresh_sample(next(pilot_scenarios()),.2,100,())
        for row in rows:
            from score_fcw_sample import constant_speed_ttc
            ttc = constant_speed_ttc(row)
            value = estimator(row)
            if ttc is not None and ttc <= 3:
                self.assertLessEqual(value,ttc)
