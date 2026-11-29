#!/usr/bin/env sh
# Starts PeakCut on Mac and Linux (sh start.sh in this folder), then open http://127.0.0.1:8765
# Run setup.sh once first. Press Ctrl+C to stop PeakCut.
cd "$(dirname "$0")"
[ -x .venv/bin/python ] || { echo "PeakCut is not set up yet: run sh setup.sh first."; exit 1; }
echo "Starting PeakCut at http://127.0.0.1:8765 ..."
exec .venv/bin/python -m studio.server
