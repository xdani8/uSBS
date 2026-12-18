#!/usr/bin/env python3
"""Generate Ethernet/ARP/IPv4/UDP benchmark captures; no network traffic is sent."""
import argparse
from pathlib import Path
import socket
import struct

MARKER = bytes.fromhex('be ef fa ce')
CLIENT_MAC = bytes.fromhex('06 00 00 00 00 00')
SERVER_MAC = bytes.fromhex('02 00 00 00 00 00')
CLIENT_IP = socket.inet_aton('192.168.0.11')
SERVER_IP = socket.inet_aton('192.168.0.10')


def checksum(data):
    if len(data) % 2:
        data += b'\0'
    total = sum(struct.unpack('!%dH' % (len(data) // 2), data))
    while total >> 16:
        total = (total & 0xffff) + (total >> 16)
    return (~total) & 0xffff


def ethernet(destination, kind, body):
    # Pad short Ethernet frames to 60 bytes, excluding the FCS as in the captures.
    return (destination + CLIENT_MAC + struct.pack('!H', kind) + body).ljust(60, b'\0')


def arp_request():
    body = struct.pack('!HHBBH', 1, 0x0800, 6, 4, 1)
    body += CLIENT_MAC + CLIENT_IP + bytes(6) + SERVER_IP
    return ethernet(bytes([255]) * 6, 0x0806, body)


def udp_request(payload, identification):
    length = 8 + len(payload)
    udp = struct.pack('!HHHH', 49153, 7, length, 0) + payload
    pseudo = CLIENT_IP + SERVER_IP + struct.pack('!BBH', 0, 17, length)
    udp_sum = checksum(pseudo + udp) or 0xffff
    udp = udp[:6] + struct.pack('!H', udp_sum) + udp[8:]
    ip = struct.pack('!BBHHHBBH4s4s', 0x45, 0, 20 + length,
                     identification, 0, 64, 17, 0, CLIENT_IP, SERVER_IP)
    ip = ip[:10] + struct.pack('!H', checksum(ip)) + ip[12:]
    return ethernet(SERVER_MAC, 0x0800, ip + udp)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--payload', default='test benchmark usbs', help='UTF-8 payload text')
    parser.add_argument('--size', type=int, help='Payload bytes: repeat/truncate the text to this size')
    parser.add_argument('--count', type=int, default=1, help='Number of UDP requests (default: 1)')
    parser.add_argument('--output', type=Path, default=Path(__file__).resolve().parent / 'inputs' / 'udp_test', help='Output path without extension')
    args = parser.parse_args()
    payload = args.payload.encode('utf-8')
    if not payload:
        parser.error('The payload must not be empty')
    size = args.size if args.size is not None else len(payload)
    if not 1 <= size <= 1472:
        parser.error('Payload size must be between 1 and 1472 bytes (no IP fragmentation)')
    if not 1 <= args.count <= 65535:
        parser.error('Count must be between 1 and 65535')
    payload = (payload * ((size + len(payload) - 1) // len(payload)))[:size]
    if payload.startswith(b'p'):
        parser.error("The first payload byte must not be 'p': it triggers bof()")
    if MARKER in payload:
        parser.error('Payload contains the HAL-Fuzz frame delimiter')
    frames = [arp_request()] + [udp_request(payload, i) for i in range(args.count)]
    if any(MARKER in frame for frame in frames):
        parser.error('A generated frame contains the HAL-Fuzz delimiter')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    pcap = Path(str(args.output) + '.pcap')
    raw = Path(str(args.output) + '.input')
    with pcap.open('wb') as f:
        f.write(struct.pack('<IHHIIII', 0xa1b2c3d4, 2, 4, 0, 0, 65535, 1))
        for i, frame in enumerate(frames):
            f.write(struct.pack('<IIII', i // 1000, (i % 1000) * 1000, len(frame), len(frame)))
            f.write(frame)
    raw.write_bytes(b''.join(frame + MARKER for frame in frames))
    print('Client: 06:00:00:00:00:00 / 192.168.0.11:49153')
    print('Server: 02:00:00:00:00:00 / 192.168.0.10:7')
    print('Frames: 1 ARP + %d UDP; payload: %d bytes' % (args.count, len(payload)))
    print('Payload:', repr(payload))
    print('PCAP:', pcap)
    print('HAL-Fuzz input:', raw)


if __name__ == '__main__':
    main()
