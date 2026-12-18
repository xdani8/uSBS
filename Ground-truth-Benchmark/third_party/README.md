# Third-party sources

## lwIP

The [lwip/](lwip/) directory contains an unmodified copy of the upstream release.

| Item | Value |
| --- | --- |
| Upstream repository | `https://git.savannah.nongnu.org/git/lwip.git` |
| Release | `STABLE-2_2_1_RELEASE` |
| Commit | `77dcd25a72509eb83f72b033d219b1d40cd8eb95` |
| License | [COPYING](lwip/COPYING) |

The [memtest demo](../firmwares_demo/README.md) and [benchmarks](../benchmark/README.md#memtest) use the same [build rules](../memtest.mk). Each build compiles [mem.c](lwip/src/core/mem.c) with its own `lwipopts.h` and `arch/` headers. The resulting `mem.o` stays in the firmware directory, so the five builds can run in parallel.

Keep the `third_party/` directory and `memtest.mk` alongside `benchmark/` and `firmwares_demo/` when copying the project.
