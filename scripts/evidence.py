"""Observed traffic outcomes and paired simulation comparisons, kept separate."""
import json
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/ngsim"
OUT = ROOT / "artifacts/evidence"


def trace(track, t):
    """One uninterrupted pair only. No interpolation across gaps."""
    x = track.loc[t-2000:t+3000].copy()
    if not x.index.is_unique or t not in x.index or x.segment.nunique() != 1:
        raise ValueError("Ambiguous event")
    if not np.all(np.diff(x.index) == 100):
        raise ValueError("Broken segment")
    x.index = (x.index - t) // 100
    future = x.loc[1:30]
    metrics = dict(pre_ticks=int(-x.index.min()), future_ticks=len(future),
                   min_gap_m=None, ego_delta_mps=None, lead_delta_mps=None)
    if len(future) == 30:
        metrics.update(min_gap_m=float(future.gap_m.min()),
                       ego_delta_mps=float(x.at[30, "ego_mps"] - x.at[0, "ego_mps"]),
                       lead_delta_mps=float(x.at[30, "lead_mps"] - x.at[0, "lead_mps"]))
    cols = ["gap_m", "ego_mps", "lead_mps", "score", "ttc_s"]
    points = json.loads(x[cols].reset_index().round(5).to_json(orient="values"))
    return metrics, points


def reconstruct():
    events = pd.read_parquet(DATA / "events/events.parquet")
    cases, traces = [], []
    for (period, site), group in events.query("scenario == 'lead_braking'").groupby(["period", "site"]):
        folder = DATA if period == "initial" else DATA / "later"
        silver = pd.read_parquet(folder / f"{site}_silver.parquet")
        gold = pd.read_parquet(folder / f"{site}_gold.parquet")
        from scripts.replay_ngsim import segments
        silver["segment"] = segments(silver)
        keys = ["segment", "global_time"]
        joined = silver.merge(gold[keys + ["score", "ttc_s"]], on=keys, how="left", validate="1:1")
        tracks = joined.set_index("global_time").groupby("segment")
        for e in group.itertuples():
            track = tracks.get_group(e.segment)
            anchor = track.loc[e.global_time]
            if (anchor.vehicle_id != e.vehicle_id or anchor.preceding != e.preceding or
                    not np.isclose(anchor.score, e.score) or not np.isclose(anchor.ttc_s, e.ttc_s)):
                raise ValueError("Event and score mismatch")
            metrics, points = trace(track, e.global_time)
            case = dict(case_id=len(cases), site=site, period=period, ego=int(e.vehicle_id),
                        lead=int(e.preceding), time=int(e.global_time), screen=e.screen,
                        gap_m=e.gap_m, score=e.score, ttc_s=e.ttc_s, **metrics)
            cases.append(case)
            traces.append(points)
    return pd.DataFrame(cases), traces


def paired(rows):
    key = ["seed", "policy"]
    if rows.duplicated(key).any() or set(rows.policy) != {"adaptive", "emergency"}:
        raise ValueError("Invalid policy keys")
    a, b = [rows[rows.policy == p].set_index("seed").sort_index()
            for p in ("adaptive", "emergency")]
    inputs = ["true_mu", "estimated_mu", "lead_braking_mps2"]
    if not a[inputs].equals(b[inputs]) or rows.isna().any().any():
        raise ValueError("Unpaired simulation")
    rng = np.random.default_rng(20261221)
    results = []
    for mu in [None, *sorted(a.true_mu.unique())]:
        mask = a.true_mu.notna() if mu is None else a.true_mu.eq(mu)
        for col in ["contact", "impact_speed_mps", "peak_jerk_mps3"]:
            new, old = [v.loc[mask, col].astype(float) for v in (a, b)]
            delta = (new-old).to_numpy()
            boot = rng.choice(delta, (5000, len(delta))).mean(axis=1)
            lo, hi = np.quantile(boot, [.025, .975])
            results.append(dict(mu="all" if mu is None else str(mu), metric=col,
                                pairs=len(delta), emergency=old.mean(), adaptive=new.mean(),
                                delta=delta.mean(), low=lo, high=hi))
    return pd.DataFrame(results)


def main():
    OUT.mkdir(exist_ok=True, parents=True)
    cases, traces = reconstruct()
    cases.to_csv(OUT / "decelerations.csv", index=False)
    with sqlite3.connect(":memory:") as db:
        cases.to_sql("decelerations", db, index=False)
        slices = pd.read_sql_query((ROOT / "sql/deceleration_followup.sql").read_text(), db)
    if slices.events.sum() != len(cases) or slices.complete.sum() != cases.min_gap_m.count():
        raise ValueError("Follow-up counts disagree")
    slices.to_csv(OUT / "followup.csv", index=False)
    summary = cases.groupby("screen").agg(events=("case_id", "size"),
        complete=("min_gap_m", "count"), median_min_gap_m=("min_gap_m", "median"),
        median_ego_delta_mps=("ego_delta_mps", "median"))
    summary.to_csv(OUT / "observed.csv")
    policies = paired(pd.read_csv(ROOT / "artifacts/vehicle_system/policy_replays.csv"))
    policies.to_csv(OUT / "paired.csv", index=False)
    pilot = pd.read_csv(ROOT / "data/fcw_sample/ttc_comparison.csv")
    pilot = pilot.loc[pilot.suite.eq("pilot") & pilot.method.isin(
        ["constant_speed", "windowed_acceleration"]) & pilot.scenario_id.ne("cut_in")]
    if pilot.duplicated(["method", "scenario_id"]).any() or len(pilot) != 16:
        raise ValueError("Unexpected pilot case set")
    bundle = dict(pilot=json.loads(pilot.to_json(orient="records")),
                  cases=json.loads(cases.to_json(orient="records")), traces=traces,
                  policies=json.loads(policies.to_json(orient="records")),
                  events=pd.read_csv(DATA / "events/summary.csv").to_dict("records"),
                  risk=json.loads((ROOT / "artifacts/collision_risk/metrics.json").read_text()),
                  system=json.loads((ROOT / "artifacts/vehicle_system/metrics.json").read_text()))
    (OUT / "review.json").write_text(json.dumps(bundle, allow_nan=False))
    template = (ROOT / "reports/dashboard.html").read_text()
    payload = json.dumps(bundle, allow_nan=False).replace("<", r"\u003c")
    (OUT / "dashboard.html").write_text(template.replace("__PAYLOAD__", payload))
    print(summary.to_string(), policies.round(4).to_string(), sep="\n")


if __name__ == "__main__":
    main()
