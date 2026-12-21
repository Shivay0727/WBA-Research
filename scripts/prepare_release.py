"""Generate deployment inputs offline. This module never calls a cloud service."""
import json
import sqlite3
from pathlib import Path

import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "artifacts/deployment"


def write(name, value):
    (OUT / name).write_text(json.dumps(value, indent=2)+"\n")


def main():
    OUT.mkdir(exist_ok=True, parents=True)
    image = "REPLACE_WITH_PRIVATE_IMAGE_DIGEST"
    write("cloud-run.json", {
        "apiVersion":"serving.knative.dev/v1", "kind":"Service",
        "metadata":{"name":"wba-simulation","annotations":{"run.googleapis.com/ingress":"internal"}},
        "spec":{"template":{"metadata":{"annotations":{"autoscaling.knative.dev/maxScale":"1",
                                                       "autoscaling.knative.dev/minScale":"0"}},
            "spec":{"serviceAccountName":"REPLACE_WITH_RUNTIME_IDENTITY","timeoutSeconds":30,
                    "containers":[{"image":image,"ports":[{"containerPort":8080}],
                       "startupProbe":{"httpGet":{"path":"/health","port":8080}},
                       "resources":{"limits":{"cpu":"1","memory":"512Mi"}}}]}}}})
    write("ecs-task.json", {"family":"wba-simulation","requiresCompatibilities":["FARGATE"],
        "networkMode":"awsvpc","cpu":"256","memory":"512",
        "executionRoleArn":"REPLACE_WITH_EXECUTION_ROLE",
        "containerDefinitions":[{"name":"wba","image":image,"essential":True,
          "portMappings":[{"containerPort":8080}],
          "healthCheck":{"command":["CMD","python","-c",
            "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health',timeout=3)"],
            "interval":30,"timeout":5,"retries":3}}]})
    write("bigquery-load.json", {"configuration":{"load":{
        "sourceUris":["gs://REPLACE_WITH_PRIVATE_BUCKET/gold/scenario_scorecard.parquet"],
        "sourceFormat":"PARQUET","writeDisposition":"WRITE_EMPTY",
        "destinationTable":{"projectId":"REPLACE_WITH_PROJECT","datasetId":"wba","tableId":"scenario_scorecard"}}}})
    gold = pq.read_table(ROOT/"data/lake/gold/scenario_scorecard.parquet").to_pandas()
    with sqlite3.connect(":memory:") as db:
        gold.to_sql("scenario_scorecard",db,index=False)
        db.row_factory = sqlite3.Row
        rows = [dict(r) for r in db.execute((ROOT/"sql/bigquery_scenario_summary.sql").read_text())]
    if sum(r["scenarios"] for r in rows) != len(gold) or len(gold) != 9:
        raise ValueError("Scenario summary did not reconcile")
    write("local-sql-check.json", rows)
    print("Offline deployment templates prepared. SQL totals reconciled locally.")


if __name__ == "__main__":
    main()
