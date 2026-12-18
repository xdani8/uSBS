"""Build the uninstrumented firmware and regenerate its benchmark configuration."""
import hashlib
import json
from pathlib import Path
import subprocess
import yaml

root = Path(__file__).resolve().parent
subprocess.run(['make', '-B', '-C', str(root)], check=True)
subprocess.run(['arm-none-eabi-objcopy', '-O', 'binary', str(root/'memtest.elf'), str(root/'memtest.bin')], check=True)
symbols = {}
for line in subprocess.check_output(['arm-none-eabi-nm', '--defined-only', str(root/'memtest.elf')], text=True).splitlines():
    fields = line.split()
    if len(fields) == 3:
        addr, kind, name = fields
        symbols[name] = int(addr, 16)
config = dict(architecture='ARMCortexM', entry_point=symbols['Reset_Handler']|1,
              initial_sp=symbols['_estack'], use_nvic=False, use_timers=False,
              symbols={symbols[n]: n for n in ['main','test_finished','iprintf','benchmark_run','benchmark_end','benchmark_iterations','benchmark_buffer_size','benchmark_completed','benchmark_checksum','mem_malloc','mem_free']},
              memory_map=dict(
                  ivt=dict(base_addr=0, file='memtest.bin', permissions='r-x', size=0x80000),
                  rom=dict(base_addr=0x08000000, file='memtest.bin', permissions='r-x', size=0x80000),
                  ram=dict(base_addr=0x20000000, permissions='rw-', size=0x14000)),
              handlers={'iprintf': {'handler':'hal_fuzz.handlers.generic.stdio.printf'}})
(root/'benchmark.yml').write_text(yaml.safe_dump(config, sort_keys=False))
(root/'build.json').write_text(json.dumps(dict(
    compiler=subprocess.check_output(['arm-none-eabi-gcc','--version'],text=True).splitlines()[0],
    sha256={n:hashlib.sha256((root/n).read_bytes()).hexdigest() for n in ['main.c','memtest.elf','memtest.bin']}
),indent=2)+'\n')
