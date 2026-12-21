import unittest

import pandas as pd

from scripts.ngsim_signal_review import windows


class SignalTests(unittest.TestCase):
    def setUp(self):
        self.d = pd.DataFrame(dict(vehicle_id=1, preceding=2, lane_id=1,
                                   global_time=range(0, 1000, 100),
                                   lead_mps=[i * .2 for i in range(10)]))

    def test_past_only(self):
        self.d.loc[9, "lead_mps"] = 200
        x = windows(self.d)
        for n in (2, 4, 8):
            self.assertAlmostEqual(x.loc[8, f"a{n}"], 2)
            self.assertTrue(x[f"a{n}"].iloc[:n].isna().all())

    def test_continuity(self):
        for field in ("lane_id", "preceding", "vehicle_id", "global_time"):
            d = self.d.copy()
            d.loc[4:, field] += 1
            self.assertTrue(windows(d).a8.isna().all())
