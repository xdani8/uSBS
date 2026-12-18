Memtest with a 1024-byte buffer
==============================

Each of the 100 iterations allocates 1024 bytes, writes all 1024 bytes, reads
and verifies them, then frees the buffer. The measured interval starts at
benchmark_run and ends just before benchmark_end. It includes comparisons
and checksum calculation. Startup, mem_init and print calls are excluded.

Run these commands from this directory.

  ./original/build_and_verify.sh   Build and verify the original firmware
  ./instructions/run.sh            Count instructions for each variant
  ./time/run_time.sh               Compare emulation times

To rebuild the rewritten firmware, give original/memtest.elf to uSBS twice.
Use enable_asan = False for instrumented_checks_disabled/ and True for
instrumented/. For each rewrite, keep memtest.elf-r and its own map.json in
the corresponding directory. Generate the binary there with the command

  arm-none-eabi-objcopy -O binary memtest.elf-r memtest.bin

The benchmark launchers call prepare.py to validate each rewritten binary
and regenerate its configuration. Results are stored separately under
instructions/results/ and time/results/.
