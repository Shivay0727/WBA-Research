"""Compare unchanged screens on the first fully observed pair per ego and window."""
import argparse
import hashlib
import json

import numpy as np
import pandas as pd

from scripts.replay_ngsim import ROOT, DATA, START, download, evaluate, source
from service.simulation import contact_risk


def classify(r):
    r = r.sort_values("global_time").copy()
    r["speed_change_mps"] = r.groupby("segment").ego_mps.shift(-30) - r.ego_mps
    x = r.dropna(subset=["future_min_gap_m"]).drop_duplicates("vehicle_id").copy()
    if x.speed_change_mps.isna().any():
        raise ValueError("Incomplete follow-up")
    ml, ttc = x.score >= .35, x.ttc_s <= 3
    x["screen"] = np.select([ml & ttc, ml, ttc], ["both", "ML only", "TTC only"], "neither")
    x["low"] = x.ego_mps < 8
    x["nonclosing"] = x.closing_mps <= 0
    x["gap_change_m"] = x.future_min_gap_m - x.gap_m
    x["slowed"] = x.speed_change_mps < 0
    x["below_cutoff_zero_accel"] = [
        contact_risk(a, b, c, 0) < .35
        for a, b, c in x[["gap_m", "closing_mps", "ego_mps"]].to_numpy()]
    return x


def main(refresh):
    later = DATA / "later"
    later.mkdir(exist_ok=True)
    manifest = json.loads((DATA / "report.json").read_text())
    manifest["sites"] = {}
    manifest["model_sha256"] = hashlib.sha256((ROOT / "service/collision_model.json").read_bytes()).hexdigest()
    frames = []
    for site in START:
        if refresh:
            download(source(site, 300000), later / f"{site}.csv")
        for period, folder, offset in [("initial", DATA, 0), ("later", later, 300000)]:
            manifest["sites"][period + "_" + site] = evaluate(site, folder, offset)
            frame = classify(pd.read_parquet(folder / f"{site}_gold.parquet"))
            frames.append(frame.assign(period=period, site=site))
    x = pd.concat(frames, ignore_index=True)
    manifest["repeated_site_ego"] = int(x.duplicated(["site", "vehicle_id"]).sum())
    print("Repeated IDs", manifest["repeated_site_ego"])
    (later / "report.json").write_text(json.dumps(manifest, indent=2, default=int))
    x.to_csv(later / "cases.csv", index=False)
    summary = x.groupby(["period", "screen"]).agg(
        n=("vehicle_id", "size"), low=("low", "sum"), nonclosing=("nonclosing", "sum"),
        slowed=("slowed", "sum"), gap=("gap_m", "median"), min_gap=("future_min_gap_m", "median"),
        change=("gap_change_m", "median"), zero_below=("below_cutoff_zero_accel", "sum"))
    summary.to_csv(later / "summary.csv")
    print(summary.round(2).to_string())
    print(pd.crosstab([x.period, x.low], x.screen))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--download", action="store_true")
    main(parser.parse_args().download)
