import argparse,json,os,statistics,subprocess,sys
from datetime import datetime
from pathlib import Path
root=Path(__file__).resolve().parent
p=argparse.ArgumentParser()
p.add_argument('--rounds',type=int,default=30)
p.add_argument('--input',type=Path,default=root.parent/'inputs/udp_test.input')
a=p.parse_args()
if a.rounds<2: p.error('Use at least 2 rounds')
folder=root/'results'/datetime.now().strftime('%m-%d_%H-%M-%S'); folder.mkdir(parents=True)
variants=['original','instrumented_checks_disabled','instrumented']
data={s:{v:[] for v in variants} for s in ['udp','startup']}
for i in range(a.rounds):
    for scope in (['udp','startup'] if i%2==0 else ['startup','udp']):
        for v in variants[i%3:]+variants[:i%3]:
            work=root.parent/v; sample=folder/'sample.json'
            try:
                proc=subprocess.run([sys.executable,str(root/'worker.py'),'--config',str(work/'stm32_udp_echo_server.yml'),'--input',str(a.input.resolve()),'--output',str(sample),'--scope',scope],cwd=work,capture_output=True,text=True,timeout=120)
                record=json.loads(sample.read_text())
                if proc.returncode or record['status']!='completed':
                    (folder/'error.log').write_text(proc.stdout+proc.stderr)
                    raise RuntimeError(str(record))
                record['round']=i+1; data[scope][v].append(record)
                (folder/'details.json').write_text(json.dumps(data,indent=2)+'\n')
                sample.unlink()
            except Exception as exc: raise SystemExit('Run failed for %s/%s. %s'%(scope,v,exc))
    print('Round %d/%d, 6 successful runs'%(i+1,a.rounds),flush=True)
summary={}; lines=[]
for scope,label in [('udp','UDP ONLY'),('startup','STARTUP + ARP + UDP')]:
    summary[scope]={}
    for v in variants:
        vals=[r['elapsed_ns']/1e6 for r in data[scope][v]]
        q=statistics.quantiles(vals,n=4,method='inclusive')
        summary[scope][v]=dict(n=len(vals),median_ms=statistics.median(vals),q1_ms=q[0],q3_ms=q[2])
    base=summary[scope][variants[0]]['median_ms']
    lines += [label,'Variant                         Median ms     Q1 ms     Q3 ms   Overhead']
    for v in variants:
        r=summary[scope][v]; r['overhead_pct']=(r['median_ms']/base-1)*100
        lines.append('%-30s %10.4f %9.4f %9.4f %9.2f%%'%(v,r['median_ms'],r['q1_ms'],r['q3_ms'],r['overhead_pct']))
    lines.append('')
text='\n'.join(lines)+'\nEmulation times in milliseconds. Each sample uses a fresh process with instruction counting disabled.\n'
(folder/'summary.txt').write_text(text)
(folder/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
print(text+'Results saved to '+str(folder))
