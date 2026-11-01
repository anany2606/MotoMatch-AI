#!/bin/sh
# Runs everything: backend + consistency tests, then the real-browser test (needs: pip install -r backend/requirements-dev.txt && python -m playwright install chromium)
set -e; cd "$(dirname "$0")/backend"
python -m unittest discover -s tests -t . && python tests/e2e_browser.py
