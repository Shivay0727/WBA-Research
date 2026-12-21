"""Exploratory, offline scenario mining. Run python -m scripts.ngsim_events."""
import hashlib
import json
import sqlite3

import numpy as np
import pandas as pd

from scripts.replay_ngsim import DATA, ROOT, START, pairs, replay, segments


def onsets(x, flag):
    """Merge nearby positive samples only inside one uninterrupted track."""
    hits = x.loc[flag]
    return hits.loc[hits.groupby("segment").global_time.diff().fillna(500) > 400]


def mine(raw):
    raw = raw.drop_duplicates()
    p = pairs(raw)
    # Preserve the first four ticks of each segment for switch detection.
    p["segment"] = segments(p)
    scores = replay(p).set_index(["segment", "global_time"])
    g = p.groupby("segment")
    p["old_lead"] = p.preceding.shift()
    switch = (p.vehicle_id.eq(p.vehicle_id.shift()) & p.lane_id.eq(p.lane_id.shift())
              & p.global_time.diff().eq(100) & p.preceding.ne(p.old_lead))
    prior = raw.set_index(["vehicle_id", "global_time"]).lane_id
    keys = pd.MultiIndex.from_arrays([p.preceding, p.global_time - 100])
    previous_lane = prior.reindex(keys).to_numpy()
    cut = switch & (abs(previous_lane - p.lane_id) == 1)
    # Two successive half-second speed drops, each at least 1.5 m/s.
    drop = g.lead_mps.diff(5).le(-1.5)
    braking = drop & drop.groupby(p.segment).shift(5, fill_value=False)
    close = p.gap_m.le(5) & p.closing_mps.ge(1)
    moving = p.ego_mps.ge(3)
    stopped = p.ego_mps.le(.5)
    state = moving.astype(float).where(moving | stopped).groupby(p.segment).ffill()
    restart = moving & state.groupby(p.segment).shift().eq(0)
    events = []
    for name, rows, delay in [
        ("lead_braking", onsets(p, braking), 0),
        ("close_approach", onsets(p, close), 0),
        ("restart", p[restart], 0),
        ("cut_in_candidate", p[cut], 400),
        ("other_switch", p[switch & ~cut], 400),
    ]:
        e = rows.copy()
        e["scenario"] = name
        e["score_time"] = e.global_time + delay
        e["prior_lead_lane"] = previous_lane[e.index]
        e["old_lead"] = e.old_lead.where(switch.loc[e.index])
        events.append(e)
    out = pd.concat(events, ignore_index=True)
    values = scores[["ttc_s", "score", "lead_accel", "gap_m"]].rename(
        columns={"gap_m": "score_gap_m"})
    out = out.join(values, on=["segment", "score_time"], validate="many_to_one")
    # Offline review only. Never feed later lane observations into the model.
    candidates = out.loc[out.scenario.eq("cut_in_candidate")]
    stable = pd.Series(True, index=candidates.index)
    for tick in range(-5, 6):
        keys = pd.MultiIndex.from_arrays([candidates.preceding, candidates.global_time + tick * 100])
        expected = candidates.prior_lead_lane if tick < 0 else candidates.lane_id
        stable &= prior.reindex(keys).to_numpy() == expected
    out["lane_persistent"] = stable.astype("boolean").reindex(out.index)
    ml, ttc = out.score.ge(.35), out.ttc_s.le(3)
    out["screen"] = np.select([out.score.isna(), ml & ttc, ml, ttc],
                              ["unscored", "both", "ML only", "TTC only"], "neither")
    return out


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    folder = DATA / "events"
    folder.mkdir(exist_ok=True)
    tables = []
    hashes = {}
    for period, base in [("initial", DATA), ("later", DATA / "later")]:
        for site in START:
            path = base / f"{site}.csv"
            hashes[str(path.relative_to(DATA))] = digest(path)
            tables.append(mine(pd.read_csv(path)).assign(site=site, period=period))
    events = pd.concat(tables, ignore_index=True)
    events.to_parquet(folder / "events.parquet", index=False)
    events.to_csv(folder / "events.csv", index=False)
    hashes["model"] = digest(ROOT / "service/collision_model.json")
    (folder / "hashes.json").write_text(json.dumps(hashes, indent=2))
    with sqlite3.connect(":memory:") as db:
        events.to_sql("events", db, index=False)
        summary = pd.read_sql_query((ROOT / "sql/ngsim_events.sql").read_text(), db)
    if summary.total.sum() != len(events):
        raise ValueError("Scenario SQL totals do not match event count")
    summary.to_csv(folder / "summary.csv", index=False)
    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()
