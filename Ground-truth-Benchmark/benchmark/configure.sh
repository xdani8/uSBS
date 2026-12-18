#!/usr/bin/env bash
# Save the HAL-Fuzz directory for all launchers and UDP YAML includes.
set -euo pipefail

HERE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
LINK="$HERE/.hal-fuzz"

if [[ $# != 1 || -z "$1" ]]; then
    printf 'Usage: %s /path/to/hal-fuzz\n' "$0" >&2
    exit 2
fi
if [[ ! -d "$1" ]]; then
    printf 'HAL-Fuzz directory not found: %s\n' "$1" >&2
    exit 1
fi
ROOT="$(cd -- "$1" && pwd -P)"
for file in hal_fuzz/hal_fuzz/harness.py configs/hw/cortexm_memory.yml configs/hals/stm32f4_hal.yml; do
    if [[ ! -f "$ROOT/$file" ]]; then
        printf 'Missing %s. Select the HAL-Fuzz directory containing hal_fuzz/ and configs/.\n' "$ROOT/$file" >&2
        exit 1
    fi
done

if [[ -e "$LINK" && ! -L "$LINK" ]]; then
    printf 'Cannot replace %s because it is not a symbolic link.\n' "$LINK" >&2
    exit 1
fi
ln -sfnrT -- "$ROOT" "$LINK"
printf 'HAL-Fuzz configured for all benchmarks: %s\n' "$ROOT"
