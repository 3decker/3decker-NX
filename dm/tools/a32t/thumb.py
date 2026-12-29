"""The Thumb-1 and Thumb-2 decoder: one instruction at a guest address -> an Op, named after the A32 instruction of the same work with that one's fields
(dm/tools/a32/arm_table.py), so the a32 translator's emitters do the work; the forms A32 does not have (or has with other rules) get a name of their
own, 'thumb_*' (emit.py). VFP and Advanced SIMD words are A32's with other top bits (to_arm). What is not decoded is 'thumb_undef': it stops at run time
and says where. Standard library only: this runs in the phone's Prepare."""
import struct
from typing import NamedTuple

from a32.decode import decode_any

AL = 14


class Op(NamedTuple):
    size: int          # 2 or 4
    word: int          # the instruction, its first halfword on top when there are two
    name: str
    f: dict


def u16(img, at): return struct.unpack_from('<H', img, at)[0]
def sext(v, bits): return v - (1 << bits) if v >> (bits - 1) & 1 else v
def is32(h): return h >> 11 >= 29


def it_conds(w):
    """the conditions of the instructions after an IT (its first condition, then T or E for each of the mask's bits above its lowest one)"""
    first, mask = w >> 4 & 15, w & 15
    n = 4 - (mask & -mask).bit_length() + 1
    out = [first] + [first & 14 | mask >> (4 - k) & 1 for k in range(1, n)]
    return [AL if c == 15 else c for c in out]


def expand_imm(c12):
    """ThumbExpandImm_C -> the a32 emitters' immediate fields: v is the whole value; r = 0 leaves the carry as it is, r = 16 (a rotation by 32) makes it the
    value's bit 31, as a rotated Thumb immediate's is"""
    b = c12 & 0xFF
    if c12 >> 10 == 0:
        return {'v': (b, b << 16 | b, b << 24 | b << 8, b * 0x01010101)[c12 >> 8 & 3], 'r': 0}
    rot, v = c12 >> 7, 0x80 | c12 & 0x7F
    return {'v': (v >> rot | v << (32 - rot)) & 0xFFFFFFFF, 'r': 16}


def to_arm(w):
    """a 32-bit Thumb coprocessor or Advanced SIMD word as the A32 word of the same instruction"""
    if w >> 24 & 0xEF == 0xEF: return 0xF2000000 | (w >> 28 & 1) << 24 | w & 0xFFFFFF
    if w >> 24 == 0xF9: return 0xF4000000 | w & 0xFFFFFF
    return w


SHIFT_OP = ('AND', 'EOR', 'LSL', 'LSR', 'ASR', 'ADC', 'SBC', 'ROR', 'TST', 'RSB', 'CMP', 'CMN', 'ORR', 'MUL', 'BIC', 'MVN')
REG_LDST = ('STR', 'STRH', 'STRB', 'LDRSB', 'LDR', 'LDRH', 'LDRB', 'LDRSH')
IMM_LDST = {12: ('STR', 4), 13: ('LDR', 4), 14: ('STRB', 1), 15: ('LDRB', 1), 16: ('STRH', 2), 17: ('LDRH', 2)}


