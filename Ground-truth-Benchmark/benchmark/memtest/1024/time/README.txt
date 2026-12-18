Emulation time for the 1024-byte buffer
=======================================

Run ./run_time.sh from this directory with all three variants prepared.
Timing starts at benchmark_run and stops before benchmark_end, using the
relocated symbols in both rewrites. The interval includes allocation,
writes, reads, comparisons, checksum calculation and free. It excludes
startup, mem_init and print calls. The worker verifies the return value,
completed iterations and checksum after the timer stops.

Each of the 30 rounds runs all three variants in a rotating order
(ABC, BCA, CAB). Each of the 90 samples uses a new process and emulator.
Use ./run_time.sh --rounds 4 for a shorter check. The minimum is 4 rounds.

The timer uses perf_counter_ns around emu_start. It includes the cost of
that call and first-run JIT translation. Python garbage collection is
disabled during measurement. Instruction and tick counting are disabled.
Each process has a 30-second timeout. Failed runs stop the comparison.

Results go to results/MM-DD_HH-MM/ in the Europe/Rome time zone. Runs
started in the same minute get suffixes such as _02. The output includes
summary.txt, samples.csv, details.json and metadata.json. The script writes
error.txt on failure. All samples contribute to the median and inclusive
quartiles. The report uses unrounded medians to calculate overhead.

  Overhead (%) = (variant median / baseline median - 1) x 100

The table uses the original firmware as its baseline. The report also
compares checks enabled against checks disabled. The times describe this
workload on HAL-Fuzz and Unicorn. Hardware performance may differ.
