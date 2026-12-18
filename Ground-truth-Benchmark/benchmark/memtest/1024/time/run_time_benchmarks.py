"""Run 30 rotating rounds, one fresh process per firmware per round."""
import argparse
import csv
from datetime import datetime
from zoneinfo import ZoneInfo
import hashlib
import json
import os
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import time
import tempfile
from report import write_report

base = Path(__file__).resolve().parent
firmware_base = base.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--rounds', type=int, default=30)
parser.add_argument('--output-root', type=Path, default=base/'results')
args = parser.parse_args()
if args.rounds < 4:
    parser.error('Use at least 4 rounds')
variants = ['original', 'instrumented_checks_disabled', 'instrumented']
# Require all three versions before starting a timing comparison.
for variant in variants:
    folder=firmware_base/variant
    required=['memtest.bin','benchmark.yml','build.json'] if variant=='original' else ['memtest.bin','memtest.elf-r','map.json']
    missing=[name for name in required if not (folder/name).is_file()]
    if missing:
        raise SystemExit('Prepare '+str(folder)+'. Missing files '+', '.join(missing))
# Validate BIN/config provenance before measurement, without rebuilding supplied firmware.
for name in variants:
    folder = firmware_base/name
    if name != 'original':
        subprocess.run([sys.executable, str(folder/'prepare.py')], check=True)
    else:
        build = json.loads((folder/'build.json').read_text())
        if hashlib.sha256((folder/'memtest.bin').read_bytes()).hexdigest() != build['sha256']['memtest.bin']:
            raise RuntimeError('Original BIN differs from recorded build')
started_at = datetime.now(ZoneInfo('Europe/Rome'))
folder_name = started_at.strftime('%m-%d_%H-%M')
args.output_root.mkdir(parents=True, exist_ok=True)
sequence = 1
while True:
    suffix = '' if sequence == 1 else '_%02d' % sequence
    out = args.output_root/(folder_name + suffix)
    try:
        out.mkdir()
        break
    except FileExistsError:
        sequence += 1
metadata = dict(started_at=started_at.isoformat(), timezone="Europe/Rome", rounds=args.rounds, order='ABC, BCA, CAB, repeated',
                python=sys.executable, platform=platform.platform(),
                clock=vars(time.get_clock_info('perf_counter')),
                scope='benchmark_run inclusive -> benchmark_end exclusive; emu_start call overhead included',
                cache='fresh emulator per sample, first execution including JIT translation',
                instruction_counting=False,
                cpu_affinity=sorted(os.sched_getaffinity(0)) if hasattr(os,'sched_getaffinity') else None,
                runner_sha256=hashlib.sha256((base/'benchmark_time.py').read_bytes()).hexdigest())
metadata['builds']={name:json.loads((firmware_base/name/'build.json').read_text()) for name in variants}
(out/'metadata.json').write_text(json.dumps(metadata, indent=2)+'\n')
rows = []
details = []
with (out/'samples.csv').open('w', newline='') as f:
    writer = csv.DictWriter(f, fieldnames=['round','position','variant','status','elapsed_ns'])
    writer.writeheader()
    for i in range(args.rounds):
        offset = i % 3
        order = variants[offset:] + variants[:offset]
        for position, name in enumerate(order, 1):
            prefix = out/('%02d_%s' % (i+1, name))
            command = [sys.executable, '-u', str(base/'benchmark_time.py'),
                       '-c', str(firmware_base/name/'benchmark.yml'), '--output', str(prefix)+'.json']
            if name != 'original':
                command += ['--start','benchmark_run_new','--end','benchmark_end_new']
            # Only failed runs produce a diagnostic text file.
            with tempfile.TemporaryDirectory(prefix='memtest-time-') as temp:
                command[command.index('--output')+1] = str(Path(temp)/'sample.json')
                try:
                    proc = subprocess.run(command, stdout=subprocess.PIPE,
                                          stderr=subprocess.STDOUT, timeout=30, text=True)
                except subprocess.TimeoutExpired as exc:
                    (out/'error.txt').write_text('Timeout: '+str(prefix)+'\n'+str(exc.stdout))
                    raise
                result_file = Path(temp)/'sample.json'
                result = json.loads(result_file.read_text()) if result_file.exists() else {}
                if proc.returncode != 0 or result.get('status') != 'completed':
                    (out/'error.txt').write_text('Run failed. See '+str(prefix)+'\n'+proc.stdout)
                    raise RuntimeError('Run failed. See '+str(out/'error.txt'))
            result.pop('firmware_output', None)
            details.append(dict(round=i+1, position=position, variant=name, **result))
            (out/'details.json').write_text(json.dumps(details, indent=2)+'\n')
            row = dict(round=i+1, position=position, variant=name,
                       status=result['status'], elapsed_ns=result['elapsed_ns'])
            rows.append(row)
            writer.writerow(row)
            f.flush()
        print('Round %d/%d, all 3 variants completed, %d/%d runs' % (i+1, args.rounds, (i+1)*3, args.rounds*3), flush=True)
assert len({(r['iterations'],r['buffer_size'],r['completed'],r['checksum']) for r in details}) == 1, 'Cannot compare different workloads or results'
print(write_report(out))
print('Results saved to', out)
