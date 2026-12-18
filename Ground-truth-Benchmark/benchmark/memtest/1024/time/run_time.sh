#!/bin/bash
set -euo pipefail
HERE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../../../env.sh"
exec "$PYTHON" -u "$HERE/run_time_benchmarks.py" "$@"
