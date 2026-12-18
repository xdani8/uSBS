"""Correctness check only: these hooks are NOT used for timing."""
import argparse
import json
from pathlib import Path
import struct
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_PC, UC_ARM_REG_R0
from hal_fuzz import globs, harness, native

root=Path(__file__).resolve().parent
args=argparse.Namespace(config=str(root/'benchmark.yml'), native_lib=str(
    Path(harness.__file__).parent/'native/native_hooks.so'),
    ram_trace_file=None,bb_trace_file=None,mmio_trace_file=None,
    debug=False,trace_memory=False,trace_funcs=False,breakpoint=None)
globs.debug_enabled=False
uc=harness.configure_unicorn(args)
globs.uc=uc
native.load_fuzz('/dev/null')
counts={'mem_malloc':0,'mem_free':0}
def counter(name):
    def count(engine,address,size,data): counts[name]+=1
    return count
for name in counts:
    address=uc.symbols[name]&~1
    uc.hook_add(UC_HOOK_CODE,counter(name),begin=address,end=address)
end=uc.symbols['test_finished']&~1
uc.emu_start(uc.reg_read(UC_ARM_REG_PC)|1,end,count=50000000)
def read(name): return struct.unpack('<I',uc.mem_read(uc.symbols[name],4))[0]
iterations=read('benchmark_iterations')
size=read('benchmark_buffer_size')
expected=sum((r+i)&255 for r in range(iterations) for i in range(size))&0xffffffff
result=dict(return_value=uc.reg_read(UC_ARM_REG_R0),
    reached_end=uc.reg_read(UC_ARM_REG_PC)==end,
    iterations=iterations,buffer_size=size,completed=read('benchmark_completed'),
    checksum=read('benchmark_checksum'),expected_checksum=expected,
    allocation_calls=counts['mem_malloc'],free_calls=counts['mem_free'])
assert result['reached_end'] and result['return_value']==0,result
assert result['completed']==iterations,result
assert result['checksum']==expected,result
assert counts['mem_malloc']==counts['mem_free']==iterations,result
(root/'verification.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
