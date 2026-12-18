"""Standalone instruction benchmark; no AFL fuzzing or timing measurements."""
import argparse
import hashlib
import json
import struct
from pathlib import Path

from unicorn import UC_HOOK_CODE, UcError
from unicorn.arm_const import UC_ARM_REG_PC, UC_ARM_REG_R0
from hal_fuzz import globs, harness, native
from hal_fuzz.exit import add_exit_hook


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('-c', '--config', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--start', default='benchmark_run')
    parser.add_argument('--end', default='benchmark_end')
    parser.add_argument('--limit', type=int, default=100000000)
    args = parser.parse_args()
    if args.limit <= 0:
        parser.error('--limit must be positive')
    config = Path(args.config).resolve()
    output = Path(args.output).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    result = dict(status='incomplete', instructions=0, start=args.start,
                  end=args.end, config=str(config), harness=harness.__file__,
                  firmware_sha256=hashlib.sha256((config.parent/'memtest.bin').read_bytes()).hexdigest(),
                  config_sha256=hashlib.sha256(config.read_bytes()).hexdigest(),
                  metric='UC_HOOK_CODE callbacks between start inclusive and end exclusive')

    def save(uc=None):
        output.write_text(json.dumps(result, indent=2) + '\n')

    # Also preserve an incomplete result if a HAL handler calls os._exit().
    save()
    add_exit_hook(save)
    setup = argparse.Namespace(config=str(config), native_lib=str(
        Path(harness.__file__).parent / 'native/native_hooks.so'),
        ram_trace_file=None, bb_trace_file=None, mmio_trace_file=None,
        debug=False, trace_memory=False, trace_funcs=False, breakpoint=None)
    globs.debug_enabled = False
    uc = harness.configure_unicorn(setup)
    globs.uc = uc
    start = uc.symbols[args.start] & ~1
    end = uc.symbols[args.end] & ~1
    # End must be observed by the instruction hook, not an earlier exit handler.
    if end in harness.handlers.func_hooks:
        raise ValueError('Remove the handler for the benchmark end symbol')
    active = False

    def count(engine, address, size, userdata):
        nonlocal active
        if address == end:
            result['return_value'] = engine.reg_read(UC_ARM_REG_R0)
            result['status'] = ('completed' if active and result['return_value'] == 0
                                else 'invalid_result')
            engine.emu_stop()
            return
        if address == start:
            active = True
        if active:
            result['instructions'] += 1

    uc.hook_add(UC_HOOK_CODE, count)
    native.load_fuzz('/dev/null')
    try:
        uc.emu_start(uc.reg_read(UC_ARM_REG_PC) | 1, 0, count=args.limit)
        if result['status'] == 'incomplete':
            result['status'] = 'limit_or_early_stop'
    except UcError as exc:
        result.update(status='emulation_error', error=str(exc))
    finally:
        result['final_pc'] = hex(uc.reg_read(UC_ARM_REG_PC))
        if result['status'] == 'completed':
            def read(name):
                return struct.unpack('<I', uc.mem_read(uc.symbols[name], 4))[0]
            iterations = read('benchmark_iterations')
            size = read('benchmark_buffer_size')
            completed = read('benchmark_completed')
            checksum = read('benchmark_checksum')
            expected = sum((r+i)&255 for r in range(iterations) for i in range(size)) & 0xffffffff
            result.update(iterations=iterations, buffer_size=size,
                          completed=completed, checksum=checksum, expected_checksum=expected)
            if iterations == 0 or size == 0 or completed != iterations or checksum != expected:
                result['status'] = 'invalid_result'
        save()
    print(json.dumps(result, indent=2), flush=True)
    return 0 if result['status'] == 'completed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
