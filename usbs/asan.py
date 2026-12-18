
import logging
import sys
import time
from elftools.elf.elffile import ELFFile
from usbs import Rewriter
from usbs_assembler import asm, ks_asm

logging.basicConfig(
    format="%(asctime)s,%(msecs)d %(levelname)-8s "
    "[%(filename)s:%(lineno)d] %(message)s",
    datefmt="%Y-%m-%d:%H:%M:%S",
    level="DEBUG",
)

# Synced from Context in main(); used by instrumentation templates.
SHADOW_DELTA = 0x50000
RAM_BASE = 0x20000000
RAM_TOP = 0x20050000
ASM_VMA = 0x08100000


def configure_layout(ctx):
    global SHADOW_DELTA, RAM_BASE, RAM_TOP, ASM_VMA
    SHADOW_DELTA = ctx.shadow_delta
    RAM_BASE = ctx.ram_base
    RAM_TOP = ctx.ram_top
    ASM_VMA = ctx.newbase


def _addr_halves(addr):
    return "0x%04x" % (addr & 0xFFFF), "0x%04x" % ((addr >> 16) & 0xFFFF)


def get_symbol_address(elf_path, symbol_name):
    with open(elf_path, 'rb') as f:
        elf = ELFFile(f)
        symtab = elf.get_section_by_name('.symtab')
        if not symtab:
            return None
        symbols = symtab.get_symbol_by_name(symbol_name)
        if symbols and len(symbols) > 0:
            return symbols[0]['st_value'] | 1  # Thumb bit
    return None


def push_poison(inst):
    # Poison shadow slot just below the upcoming pushed frame (sp-4).
    calltemp = """
    str r2, [sp, #-96]
    str r3, [sp, #-160]
    mov.w r2, #0xffffffff
    add.w r3, sp, #%d
    str r2, [r3, #-4]
    ldr r3, [sp, #-160]
    ldr r2, [sp, #-96]
  """ % SHADOW_DELTA
    return asm(calltemp, ASM_VMA)


def push_it_poison(inst, regnum, it_cond):
    # IT-friendly approximation: poison shadow(sp + reg*4 - 4).
    # Not wired by the translator today; kept consistent with SHADOW_DELTA.
    calltemp = """
    itttt %s
    str r2, [sp, #-128]
    str r3, [sp, #-160]
    ldr r2, =0xffffffff
    ldr r3, =%d
    itttt %s
    add r3, sp
    add r3, %s
    str r2, [r3, #-4]
    ldr r3, [sp, #-160]
    itt %s
    ldr r2, [sp, #-128]
  """ % (it_cond, SHADOW_DELTA, it_cond, regnum * 4, it_cond)
    return asm(calltemp, ASM_VMA)


def _free_regs(target, offset1, src, extra=None):
    registers = ["r0", "r1", "r2", "r3", "r4", "r5", "r6"]
    banned = set([target, offset1, src])
    if extra:
        banned |= set(extra)
    free_register1 = None
    free_register2 = None
    for r in registers:
        if r not in banned:
            free_register1 = r
            registers.remove(r)
            break
    for r in registers:
        if r not in banned:
            free_register2 = r
            break
    return free_register1, free_register2


