#!/usr/bin/env bash
set -euo pipefail
HERE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../../env.sh"
INPUT="${1:-$HERE/../inputs/udp_test.input}"
INPUT="$(realpath -- "$INPUT")"
cd "$HERE"
"$PYTHON" prepare.py
exec "$PYTHON" -m hal_fuzz.harness -c "$HERE/stm32_udp_echo_server.yml" "$INPUT"
