"""Build, evaluate and track the local WBA simulation system."""

import json
if __package__:
    from .local_runtime import stage as run_stage, test_suite
else:
    from local_runtime import stage as run_stage, test_suite
from pathlib import Path

import mlflow

ROOT = Path(__file__).resolve().parents[1]


def main():
    mlflow.set_tracking_uri((ROOT / "mlruns").as_uri())
    mlflow.set_experiment("WBA synthetic system")
    with mlflow.start_run(run_name="local-system"):
        for stage in ("run_local_pipeline", "build_telemetry_layers",
                      "train_collision_risk", "evaluate_vehicle_system"):
            run_stage(stage)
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
        test_suite("integration_tests")
        print("MLflow run", mlflow.active_run().info.run_id)


if __name__ == "__main__":
    main()
