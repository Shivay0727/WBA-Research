#!/bin/sh
# Scan the exact local build. Never share the Docker socket with the scanner.
set -eu
dir=$(mktemp -d)
trap 'rm -f "$dir/image.tar"; rmdir "$dir"' EXIT
docker save --output "$dir/image.tar" wba-simulation
# The private parent stays mode 0700. Expose only this file to the scanner.
chmod 0644 "$dir/image.tar"
docker run --rm --cap-drop ALL --security-opt no-new-privileges \
  --mount "type=bind,src=$dir/image.tar,dst=/image.tar,readonly" \
  aquasec/trivy@sha256:6c905f47039ccead7e05e9c452b9a880e02d5a410d7eb6b70fa71fd9f7f54a36 \
  image --input /image.tar --scanners vuln --no-progress --format json > "$dir/report.json" || {
    rm -f "$dir/report.json"
    exit 1
  }
python3 - "$dir/report.json" <<'PY'
import json
import sys
from pathlib import Path

path = Path(sys.argv[1])
report = json.loads(path.read_text())
path.unlink()
results = report["Results"]
if not {"os-pkgs", "lang-pkgs"} <= {item.get("Class") for item in results}:
    raise SystemExit("Missing OS or language package scan")
findings = [v for item in results for v in (item.get("Vulnerabilities") or [])]
print("Trivy findings", len(findings))
for v in findings:
    print(v["Severity"], v["VulnerabilityID"], v["PkgName"], v["InstalledVersion"], v.get("FixedVersion", "no fix"))
if any(v.get("FixedVersion") or v["Severity"] in ("HIGH", "CRITICAL") for v in findings):
    raise SystemExit("Review image before release")
PY
