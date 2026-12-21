import unittest

import pandas as pd
from fastapi.testclient import TestClient

from scripts.evidence import trace, paired
from service.app import app


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.track = pd.DataFrame(dict(segment=1, gap_m=range(31), ego_mps=3,
                                        lead_mps=4, score=.2, ttc_s=float("inf")),
                                  index=range(0, 3100, 100))

    def test_excludes_anchor_and_censors(self):
        full, pts = trace(self.track, 0)
        self.assertEqual(full["min_gap_m"], 1)
        self.assertIsNone(pts[0][-1])
        short, _ = trace(self.track.iloc[:-1], 0)
        self.assertIsNone(short["min_gap_m"])

    def test_breaks(self):
        with self.assertRaises(ValueError):
            trace(self.track.drop(500), 0)
        self.track.loc[1000:, "segment"] = 2
        with self.assertRaises(ValueError):
            trace(self.track, 0)

    def test_pair_integrity(self):
        d = pd.DataFrame(dict(policy=["adaptive", "emergency"], seed=1, true_mu=.55,
                              estimated_mu=.5, lead_braking_mps2=4, contact=[False, True],
                              peak_jerk_mps3=1, impact_speed_mps=0))
        self.assertEqual(paired(d).iloc[0].delta, -1)
        with self.assertRaises(ValueError):
            paired(pd.concat([d, d]))
        with self.assertRaises(ValueError):
            paired(d.assign(seed=[1, 2]))

    def test_api_screen_boundary(self):
        with TestClient(app, base_url="http://127.0.0.1", client=("127.0.0.1", 50000)) as client:
            self.assertEqual(client.get("/health").json()["status"], "ok")
            x = dict(target_id="test", in_path=True, gap_m=6, range_rate_mps=-2)
            self.assertTrue(client.post("/v1/simulation/fcw", json=x).json()["warning"])
            x.update(ego_speed_mps=10, lead_acceleration_mps2=0, in_path=False)
            result = client.post("/v1/simulation/risk", json=x)
            self.assertIsNone(result.json()["contact_probability"])

    def test_gold_schema(self):
        import json
        import pyarrow.parquet as pq
        from scripts.evidence import ROOT
        schema = pq.read_schema(ROOT / "data/lake/gold/scenario_scorecard.parquet")
        types = {"string": "STRING", "double": "FLOAT", "int64": "INTEGER"}
        target = json.loads((ROOT / "schemas/scenario_scorecard.json").read_text())
        self.assertEqual([(f.name, types[str(f.type)]) for f in schema],
                         [(row["name"], row["type"]) for row in target])

    def test_monitoring(self):
        import json
        with TestClient(app, base_url="http://127.0.0.1", client=("127.0.0.1", 50000)) as client, self.assertLogs("uvicorn.error", level="INFO") as logs:
            client.get("/health")
            client.post("/v1/simulation/fcw", json={})
        records = [json.loads(record.getMessage()) for record in logs.records]
        self.assertEqual([r["status"] for r in records], [200, 422])
        self.assertTrue(all(r["latency_ms"] >= 0 for r in records))
