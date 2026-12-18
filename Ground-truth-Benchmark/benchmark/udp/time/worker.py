import argparse, contextlib, gc, hashlib, io, json, time
from collections import deque
from pathlib import Path
import dpkt
from unicorn import UC_HOOK_BLOCK
from unicorn.arm_const import UC_ARM_REG_PC, UC_ARM_REG_LR
from hal_fuzz import globs, harness
from hal_fuzz.exit import add_exit_hook
from hal_fuzz.models.ethernet import EthernetModel
p=argparse.ArgumentParser()
for n in ['config','input','output','scope']: p.add_argument('--'+n,required=True)
a=p.parse_args()
config=Path(a.config).resolve(); inp=Path(a.input).resolve(); out=Path(a.output)
frames=[b for b in inp.read_bytes().split(bytes.fromhex('beefface')) if b]
parsed=[dpkt.ethernet.Ethernet(b) for b in frames]
is_udp=[isinstance(e.data,dpkt.ip.IP) and isinstance(e.data.data,dpkt.udp.UDP) for e in parsed]
if sum(is_udp)!=1: raise SystemExit('The input must contain exactly one UDP request')
request=parsed[is_udp.index(True)]; expected=bytes(request.data.data.data)
queue=deque(zip(frames,is_udp)); transmitted=[]
r=dict(status='incomplete',scope=a.scope,instruction_counting=False,udp_received=0,
 firmware_sha256=hashlib.sha256((config.parent/'udp.bin').read_bytes()).hexdigest(),
 input_sha256=hashlib.sha256(inp.read_bytes()).hexdigest(),payload_hex=expected.hex(),
 metric='perf_counter_ns; targeted block hooks at ethernetif_input entry/return; no instruction hooks',
 translation_cache='fresh process, no workload warmup',
 boundary='UDP delivery to ethernetif_input return' if a.scope=='udp' else 'configured entry point to ethernetif_input return after UDP')
def save(uc=None): out.write_text(json.dumps(r,indent=2)+'\n')
save(); add_exit_hook(save)
globs.debug_enabled=False
setup=argparse.Namespace(config=str(config),native_lib=str(Path(harness.__file__).parent/'native/native_hooks.so'),ram_trace_file=None,bb_trace_file=None,mmio_trace_file=None,debug=False,trace_memory=False,trace_funcs=False,breakpoint=None)
uc=harness.configure_unicorn(setup); globs.uc=uc
active=False; t0=None; end_hook=None

def end(engine,address,size,user):
    if active:
        r['elapsed_ns']=time.perf_counter_ns()-t0
        r['status']='returned'
        engine.emu_stop()

def enter(engine,address,size,user):
    global end_hook
    if end_hook is not None: engine.hook_del(end_hook)
    ret=engine.reg_read(UC_ARM_REG_LR)&~1
    end_hook=engine.hook_add(UC_HOOK_BLOCK,end,begin=ret,end=ret)

def receive(cls,interface):
    global active,t0
    if not queue: raise RuntimeError('Input exhausted before UDP processing finished')
    frame,udp=queue.popleft()
    if udp:
        r['udp_received']+=1; active=True
        if a.scope=='udp': t0=time.perf_counter_ns()
    return frame

def transmit(cls,interface,frame): transmitted.append(bytes(frame))
EthernetModel.get_rx_frame=classmethod(receive)
EthernetModel.tx_frame=classmethod(transmit)
entry=uc.symbols['ethernetif_input_new' if 'ethernetif_input_new' in uc.symbols else 'ethernetif_input']&~1
uc.hook_add(UC_HOOK_BLOCK,enter,begin=entry,end=entry)
captured=io.StringIO()
gc.collect(); gc.disable()
try:
    with contextlib.redirect_stdout(captured):
        if a.scope=='startup': t0=time.perf_counter_ns()
        uc.emu_start(uc.reg_read(UC_ARM_REG_PC)|1,0,count=0)
    replies=[]
    for frame in transmitted:
        e=dpkt.ethernet.Ethernet(frame)
        if isinstance(e.data,dpkt.ip.IP) and isinstance(e.data.data,dpkt.udp.UDP):
            ip=e.data; udp=ip.data
            replies.append(dict(payload_hex=bytes(udp.data).hex(),src=ip.src.hex(),dst=ip.dst.hex(),sport=udp.sport,dport=udp.dport))
    r['echoes']=replies
    ok=(r['status']=='returned' and r['udp_received']==1 and len(replies)==1 and replies[0]==dict(payload_hex=expected.hex(),src=request.data.dst.hex(),dst=request.data.src.hex(),sport=7,dport=7))
    r['status']='completed' if ok else 'invalid_echo_or_stop'
except Exception as exc: r.update(status='error',error=repr(exc))
finally:
    gc.enable(); r['final_pc']=hex(uc.reg_read(UC_ARM_REG_PC)); save()
raise SystemExit(0 if r['status']=='completed' else 1)
