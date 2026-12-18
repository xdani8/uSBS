"""Generate a readable report from completed timing samples, without rerunning them."""
import csv
import json
import statistics
from pathlib import Path

VARIANTS = ['original','instrumented_checks_disabled','instrumented']
LABELS = ['Original','Rewritten (checks disabled)','Rewritten (checks enabled)']

def write_report(folder):
    folder=Path(folder)
    with (folder/'samples.csv').open() as f:
        rows=list(csv.DictReader(f))
    rounds=sorted({int(r['round']) for r in rows})
    assert rounds == list(range(1,len(rounds)+1)), 'Missing rounds'
    for round_id in rounds:
        batch=[r for r in rows if int(r['round'])==round_id]
        assert len(batch)==3 and {r['variant'] for r in batch}==set(VARIANTS)
        assert all(r['status']=='completed' for r in batch), 'Incomplete benchmark run'
    details=json.loads((folder/'details.json').read_text())
    workload=details[0]
    stats=[]
    for name in VARIANTS:
        values=[int(r['elapsed_ns'])/1e6 for r in rows if r['variant']==name]
        assert all(v>0 for v in values)
        q1,_,q3=statistics.quantiles(values,n=4,method='inclusive')
        stats.append((len(values),statistics.median(values),q1,q3,min(values),max(values)))
    baseline=stats[0][1]
    lines=['MEMTEST HEAP LOOP 1024 BYTES - EMULATION TIME', '',
           'Workload of %d iterations with a %d-byte buffer.'%(workload['iterations'],workload['buffer_size']),
           'Timing starts at benchmark_run and stops before benchmark_end. Rewritten builds use relocated symbols.',
           '%d rounds x 3 variants = %d completed runs.'%(len(rounds),len(rows)),
           '%d samples per variant. Each run uses a fresh process.'%len(rounds),
           'The median is the middle sample in sorted order, or the mean of the two middle samples for an even count.',
           'Times are in milliseconds (ms). Q1 to Q3 spans the middle 50% of samples.', '',
           '%-28s %5s %12s %20s %18s'%('Variant','Runs','Median ms','Q1 - Q3 ms','Overhead vs orig.'),
           '-'*89]
    for label,(n,median,q1,q3,low,high) in zip(LABELS,stats):
        delta=(median/baseline-1)*100
        lines.append('%-28s %5d %12.6f %20s %18s'%(label,n,median,'%.6f - %.6f'%(q1,q3), ('baseline' if label==LABELS[0] else '%+.2f%%'%delta)))
    lines+=['','OVERHEAD CALCULATION','Overhead (%) = (variant median / baseline median - 1) x 100.','Calculations use the full values before rounding.','']
    for label,a,b in [('Checks disabled vs. original',1,0),('Checks enabled vs. original',2,0),('Checks enabled vs. checks disabled',2,1)]:
        ratio=stats[a][1]/stats[b][1]
        lines += [label+':','  (%.6f / %.6f - 1) x 100 = %+.2f%%, ratio %.3fx.'%(stats[a][1],stats[b][1],(ratio-1)*100,ratio)]
    lines+=['','+100% means twice the baseline time. +7% means 1.07 times the baseline time.',
            'A negative percentage means this set of runs had a lower median.',
            'A lower median can reflect run-to-run variation.',
            'Do not add percentages calculated against different baselines.', '',
            'MEASUREMENT SCOPE',
            'Each sample uses a fresh emulator and includes first-run JIT translation.',
            'The timer excludes startup, mem_init and print calls. Instruction and tick counting are disabled.',
            'These measurements apply to this workload in HAL-Fuzz and Unicorn. Hardware performance may differ.',
            'Timing includes allocation, writes, reads, comparisons, checksum calculation and free.\nThe return value, iteration count and checksum are verified after timing stops.',
            'All samples are retained, including outliers.','']
    text='\n'.join(lines)
    (folder/'summary.txt').write_text(text)
    return text
