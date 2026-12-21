import unittest

import pandas as pd

from scripts.ngsim_events import mine


def sample():
    rows = []
    for i in range(22):
        rows.extend([[100*i, i, 1, 2 if i < 10 else 3, 1, 0, 35, 10, 20],
                     [100*i, i, 2, 0, 1, 35, 0, 10, 15],
                     [100*i, i, 3, 0, 2 if i < 10 else 1, 35, 0, 10, 30-i]])
    return pd.DataFrame(rows, columns="global_time frame_id vehicle_id preceding lane_id local_y space_headway v_length v_vel".split())


class MiningTests(unittest.TestCase):
    def test_cut_and_braking(self):
        e = mine(sample()).set_index("scenario")
        cut = e.loc["cut_in_candidate"]
        self.assertTrue(cut.lane_persistent)
        self.assertEqual(cut.score_time, 1400)
        self.assertAlmostEqual(cut.lead_accel, -3.048)
        self.assertEqual(e.loc["lead_braking", "global_time"], 2000)

    def test_gap_and_insufficient_history(self):
        d = sample()
        self.assertTrue(mine(d[d.global_time != 900]).scenario.ne("cut_in_candidate").all())
        cut = mine(d[d.global_time <= 1200]).iloc[0]
        self.assertEqual(cut.screen, "unscored")
        self.assertFalse(cut.lane_persistent)

    def test_restart_and_close(self):
        d = sample()
        ego = d.vehicle_id.eq(1)
        d.loc[ego & d.global_time.lt(500), "v_vel"] = 0
        d.loc[ego, "space_headway"] = 20
        d.loc[d.vehicle_id.ne(1), "local_y"] = 20
        e = mine(d)
        self.assertEqual(e.loc[e.scenario.eq("restart"), "global_time"].tolist(), [500])
        self.assertEqual(e.loc[e.scenario.eq("close_approach"), "global_time"].tolist(), [500, 1400])
