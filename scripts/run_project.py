"""Rebuild local evidence. Network access is opt-in."""
import argparse
import hashlib
import json
import platform
if __package__:
    from .local_runtime import stage
else:
    from local_runtime import stage
from importlib.metadata import version
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "artifacts/evidence"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--download", action="store_true", help="Refresh four public US DOT windows")
    parser.add_argument("--external", action="store_true", help="Include the public 100-Car pre-event review")
    args = parser.parse_args()
    OUT.mkdir(exist_ok=True, parents=True)
    manifest = OUT / "verification.json"
    manifest.write_text(json.dumps({"status": "incomplete"}))
    steps = ["run_system", "replay_ngsim", "ngsim_disagreements", "ngsim_signal_review",
             "ngsim_events", "evidence", "verify_evidence"]
    if args.external:
        steps.extend(["validate_100car", "acceptance_review"])
    for step in steps:
        args_for_step = []
        if args.download and step in ("replay_ngsim", "ngsim_disagreements", "validate_100car"):
            args_for_step.append("--download")
        print("Running", step, flush=True)
        stage(step, *args_for_step)
    files = [OUT / name for name in ("dashboard.html", "review.json", "decelerations.csv",
                                       "observed.csv", "followup.csv", "paired.csv")]
    files += [ROOT / name for name in ("data/ngsim/events/hashes.json",
              "data/ngsim/later/report.json", "service/collision_model.json")]
    files.append(ROOT / "data/fcw_sample/release_trials.csv")
    if args.external:
        files.extend(ROOT / "artifacts/100car" / name for name in
                     ("events.csv", "sources.json", "acceptance.json"))
    pilot = json.loads((OUT / "review.json").read_text())["pilot"]
    gates = {}
    for method in ("constant_speed", "windowed_acceleration"):
        rows = [r for r in pilot if r["method"] == method]
        timely = sum(r["result"] == "timely" for r in rows)
        clean = sum(r["result"] == "no false warning" for r in rows)
        gates[method] = dict(timely=timely, clean_controls=clean,
                             passed=timely == 4 and clean == 4)
    report = dict(status="local checks passed", pilot=gates, steps=steps, python=platform.python_version(),
                  versions={p: version(p) for p in ("numpy", "pandas", "scikit-learn",
                            "pyarrow", "fastapi", "mlflow-skinny")},
                  sha256={str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                          for p in files})
    manifest.write_text(json.dumps(report, indent=2))
    print("Verified", OUT / "dashboard.html")


if __name__ == "__main__":
    main()
