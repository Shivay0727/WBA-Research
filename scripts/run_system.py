"""Build, evaluate and track the local WBA simulation system."""

import os
import json
import subprocess
import sys
from pathlib import Path

import mlflow

ROOT = Path(__file__).resolve().parents[1]


def main():
    mlflow.set_tracking_uri((ROOT / "mlruns").as_uri())
    mlflow.set_experiment("WBA synthetic system")
    with mlflow.start_run(run_name="local-system"):
        for stage in ("run_local_pipeline", "build_telemetry_layers",
                      "train_collision_risk", "evaluate_vehicle_system"):
            subprocess.run([sys.executable, str(ROOT / "scripts" / f"{stage}.py")],
                           cwd=ROOT, check=True)
        risk = json.loads((ROOT / "artifacts/collision_risk/metrics.json").read_text())
        physical = json.loads((ROOT / "artifacts/vehicle_system/metrics.json").read_text())
        mlflow.log_params({"risk_horizon_s": risk["horizon_s"], "risk_train_sessions": 4000,
                           "policy_pairs": 250, "source": "synthetic"})
        mlflow.log_metrics({"risk_brier": risk["metrics"]["logistic"]["brier"],
                            "adaptive_contact_fraction": physical["policies"]["adaptive"]["contact"],
                            "friction_mae": physical["traction_limited_mu_mae"]})
        for name in ("collision_risk", "vehicle_system"):
            mlflow.log_artifacts(str(ROOT / "artifacts" / name), artifact_path=name)
        mlflow.log_artifact(str(ROOT / "service" / "collision_model.json"))
        subprocess.run(
            [sys.executable, "-m", "unittest", "discover", "-s", "integration_tests", "-v"],
            cwd=ROOT, env={**os.environ, "PYTHONPATH": os.pathsep.join((str(ROOT), str(ROOT / "scripts")))},
            check=True,
        )
        print("MLflow run", mlflow.active_run().info.run_id)


if __name__ == "__main__":
    main()