def mem_poison(inst, target, offset1, offset2, stackaddr, src):
    """OOB/UAF check before STR/LDR: crash if shadow byte != 0."""
    stack_low_addr, stack_high_addr = _addr_halves(stackaddr if stackaddr else RAM_BASE)
    peri_low, peri_high = _addr_halves(RAM_TOP)
    free_register1, free_register2 = _free_regs(target, offset1, src)

    # Template 1: [Rn]
    memtemp1 = """
    str {fr1}, [sp, #-128]
    mrs {fr1}, apsr
    str {fr1}, [sp, #-96]
    movw {fr1}, {ram_lo}
    movt {fr1}, {ram_hi}
    cmp {tgt}, {fr1}
    blt label
    movw {fr1}, {top_lo}
    movt {fr1}, {top_hi}
    cmp {tgt}, {fr1}
    bge label
    add.w {fr1}, {tgt}, #{delta}
    ldrb {fr1}, [{fr1}]
    cmp {fr1}, #0
    bne asan_crash
    b label
    asan_crash:
    b asan_crash
    label:
    ldr {fr1}, [sp, #-96]
    msr apsr, {fr1}
    ldr {fr1}, [sp,#-128]
    """.format(
        fr1=free_register1, tgt=target, delta=SHADOW_DELTA,
        ram_lo=stack_low_addr, ram_hi=stack_high_addr,
        top_lo=peri_low, top_hi=peri_high,
    )

    memtemp2 = """
    str {fr1}, [sp, #-128]
    str {fr2}, [sp, #-160]
    mrs {fr1}, apsr
    str {fr1}, [sp, #-96]
    add {fr2}, {tgt}, {off1}
    movw {fr1}, {ram_lo}
    movt {fr1}, {ram_hi}
    cmp {fr2}, {fr1}
    blt label
    movw {fr1}, {top_lo}
    movt {fr1}, {top_hi}
    cmp {fr2}, {fr1}
    bge label
    add.w {fr1}, {fr2}, #{delta}
    ldrb {fr1}, [{fr1}]
    cmp {fr1}, #0
    bne asan_crash
    b label
    asan_crash:
    b asan_crash
    label:
    ldr {fr1}, [sp, #-96]
    msr apsr, {fr1}
    ldr {fr2}, [sp, #-160]
    ldr {fr1}, [sp, #-128]
    """.format(
        fr1=free_register1, fr2=free_register2, tgt=target, off1=offset1,
        delta=SHADOW_DELTA, ram_lo=stack_low_addr, ram_hi=stack_high_addr,
        top_lo=peri_low, top_hi=peri_high,
    )

    memtemp3 = """
    str {fr1}, [sp, #-128]
    str {fr2}, [sp, #-160]
    mrs {fr1}, apsr
    str {fr1}, [sp, #-96]
    add {fr2}, {tgt}, {off1}, {off2}
    movw {fr1}, {ram_lo}
    movt {fr1}, {ram_hi}
    cmp {fr2}, {fr1}
    blt label
    movw {fr1}, {top_lo}
    movt {fr1}, {top_hi}
    cmp {fr2}, {fr1}
    bge label
    add.w {fr1}, {fr2}, #{delta}
    ldrb {fr1}, [{fr1}]
    cmp {fr1}, #0
    bne asan_crash
    b label
    asan_crash:
    b asan_crash
    label:
    ldr {fr1}, [sp, #-96]
    msr apsr, {fr1}
    ldr {fr2}, [sp, #-160]
    ldr {fr1}, [sp, #-128]
    """.format(
        fr1=free_register1, fr2=free_register2, tgt=target,
        off1=offset1, off2=offset2, delta=SHADOW_DELTA,
        ram_lo=stack_low_addr, ram_hi=stack_high_addr,
        top_lo=peri_low, top_hi=peri_high,
    )

    if offset1 is None:
        return ks_asm(memtemp1, ASM_VMA)
    elif offset2 is None:
        return ks_asm(memtemp2, ASM_VMA)
    elif any(s in offset2 for s in ("lsl", "lsr", "asr", "ror", "rrx")):
        # [Rn, Rm, <shift>] e.g. ldr r0, [r1, r2, lsl #2]
        return ks_asm(memtemp3, ASM_VMA)
    else:
        # Not a shifted-register form (e.g. misparsed ldrd); skip safely.
        return None


