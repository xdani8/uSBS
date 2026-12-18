Original memtest with a 1024-byte buffer
=======================================

Run ./build_and_verify.sh from this directory. Make builds memtest.elf.
The preparation script generates memtest.bin and benchmark.yml, then
records the compiler and file hashes in build.json. The verification
script checks the return value, allocator calls, completed iterations
and checksum. It writes verification.json. Only verification uses the
allocator hooks.

The workload parameters in main.c are benchmark_iterations = 100 and
benchmark_buffer_size = 1024. Rebuild all three variants together if either
value changes. Use this directory's memtest.elf for both uSBS rewrites.

Each iteration allocates a fresh buffer with mem_malloc. The firmware
writes (iteration + index) modulo 256 to each byte, then reads each value
back, checks it and updates the checksum. Volatile accesses keep the
compiler from removing these operations. The iteration ends with mem_free.
The full loop performs 100 allocations, 102,400 byte writes, 102,400 byte
reads and 100 frees, excluding allocator internals.

The emulator reads benchmark_completed and benchmark_checksum. At entry to
benchmark_end, R0 holds the result of benchmark_run.

  0  Success
  1  Allocation failed
  2  Data mismatch
  3  Invalid parameters
