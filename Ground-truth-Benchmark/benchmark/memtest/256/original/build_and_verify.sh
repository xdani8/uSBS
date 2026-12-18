#!/bin/bash
set -euo pipefail
HERE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../../../env.sh"
"$PYTHON" "$HERE/prepare.py"
timeout 30s "$PYTHON" -u "$HERE/verify.py"