def dec16(w, pc, in_it):
    s, top = 0 if in_it else 1, w >> 11
    lo = lambda at: w >> at & 7
    if top < 3: return 'arm_MOV_reg', {'S': s, 'd': lo(0), 'm': lo(3), 'v': w >> 6 & 31, 'r': top}
    if top == 3:
        op = 'SUB' if w >> 9 & 1 else 'ADD'
        if w >> 10 & 1: return f'arm_{op}_imm', {'S': s, 'd': lo(0), 'n': lo(3), 'v': lo(6), 'r': 0}
        return f'arm_{op}_reg', {'S': s, 'd': lo(0), 'n': lo(3), 'm': lo(6), 'v': 0, 'r': 0}
    if top < 8:
        r, f = lo(8), {'v': w & 0xFF, 'r': 0}
        if top == 4: return 'arm_MOV_imm', {'S': s, 'd': r, **f}
        if top == 5: return 'arm_CMP_imm', {'n': r, **f}
        return ('arm_ADD_imm' if top == 6 else 'arm_SUB_imm'), {'S': s, 'd': r, 'n': r, **f}
    if top == 8:
        if not w >> 10 & 1:
            op, d, m = SHIFT_OP[w >> 6 & 15], lo(0), lo(3)
            if op in ('LSL', 'LSR', 'ASR', 'ROR'): return 'arm_MOV_rsr', {'S': s, 'd': d, 'm': d, 's': m, 'r': ('LSL', 'LSR', 'ASR', 'ROR').index(op)}
            if op == 'RSB': return 'arm_RSB_imm', {'S': s, 'd': d, 'n': m, 'v': 0, 'r': 0}
            if op == 'MUL': return 'arm_MUL', {'S': s, 'd': d, 'm': d, 'n': m}
            if op in ('TST', 'CMP', 'CMN'): return f'arm_{op}_reg', {'n': d, 'm': m, 'v': 0, 'r': 0}
            if op == 'MVN': return 'arm_MVN_reg', {'S': s, 'd': d, 'm': m, 'v': 0, 'r': 0}
            return f'arm_{op}_reg', {'S': s, 'd': d, 'n': d, 'm': m, 'v': 0, 'r': 0}
        op, d, m = w >> 8 & 3, w >> 4 & 8 | lo(0), w >> 3 & 15
        if op == 3:
            if w & 7: return None
            return ('thumb_blx_reg' if w >> 7 & 1 else 'thumb_bx'), {'m': m}
        if op == 1: return 'arm_CMP_reg', {'n': d, 'm': m, 'v': 0, 'r': 0}
        if d == 15: return ('thumb_mov_pc' if op else 'thumb_add_pc'), {'m': m}
        if op == 0: return 'arm_ADD_reg', {'S': 0, 'd': d, 'n': d, 'm': m, 'v': 0, 'r': 0}
        return 'arm_MOV_reg', {'S': 0, 'd': d, 'm': m, 'v': 0, 'r': 0}
    if top == 9: return 'arm_LDR_lit', {'u': 1, 't': lo(8), 'v': (w & 0xFF) * 4}
    if top < 12:
        return f'arm_{REG_LDST[w >> 9 & 7]}_reg', {'p': 1, 'u': 1, 'w': 0, 't': lo(0), 'n': lo(3), 'm': lo(6), 'v': 0, 'r': 0}
    if top in IMM_LDST:
        op, scale = IMM_LDST[top]
        return f'arm_{op}_imm', {'p': 1, 'u': 1, 'w': 0, 't': lo(0), 'n': lo(3), 'v': (w >> 6 & 31) * scale}
    if top in (18, 19): return ('arm_LDR_imm' if top == 19 else 'arm_STR_imm'), {'p': 1, 'u': 1, 'w': 0, 't': lo(8), 'n': 13, 'v': (w & 0xFF) * 4}
    if top == 20: return 'thumb_adr', {'d': lo(8), 'at': (pc + 4 & ~3) + (w & 0xFF) * 4}
    if top == 21: return 'arm_ADD_imm', {'S': 0, 'd': lo(8), 'n': 13, 'v': (w & 0xFF) * 4, 'r': 0}
    if top in (22, 23): return misc16(w, pc)
    if top in (24, 25):
        n, regs = lo(8), w & 0xFF
        return ('arm_LDM' if top == 25 else 'arm_STM'), {'w': 0 if top == 25 and regs >> n & 1 else 1, 'n': n, 'x': regs}
    if top in (26, 27):
        c = w >> 8 & 15
        if c == 14: return 'thumb_udf', {}
        if c == 15: return 'thumb_svc', {'v': w & 0xFF}
        return 'thumb_b', {'c': c, 'to': pc + 4 + sext((w & 0xFF) << 1, 9)}
    if top == 28: return 'thumb_b', {'c': AL, 'to': pc + 4 + sext((w & 0x7FF) << 1, 12)}
    return None


