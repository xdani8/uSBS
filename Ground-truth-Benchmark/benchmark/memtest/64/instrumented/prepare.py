"""Validate supplied uSBS firmware and generate its benchmark configuration."""
from pathlib import Path
import hashlib
import json
import subprocess
import yaml
from elftools.elf.elffile import ELFFile

root=Path(__file__).resolve().parent
original=root.parent/'original'
mapping=json.loads((root/'map.json').read_text())
blob=(root/'memtest.bin').read_bytes()
baseline=(original/'memtest.bin').read_bytes()
if blob[:len(baseline)] != baseline:
    raise ValueError('The rewritten firmware does not match the original binary')
symbols={}
for line in subprocess.check_output(['arm-none-eabi-nm','--defined-only',str(root/'memtest.elf-r')],text=True).splitlines():
    fields=line.split()
    if len(fields)==3:
        symbols[fields[2]]=int(fields[0],16)
with (root/'memtest.elf-r').open('rb') as f:
    elf=ELFFile(f)
    section=elf.get_section_by_name('.newtext')
    newbase=section['sh_addr']
    offset=newbase-0x08000000
    if section.data()!=blob[offset:offset+section.data_size]:
        raise ValueError('The binary does not match the ELF .newtext section')
def relocated(name):
    return newbase+mapping[str(symbols[name]&~1)]
config=dict(architecture='ARMCortexM', entry_point=relocated('Reset_Handler')|1,
    initial_sp=symbols['_estack'], use_nvic=False, use_timers=False,
    symbols={relocated(n):n+'_new' for n in ['main','test_finished','iprintf','benchmark_run','benchmark_end']},
    memory_map=dict(
        ivt=dict(base_addr=0,file='memtest.bin',permissions='r-x',size=0x200000),
        rom=dict(base_addr=0x08000000,file='memtest.bin',permissions='r-x',size=0x200000),
        ram=dict(base_addr=0x20000000,permissions='rw-',size=0x50000),
        shadow=dict(base_addr=0x20050000,permissions='rw-',size=0x50000)),
    handlers={'iprintf_new':{'handler':'hal_fuzz.handlers.generic.stdio.printf'}})
for name in ['benchmark_iterations','benchmark_buffer_size','benchmark_completed','benchmark_checksum']:
    config['symbols'][symbols[name]]=name
(root/'benchmark.yml').write_text(yaml.safe_dump(config,sort_keys=False))
(root/'build.json').write_text(json.dumps(dict(
    sha256={n:hashlib.sha256((root/n).read_bytes()).hexdigest() for n in ['memtest.elf-r','memtest.bin','map.json']},
    original_bin_sha256=hashlib.sha256(baseline).hexdigest(),
    relocated_symbols={n:hex(relocated(n)) for n in ['main','Reset_Handler','test_finished','iprintf']}
),indent=2)+'\n')
