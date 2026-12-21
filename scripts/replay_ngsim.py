"""Offline US DOT NGSIM traffic replay. Run from repo root with python -m scripts.replay_ngsim."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path
from urllib.parse import urlencode

import numpy as np
import pandas as pd

from service.simulation import contact_risk

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/ngsim"
START = {"us-101": 1118848100000, "i-80": 1113437400000}
BASE = "https://data.transportation.gov/"
FT = 0.3048


def source(site, offset=0):
    t = START[site] + offset
    query = {"$where": f"location='{site}' and global_time between {t} and {t+59900}",
             "$limit": 300000}
    return BASE + "resource/8ect-6jqj.csv?" + urlencode(query).replace("+", "%20")


def download(url, path):
    temp = path.with_suffix(".part")
    subprocess.run(["curl", "-q", "--proto", "=https", "--proto-redir", "=https", "--max-time", "300", "-fsSL", "--retry", "2", url, "-o", str(temp)], check=True)
    temp.replace(path)


def pairs(d):
    key = ["global_time", "vehicle_id"]
    if d.duplicated(key).any():
        raise ValueError("Conflicting vehicle timestamp")
    x = d.merge(d.add_prefix("lead_"), left_on=["global_time", "preceding"],
                right_on=["lead_global_time", "lead_vehicle_id"], validate="many_to_one")
    x["gap_m"] = (x.space_headway - x.lead_v_length) * FT
    x["ego_mps"] = x.v_vel * FT
    x["lead_mps"] = x.lead_v_vel * FT
    x["closing_mps"] = x.ego_mps - x.lead_mps
    error = (x.lead_local_y - x.local_y - x.space_headway).abs() * FT
    ok = ((x.preceding > 0) & (x.vehicle_id != x.preceding) &
          (x.lane_id == x.lead_lane_id) & (x.frame_id == x.lead_frame_id) &
          (x.lead_v_length > 0) & (x.gap_m > 0) & (error <= 0.5) &
          (x.ego_mps >= 0) & (x.lead_mps >= 0))
    cols = key + ["preceding", "lane_id", "gap_m", "ego_mps", "lead_mps", "closing_mps"]
    return x.loc[ok, cols].sort_values(key[::-1]).reset_index(drop=True)


def segments(x):
    identity = ["vehicle_id", "preceding", "lane_id"]
    change = x[identity].ne(x[identity].shift()).any(axis=1)
    return (change | x.global_time.diff().ne(100)).cumsum()


def replay(x):
    x = x.copy()
    x["segment"] = segments(x)
    g = x.groupby("segment")
    x["lead_accel"] = g.lead_mps.diff(4) / 0.4
    x["ttc_s"] = x.gap_m / x.closing_mps.where(x.closing_mps > 0, np.nan)
    x["ttc_s"] = x.ttc_s.fillna(np.inf)
    x = x.dropna(subset=["lead_accel"]).copy()
    x["score"] = [contact_risk(*row) for row in x[
        ["gap_m", "closing_mps", "ego_mps", "lead_accel"]].to_numpy()]
    # Outcome only. A switch, missing frame or end of recording censors follow-up.
    x["future_min_gap_m"] = x.groupby("segment").gap_m.transform(
        lambda s: s.rolling(30).min().shift(-30))
    return x


def evaluate(site, folder=DATA, offset=0):
    path = folder / f"{site}.csv"
    raw = pd.read_csv(path)
    if (len(raw) >= 300000 or not raw.location.eq(site).all() or
            set(raw.global_time) != set(range(START[site]+offset, START[site]+offset+60000, 100))):
        raise ValueError("Incomplete or unexpected recording")
    d = raw.drop_duplicates()
    x = pairs(d)
    r = replay(x)
    complete = r.dropna(subset=["future_min_gap_m"])
    first = complete.drop_duplicates("vehicle_id")
    if first.empty:
        raise ValueError("No eligible vehicles")
    x.to_parquet(folder / f"{site}_silver.parquet", index=False)
    r.to_parquet(folder / f"{site}_gold.parquet", index=False)
    return dict(url=source(site, offset), sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                raw=len(raw), duplicates=len(raw)-len(d), vehicles=d.vehicle_id.nunique(),
                matched=len(x), scored=len(r), complete=len(complete), first=len(first),
                low_speed_first=int((first.ego_mps < 8).sum()),
                low_speed_flags=int(((first.ego_mps < 8) & (first.score >= .35)).sum()),
                both_first=int(((first.score >= .35) & (first.ttc_s <= 3)).sum()),
                score_ge_035_first=int((first.score >= .35).sum()),
                ttc_le_3_first=int((first.ttc_s <= 3).sum()),
                score_ge_035_frames=int((r.score >= .35).sum()),
                ttc_le_3_frames=int((r.ttc_s <= 3).sum()),
                both_frames=int(((r.score >= .35) & (r.ttc_s <= 3)).sum()),
                median_gap_m=float(first.gap_m.median()),
                median_future_min_gap_m=float(first.future_min_gap_m.median()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    DATA.mkdir(parents=True, exist_ok=True)
    if args.download:
        download(BASE + "api/views/8ect-6jqj", DATA / "meta.json")
        for name in START:
            download(source(name), DATA / f"{name}.csv")
    meta = json.loads((DATA / "meta.json").read_text())
    report = dict(source="US DOT ITS DataHub NGSIM 8ect-6jqj", license=meta["license"],
                  updated=meta["rowsUpdatedAt"], model_sha256=hashlib.sha256(
                      (ROOT / "service/collision_model.json").read_bytes()).hexdigest(),
                  sites={s: evaluate(s) for s in START})
    result = json.dumps(report, indent=2, default=int)
    (DATA / "report.json").write_text(result + "\n")
    print(result)