def misc16(w, pc):
    k = w >> 8 & 15
    if k == 0: return ('arm_SUB_imm' if w >> 7 & 1 else 'arm_ADD_imm'), {'S': 0, 'd': 13, 'n': 13, 'v': (w & 0x7F) * 4, 'r': 0}
    if k & 5 == 1: return 'thumb_cbz', {'n': w & 7, 'nz': w >> 11 & 1, 'to': pc + 4 + (w >> 9 & 1) * 64 + (w >> 3 & 31) * 2}
    if k == 2: return 'arm_' + ('SXTH', 'SXTB', 'UXTH', 'UXTB')[w >> 6 & 3], {'d': w & 7, 'm': w >> 3 & 7, 'r': 0}
    if k in (4, 5): return ('arm_STMDB', {'w': 1, 'n': 13, 'x': w & 0xFF | (w >> 8 & 1) << 14}) if w & 0x1FF else None
    if k in (12, 13): return ('arm_LDM', {'w': 1, 'n': 13, 'x': w & 0xFF | (w >> 8 & 1) << 15}) if w & 0x1FF else None
    if k == 10 and w >> 6 & 3 != 2: return 'arm_' + ('REV', 'REV16', '', 'REVSH')[w >> 6 & 3], {'d': w & 7, 'm': w >> 3 & 7}
    if k == 14: return 'thumb_bkpt', {'v': w & 0xFF}
    if k == 15: return ('thumb_it', {}) if w & 15 else ('arm_NOP', {})   # a hint: nop, yield, wfe, wfi, sev
    return None


DP_OP = {0: 'AND', 1: 'BIC', 2: 'ORR', 3: 'ORN', 4: 'EOR', 8: 'ADD', 10: 'ADC', 11: 'SBC', 13: 'SUB', 14: 'RSB'}
DP_TEST = {'AND': 'TST', 'EOR': 'TEQ', 'ADD': 'CMN', 'SUB': 'CMP'}


def dp32(op, s, n, d, form, f):
    """a 32-bit data-processing instruction (its operand's fields in f) by its A32 name"""
    name = DP_OP.get(op)
    if name is None: return None
    if d == 15:
        if not s or name not in DP_TEST or n == 15: return None
        return f'arm_{DP_TEST[name]}_{form}', {'n': n, **f}
    if n == 15:
        if name not in ('ORR', 'ORN'): return None
        return f'arm_{"MOV" if name == "ORR" else "MVN"}_{form}', {'S': s, 'd': d, **f}
    return (f'thumb_orn_{form}' if name == 'ORN' else f'arm_{name}_{form}'), {'S': s, 'd': d, 'n': n, **f}


def dec32(h1, h2, pc):
    w = h1 << 16 | h2
    if w >> 24 & 0xEF == 0xEF or w >> 24 == 0xF9 and not h1 >> 4 & 1: return coproc(w)   # Advanced SIMD
    top = h1 >> 11 & 3
    if h1 >> 10 & 1 and top in (1, 3): return coproc(w)
    if top == 1:
        n = h1 & 15
        if h1 >> 9 & 1:
            s, d, imm5, typ, m = h1 >> 4 & 1, h2 >> 8 & 15, h2 >> 10 & 28 | h2 >> 6 & 3, h2 >> 4 & 3, h2 & 15
            if h1 >> 5 & 15 == 6:   # PKHBT / PKHTB
                if s or typ & 1: return None
                return ('arm_PKHTB' if typ else 'arm_PKHBT'), {'n': n, 'd': d, 'm': m, 'v': imm5}
            return dp32(h1 >> 5 & 15, s, n, d, 'reg', {'m': m, 'v': imm5, 'r': typ})
        if not h1 >> 6 & 1:
            mode = {1: '', 2: 'DB'}.get(h1 >> 7 & 3)
            if mode is None: return None
            return f'arm_{"LDM" if h1 >> 4 & 1 else "STM"}{mode}', {'w': h1 >> 5 & 1, 'n': n, 'x': h2}
        return dual_exclusive(h1, h2, pc)
    if top == 2:
        if h2 >> 15: return branch32(h1, h2, pc)
        n, d, c12 = h1 & 15, h2 >> 8 & 15, (h1 >> 10 & 1) << 11 | (h2 >> 12 & 7) << 8 | h2 & 0xFF
        if not h1 >> 9 & 1: return dp32(h1 >> 5 & 15, h1 >> 4 & 1, n, d, 'imm', expand_imm(c12))
        return plain_imm(h1, h2, pc, n, d, c12)
    if h1 >> 9 & 1: return data_reg(h1, h2)
    return load_store(h1, h2, pc)


