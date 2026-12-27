#!/usr/bin/env bash
# Runs everything in a GitHub Codespace: unpack, pipeline, checks, bad inputs, query page.
#   bash scripts/online.sh            uses the zip in the project folder
#   bash scripts/online.sh file.zip   uses this zip
set -euo pipefail
cd "$(dirname "$0")/.."

zip="${1:-$(find . -maxdepth 1 -name '*.zip' | head -n 1)}"
if [ ! -f "$zip" ]; then
  echo "No data zip found. Drag it into the file list on the left, wait for it to finish, then run this again."
  exit 1
fi
command -v uv >/dev/null || python3 -m pip install --quiet uv
# The editor may be setting up Python in the background. Separate folders keep the two from
# waiting on each other.
export UV_CACHE_DIR=/tmp/clinical-uv-cache UV_PROJECT_ENVIRONMENT=/tmp/clinical-venv UV_LINK_MODE=copy

echo "Unpacking the data"
rm -rf data
python3 -m zipfile -e "$zip" data
patients="$(find data -name patients.csv -not -path '*__MACOSX*' | head -n 1)"
if [ -z "$patients" ]; then
  echo "That zip has no patients.csv. Check that it finished uploading."
  exit 1
fi
folder="$(dirname "$patients")"

echo; echo "Running the pipeline, one to three minutes"
time uv run clinical run --data "$folder" --out out
echo; uv run clinical answer --out out
echo; echo "Recounting from the raw files"
uv run python scripts/verify_answer.py --data "$folder" --out out
echo; echo "Looking for leaks"
uv run python scripts/leak_scan.py --data "$folder" --out out
echo; echo "Trying bad inputs"
uv run clinical attack --out out
echo; echo "Opening the query page. Press Ctrl+C to stop."
uv run clinical serve --out out
