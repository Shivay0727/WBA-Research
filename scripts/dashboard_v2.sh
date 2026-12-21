#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
if [ -x .venv/release/bin/python ]; then
    export PYTHONPATH="$PWD"
    python=.venv/release/bin/python
else
    export PYTHONPATH="$PWD/.venv/dashboard_v2:$PWD"
    python=.venv/bin/python
fi
exec "$python" -m streamlit run dashboard/app.py --global.developmentMode false --server.address 127.0.0.1 --server.port 8501 --server.headless true --browser.gatherUsageStats false --server.fileWatcherType none --theme.base light --theme.primaryColor '#00796d'
