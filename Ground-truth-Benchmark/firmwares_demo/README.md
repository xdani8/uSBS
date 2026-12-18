# uSBS firmware demos

Run two instrumented firmware examples in HAL-Fuzz and inspect their console output. Both demos include a ready-to-run binary. For instruction counts and timing measurements, see the [benchmarks](../benchmark/README.md).

| Demo | What you can try | Included files |
| --- | --- | --- |
| [memtest](memtest/) | Valid heap accesses and three memory errors | C source, build files, original and rewritten ELF files, and the instrumented binary |
| [UDP echo server](UDP/) | The same server with two different inputs | Instrumented binary, test inputs, and the authors' original ELF |

## Set up HAL-Fuzz

**Activate the HAL-Fuzz virtual environment before running either script.** Both scripts call `python3` directly. They use the interpreter active in your shell and run independently of the benchmark setup.

Start in the uSBS repository root and use the activation path for your environment.

```bash
cd Ground-truth-Benchmark/firmwares_demo
source /path/to/hal-fuzz/halfuzz/bin/activate
```

Activate the environment again whenever you open a new shell.

The demo configurations contain absolute paths to HAL-Fuzz. Before the first run, update the paths under `include` to match your HAL-Fuzz directory. Keep the entries starting with `./` unchanged.

| Demo configuration | Files under your HAL-Fuzz directory |
| --- | --- |
| [memtest/memtest.yml](memtest/memtest.yml) | `configs/hw/cortexm_memory.yml` |
| [UDP/stm32_udp_echo_server.yml](UDP/stm32_udp_echo_server.yml) | `configs/hw/cortexm_memory.yml` and `configs/hals/stm32f4_hal.yml` |

## Run memtest

From `firmwares_demo/memtest`, run the supplied image with the default `SCEN_CLEAN` scenario.

```bash
./memtest.sh
```

The firmware allocates a 64-byte buffer and writes to every byte. A successful run prints the following messages.

```text
[memtest] mem_init ok
[memtest] mem_malloc ok
[memtest] write in-bounds ok
[memtest] done
```

## Run the UDP echo server

The [UDP directory](UDP/) contains the instrumented `STM32469I_EVAL_stm32_udp_echo_server.bin`. The [original ELF](UDP/original/STM32469I_EVAL_stm32_udp_echo_server.elf) comes directly from the uSBS authors' `Ground-truth Benchmark/fw/udp_echo_server_bof_expl/` directory.

From `firmwares_demo/UDP`, run the supplied script with the HAL-Fuzz environment active.

```bash
./crasher.sh
```

The script runs the **same instrumented firmware** twice. It first uses the supplied error case, then the valid [UDP test input](UDP/inputs/udp_test.input). The valid request prints `NO PROB`. The ELF in `UDP/original/` is provided for reference.

### Regenerate the UDP symbol file (optional)

The demo already includes `stm32_udp_echo_server_addrs.yml`. To regenerate it, use the [matching rewritten ELF](../benchmark/udp/instrumented/udp.elf-r) from the benchmarks and the `map_hex.json` supplied with the demo. From `firmwares_demo/UDP/`, run these commands with `pyelftools` installed in your Python environment.

```bash
cp ../../benchmark/udp/instrumented/udp.elf-r STM32469I_EVAL_stm32_udp_echo_server.elf-r
python3 dump_symbols.py
```

The script also looks for functions used by other firmware images. Warnings about missing optional symbols are expected with the supplied ELF.

If you rewrite the original ELF yourself, use the `.elf-r` and `map_hex.json` from that same run and regenerate the corresponding `.bin` before running the demo.

## Choose a memtest scenario

Set the global `scenario` variable in [memtest/main.c](memtest/main.c) to one of the constants below, then rebuild the image.

```c
volatile int scenario = SCEN_CLEAN;
```

| Value | Constant | Behavior |
| --- | --- | --- |
| 0 | `SCEN_CLEAN` | Writes within the allocated buffer. |
| 1 | `SCEN_OOB` | Writes one byte past the end of the buffer. |
| 2 | `SCEN_UNDER` | Writes one byte before the start of the buffer. |
| 3 | `SCEN_UAF` | Writes to the buffer after freeing it. |
| 4 | `SCEN_REUSE` | Frees the buffer, allocates a new one and writes through the newly returned pointer. |

In the three invalid cases, the memory check is expected to stop execution before the next print statement. A successful `SCEN_REUSE` run prints `[memtest] write after new allocation ok` and returns immediately.

### Rebuild after changing the scenario

**`make` builds `memtest.elf`. The launcher loads `memtest.bin`.** After editing `scenario`, rebuild and instrument the firmware, then refresh the binary and symbol addresses together. This replaces the prepared memtest files.

Rebuilding requires Make, the GNU Arm embedded toolchain and Docker. The demo and benchmarks share the [bundled lwIP sources](../third_party/README.md). No separate download or Git submodule is required.

From `firmwares_demo/memtest/`, compile the selected scenario and copy `memtest.elf` into the `elf/` directory at the root of the uSBS repository. The `make run` command automatically mounts this directory at `/elf` inside the container.

```bash
make -B
cd ../../..  # Return to the uSBS repository root
cp Ground-truth-Benchmark/firmwares_demo/memtest/memtest.elf elf/
make run
```

Inside the container, run uSBS with memory checks enabled.

```bash
cd usbs
python2 asan.py /elf/memtest.elf
exit
```

After exiting the container, you are back at the repository root on the host. Keep the HAL-Fuzz environment active. Copy the rewritten ELF and its matching map back to the demo directory, then regenerate the binary and symbol addresses.

```bash
cp elf/memtest.elf-r usbs/map_hex.json Ground-truth-Benchmark/firmwares_demo/memtest/
cd Ground-truth-Benchmark/firmwares_demo/memtest
arm-none-eabi-objcopy -O binary memtest.elf-r memtest.bin
python3 dump_symbols.py
./memtest.sh
```
