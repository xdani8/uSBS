"""Compare instruction counts for the available versions of the heap-loop test."""
import csv
from datetime import datetime
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from zoneinfo import ZoneInfo

base=Path(__file__).resolve().parent
variants=[('original',base.parent/'original','benchmark_run','benchmark_end')]
def available(folder):
    required=['memtest.elf-r','memtest.bin','map.json']
    present=[name for name in required if (folder/name).is_file()]
    if not present:
        print('Skipping unavailable variant '+folder.name,flush=True)
        return False
    if len(present)!=len(required):
        raise SystemExit('Missing files in '+str(folder)+': '+', '.join(n for n in required if n not in present))
    return True

rewritten=base.parent/'instrumented_checks_disabled'
if available(rewritten):
    variants.append(('instrumented_checks_disabled',rewritten,'benchmark_run_new','benchmark_end_new'))
instrumented=base.parent/'instrumented'
if available(instrumented):
    variants.append(('instrumented',instrumented,'benchmark_run_new','benchmark_end_new'))
for label,firmware,start,end in variants:
    subprocess.run([sys.executable,str(firmware/'prepare.py')],check=True)
started=datetime.now(ZoneInfo('Europe/Rome'))
name=started.strftime('%m-%d_%H-%M')
(base/'results').mkdir(exist_ok=True)
sequence=1
while True:
    out=base/'results'/(name+('' if sequence==1 else '_%02d'%sequence))
    try:
        out.mkdir()
        break
    except FileExistsError:
        sequence+=1
(out/'build.json').write_text(json.dumps({label:json.loads((fw/'build.json').read_text()) for label,fw,_,_ in variants},indent=2)+'\n')
rows=[]
for label,firmware,start,end in variants:
    for index in range(1,4):
        with tempfile.TemporaryDirectory(prefix='heap-instructions-') as tmp:
            output=Path(tmp)/'result.json'
            command=[sys.executable,'-u',str(base/'benchmark_instructions.py'),
                     '-c',str(firmware/'benchmark.yml'),'--output',str(output),
                     '--start',start,'--end',end]
            try:
                process=subprocess.run(command,capture_output=True,text=True,timeout=180)
            except subprocess.TimeoutExpired as exc:
                (out/'error.txt').write_text('Timed out during %s run %d\n%s'%(label,index,exc))
                raise
            result=json.loads(output.read_text()) if output.exists() else {}
            if process.returncode or result.get('status')!='completed':
                (out/'error.txt').write_text(process.stdout+'\n'+process.stderr+'\n'+json.dumps(result))
                raise RuntimeError('Run failed. See '+str(out/'error.txt'))
        result.update(variant=label,run=index,started_at=started.isoformat())
        rows.append(result)
        (out/'details.json').write_text(json.dumps(rows,indent=2)+'\n')
        print('%s, run %d/3, %d instructions, %d iterations completed'%(label,index,result['instructions'],result['completed']),flush=True)
for label,_,_,_ in variants:
    assert len({r['instructions'] for r in rows if r['variant']==label})==1,'Inconsistent instruction counts'
assert len({(r['iterations'],r['buffer_size'],r['checksum']) for r in rows})==1,'Workloads or results differ'
with (out/'samples.csv').open('w',newline='') as f:
    writer=csv.writer(f)
    writer.writerow(['variant','run','instructions','iterations','buffer_size','status'])
    for r in rows:
        writer.writerow([r['variant'],r['run'],r['instructions'],r['iterations'],r['buffer_size'],r['status']])
r=rows[0]
baseline=r['instructions']
lines=['MEMTEST HEAP LOOP 1024 BYTES - INSTRUCTIONS','',
       'Counting starts at benchmark_run and stops before benchmark_end. Rewritten builds use relocated symbols.',
       'Workload of %d iterations with a %d-byte buffer.'%(r['iterations'],r['buffer_size']),
       'Each iteration allocates the buffer, writes and verifies each byte, then frees the buffer.','',
       '%-30s %5s %14s %18s'%('Variant','Runs','Instructions','Overhead vs orig.'),'-'*70]
for label,_,_,_ in variants:
    n=next(r['instructions'] for r in rows if r['variant']==label)
    lines.append('%-30s %5d %14d %18s'%(label,3,n,'baseline' if label=='original' else '%+.2f%%'%((n/baseline-1)*100)))
for label,_,_,_ in variants[1:]:
    n=next(r['instructions'] for r in rows if r['variant']==label)
    lines+=['','%s: (%d / %d - 1) x 100 = %+.2f%%, %d additional instructions.'%(label,n,baseline,(n/baseline-1)*100,n-baseline)]
lines+=['','All three runs produced the same count for each variant.',
        'All runs returned zero and passed the iteration and checksum checks.',
        'The count includes comparisons and the checksum. It excludes mem_init and print calls.',
        'Overhead reflects the increase in instructions executed by Unicorn.',
        '']
counts={row['variant']:row['instructions'] for row in rows}
if 'instrumented' in counts and 'instrumented_checks_disabled' in counts:
    a,b=counts['instrumented'],counts['instrumented_checks_disabled']
    lines+=['Checks enabled vs. checks disabled',
            '(%d / %d - 1) x 100 = %+.2f%%, %d additional instructions.'%(a,b,(a/b-1)*100,a-b),'']
report='\n'.join(lines)
(out/'summary.txt').write_text(report)
print(report)
print('Results saved to',out)
