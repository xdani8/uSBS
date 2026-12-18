# uSBS benchmarks

Compare instruction counts and emulation times in HAL-Fuzz and Unicorn for [memtest](memtest/) and the [UDP echo server](udp/). Each workload runs on three firmware variants.

| Directory | Firmware | uSBS setting |
| --- | --- | --- |
| `original/` | Original firmware used as the baseline | — |
| `instrumented_checks_disabled/` | Rewritten firmware with memory checks disabled | `enable_asan = False` |
| `instrumented/` | Rewritten firmware with memory checks enabled | `enable_asan = True` |

## Requirements

- Bash and GNU coreutils. The scripts have been tested on Linux.
- A working HAL-Fuzz installation with `hal_fuzz/hal_fuzz/native/native_hooks.so` built under the HAL-Fuzz directory.
- Python 3 with HAL-Fuzz's dependencies, including Unicorn, plus PyYAML, pyelftools and dpkt. Memtest uses Python 3.9 or later for `zoneinfo`.
- Make, `arm-none-eabi-gcc` and ARM binutils for memtest. The instruction benchmark rebuilds the original firmware automatically.

## Configure HAL-Fuzz once

Start in the uSBS repository root. Point [configure.sh](configure.sh) to the **HAL-Fuzz directory** containing `hal_fuzz/` and `configs/`. The virtual environment can live elsewhere.

```bash
cd Ground-truth-Benchmark/benchmark
./configure.sh "/path/to/hal-fuzz"
```

The script accepts absolute or relative paths. It saves a local `.hal-fuzz` symbolic link shared by every launcher and UDP configuration file. Git ignores the link. If you move uSBS or HAL-Fuzz and the link breaks, run `./configure.sh` again with the correct path.

Run the remaining examples from `Ground-truth-Benchmark/benchmark/`.

## How the launchers choose Python

Every launcher loads [env.sh](env.sh) automatically and adds the configured HAL-Fuzz package directory to `PYTHONPATH`.

1. The launcher first checks for an executable `<HAL-Fuzz directory>/halfuzz/bin/python3`. **This interpreter takes precedence even if another virtual environment is active.**
2. Otherwise, it uses the first `python3` on `PATH`. Activating a virtual environment puts its interpreter first.

| Your setup | What to do before running a benchmark |
| --- | --- |
| A virtual environment named `halfuzz` inside the HAL-Fuzz directory | Run the benchmark directly. The launcher finds the interpreter automatically. |
| A different virtual environment and no local `halfuzz/bin/python3` | Activate your environment once in each new shell. |
| System Python or a container without a virtual environment | Run the benchmark directly if the required packages are available to `python3` on `PATH`. |

For example, if your virtual environment is named `myenv` inside the HAL-Fuzz directory, activate it through the saved link and run a short UDP test.

```bash
source .hal-fuzz/myenv/bin/activate
./udp/instructions/run.sh
```

If the environment lives elsewhere, use its own `bin/activate` path. The saved HAL-Fuzz path persists across shell sessions.

### Check which Python is in use

To diagnose import errors, print the selected Python executable and the loaded HAL-Fuzz harness. The parentheses keep the environment changes local to this check.

```bash
(
  source ./env.sh
  echo "$PYTHON"
  "$PYTHON" -c 'from hal_fuzz import harness; print(harness.__file__)'
)
```

> **Changing the HAL-Fuzz directory**
>
> Setting `HALFUZZ_ROOT` when launching a benchmark also updates the saved link for future runs. If an old setting overrides your choice, run `unset HALFUZZ_ROOT` and rerun `./configure.sh` with the desired path.

## Run the benchmarks

### Memtest

All four buffer sizes use the [lwIP sources bundled with the demo](../third_party/README.md). Each build compiles its own `mem.o` in the corresponding `original/` directory.

Each of the 100 iterations allocates a buffer, writes and verifies each byte, then frees the buffer. Measurement starts at `benchmark_run` and stops before `benchmark_end`, excluding initialization and print calls.

Use `16`, `64`, `256` or `1024` in the path to select the buffer size in bytes.

```bash
# Count instructions for all three variants
./memtest/16/instructions/run.sh

# Measure emulation time for all three variants
./memtest/16/time/run_time.sh
```

To rebuild and verify only the original firmware, run `./memtest/16/original/build_and_verify.sh`. If the original binary changes, regenerate both rewrites from the same ELF before comparing them. See the [memtest build instructions](memtest/16/README.txt).

### UDP echo server

The default [test input](udp/inputs/udp_test.input) contains one ARP request followed by one UDP request. The benchmark checks the echoed payload, addresses and ports.

```bash
# Count instructions from UDP delivery through the reply and buffer release
./udp/instructions/run.sh

# Include firmware startup and ARP in the count
./udp/instructions_with_startup/run.sh

# Measure emulation time for both intervals
./udp/time/run.sh
```

## Read the results

Each launcher creates a timestamped directory under its own `results/` folder. Start with **`summary.txt`** for the comparison and open `details.json` for individual runs. The summary tables express overhead relative to the original firmware.

| Measurement | Default | Short run |
| --- | --- | --- |
| Memtest instruction count | 3 runs per variant | Fixed at 3 runs |
| UDP instruction count | 3 runs per variant and selected interval | Add `--repeats 1` |
| Memtest timing | 30 rounds × 3 variants = 90 samples | Add `--rounds 4` |
| UDP timing | 30 rounds × 3 variants × 2 intervals = 180 samples | Add `--rounds 4` |

Timing runs use a fresh process for each sample with instruction counting disabled. The reports show the median and quartiles in milliseconds. These times describe emulation on the host. Keep the host and emulator settings consistent when comparing runs.

The `results/` rule in [`.gitignore`](.gitignore) excludes new files in every benchmark `results/` directory from a normal `git add`. Files that Git already tracks remain tracked. Check the metadata for local paths before sharing results separately.

## STMicroelectronics firmware license

The [original benchmark README](https://github.com/pwnforce/uSBS/blob/9f2904b70de3d1d4ccb08353c40b2f827907ea5d/Ground-truth%20Benchmark/README.md#license) includes the following notice for firmware developed by STMicroelectronics.

> Regarding the license of the collected firmware, the ones developed by STMicroelectronics can be redistributed as a benchmark. However, they must be used and executed solely and exclusively on or in combination with a microcontroller or a microprocessor device manufactured by or for STMicroelectronics.
