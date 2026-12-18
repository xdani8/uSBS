"""Time benchmark_run up to benchmark_end in a fresh emulator, without instruction hooks."""
import argparse
import contextlib
import gc
import hashlib
import io
import json
import time
import struct
from pathlib import Path

from unicorn.arm_const import UC_ARM_REG_PC, UC_ARM_REG_R0
from hal_fuzz import globs, harness, native
from hal_fuzz.exit import add_exit_hook


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('-c', '--config', required=True)
    p.add_argument('--output', required=True)
    p.add_argument('--start', default='benchmark_run')
    p.add_argument('--end', default='benchmark_end')
    args = p.parse_args()
    config, output = Path(args.config).resolve(), Path(args.output).resolve()
    result = dict(status='incomplete', start=args.start, end=args.end,
                  config=str(config), harness=harness.__file__,
                  metric='perf_counter_ns around emu_start(start, end)',
                  translation_cache='fresh process; no workload warmup',
                  stdout='HAL output buffered in memory during timed region',
                  instruction_counting=False,
                  sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                          for p in (config, config.parent/'memtest.bin')})
    def save(uc=None):
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(result, indent=2)+'\n')
    save()
    add_exit_hook(save)
    globs.debug_enabled = False
    setup = argparse.Namespace(config=str(config), native_lib=str(
        Path(harness.__file__).parent/'native/native_hooks.so'),
        ram_trace_file=None, bb_trace_file=None, mmio_trace_file=None,
        debug=False, trace_memory=False, trace_funcs=False, breakpoint=None)
    captured = io.StringIO()
    try:
        uc = harness.configure_unicorn(setup)
        globs.uc = uc
        start, end = (uc.symbols[n] & ~1 for n in (args.start, args.end))
        if start in harness.handlers.func_hooks or end in harness.handlers.func_hooks:
            raise ValueError('Start/end symbols must not have HAL handlers')
        native.load_fuzz('/dev/null')
        # Execute startup outside the measurement. No per-instruction hook/count.
        uc.emu_start(uc.reg_read(UC_ARM_REG_PC) | 1, start, count=0)
        if uc.reg_read(UC_ARM_REG_PC) != start:
            raise RuntimeError('Startup did not reach the requested start')
        gc.collect()
        enabled = gc.isenabled()
        gc.disable()
        try:
            with contextlib.redirect_stdout(captured):
                t0 = time.perf_counter_ns()
                uc.emu_start(start | 1, end, count=0)
                elapsed = time.perf_counter_ns() - t0
        finally:
            if enabled:
                gc.enable()
        result.update(elapsed_ns=elapsed, final_pc=hex(uc.reg_read(UC_ARM_REG_PC)),
                      return_value=uc.reg_read(UC_ARM_REG_R0))
        result['status'] = ('completed' if uc.reg_read(UC_ARM_REG_PC) == end
                            and result['return_value'] == 0 else 'invalid_result')
        # Read and validate results AFTER stopping the timer.
        if result['status'] == 'completed':
            def read(name):
                return struct.unpack('<I', uc.mem_read(uc.symbols[name], 4))[0]
            iterations = read('benchmark_iterations')
            size = read('benchmark_buffer_size')
            completed = read('benchmark_completed')
            checksum = read('benchmark_checksum')
            expected = sum((r+i)&255 for r in range(iterations) for i in range(size)) & 0xffffffff
            result.update(iterations=iterations, buffer_size=size, completed=completed,
                          checksum=checksum, expected_checksum=expected)
            if iterations == 0 or size == 0 or completed != iterations or checksum != expected:
                result['status'] = 'invalid_result'
    except Exception as exc:
        result.update(status='error', error=repr(exc))
    finally:
        result['firmware_output'] = captured.getvalue()
        save()
    print(captured.getvalue(), end='')
    print(json.dumps(result, indent=2), flush=True)
    return 0 if result['status'] == 'completed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