def coproc(w):
    arm = to_arm(w)
    i = decode_any(arm)
    if i is None or not i.name.startswith(('vfp_', 'asimd_', 'v8_', 'arm_MRC', 'arm_MCR')) or i.name.startswith(('arm_MRRC', 'arm_MCRR')): return None
    return i.name, {**i.fields, 'arm': arm}


def dual_exclusive(h1, h2, pc):
    n, t, t2, load = h1 & 15, h2 >> 12, h2 >> 8 & 15, h1 >> 4 & 1
    p, u, wb = h1 >> 8 & 1, h1 >> 7 & 1, h1 >> 5 & 1
    if p or wb: return 'thumb_dual', {'load': load, 'n': n, 't': t, 't2': t2, 'p': p, 'u': u, 'w': wb, 'v': (h2 & 0xFF) * 4}
    if not u:   # LDREX / STREX with an offset
        if load: return 'thumb_ldrex', {'n': n, 'd': t, 'v': (h2 & 0xFF) * 4}
        return 'thumb_strex', {'n': n, 'd': t2, 'm': t, 'v': (h2 & 0xFF) * 4}
    op, rd = h2 >> 4 & 15, h2 & 15
    if op < 2: return ('thumb_tb', {'n': n, 'm': rd, 'h': op}) if load else None
    size = {0: 'B', 1: 'H', 2: '', 3: 'D'}[op & 3]
    kind = {1: 'EX', 2: 'A', 3: 'AEX'}.get(op >> 2)
    if kind is None or kind == 'A' and size == 'D' or kind == 'EX' and size == '': return None
    if size == 'D': return ('thumb_ldrexd', {'n': n, 't': t, 't2': t2}) if load else ('thumb_strexd', {'n': n, 't': t, 't2': t2, 'd': rd})
    if load: return ('arm_LDREX' if kind == 'EX' else f'arm_LD{kind}') + size, {'n': n, 'd': t}
    if kind == 'A': return f'arm_STL{size}', {'n': n, 't': t}
    return ('arm_STREX' if kind == 'EX' else 'arm_STLEX') + size, {'n': n, 'd': rd, 'm': t}


def branch32(h1, h2, pc):
    s, j1, j2 = h1 >> 10 & 1, h2 >> 13 & 1, h2 >> 11 & 1
    far = sext(s << 24 | (1 ^ j1 ^ s) << 23 | (1 ^ j2 ^ s) << 22 | (h1 & 0x3FF) << 12 | (h2 & 0x7FF) << 1, 25)
    if h2 >> 14 & 1:
        if h2 >> 12 & 1: return 'thumb_bl', {'to': pc + 4 + far}
        return None if h2 & 1 else ('thumb_blx', {'to': (pc + 4 & ~3) + far})
    if h2 >> 12 & 1: return 'thumb_b', {'c': AL, 'to': pc + 4 + far}
    c = h1 >> 6 & 15
    if c < 14: return 'thumb_b', {'c': c, 'to': pc + 4 + sext(s << 20 | j2 << 19 | j1 << 18 | (h1 & 63) << 12 | (h2 & 0x7FF) << 1, 21)}
    if h1 & 0xFFF0 == 0xF380 and h2 & 0xF0FF == 0x8000: return 'arm_MSR_reg', {'n': h1 & 15, 'm': h2 >> 8 & 15}
    if h1 == 0xF3EF and h2 & 0xF0FF == 0x8000: return 'arm_MRS', {'d': h2 >> 8 & 15}
    if h1 == 0xF3AF and h2 >> 8 == 0x80: return 'arm_NOP', {}
    if h1 == 0xF3BF and h2 >> 8 == 0x8F:
        name = {2: 'arm_CLREX', 4: 'arm_DSB', 5: 'arm_DMB', 6: 'arm_ISB'}.get(h2 >> 4 & 15)
        return name and (name, {'o': h2 & 15})
    if h1 & 0xFFF0 == 0xF7F0 and h2 >> 12 == 0xA: return 'thumb_udf', {}
    return None


