"""Regenerate all approved synthetic experiments and run regression checks."""

from pathlib import Path
import os
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    experiments = (
        ("generate_fcw_sample",),
        ("score_fcw_sample",),
        ("compare_fcw_baselines",),
        ("validate_fcw_baselines",),
        ("validate_fcw_baselines", "--safeguards"),
        ("evaluate_fcw_holdout",),
        ("benchmark_acceleration",),
        ("release_trials",),
        ("diagnose_fcw_coverage",),
        ("evaluate_fcw_delivery",),
        ("evaluate_fcw_jitter",),
        ("run_fcw_sql",),
        ("run_fcw_sql", "events"),
        ("evaluate_fcw_event_mining",),
        ("compare_fcw_event_detectors",),
    )
    for name, *arguments in experiments:
        print(f"Running {name} {' '.join(arguments)}", flush=True)
        subprocess.run(
            [sys.executable, str(ROOT / "scripts" / f"{name}.py"), *arguments],
            cwd=ROOT, check=True,
        )
    subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
        cwd=ROOT, env={**os.environ, "PYTHONPATH": str(ROOT / "scripts")}, check=True,
    )


if __name__ == "__main__":
    main()
