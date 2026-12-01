#!/usr/bin/env sh
# PeakCut setup for Mac and Linux: run once on a new computer (sh setup.sh in this folder).
# Makes a private Python environment in .venv, installs requirements.txt, then downloads everything else
# (speech model, 3D models, voices, movements, sounds, music, background sounds, CMU movements: about 5 GB downloaded and 6 GB
# kept, the first time). Safe to run again.
set -e
cd "$(dirname "$0")"
PY=$(command -v python3 || command -v python) || { echo "Install Python 3.10 or newer first: https://www.python.org/downloads/"; exit 1; }
[ -x .venv/bin/python ] || "$PY" -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m studio.fetch_assets
echo "Setup finished. Start PeakCut with: sh start.sh"
