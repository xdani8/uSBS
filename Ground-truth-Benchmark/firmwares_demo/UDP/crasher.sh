#!/bin/bash

BINARY=./stm32_udp_echo_server.yml
INPUTS=./inputs
OUTPUTS=./test/output/
HARNESS="python3 -m hal_fuzz.harness -c $BINARY"

echo "----- TEST CRASH INPUT -----"
sleep 1s
$HARNESS $INPUTS/UDP_Echo_Server_Client_crasher.input
echo "----- TEST CORRECT INPUT -----"
sleep 1s
$HARNESS $INPUTS/udp_test.input