def mem_poison2(inst, target, offset, stackaddr, src1, src2):
    stack_low_addr, stack_high_addr = _addr_halves(stackaddr if stackaddr else RAM_BASE)
    peri_low, peri_high = _addr_halves(RAM_TOP)
    free_register1, free_register2 = _free_regs(
        target, offset, src1, extra=[src2]
    )

    if offset is None:
        memtemp = """
    str {fr1}, [sp, #-128]
    str {fr2}, [sp, #-160]
    mrs {fr1}, apsr
    str {fr1}, [sp, #-96]
    movw {fr1}, {ram_lo}
    movt {fr1}, {ram_hi}
    cmp {tgt}, {fr1}
    blt label
    movw {fr1}, {top_lo}
    movt {fr1}, {top_hi}
    cmp {tgt}, {fr1}
    bge label
    add.w {fr1}, {tgt}, #{delta}
    ldrb {fr2}, [{fr1}]
    cmp {fr2}, #0
    bne asan_crash
    ldrb {fr2}, [{fr1}, #4]
    cmp {fr2}, #0
    bne asan_crash
    b label
    asan_crash:
    b asan_crash
    label:
    ldr {fr1}, [sp, #-96]
    msr apsr, {fr1}
    ldr {fr2}, [sp, #-160]
    ldr {fr1}, [sp, #-128]
    """.format(
            fr1=free_register1, fr2=free_register2, tgt=target,
            delta=SHADOW_DELTA, ram_lo=stack_low_addr, ram_hi=stack_high_addr,
            top_lo=peri_low, top_hi=peri_high,
        )
    else:
        memtemp = """
    str {fr1}, [sp, #-128]
    str {fr2}, [sp, #-160]
    mrs {fr1}, apsr
    str {fr1}, [sp, #-96]
    add {fr2}, {tgt}, {off}
    movw {fr1}, {ram_lo}
    movt {fr1}, {ram_hi}
    cmp {fr2}, {fr1}
    blt label
    movw {fr1}, {top_lo}
    movt {fr1}, {top_hi}
    cmp {fr2}, {fr1}
    bge label
    add.w {fr1}, {fr2}, #{delta}
    ldrb {fr2}, [{fr1}]
    cmp {fr2}, #0
    bne asan_crash
    ldrb {fr2}, [{fr1}, #4]
    cmp {fr2}, #0
    bne asan_crash
    b label
    asan_crash:
    b asan_crash
    label:
    ldr {fr1}, [sp, #-96]
    msr apsr, {fr1}
    ldr {fr2}, [sp, #-160]
    ldr {fr1}, [sp, #-128]
    """.format(
            fr1=free_register1, fr2=free_register2, tgt=target, off=offset,
            delta=SHADOW_DELTA, ram_lo=stack_low_addr, ram_hi=stack_high_addr,
            top_lo=peri_low, top_hi=peri_high,
        )
    return ks_asm(memtemp, ASM_VMA)


def ret_poison(inst, offset):
    # Unpoison the stack canary slot written by push_poison.
    rettemp = """
    str r2, [sp, #-96]
    str r3, [sp, #-160]
    add.w r3, sp, #%d
    add r3, r3, %s
    mov.w r2, #0x00000000
    str r2, [r3]
    ldr r3, [sp, #-160]
    ldr r2, [sp, #-96]
    """ % (SHADOW_DELTA, offset)
    return asm(rettemp, ASM_VMA)


def ret_bxlr_poison(inst, offset):
    rettemp = """
    str r2, [sp, #-96]
    str r3, [sp, #-160]
    add.w r3, sp, #%d
    add r3, r3, %s
    mov.w r2, #0x00000000
    str r2, [r3]
    ldr r3, [sp, #-160]
    ldr r2, [sp, #-96]
    """ % (SHADOW_DELTA, offset)
    return asm(rettemp, ASM_VMA)


if __name__ == "__main__":

    if len(sys.argv) == 2:
        start = time.time()
        f = open(sys.argv[1])
        e = ELFFile(f)
        entry_point = e.header.e_entry
        f.close()
        rewriter = Rewriter()
        configure_layout(rewriter.context)
        rewriter.context.enable_asan = True
        rewriter.context.malloc_addr = get_symbol_address(sys.argv[1], 'mem_malloc')
        rewriter.context.free_addr = get_symbol_address(sys.argv[1], 'mem_free')
        if rewriter.context.malloc_addr:
            logging.getLogger(__name__).info(
                "mem_malloc @ 0x%x", rewriter.context.malloc_addr
            )
        else:
            logging.getLogger(__name__).warning(
                "mem_malloc not found; heap OOB/UAF wrappers disabled"
            )
        if rewriter.context.free_addr:
            logging.getLogger(__name__).info(
                "mem_free @ 0x%x", rewriter.context.free_addr
            )
        rewriter.set_before_push(push_poison)
        rewriter.set_before_push_it(push_it_poison)
        rewriter.set_before_str(mem_poison)
        rewriter.set_before_strd(mem_poison2)
        rewriter.set_before_ret(ret_poison)
        rewriter.set_before_ret_bxlr(ret_bxlr_poison)
        with open(sys.argv[1], 'rb') as f:
            e2 = ELFFile(f)
            symtab = e2.get_section_by_name('.symtab')
            if symtab:
                for sym in symtab.iter_symbols():
                    if sym['st_info']['type'] == 'STT_FUNC' and sym['st_size'] > 0:
                        name = sym.name if hasattr(sym, 'name') else (
                            sym['st_name'] or hex(sym['st_value'])
                        )
                        rewriter.context.flist[sym['st_value'] | 1] = {
                            'name': name
                        }
        rewriter.rewrite(sys.argv[1], "arm")
        end = time.time()
        print("Processing Time:")
        print(end - start)
    else:
        print(
            "Error: must pass executable filename.\nCorrect usage: %s <filename>"
            % sys.argv[0]
        )
