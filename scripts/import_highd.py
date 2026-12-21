"""Convert a locally authorized highD recording into derived FCW replay inputs."""

import argparse
import hashlib
from pathlib import Path

import numpy as np
import pandas as pd


def convert(tracks, meta, recording):
    if len(meta) != 1 or meta.iloc[0]["frameRate"] <= 0:
        raise ValueError("Expected one recording metadata row with a positive frame rate")
    if tracks.duplicated(["frame", "id"]).any():
        raise ValueError("Duplicate vehicle observation within frame")
    lead = tracks[["frame", "id", "laneId", "xVelocity"]].rename(columns={
        "id": "precedingId", "laneId": "lead_lane", "xVelocity": "lead_velocity",
    })
    pairs = tracks.merge(lead, on=["frame", "precedingId"], how="left", validate="many_to_one")
    direction = np.sign(pairs.groupby("id")["xVelocity"].transform("median"))
    associated = (pairs["precedingId"] > 0) & pairs["lead_lane"].eq(pairs["laneId"])
    valid = associated & (direction != 0) & (pairs["dhw"] > 0)
    return pd.DataFrame({
        "recording_id": recording, "ego_id": pairs["id"], "frame": pairs["frame"],
        "recording_time_s": (pairs["frame"] - tracks["frame"].min()) / meta.iloc[0]["frameRate"],
        "target_id": pairs["precedingId"].where(valid).astype("Int64"),
        "in_path": valid, "ego_speed_mps": pairs["xVelocity"].abs(),
        "gap_m": pairs["dhw"].where(valid),
        "range_rate_mps": ((pairs["lead_velocity"] - pairs["xVelocity"]) * direction).where(valid),
        "signal_source": "offline_trajectory_derived",
    })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tracks", type=Path)
    parser.add_argument("recording_meta", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    meta = pd.read_csv(args.recording_meta)
    tracks = pd.read_csv(args.tracks, usecols=["frame", "id", "precedingId", "laneId", "dhw", "xVelocity"])
    result = convert(tracks, meta, str(meta.iloc[0]["id"]))
    result["source_sha256"] = hashlib.sha256(args.tracks.read_bytes()).hexdigest()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    result.to_parquet(args.output, index=False)


if __name__ == "__main__":
    main()
