import csv
import json
import unittest
from pathlib import Path

import pyarrow.parquet as pq
from fastapi.testclient import TestClient

from service.app import app
from service.simulation import advance, contact_risk

ROOT = Path(__file__).resolve().parents[1]
CLIENT = TestClient(app, base_url="http://127.0.0.1", client=("127.0.0.1", 50000))


class SystemTests(unittest.TestCase):
    def test_decoded_frame_keys_and_provenance(self):
        rows = pq.read_table(ROOT / "data/lake/silver/telemetry.parquet").to_pylist()
        self.assertEqual(len(rows), 655)
        self.assertEqual(len({(r["scenario_id"], r["scenario_time_s"]) for r in rows}), 655)
        self.assertTrue(all(r["provenance"] == "wba_synthetic_v1" for r in rows))
        self.assertEqual(len(pq.read_table(ROOT / "data/lake/gold/scenario_scorecard.parquet")), 9)

    def test_trajectory_direction_and_missing_target(self):
        from import_highd import convert
        import pandas as pd
        columns = ["frame", "id", "precedingId", "laneId", "dhw", "xVelocity"]
        tracks = pd.DataFrame([(1, 1, 2, 1, 10, -20), (1, 2, 0, 1, 0, -15)], columns=columns)
        result = convert(tracks, pd.DataFrame([{"frameRate": 25}]), "fixture")
        self.assertEqual(result.iloc[0]["range_rate_mps"], -5)
        self.assertTrue(pd.isna(result.iloc[1]["range_rate_mps"]))

    def test_stop_inside_step(self):
        self.assertEqual(advance(1, 2, 1), (0.25, 0))

    def test_friction_observability_and_policy_bounds(self):
        reply = CLIENT.post("/v1/simulation/friction", json={
            "deceleration_mps2": 1.962, "traction_limited": False,
        })
        self.assertIsNone(reply.json()["estimate"])
        self.assertAlmostEqual(reply.json()["lower_bound"], 0.2)
        inputs = dict(target_id="lead", in_path=True, gap_m=5, range_rate_mps=-6,
                      ego_speed_mps=15, lead_acceleration_mps2=-2, available_mu=0.25,
                      policy="adaptive")
        reply = CLIENT.post("/v1/simulation/demand", json=inputs)
        self.assertEqual(reply.status_code, 200)
        self.assertAlmostEqual(reply.json()["simulated_deceleration_mps2"], 0.25 * 9.81)
        inputs["in_path"] = False
        self.assertEqual(CLIENT.post("/v1/simulation/demand", json=inputs).json()["simulated_deceleration_mps2"], 0)
        inputs["gap_m"] = -1
        self.assertEqual(CLIENT.post("/v1/simulation/demand", json=inputs).status_code, 422)

    def test_serving_export_matches_heldout_predictions(self):
        from train_collision_risk import session
        with (ROOT / "artifacts/collision_risk/heldout_predictions.csv").open() as file:
            for row in csv.DictReader(file):
                features, label = session(int(row["session_seed"]))
                self.assertEqual(label, int(row["contact"]))
                self.assertAlmostEqual(contact_risk(*features), float(row["logistic"]), places=10)

    def test_paired_policy_and_censoring_counts(self):
        with (ROOT / "artifacts/vehicle_system/policy_replays.csv").open() as file:
            rows = list(csv.DictReader(file))
        self.assertEqual(len({(r["seed"], r["policy"]) for r in rows}), 500)
        for a, b in zip(rows[::2], rows[1::2]):
            self.assertEqual((a["seed"], a["true_mu"]), (b["seed"], b["true_mu"]))
        metrics = json.loads((ROOT / "artifacts/vehicle_system/metrics.json").read_text())
        self.assertEqual(metrics["observed_wear_crossings"] + metrics["censored_assets"], 250)