def plain_imm(h1, h2, pc, n, d, c12):
    op = h1 >> 4 & 31
    imm16, imm5, low = (h1 & 15) << 12 | c12, h2 >> 10 & 28 | h2 >> 6 & 3, h2 & 31
    if op in (0, 10):
        if n == 15: return 'thumb_adr', {'d': d, 'at': (pc + 4 & ~3) + (c12 if op == 0 else -c12)}
        return ('arm_ADD_imm' if op == 0 else 'arm_SUB_imm'), {'S': 0, 'd': d, 'n': n, 'v': c12, 'r': 0}
    if op == 4: return 'arm_MOVW', {'d': d, 'v': imm16}
    if op == 12: return 'arm_MOVT', {'d': d, 'v': imm16}
    if op in (16, 18, 24, 26):
        sh = op >> 1 & 1
        if sh and not imm5: return None   # SSAT16 / USAT16
        return ('arm_USAT' if op & 8 else 'arm_SSAT'), {'d': d, 'n': n, 'v': low << 5 | imm5, 'r': sh}
    if op in (20, 28): return ('arm_UBFX' if op == 28 else 'arm_SBFX'), {'d': d, 'n': n, 'v': imm5, 'w': low}
    if op == 22:
        if n == 15: return 'arm_BFC', {'d': d, 'v': low << 5 | imm5}
        return 'arm_BFI', {'d': d, 'n': n, 'v': low << 5 | imm5}
    return None


def data_reg(h1, h2):
    n, a, d, m, op2 = h1 & 15, h2 >> 12, h2 >> 8 & 15, h2 & 15, h2 >> 4 & 15
    if h1 >> 8 & 1: return multiply(h1, h2, n, a, d, m, op2)
    if a != 15: return None
    k = h1 >> 4 & 15
    if k < 8 and op2 == 0: return 'arm_MOV_rsr', {'S': k & 1, 'd': d, 'm': n, 's': m, 'r': k >> 1}
    if k < 6 and op2 >> 3:
        if op2 & 4: return None
        name, f = ('SXTH', 'UXTH', 'SXTB16', 'UXTB16', 'SXTB', 'UXTB')[k], {'d': d, 'm': m, 'r': op2 & 3}
        if n == 15: return 'arm_' + name, f
        return f'arm_{name[:3].replace("XT", "XTA")}{name[3:]}', {**f, 'n': n}
    if k < 8: return None
    if op2 < 8:
        pre, name = {0: 'S', 1: 'Q', 2: 'SH', 4: 'U', 5: 'UQ', 6: 'UH'}.get(op2), {8: 'ADD8', 9: 'ADD16', 10: 'ASX', 12: 'SUB8', 13: 'SUB16', 14: 'SAX'}.get(k)
        return pre and name and (f'arm_{pre}{name}', {'d': d, 'n': n, 'm': m}) or None
    if op2 >= 12: return None
    if k == 8: return 'arm_' + ('QADD', 'QDADD', 'QSUB', 'QDSUB')[op2 & 3], {'d': d, 'n': n, 'm': m}
    if k == 9 and n == m: return 'arm_' + ('REV', 'REV16', 'RBIT', 'REVSH')[op2 & 3], {'d': d, 'm': m}
    if k == 10 and op2 == 8: return 'arm_SEL', {'d': d, 'n': n, 'm': m}
    if k == 11 and op2 == 8 and n == m: return 'arm_CLZ', {'d': d, 'm': m}
    if k in (12, 13) and op2 & 3 != 3: return ('arm_CRC32C' if k == 13 else 'arm_CRC32'), {'z': op2 & 3, 'd': d, 'n': n, 'm': m}
    return None


