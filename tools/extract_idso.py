#!/usr/bin/env python3
"""Extrait les enregistrements IdSoTable::add(table, id, so, classe) de libObj.so :
émulation minimale Thumb-2 (mov/movw/ldr littéral/add pc/str-ldr [r7+x]) avant chaque appel PLT.
usage: extract_idso.py <libObj.so> <stub_plt_hex> <fichier_appels.txt> > sortie.tsv"""
import sys, struct, re
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB
from capstone.arm import ARM_OP_IMM, ARM_OP_REG, ARM_OP_MEM

if len(sys.argv) < 4:
    sys.exit(__doc__)
lib, stub = sys.argv[1], int(sys.argv[2], 16)
IDGEN = int(sys.argv[4], 16) if len(sys.argv) > 4 else 0x19d87c   # stub PLT d'IdGenerator::Get
PC = ('pc', 'r15')
calls = sorted(int(x, 16) for x in open(sys.argv[3]).read().split())
if not calls:
    sys.exit("aucune adresse d'appel dans %s" % sys.argv[3])
d = open(lib, 'rb').read()
md = Cs(CS_ARCH_ARM, CS_MODE_THUMB); md.detail = True

def cstr(a):
    if a < 0 or a >= len(d): return None
    e = d.find(b'\0', a)
    s = d[a:e]
    return s.decode('latin-1') if 0 < len(s) < 80 and all(32 <= c < 127 for c in s) else None

def u32(a): return struct.unpack_from('<I', d, a)[0]

def run(start, end):
    """émule [start,end) ; renvoie liste (adresse_appel, r1, r2, r3)"""
    regs, stack, out = {}, {}, []
    code = d[start:end + 8]
    for ins in md.disasm(code, start):
        m, ops = ins.mnemonic, ins.operands
        base = m.split('.')[0]
        def R(i): return ins.reg_name(ops[i].reg)
        try:
            if base in ('mov', 'movs', 'movw') and len(ops) == 2 and ops[1].type == ARM_OP_IMM:
                regs[R(0)] = ops[1].imm & 0xffffffff
            elif base == 'mvn' and len(ops) == 2 and ops[1].type == ARM_OP_IMM:
                regs[R(0)] = (~ops[1].imm) & 0xffffffff
            elif base in ('mov', 'movs') and len(ops) == 2 and ops[1].type == ARM_OP_REG:
                regs[R(0)] = regs.get(R(1))
            elif base == 'movt' and R(0) in regs and regs[R(0)] is not None:
                regs[R(0)] = (regs[R(0)] & 0xffff) | (ops[1].imm << 16)
            elif base == 'ldr' and ops[1].type == ARM_OP_MEM:
                mem = ops[1].mem
                if ins.reg_name(mem.base) in PC:
                    a = ((ins.address + 4) & ~3) + mem.disp
                    regs[R(0)] = u32(a)
                elif ins.reg_name(mem.base) in ('r7', 'sp'):
                    regs[R(0)] = stack.get((ins.reg_name(mem.base), mem.disp))
                else:
                    regs[R(0)] = None
            elif base == 'str' and ops[1].type == ARM_OP_MEM:
                mem = ops[1].mem
                if ins.reg_name(mem.base) in ('r7', 'sp'):
                    stack[(ins.reg_name(mem.base), mem.disp)] = regs.get(R(0))
            elif base == 'add' and len(ops) == 2 and ops[1].type == ARM_OP_REG and ins.reg_name(ops[1].reg) in PC:
                v = regs.get(R(0))
                regs[R(0)] = None if v is None else (v + ins.address + 4) & 0xffffffff
            elif base == 'add' and len(ops) == 3 and ops[2].type == ARM_OP_REG and ins.reg_name(ops[2].reg) in PC:
                v = regs.get(R(1))
                regs[R(0)] = None if v is None else (v + ins.address + 4) & 0xffffffff
            elif base in ('blx', 'bl'):
                tgt = ops[0].imm if ops[0].type == ARM_OP_IMM else None
                if tgt == stub:
                    out.append((ins.address, regs.get('r1'), regs.get('r2'), regs.get('r3')))
                idv = None
                if tgt == IDGEN and regs.get('r0') is not None:
                    st = cstr(regs['r0'])
                    if st and st.startswith('@M'):
                        idv = -2 if st[:5] == '@MFFE' else int(st[2:5], 16)
                for r in ('r0', 'r1', 'r2', 'r3', 'r12'): regs[r] = None
                if idv is not None: regs['r0'] = idv & 0xffffffff
        except Exception:
            pass
    return out

# regroupe les appels en blocs contigus (écart < 0x400) et émule chaque bloc depuis un peu avant
blocks, cur = [], [calls[0]]
for c in calls[1:]:
    if c - cur[-1] < 0x400:
        cur.append(c)
    else:
        blocks.append(cur)
        cur = [c]
blocks.append(cur)
seen = set()
for b in blocks:
    start = b[0] - 0x60
    for (a, r1, r2, r3) in run(start, b[-1] + 8):
        if a in seen or a not in set(calls): continue
        seen.add(a)
        print('%x\t%s\t%s\t%s' % (a, ('%#x' % r1) if r1 is not None else '?', cstr(r2) if r2 else '?', cstr(r3) if r3 else '?'))
