#!/usr/bin/env python3
"""Pour une lib et un symbole importé (substring du nom mangled), liste les sites d'appel Thumb
avec les valeurs constantes de r0..r3 reconstruites par émulation minimale.
usage: calls_const_args.py <lib.so> <substring_symbole>  -> lignes: lib adresse r0 r1 r2 r3"""
import sys, struct, subprocess, re, os
sys.path.insert(0, os.path.dirname(__file__))
import plt
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB
from capstone.arm import ARM_OP_IMM, ARM_OP_REG, ARM_OP_MEM
if len(sys.argv) < 3:
    sys.exit(__doc__)
lib, sub = sys.argv[1], sys.argv[2]
d = open(lib, 'rb').read()
secs = plt.sections(lib); got = plt.got_map(lib)
if '.plt' not in secs or '.text' not in secs:
    sys.exit("%s : pas de section .plt ou .text ; outil non applicable" % lib)
want = [g for g, s in got.items() if sub in s]
if not want:
    sys.exit("%s : aucun symbole importé ne contient « %s »" % (lib, sub))
pa, po, ps = secs['.plt']
stubs = set()
for t in range(pa + 20, pa + ps - 11, 12):
    i1, i2, i3 = struct.unpack_from('<III', d, po + (t - pa))
    if (i1 & 0xfffff000) == 0xe28fc000 and (i2 & 0xfffff000) == 0xe28cc000 and (i3 & 0xfffff000) == 0xe5bcf000:
        if t + 8 + plt.imm(i1) + plt.imm(i2) + (i3 & 0xfff) in want: stubs.add(t)
if not stubs:
    sys.exit("%s : symbole trouvé mais aucun stub .plt ne le vise" % lib)
tva, toff, tsz = secs['.text']
md = Cs(CS_ARCH_ARM, CS_MODE_THUMB); md.detail = True
PC = ('pc', 'r15')
def u32(a): return struct.unpack_from('<I', d, a)[0] if 0 <= a + 4 <= len(d) else None
regs = {}
# balayage linéaire (resynchronisé à chaque push de prologue)
code = d[toff:toff + tsz]
def instructions():
    pos = 0
    while pos < len(code):
        last = pos
        for ins in md.disasm(code[pos:], toff + pos):
            last = ins.address + ins.size - toff
            yield ins
        pos = last + 2          # octet non décodable (table littérale) : on saute et on reprend
for ins in instructions():
    m = ins.mnemonic.split('.')[0]; ops = ins.operands
    try:
        if m == 'push' and ins.op_str.find('lr') >= 0: regs = {}
        if m in ('mov', 'movs', 'movw') and len(ops) == 2 and ops[1].type == ARM_OP_IMM:
            regs[ins.reg_name(ops[0].reg)] = ops[1].imm & 0xffffffff
        elif m in ('mov', 'movs') and len(ops) == 2 and ops[1].type == ARM_OP_REG:
            regs[ins.reg_name(ops[0].reg)] = regs.get(ins.reg_name(ops[1].reg))
        elif m == 'movt' and regs.get(ins.reg_name(ops[0].reg)) is not None:
            r = ins.reg_name(ops[0].reg); regs[r] = (regs[r] & 0xffff) | (ops[1].imm << 16)
        elif m == 'ldr' and ops[1].type == ARM_OP_MEM and ins.reg_name(ops[1].mem.base) in PC:
            regs[ins.reg_name(ops[0].reg)] = u32(((ins.address + 4) & ~3) + ops[1].mem.disp)
        elif m == 'add' and len(ops) == 2 and ops[1].type == ARM_OP_REG and ins.reg_name(ops[1].reg) in PC:
            r = ins.reg_name(ops[0].reg); v = regs.get(r)
            regs[r] = None if v is None else (v + ins.address + 4) & 0xffffffff
        elif m in ('blx', 'bl'):
            if ops[0].type == ARM_OP_IMM and ops[0].imm in stubs:
                print(os.path.basename(lib), '%x' % ins.address, *[('%#x' % regs[r]) if regs.get(r) is not None else '?' for r in ('r0', 'r1', 'r2', 'r3')])
            for r in ('r0', 'r1', 'r2', 'r3', 'r12'): regs[r] = None
        elif m in ('b', 'bx', 'pop'): pass
        else:
            if ops and ops[0].type == ARM_OP_REG and m not in ('cmp', 'tst', 'str', 'strb', 'strh', 'cbz', 'cbnz', 'it'):
                r = ins.reg_name(ops[0].reg)
                if m not in ('mov', 'movs', 'movw', 'movt', 'ldr', 'add'): regs[r] = None
    except Exception:
        pass
