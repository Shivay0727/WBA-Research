"""Check consistency of a complete local run, including every chart point at detection."""
import json
from math import isclose

import pandas as pd

from scripts.evidence import DATA, OUT, ROOT
from scripts.ngsim_events import digest


def check(condition, message):
    if not condition:
        raise ValueError(message)


def main():
    hashes = json.loads((DATA / "events/hashes.json").read_text())
    manifest = json.loads((DATA / "later/report.json").read_text())
    check(hashes["model"] == manifest["model_sha256"] ==
          digest(ROOT / "service/collision_model.json"), "model mismatch")
    for key, row in manifest["sites"].items():
        period, site = key.split("_", 1)
        path = ("later/" if period == "later" else "") + site + ".csv"
        check(row["sha256"] == hashes[path] == digest(DATA / path), "source mismatch")
    bundle = json.loads((OUT / "review.json").read_text())
    html = (OUT / "dashboard.html").read_text()
    payload = html.split('id="payload" type="application/json">')[1].split("</script>")[0]
    check(json.loads(payload) == bundle, "dashboard payload mismatch")
    events = pd.read_parquet(DATA / "events/events.parquet")
    check(len(events) == sum(e["total"] for e in bundle["events"]), "event totals")
    cases = bundle["cases"]
    check(len(cases) == len(bundle["traces"]) == events.scenario.eq("lead_braking").sum() > 0,
          "missing cases")
    for i, c in enumerate(cases):
        pts = bundle["traces"][i]
        check(c["case_id"] == i, "case link")
        check([p[0] for p in pts] == list(range(-c["pre_ticks"], c["future_ticks"]+1)), "ticks")
        anchor = pts[c["pre_ticks"]]
        check(isclose(anchor[4], c["score"], abs_tol=1e-5), "score")
        if c["future_ticks"] == 30:
            check(isclose(min(p[1] for p in pts if p[0] > 0), c["min_gap_m"], abs_tol=1e-5),
                  "gap outcome")
        else:
            check(c["min_gap_m"] is None and c["ego_delta_mps"] is None, "censored outcome")
    print("Verified", len(cases), "traces and", len(events), "event rows")


if __name__ == "__main__":
    main()
