"""Exercise CAN and MDF decoding with synthetic measurements and write Parquet."""

import csv
import hashlib
import json
from pathlib import Path

import cantools
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
from asammdf import MDF, Signal

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "data" / "fcw_sample"
LAKE = ROOT / "data" / "lake"


def main():
    schema = ROOT / "schemas" / "wba_synthetic.dbc"
    digest = hashlib.sha256((SAMPLE / "telemetry.csv").read_bytes() + schema.read_bytes()).hexdigest()
    bronze = LAKE / "bronze" / digest
    bronze.mkdir(parents=True, exist_ok=True)
    message = cantools.database.load_file(schema).get_message_by_name("Longitudinal")
    with (SAMPLE / "telemetry.csv").open() as file:
        raw = list(csv.DictReader(file))
    # MF4 file represents a sequential test recording. Preserve scenario time separately.
    ticks = np.arange(len(raw), dtype=float) / 10
    frames = []
    for tick, row in zip(ticks, raw):
        values = {signal: float(row[field]) for signal, field in (
            ("EgoSpeed", "ego_speed_mps"), ("Range", "gap_m"), ("RangeRate", "range_rate_mps")
        )}
        frames.append(dict(record_time_s=tick, scenario_id=row["scenario_id"], target_id=row["target_id"],
                           scenario_time_s=float(row["time_from_onset_s"]), in_path=int(row["in_path"]),
                           frame_id=message.frame_id, payload=message.encode(values).hex()))
    can_path, mdf_path = bronze / "can.jsonl", bronze / "measurements.mf4"
    if not can_path.exists():
        can_path.write_text("".join(json.dumps(frame) + "\n" for frame in frames))
    if not mdf_path.exists():
        values = np.array([float(row["ego_speed_mps"]) for row in raw])
        with MDF(version="4.10") as recording:
            recording.append(Signal(samples=values, timestamps=ticks, name="EgoSpeed", unit="m/s"))
            recording.save(mdf_path, overwrite=False)

    decoded = []
    with MDF(mdf_path) as recording:
        channel = recording.get("EgoSpeed")
        lookup = dict(zip(np.round(channel.timestamps, 6), channel.samples))
        for line in can_path.read_text().splitlines():
            frame = json.loads(line)
            signals = message.decode(bytes.fromhex(frame.pop("payload")))
            aligned = lookup[round(frame["record_time_s"], 6)]
            if abs(aligned - signals["EgoSpeed"]) > 0.006:
                raise ValueError("MDF and CAN ego speeds disagree after alignment")
            decoded.append(dict(**frame, **signals, mdf_ego_speed_mps=float(aligned),
                                provenance="wba_synthetic_v1", source_digest=digest))
    for layer in ("silver", "gold"):
        (LAKE / layer).mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.Table.from_pylist(decoded), LAKE / "silver" / "telemetry.parquet")
    from pyarrow import csv as arrow_csv
    gold = arrow_csv.read_csv(SAMPLE / "sql_scorecard.csv")
    pq.write_table(gold, LAKE / "gold" / "scenario_scorecard.parquet")
    print(f"Decoded and aligned {len(decoded)} frames. Wrote {len(gold)} gold scenario records.")


if __name__ == "__main__":
    main()
