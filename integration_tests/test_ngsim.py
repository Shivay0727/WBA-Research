import unittest

import numpy as np
import pandas as pd

from scripts.replay_ngsim import pairs, replay


def traffic():
    rows = []
    for i in range(35):
        rows.extend([[100*i, i, 1, 2, 1, 0, 30, 10, 20],
                     [100*i, i, 2, 0, 1, 30, 0, 12, 15]])
    return pd.DataFrame(rows, columns="global_time frame_id vehicle_id preceding lane_id local_y space_headway v_length v_vel".split())


class ReplayTests(unittest.TestCase):
    def test_units_and_followup(self):
        r = replay(pairs(traffic()))
        self.assertAlmostEqual(r.iloc[0].gap_m, 18 * .3048)
        self.assertAlmostEqual(r.iloc[0].ttc_s, 3.6)
        self.assertEqual(r.future_min_gap_m.count(), 1)

    def test_breaks(self):
        x = pairs(traffic())
        self.assertTrue(replay(x.drop(index=10)).future_min_gap_m.isna().all())
        x.loc[10:, "preceding"] = 3
        self.assertTrue(replay(x).future_min_gap_m.isna().all())

    def test_future_only_changes_outcome(self):
        x = pairs(traffic())
        x["closing_mps"] = -1
        before = replay(x).iloc[0]
        x.loc[20, "gap_m"] = 1
        after = replay(x).iloc[0]
        self.assertTrue(np.isinf(after.ttc_s))
        self.assertEqual(before.score, after.score)
        self.assertEqual(after.future_min_gap_m, 1)

    def test_conflicting_timestamp(self):
        with self.assertRaises(ValueError):
            pairs(pd.concat([traffic(), traffic().iloc[:1].assign(v_vel=42)]))

    def test_screen_boundaries_and_future(self):
        from scripts.ngsim_disagreements import classify

        r = replay(pairs(traffic()))
        for score, ttc, expected in [(.35, 3, "both"), (.35, 4, "ML only"),
                                     (.34, 3, "TTC only"), (.34, np.inf, "neither")]:
            case = classify(r.assign(score=score, ttc_s=ttc))
            self.assertEqual(len(case), 1)
            self.assertEqual(case.iloc[0].screen, expected)
            self.assertEqual(case.iloc[0].speed_change_mps, 0)
