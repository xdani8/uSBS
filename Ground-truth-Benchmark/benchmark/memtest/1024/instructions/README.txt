Instruction count for the 1024-byte buffer
==========================================

Run ./run.sh from this directory. The script rebuilds the original, checks
the rewritten files and runs each available variant three times. Counts
must agree across the three runs of a variant. Each run must return zero
and pass the iteration and checksum checks.

Unicorn counts instructions from benchmark_run up to, but excluding,
benchmark_end. The rewritten variants use the relocated symbols. Startup,
mem_init and print calls are outside the measured interval. The worker
limits each run to 100,000,000 instructions and 180 seconds. Reaching either
limit before the end of the workload invalidates the run.

See results/MM-DD_HH-MM/ for summary.txt, samples.csv, details.json and
build.json. Failed runs write error.txt. Use ../time/run_time.sh to
measure emulation time separately.
