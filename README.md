# uSBS: Heapped

*Static Binary Sanitization of Bare-Metal Embedded Devices*

This fork extends [the original μSBS project](https://github.com/pwnforce/uSBS) with **heap memory checks for lwIP**. It also preserves the original **stack frame checks** that detect attempts to overwrite saved return addresses. It rewrites ARM Thumb firmware directly from an ELF file, without requiring source code. The instrumented firmware can detect out-of-bounds accesses and use-after-free errors at runtime.

## What's new

- uSBS tracks heap allocations and deallocations through lwIP's `mem_malloc` and `mem_free` functions.
- Instrumented loads and stores check shadow memory to detect accesses to the guard regions around each buffer or to freed memory. A new allocation marks the reused bytes as accessible again.
- The rewriter checks that generated instructions appear at the offsets recorded in the address map.
- Memory checks are enabled by default. To measure the cost of rewriting alone, set `rewriter.context.enable_asan` to `False` in [asan.py](usbs/asan.py) before running uSBS.

## Instrument a firmware image

You need **Docker** and **Make**. The Docker image includes Python 2 and the uSBS dependencies.

From the repository root, copy your firmware into `elf/` and start the container.

```bash
mkdir -p elf
make run
```

`make run` builds the image, opens a shell in the container and mounts the local `elf/` directory at `/elf`. Inside the container, run the following commands.

```bash
cd usbs
python2 asan.py /elf/file.elf
exit
```

When instrumentation finishes, the rewritten firmware is available on the host as **`elf/file.elf-r`**. The original ELF stays unchanged. Each run replaces `usbs/map.json` and `usbs/map_hex.json`, so save the matching maps before processing the next image.

## Limitations

- **Allocator support** depends on the lwIP functions `mem_malloc` and `mem_free`. Keep both symbols in the ELF. Other allocators require changes to the instrumentation.
- **Address reuse** can hide a use-after-free. Shadow memory tracks which bytes are accessible. Once a new allocation reuses an address, the checks cannot distinguish a stale pointer from the new pointer to those bytes.
- **Stack checks** protect saved return addresses in instrumented stack frames. An overflow from one local variable into another can go undetected.
- **Memory layout** is configured in [context.py](usbs/context.py). By default, uSBS monitors 320 KiB of RAM starting at `0x20000000` and uses one shadow byte per monitored byte starting at `0x20050000`. Make sure the shadow region is writable and reserved for uSBS. The rewritten code starts at `0x08100000`. Check these ranges against the target's memory map before using another firmware image.

## Run the demos and benchmarks

The examples in [Ground-truth-Benchmark](Ground-truth-Benchmark/) use [HAL-Fuzz](https://github.com/ucsb-seclab/hal-fuzz) to emulate the firmware. Install HAL-Fuzz separately and follow the setup instructions for the task you want to run.

| Guide | What you can do |
| --- | --- |
| [Firmware demos](Ground-truth-Benchmark/firmwares_demo/README.md) | Try five memtest scenarios or run the UDP echo server with the two supplied inputs. |
| [Benchmarks](Ground-truth-Benchmark/benchmark/README.md) | Compare instruction counts and emulation times for the original firmware and two rewritten versions, one with checks disabled and one with checks enabled. |

## Original work

Majid Salehi, Danny Hughes and Bruno Crispo. [μSBS: Static Binary Sanitization of Bare-metal Embedded Devices for Fault Observability](https://www.usenix.org/conference/raid2020/presentation/salehi). RAID 2020.
