#!/usr/bin/env bash
set -euo pipefail

usage() {
  printf '%s\n' 'Usage: scripts/dev.sh [--full]' \
    'Run tests and generate an offline mock replay. Use --full for the recommended profile.'
}

case "$#:${1:-}" in
  0:) profile=smoke ;;
  1:--full) profile=recommended ;;
  1:-h|1:--help) usage; exit 0 ;;
  *) usage >&2; exit 2 ;;
esac

cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."

python="$PWD/.venv/bin/python"
deps_ready=".venv/.aligngen-dev-ready"
if [[ ! -x "$python" ]]; then
  "${PYTHON_BIN:-python3.12}" -m venv .venv
  rm -f "$deps_ready"
fi

if [[ ! -f "$deps_ready" || requirements-lock.txt -nt "$deps_ready" || pyproject.toml -nt "$deps_ready" ]]; then
  "$python" -m pip install -r requirements-lock.txt
  "$python" -m pip install -e . --no-deps
  touch "$deps_ready"
fi

export ALIGNGEN_ALLOW_PAID=false
export MPLCONFIGDIR="${MPLCONFIGDIR:-$PWD/.venv/matplotlib}"

"$python" -m pytest -q
"$python" -m aligngen oracle --config "configs/$profile.json" --out runs/oracle
run_dir=$("$python" -m aligngen run --config "configs/$profile.json" --provider mock)
run_id=${run_dir##*/}
"$python" -m aligngen analyze --run-id "$run_id"
"$python" -m aligngen export-replay --run-id "$run_id" --out replay/data

printf '\nAnalysis  %s/analysis\nReplay    %s/replay/index.html\n' "$run_dir" "$PWD"