def multiply(h1, h2, n, a, d, m, op2):
    k = h1 >> 4 & 7
    if not h1 >> 7 & 1:
        if op2 >> 2: return None
        acc = {} if a == 15 else {'a': a}
        x, y = op2 & 1, op2 >> 1 & 1   # as the a32 emitters name them: x is the half of m, y the half of n
        base = {'d': d, 'n': n, 'm': m, **acc}
        if k == 0:
            if op2 == 0: return ('arm_MLA' if acc else 'arm_MUL'), {'S': 0, **base}
            return ('arm_MLS', {'d': d, 'n': n, 'm': m, 'a': a}) if op2 == 1 else None
        if k == 1: return ('arm_SMLAxy' if acc else 'arm_SMULxy'), {**base, 'x': x, 'y': y}
        if y: return None
        if k == 2: return ('arm_SMLAD' if acc else 'arm_SMUAD'), {**base, 'M': x}
        if k == 3: return ('arm_SMLAWy' if acc else 'arm_SMULWy'), {**base, 'y': x}
        if k == 4: return ('arm_SMLSD' if acc else 'arm_SMUSD'), {**base, 'M': x}
        if k == 5: return ('arm_SMMLA' if acc else 'arm_SMMUL'), {**base, 'R': x}
        if k == 6: return ('arm_SMMLS', {'d': d, 'n': n, 'm': m, 'a': a, 'R': x})
        return None if x else (('arm_USADA8' if acc else 'arm_USAD8'), base)
    f = {'S': 0, 'd': d, 'a': a, 'n': n, 'm': m}   # d: the high word's register, a: the low one's
    if op2 == 15 and k in (1, 3): return ('arm_SDIV' if k == 1 else 'arm_UDIV'), {'d': d, 'n': n, 'm': m}
    if op2 == 0 and k in (0, 2, 4, 6): return 'arm_' + {0: 'SMULL', 2: 'UMULL', 4: 'SMLAL', 6: 'UMLAL'}[k], f
    if k == 6 and op2 == 6: return 'arm_UMAAL', f
    if k == 4 and op2 >> 2 == 2: return 'arm_SMLALxy', {**f, 'x': op2 & 1, 'y': op2 >> 1 & 1}
    return None


def load_store(h1, h2, pc):
    n, t, load, size, sign = h1 & 15, h2 >> 12, h1 >> 4 & 1, h1 >> 5 & 3, h1 >> 8 & 1
    if size == 3 or sign and (size == 2 or not load): return None
    if load and t == 15 and size != 2: return 'arm_NOP', {}   # PLD, PLDW, PLI
    op = ('LDR' + ('S' if sign else '') if load else 'STR') + ('B', 'H', '')[size]
    if n == 15: return (f'arm_{op}_lit', {'u': h1 >> 7 & 1, 't': t, 'v': h2 & 0xFFF}) if load else None
    if h1 >> 7 & 1: return f'arm_{op}_imm', {'p': 1, 'u': 1, 'w': 0, 'n': n, 't': t, 'v': h2 & 0xFFF}
    if h2 >> 11 & 1:
        p, u, wb = h2 >> 10 & 1, h2 >> 9 & 1, h2 >> 8 & 1
        if not p and not wb: return None
        return f'arm_{op}_imm', {'p': p, 'u': u, 'w': wb if p else 0, 'n': n, 't': t, 'v': h2 & 0xFF}
    if h2 >> 6 & 31: return None
    return 'thumb_ldst_reg', {'op': op, 'n': n, 't': t, 'm': h2 & 15, 'v': h2 >> 4 & 3}


def decode(img, pc, in_it=False):
    """the instruction at pc (in_it: inside an IT block, where the 16-bit ones do not set the flags)"""
    h = u16(img, pc)
    if not is32(h):
        size, word, r = 2, h, dec16(h, pc, in_it)
    elif pc + 4 > len(img): size, word, r = 2, h, None
    else:
        h2 = u16(img, pc + 2)
        size, word, r = 4, h << 16 | h2, dec32(h, h2, pc)
    return Op(size, word, *(r or ('thumb_undef', {})))
