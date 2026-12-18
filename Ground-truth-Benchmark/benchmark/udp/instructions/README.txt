UDP instruction count
=====================

Counting starts when EthernetModel delivers the UDP frame to the HAL
handler. It stops when ethernetif_input returns, before the caller's next
instruction. This covers the network stack, callback, response and pbuf
release. Initialization, ARP and earlier receive processing are excluded.

Run ./run.sh from this directory. The default is three runs per variant,
using the prepared ELF, binary and YAML files. Override the number of runs
with --repeats N or choose an input with --input /path/to/file.input.
The default ../inputs/udp_test.input has one ARP request followed by one
UDP request. Each input must contain exactly one UDP request.

The worker checks the echoed payload, reversed IP addresses and both UDP
ports. The firmware calls udp_connect with port 7 even when the client
uses source port 49153. The reply therefore uses port 7 at both ends.

Each run uses a separate process. The worker counts emulated instructions
with UC_HOOK_CODE and validates the echo. Counts must agree across runs
of the same variant. The Python HAL handlers run on the host and do not
contribute to the ARM instruction count. The limit is 20 million emulated
instructions including startup, with a 120-second timeout per process.

See results/MM-DD_HH-MM-SS/ for summary.txt, details.json and one JSON
file per run. Each record includes the binary and input hashes. Failed
runs write error.log. Use ../time/run.sh for timing measurements.
