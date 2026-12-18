UDP emulation time
==================

Run ./run.sh from this directory. Each of the 30 rounds runs all three
variants for two measurement intervals, giving 180 samples. The variant
order rotates (ABC, BCA, CAB) and the two intervals swap order each round.
Use --rounds 4 for a shorter check. The minimum is 2 rounds.

The default ../inputs/udp_test.input contains one ARP request and one UDP
request. Use --input /path/to/file.input to choose a different input with
exactly one UDP request. All variants use the same input.

  udp       Timing starts when EthernetModel delivers the UDP frame.
  startup   Timing starts just before emulation at the configured entry
            point and includes firmware initialization and ARP.

Both intervals end when ethernetif_input returns after processing the UDP
request. The worker verifies the echo after the timer stops. It preloads
the frames and buffers transmissions and firmware output in memory.
Python garbage collection is disabled during timing.

Each sample uses a new process with a 120-second timeout. The timer
includes first-run JIT translation, HAL handlers and targeted block hooks
at entry to and return from ethernetif_input. Instruction counting is
disabled. The times describe the emulated workload on the host.

See results/MM-DD_HH-MM-SS/ for individual samples, hashes and echo
validation in details.json. The files summary.txt and summary.json show
the median, inclusive quartiles and overhead relative to the original
firmware. Overhead uses the ratio of medians. Failed runs write error.log.
