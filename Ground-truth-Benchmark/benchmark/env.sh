# Source this file from a benchmark launcher before changing directories.
BENCHMARK_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
HALFUZZ_LINK="$BENCHMARK_DIR/.hal-fuzz"

# Keep the existing HALFUZZ_ROOT option in sync with the relative YAML includes.
if [[ -n "${HALFUZZ_ROOT:-}" && ! "$HALFUZZ_ROOT" -ef "$HALFUZZ_LINK" ]]; then
    "$BENCHMARK_DIR/configure.sh" "$HALFUZZ_ROOT"
fi
if [[ ! -f "$HALFUZZ_LINK/hal_fuzz/hal_fuzz/harness.py" ]]; then
    printf 'HAL-Fuzz is not configured. Run "%s/configure.sh" /path/to/hal-fuzz first.\n' "$BENCHMARK_DIR" >&2
    exit 1
fi

HALFUZZ_ROOT="$(cd -- "$HALFUZZ_LINK" && pwd -P)"
export HALFUZZ_ROOT
export PYTHONPATH="$HALFUZZ_ROOT/hal_fuzz${PYTHONPATH:+:$PYTHONPATH}"

# Prefer the virtual environment in the HAL-Fuzz directory. Containers can use Python on PATH.
PYTHON="$HALFUZZ_ROOT/halfuzz/bin/python3"
if [[ ! -x "$PYTHON" ]]; then
    PYTHON="$(command -v python3)" || {
        printf 'Python 3 not found. Activate the HAL-Fuzz Python environment first.\n' >&2
        exit 1
    }
fi
