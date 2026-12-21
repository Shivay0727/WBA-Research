"""Public 100-Car NDS pre-event replay, separate from simulated policy results."""
import argparse
import hashlib
import json
import math
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from confirmed_acceleration import corroborated_estimator
from deadline_acceleration import balanced_estimator
from persistent_acceleration import persistent_estimator
from score_fcw_sample import TRIGGER_S, constant_speed_ttc
from service.simulation import contact_risk

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/100car"
OUT = ROOT / "artifacts/100car"
BASE = "https://raw.githubusercontent.com/Yiru-Jiao/Reconstruct100CarNDSData/a9db69192bbc2c9c743b7a8a2d7687671159c0e4/RawData/"
FILES = {
    "100CarEventVideoReducedData_v1_5.txt":"ad064ebfab1108a202bc44ecb0e905ab8faa097be128681966243d53eb753cc0",  # pragma: allowlist secret (public file SHA-256)
    "HundredCar_Crash_Public_Compiled.txt":"0ac5d7974146afe091cfc06a955b4cb35c52a022d165d70b092eb43325cc1310",  # pragma: allowlist secret (public file SHA-256)
    "HundredCar_NearCrash_Public_Compiled.txt":"64d12c2ef4e2bb463f2de4ffc43a573100430a852b5fa53537790b905511dab4",  # pragma: allowlist secret (public file SHA-256)
}
FIELDS = ["ID","range","range_rate","azimuth"]


def inputs(download):
    DATA.mkdir(parents=True,exist_ok=True)
    for name, expected in FILES.items():
        path = DATA/name
        if download and not path.exists():
            tmp = path.with_suffix(".part")
            subprocess.run(["curl", "-q", "--proto", "=https", "--proto-redir", "=https", "--max-time", "300","-fsSL","--retry","2",BASE+name,"-o",str(tmp)], check=True)
            if hashlib.sha256(tmp.read_bytes()).hexdigest() != expected:
                raise ValueError("Source checksum mismatch")
            tmp.replace(path)
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError(name)
    labels = pd.read_csv(DATA/list(FILES)[0],sep="\t",encoding="latin1",header=None,
                         usecols=[0,1,2,4,8,9])
    labels.columns = ["trip_id","vehicle","start","label","nature","type"]
    if labels.trip_id.duplicated().any():
        raise ValueError("Duplicate event")
    labels = labels[(labels.nature=="Conflict with a lead vehicle") &
                    (labels.type=="Rear-end, striking")].copy()
    cols = ["trip_id","sync","time","speed_vehicle_composite"] + [
        f"radar_forward_{field}_{i}" for i in range(1,8) for field in FIELDS]
    traces = []
    for name, severity in zip(list(FILES)[1:],["Crash","Near-Crash"]):
        x = pd.read_csv(DATA/name,usecols=cols)
        ids = set(labels.loc[labels.label==severity,"trip_id"])
        if not ids.issubset(set(x.trip_id)):
            raise ValueError("Label and radar lookup mismatch")
        traces.append(x.loc[x.trip_id.isin(ids),cols])
    raw = pd.concat(traces)
    if raw.duplicated(["trip_id","sync"]).any():
        raise ValueError("Duplicate tick")
    return labels, raw.sort_values(["trip_id","sync"])


def radar(values, width):
    targets = []
    for i in range(0,28,4):
        ident, ft, fps, angle = values[i:i+4]
        if not all(math.isfinite(v) for v in (ident,ft,fps,angle)):
            continue
        gap = ft*.3048
        if 1 <= ident <= 255 and 0 < gap and abs(angle)<math.pi/2 and abs(gap*math.sin(angle)) <= width:
            targets.append((gap, int(ident), fps*.3048))
    return min(targets) if targets else None


def assess(track, start, width):
    history = []
    methods = dict(constant=constant_speed_ttc, corroborated=corroborated_estimator(),
                   persistent=persistent_estimator(), balanced=balanced_estimator())
    alerts = {name:False for name in methods}
    risks = []
    n = 0
    times = track.loc[track.sync==start,"time"]
    if len(times)!=1:
        return dict(radar_ticks=0,model_ticks=0,reason="missing anchor")
    t0 = times.iloc[0]
    window = track[(track.sync<start)&(track.time<t0)&(track.time>=t0-3)]
    for _, tick, timestamp, mph, *slots in window.itertuples(index=False,name=None):
        picked = radar(slots,width)
        if not picked:
            history.clear()
            for method in methods.values():
                method(dict(scenario_id="ego",time_from_onset_s=timestamp))
            continue
        n += 1
        gap, target, rate = picked
        row = dict(target_id=target,in_path="1",scenario_id="ego",gap_m=gap,
                   range_rate_mps=rate,time_from_onset_s=timestamp)
        if history and (history[-1][0]!=target or tick!=history[-1][1]+1 or
                        not 0 < timestamp-history[-1][2] <= .15):
            history.clear()
            for method in methods.values():
                method(dict(scenario_id="ego",time_from_onset_s=timestamp))
        for name, method in methods.items():
            ttc = method(row)
            alerts[name] |= ttc is not None and ttc<=TRIGGER_S
        ego = mph*.44704
        history.append((target,tick,timestamp,ego+rate,ego))
        if len(history)>=5 and all(r[4]>=0 for r in history[-5:]):
            prev = history[-5]
            span = timestamp-prev[2]
            if .35<=span<=.45:
                risks.append(contact_risk(gap,-rate,ego,(ego+rate-prev[3])/span))

    return dict(radar_ticks=n,model_ticks=len(risks),reason="scored" if risks else
                ("insufficient history or speed" if n else "no selected radar"),
                peak_score=max(risks,default=None), **alerts)


def main(download=False):
    labels, raw = inputs(download)
    OUT.mkdir(exist_ok=True,parents=True)
    tracks = raw.groupby("trip_id")
    records = []
    for width in [1.5,1.,2.]:
        for case in labels.itertuples():
            result = assess(tracks.get_group(case.trip_id),case.start,width)
            records.append(dict(event=case.trip_id,vehicle=case.vehicle,label=case.label,width=width,**result))
    df = pd.DataFrame(records)
    df.to_csv(OUT/"events.csv",index=False)
    for width, cohort in df.groupby("width"):
        scored = cohort.dropna(subset=["peak_score"])
        print(width, pd.crosstab(cohort.label,cohort.reason).to_string())
        print(scored.groupby("label")[["constant","persistent","balanced","peak_score"]].mean())
        if scored.label.nunique()==2:
            print("Event ranking AUC",roc_auc_score(scored.label=="Crash",scored.peak_score))
    (OUT/"sources.json").write_text(json.dumps(dict(base=BASE,sha256=FILES),indent=2))


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--download",action="store_true")
    main(parser.parse_args().download)
