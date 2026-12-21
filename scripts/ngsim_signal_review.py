"""Run PYTHONPATH=.:scripts .venv/release/bin/python -m scripts.ngsim_signal_review after disagreements."""
import numpy as np
import pandas as pd

from scripts.replay_ngsim import DATA, START, FT, pairs, replay
from service.simulation import contact_risk


def windows(d, leader_only=False):
    keys = ["vehicle_id", "lane_id"]
    if not leader_only:
        keys.append("preceding")
    x = d.sort_values(["vehicle_id", "global_time"]).copy()
    split = x[keys].ne(x[keys].shift()).any(axis=1) | x.global_time.diff().ne(100)
    groups = x.groupby(split.cumsum())
    for n in (2, 4, 8):
        x[f"a{n}"] = groups.lead_mps.diff(n) / (n / 10)
    return x


def compare(x):
    for n in (2, 4, 8):
        features = x[["gap_m", "closing_mps", "ego_mps", f"a{n}"]]
        x[f"s{n}"] = [contact_risk(*row) if np.isfinite(row[-1]) else np.nan
                      for row in features.to_numpy()]
    np.testing.assert_allclose(x.s4, x.score, atol=1e-10)
    return x


def review(site, period, folder, cases):
    d = pd.read_csv(folder / f"{site}.csv").drop_duplicates()
    p = windows(pairs(d))
    key = ["vehicle_id", "global_time"]
    r = replay(p).dropna(subset=["future_min_gap_m", "a8"])
    common = r.drop_duplicates("vehicle_id").copy()
    common["period"], common["site"] = period, site
    leads = windows(d.assign(lead_mps=d.v_vel * FT), leader_only=True)
    leads = leads[key + ["a2", "a4", "a8", "v_acc"]].rename(columns={"vehicle_id": "preceding"})
    first = cases.loc[(cases.site == site) & (cases.period == period)].merge(
        leads, on=["preceding", "global_time"], validate="many_to_one", how="left")
    first["reported_mps2"] = first.v_acc * FT
    return compare(first), compare(common)


def main():
    from scripts.train_collision_risk import session

    out = DATA / "signal_review"
    out.mkdir(exist_ok=True)
    cases = pd.read_csv(DATA / "later/cases.csv")
    results = [review(s, label, folder, cases) for s in START
               for label, folder in [("initial", DATA), ("later", DATA / "later")]]
    first, common = [pd.concat(parts, ignore_index=True) for parts in zip(*results)]
    for label, sample in [("original", first), ("same_pair", common)]:
        sample.to_csv(out / f"{label}.csv", index=False)
        for n in (2, 8):
            valid = sample.dropna(subset=[f"s{n}"])
            old, new = valid.s4.ge(.35), valid[f"s{n}"].ge(.35)
            print(label, n, len(valid), "on to off", (old & ~new).sum(),
                  "off to on", (~old & new).sum())
    print(first.query("screen == 'TTC only'")[["a2","a4","a8","reported_mps2","s2","s4","s8"]])
    cols = ["gap_m", "closing_mps", "ego_mps", "lead_accel"]
    training = pd.DataFrame([session(i)[0] for i in range(10000, 14000)], columns=cols)
    summary = pd.concat({k: v[cols].quantile([.01, .5, .99])
                         for k, v in [("train", training), ("recorded", first)]})
    summary.to_csv(out / "features.csv")
    print(summary.round(3))
    print("outside training 1-99", ((first[cols] < training.quantile(.01)) |
                                     (first[cols] > training.quantile(.99))).sum())


if __name__ == "__main__":
    main()
