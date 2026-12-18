import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import subprocess
import sys

root=Path(__file__).resolve().parent
p=argparse.ArgumentParser()
p.add_argument('--repeats',type=int,default=3)
p.add_argument('--input',type=Path,default=root.parent/'inputs/udp_test.input')
a=p.parse_args()
if a.repeats<1: p.error('--repeats must be positive')
result=root/'results'/datetime.now().strftime('%m-%d_%H-%M-%S')
result.mkdir(parents=True,exist_ok=False)
variants=['original','instrumented_checks_disabled','instrumented']
data={v:[] for v in variants}
for i in range(a.repeats):
    for v in variants:
        folder=root.parent/v
        output=result/('%s_%02d.json'%(v,i+1))
        proc=subprocess.run([sys.executable,str(root/'worker.py'),'--config',str(folder/'stm32_udp_echo_server.yml'),'--input',str(a.input.resolve()),'--output',str(output)],cwd=folder,capture_output=True,text=True,timeout=120)
        record=json.loads(output.read_text()) if output.exists() else {}
        if proc.returncode or record.get('status')!='completed':
            (result/'error.log').write_text(proc.stdout+proc.stderr)
            raise SystemExit('Run failed for %s. See %s'%(v,result))
        data[v].append(record)
        print('%s, run %d/%d, %d instructions, echo verified'%(v,i+1,a.repeats,record['instructions']),flush=True)
counts={}
for v,records in data.items():
    values={r['instructions'] for r in records}
    if len(values)!=1: raise SystemExit('Inconsistent instruction counts for '+v)
    counts[v]=values.pop()
base=counts['original']
lines=['Startup + ARP + UDP instruction count (%d-byte payload)'%(len(bytes.fromhex(data[variants[0]][0]['payload_hex']))),
       'Variant                        Instructions       Overhead']
for v in variants:
    lines.append('%-30s %12d       %+.2f%%'%(v,counts[v],(counts[v]/base-1)*100))
lines+=['','Three variants, %d runs each. Counts agree across runs and all echoes passed validation.'%a.repeats,
        'Counting starts at the firmware entry point specified in the YAML file.',
        'Counting stops when ethernetif_input returns after processing the request and freeing the pbuf.',
        'The count includes initialization and ARP. It excludes Python HAL handlers.',
        'The firmware calls udp_connect with destination port 7 for the reply.']
text='\n'.join(lines)+'\n'
(result/'summary.txt').write_text(text)
(result/'details.json').write_text(json.dumps(data,indent=2)+'\n')
print('\n'+text+'Results saved to '+str(result))
