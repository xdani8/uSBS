import argparse
import hashlib
import json
from pathlib import Path
import dpkt
from unicorn import UC_HOOK_CODE, UcError
from unicorn.arm_const import UC_ARM_REG_PC, UC_ARM_REG_LR
from hal_fuzz import globs, harness, native
from hal_fuzz.exit import add_exit_hook
from hal_fuzz.models.ethernet import EthernetModel

p=argparse.ArgumentParser()
p.add_argument('--config',required=True)
p.add_argument('--input',required=True)
p.add_argument('--output',required=True)
a=p.parse_args()
config=Path(a.config).resolve(); inp=Path(a.input).resolve(); out=Path(a.output).resolve()
frames=inp.read_bytes().split(bytes.fromhex('beefface'))
requests=[]
for frame in frames:
    if not frame: continue
    e=dpkt.ethernet.Ethernet(frame)
    if isinstance(e.data,dpkt.ip.IP) and isinstance(e.data.data,dpkt.udp.UDP):
        requests.append(e)
if len(requests)!=1: raise SystemExit('This benchmark requires exactly one UDP request')
request=requests[0]; expected=bytes(request.data.data.data)
r=dict(status='incomplete',instructions=0,udp_received=0,echoes=[],
       firmware_sha256=hashlib.sha256((config.parent/'udp.bin').read_bytes()).hexdigest(),
       input_sha256=hashlib.sha256(inp.read_bytes()).hexdigest(),payload_hex=expected.hex(),
       scope='startup_and_udp', udp_instructions=0,
       boundary='From configured firmware entry point until ethernetif_input returns after UDP processing; includes initialization and ARP',
       metric='UC_HOOK_CODE callbacks; host HAL handler work is not counted')
def save(uc=None): out.write_text(json.dumps(r,indent=2)+'\n')
save(); add_exit_hook(save)
setup=argparse.Namespace(config=str(config),native_lib=str(Path(harness.__file__).parent/'native/native_hooks.so'),ram_trace_file=None,bb_trace_file=None,mmio_trace_file=None,debug=False,trace_memory=False,trace_funcs=False,breakpoint=None)
globs.debug_enabled=False
uc=harness.configure_unicorn(setup); globs.uc=uc
symbol='ethernetif_input_new' if 'ethernetif_input_new' in uc.symbols else 'ethernetif_input'
entry=uc.symbols[symbol]&~1
r['start_pc']=hex(uc.reg_read(UC_ARM_REG_PC))
active=False; return_pc=None
original_rx=EthernetModel.get_rx_frame

def receive(cls, interface):
    global active
    frame=original_rx(interface)
    e=dpkt.ethernet.Ethernet(frame)
    if isinstance(e.data,dpkt.ip.IP) and isinstance(e.data.data,dpkt.udp.UDP):
        if return_pc is None: raise RuntimeError('UDP frame received outside ethernetif_input')
        r['udp_received']+=1; active=True
    return frame

def transmit(cls, interface, frame):
    e=dpkt.ethernet.Ethernet(bytes(frame))
    if isinstance(e.data,dpkt.ip.IP) and isinstance(e.data.data,dpkt.udp.UDP):
        ip=e.data; udp=ip.data
        r['echoes'].append(dict(payload_hex=bytes(udp.data).hex(),src=ip.src.hex(),dst=ip.dst.hex(),sport=udp.sport,dport=udp.dport))
EthernetModel.get_rx_frame=classmethod(receive)
EthernetModel.tx_frame=classmethod(transmit)
def count(engine,address,size,data):
    global return_pc
    if active and address==return_pc:
        replies=r['echoes']
        ok=(r['udp_received']==1 and len(replies)==1 and replies[0]['payload_hex']==expected.hex()
            and replies[0]['src']==request.data.dst.hex() and replies[0]['dst']==request.data.src.hex()
            and replies[0]['sport']==7 and replies[0]['dport']==7)
        r['status']='completed' if ok else 'invalid_echo'
        engine.emu_stop(); return
    if address==entry:
        return_pc=engine.reg_read(UC_ARM_REG_LR)&~1
    r['instructions']+=1
    if active: r['udp_instructions']+=1
uc.hook_add(UC_HOOK_CODE,count)
native.load_fuzz(str(inp))
try:
    uc.emu_start(uc.reg_read(UC_ARM_REG_PC)|1,0,count=20000000)
    if r['status']=='incomplete': r['status']='limit_or_early_stop'
except UcError as exc: r.update(status='emulation_error',error=str(exc))
finally:
    r['final_pc']=hex(uc.reg_read(UC_ARM_REG_PC)); save()
raise SystemExit(0 if r['status']=='completed' else 1)
