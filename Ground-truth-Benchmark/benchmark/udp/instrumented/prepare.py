#!/usr/bin/env python3
"""Generate symbols and BIN from the ELF supplied in this directory."""
import json
from pathlib import Path
import subprocess
import yaml
from elftools.elf.elffile import ELFFile


def main():
    root = Path(__file__).resolve().parent
    rewritten = root.name != 'original'
    path = root / ('udp.elf-r' if rewritten else 'udp.elf')
    if not path.is_file():
        raise SystemExit('Missing firmware file ' + str(path))
    with path.open('rb') as f:
        elf = ELFFile(f)
        tab = elf.get_section_by_name('.symtab')
        if tab is None:
            raise SystemExit('The ELF file must contain a .symtab symbol table')
        symbols = [(s.name, int(s['st_value']), s['st_info']['type']) for s in tab.iter_symbols()
                   if s.name and not s.name.startswith('$') and s['st_value']]
        entry = int(elf.header['e_entry']) | 1
        section = elf.get_section_by_name('.newtext')
        newbase = int(section['sh_addr']) if section else None
    byname = {n: a for n, a, t in symbols}
    result = {a | 1 if t == 'STT_FUNC' else a: n for n, a, t in symbols}
    if rewritten:
        if newbase is None:
            raise SystemExit('The ELF file has no .newtext section')
        maps = [p for p in (root / 'map.json', root / 'map_hex.json') if p.is_file()]
        if len(maps) != 1:
            raise SystemExit('Supply exactly one map from this rewrite (map.json or map_hex.json)')
        raw = json.loads(maps[0].read_text())
        mapping = {int(k, 16) if k.startswith('0x') else int(k): int(v, 0) if isinstance(v, str) else int(v)
                   for k, v in raw.items()}
        reset = byname.get('Reset_Handler', byname.get('_start'))
        if reset is None or (reset & ~1) not in mapping:
            raise SystemExit('No mapping for the reset entry point (Reset_Handler or _start)')
        entry = (newbase + mapping[reset & ~1]) | 1
        for name, address, kind in symbols:
            if kind == 'STT_FUNC' and (address & ~1) in mapping:
                result[(newbase + mapping[address & ~1]) | 1] = name + '_new'
    config = dict(architecture='ARMCortexM', base_address=0x08000000,
                  entry_point=entry, symbols=result)
    if '_estack' in byname:
        config['initial_sp'] = byname['_estack']
    subprocess.run(['arm-none-eabi-objcopy', '-O', 'binary', str(path), str(root / 'udp.bin')], check=True)
    (root / 'stm32_udp_echo_server_addrs.yml').write_text(yaml.safe_dump(config, sort_keys=False))
    print('Generated udp.bin and stm32_udp_echo_server_addrs.yml. Entry point', hex(entry))


if __name__ == '__main__':
    main()
