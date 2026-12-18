#!/bin/bash

BINARY=./memtest.yml
INPUTS=/dev/null
OUTPUTS=./test/output/
HARNESS="python3 -m hal_fuzz.harness  -c $BINARY"
$HARNESS $INPUTS
