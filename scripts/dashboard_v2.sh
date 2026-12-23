#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
if [ -x .venv/release/bin/python ]; then
    project_path="$PWD"
    python=.venv/release/bin/python
else
    project_path="$PWD/.venv/dashboard_v2:$PWD"
    python=.venv/bin/python
fi
home=$(/usr/bin/mktemp -d /tmp/wba-dashboard.XXXXXXXX)
trap 'rmdir "$home" 2>/dev/null || /bin/rm -rf -- "$home"' EXIT
run_isolated() {
    /usr/bin/env -i HOME="$home" TMPDIR="$home" PATH=/usr/bin:/bin LANG=C PYTHONUTF8=1 PYTHONNOUSERSITE=1 PYTHONPATH="$project_path" "$python" "$@"
}
run_isolated scripts/check_pillow.py
run_isolated -m streamlit run dashboard/app.py --global.developmentMode false --server.address 127.0.0.1 --server.port 8501 --server.headless true --browser.gatherUsageStats false --server.fileWatcherType none --theme.base light --theme.primaryColor '#00796d'
