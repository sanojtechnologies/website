#!/bin/sh
# Run the Python test suites. Each suite is measured on its own and must reach 100%
# line and branch coverage of tools/*.py. Nothing is written inside the repo.
#   PYTHON=/path/to/python tests/python/run.sh
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "$HERE/../.." && pwd)
PY=${PYTHON:-python3}
TMP=$(mktemp -d "${TMPDIR:-/tmp}/pytests.XXXXXX") || exit 1
trap 'rm -rf "$TMP"' EXIT INT TERM
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$HERE${PYTHONPATH:+:$PYTHONPATH}"
cd "$REPO" || exit 1
RC="$REPO/.coveragerc"
status=0

for suite in unit integration; do
  echo "== $suite =="
  export COVERAGE_FILE="$TMP/$suite/.coverage"
  mkdir -p "$TMP/$suite"
  "$PY" -m coverage erase --rcfile="$RC"
  "$PY" -m coverage run --rcfile="$RC" -m unittest discover -s "$HERE/$suite" -t "$HERE" || status=1
  "$PY" -m coverage combine --rcfile="$RC" --quiet || status=1
  "$PY" -m coverage report --rcfile="$RC" || status=1
done

if [ "$status" -eq 0 ]; then echo "OK: both suites pass with 100% coverage"; else echo "FAILED"; fi
exit "$status"
