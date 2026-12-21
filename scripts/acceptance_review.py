"""Summarize matched simulation trials and a separate case-enriched naturalistic sample."""
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "artifacts/100car"


def paired_change(rows, label, rng):
    wide = rows.pivot(index="seed", columns="method", values="result")
    if wide.isna().any().any() or set(wide.index) != set(range(27000, 29500)):
        raise ValueError("Incomplete confirmation suite")
    flags = wide.eq(label).astype(int)
    delta = (flags.balanced - flags.persistent).to_numpy()
    draws = np.concatenate([rng.choice(delta, (100, len(delta))).mean(axis=1) for _ in range(50)])
    return dict(pairs=len(delta), persistent=int(flags.persistent.sum()),
                balanced=int(flags.balanced.sum()), change_pp=float(delta.mean()*100),
                interval_pp=np.quantile(draws*100, [.025,.975]).tolist(),
                gained=int((delta>0).sum()), lost=int((delta<0).sum()))


def ranking(data, rng):
    valid = data.dropna(subset=["peak_score"])
    positive = valid.label.eq("Crash")
    auc = roc_auc_score(positive, valid.peak_score)
    # Pairwise wins with ties split equally. Resample vehicles, preserving repeated events.
    pos = valid[positive]
    neg = valid[~positive]
    diff = pos.peak_score.to_numpy()[:,None] - neg.peak_score.to_numpy()
    wins = (diff>0)+.5*(diff==0)
    vehicles, idx = np.unique(valid.vehicle, return_inverse=True)
    n = len(vehicles)
    weights = rng.multinomial(n, np.full(n,1/n), size=5000)
    left = weights[:,idx[positive]]
    right = weights[:,idx[~positive]]
    denom = left.sum(axis=1)*right.sum(axis=1)
    scores = ((left @ wins)*right).sum(axis=1)
    draws = scores[denom>0]/denom[denom>0]
    if not np.isclose(wins.mean(), auc):
        raise ValueError("Ranking discrepancy")
    return dict(auc=float(auc), interval=np.quantile(draws,[.025,.975]).tolist(),
                usable_draws=len(draws), vehicles=n,
                groups={name:dict(total=len(f),scored=int(f.peak_score.count()),
                                  radar=int(f.radar_ticks.gt(0).sum()),
                                  warnings=int(f.loc[f.radar_ticks.gt(0),"balanced"].sum()),
                                  disagreements=int((f.loc[f.radar_ticks.gt(0),"balanced"] !=
                                                     f.loc[f.radar_ticks.gt(0),"constant"]).sum()))
                        for name,f in data.groupby("label")})


def main():
    rng = np.random.default_rng(20261222)
    trials = pd.read_csv(ROOT / "data/fcw_sample/release_trials.csv")
    confirm = trials[trials.suite.eq("confirmation")]
    events = pd.read_csv(OUT / "events.csv")
    if events.duplicated(["width","event"]).any() or len(events)!=384*3:
        raise ValueError("Unexpected event index")
    result = dict(timely=paired_change(confirm[confirm.scenario_id=="sustained"],"timely",rng),
                  false=paired_change(confirm[confirm.scenario_id=="pulse"],"false warning",rng),
                  public={str(w):ranking(group,rng) for w,group in events.groupby("width")},
                  model_sha256=hashlib.sha256((ROOT/"service/collision_model.json").read_bytes()).hexdigest())
    (OUT/"acceptance.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    print(result["timely"],result["false"],result["public"]["1.5"])


if __name__ == "__main__":
    main()
