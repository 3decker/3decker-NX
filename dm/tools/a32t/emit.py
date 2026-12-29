"""What the a32 translator's emitters do not have: the Thumb forms of their own ('thumb_*', thumb.py) and, for a game with `a32_thumb on`, the vector VRINT
instructions (more() adds them to EMITTERS while one of its modules is translated, so no other game's translation knows of them)."""
import contextlib

from a32 import a64 as A
from a32 import emit_branch, emit_dp, emit_mem, emit_misc, emit_neon, emit_vfp   # noqa: F401  (they register their emitters)
from a32.ctx import Exit
from a32.emit_dp import operand2, pc_write, set_nz
from a32.emit_mem import LOADS, STORES
from a32.regmap import W15, W16, W17, ZR
from a32.translate import EMITTERS, T

THUMB = {}


def thumb(*names):
    def reg(fn):
        for n in names: THUMB[n] = fn
        return fn
    return reg


class TT(T):
    """One Thumb instruction being translated. pc is four less than an A32 instruction's would be (Thumb reads its pc as its own address + 4, A32 as + 8),
    so the shared emitters read the right one; at is the instruction's address, next the address after it"""

    def __init__(self, out, at, op, insn, aligned=False):
        super().__init__(out, ((at & ~3) if aligned else at) - 4, op.word, insn)
        self.at, self.next = at, at + op.size

    def undef(self):
        self.out.undefs.append((self.at | 1, self.word))
        self.exit(Exit.UNDEF, self.at | 1, self.word)

    def branch_to(self, target):
        """target: odd for Thumb code, even for A32 code. The translation of either is known (out.host), or placed later (out.known), or the host looks it up"""
        host = self.out.host(target)
        if host is not None: self.emit(A.b(self.here, host))
        elif target in self.out.known:
            self.out.fixups.append((len(self.out.words), target))
            self.emit(A.nop())
        else: self.exit(Exit.THUMB if target & 1 else Exit.LOOKUP, target)


def _adr(d, frm, to): return 0x10000000 | (to - frm & 3) << 29 | (to - frm >> 2 & 0x7FFFF) << 5 | d


@thumb('thumb_undef')
def undef(t): t.undef()


@thumb('thumb_udf')
def udf(t): t.exit(Exit.UNDEF, t.at | 1, t.word)   # a deliberate trap


@thumb('thumb_it')
def it(t): t.emit(A.nop())


@thumb('thumb_svc')
def svc(t): t.exit(Exit.SVC, t.next | 1, t.f['v'])


@thumb('thumb_bkpt')
def bkpt(t): t.exit(Exit.BKPT, t.at | 1, t.f['v'])


@thumb('thumb_b')
def b(t): t.branch_to(t.f['to'] | 1)   # its condition is the caller's (module.py)


@thumb('thumb_bl')
def bl(t):
    t.gaddr(14, t.next | 1)
    t.branch_to(t.f['to'] | 1)


@thumb('thumb_blx')
def blx(t):   # into A32 code
    t.gaddr(14, t.next | 1)
    t.branch_to(t.f['to'])


@thumb('thumb_bx')
def bx(t):
    if t.f['m'] == 15: return t.branch_to(t.at + 4 & ~3)   # bx pc: A32 code follows
    t.emit(A.mov_reg(W15, t.f['m']))
    pc_write(t)


@thumb('thumb_blx_reg')
def blx_reg(t):
    if t.f['m'] == 15: return t.undef()
    t.emit(A.mov_reg(W15, t.f['m']))
    t.gaddr(14, t.next | 1)
    pc_write(t)


@thumb('thumb_mov_pc', 'thumb_add_pc')
def to_pc(t):
    """mov pc, rm and add pc, rm stay in Thumb whatever bit 0 is"""
    m = t.f['m']
    if m == 15: return t.undef()
    if t.insn.name == 'thumb_add_pc':
        t.gaddr(W16, t.at + 4)
        t.emit(A.add_reg(W15, W16, m))
    else: t.emit(A.mov_reg(W15, m))
    t.emit(A.movz(W16, 1), A.orr_reg(W15, W15, W16))
    pc_write(t)


@thumb('thumb_cbz')
def cbz(t):
    at = len(t.out.words)
    t.emit(A.nop())
    t.branch_to(t.f['to'] | 1)
    t.out.words[at] = (A.cbz if t.f['nz'] else A.cbnz)(t.f['n'], t.out.host_pc + 4 * at, t.here)   # the other way: over the branch


@thumb('thumb_adr')
def adr(t):
    if t.f['d'] == 15: return t.undef()
    t.gaddr(t.f['d'], t.f['at'])


@thumb('thumb_orn_reg', 'thumb_orn_imm')
def orn(t):
    f = t.f
    (r, sh, amt), carry = operand2(t, bool(f['S']), True)
    t.emit(A.orn_reg(f['d'], f['n'], r, sh, amt))
    if f['S']: set_nz(t, f['d'], carry)


@thumb('thumb_tb')
def tb(t):
    """tbb / tbh. With the table's bound known (module.py put its targets in 'to'): a table of host branches; else the guest's table is read"""
    f, m, to = t.f, t.f['m'], t.f.get('to')
    if m in (13, 15): return t.undef()
    if to:
        t.const(W16, len(to))
        t.emit(A.sub_reg(W16, m, W16, sf=1))
        over = len(t.out.words)
        t.emit(A.nop(), _adr(W17, 0, 12), A.add_reg(W17, W17, m, 'lsl', 2, sf=1), A.br(W17))
        exits = []
        for k in to:   # one word each: a branch to the target, or to its exit after the table
            host = t.out.host(k)
            if host is None and k in t.out.known: t.out.fixups.append((len(t.out.words), k))
            if host is None and k not in t.out.known: exits.append((len(t.out.words), k))
            t.emit(A.b(t.here, host) if host is not None else A.nop())
        for at, k in exits:
            t.out.words[at] = A.b(t.out.host_pc + 4 * at, t.here)
            t.exit(Exit.THUMB, k)
        t.out.words[over] = A.tbz(W16, 63, t.out.host_pc + 4 * over, t.here)   # past the table: the check before it was not what it seemed
        return t.exit(Exit.UNDEF, t.at | 1, t.word)
    n = f['n']
    if n == 15: t.gaddr(W17, t.at + 4); n = W17
    t.emit(A.add_reg(W16, n, m, 'lsl', f['h']), A.ldst_imm('ldrh' if f['h'] else 'ldrb', W16, W16, 0))
    t.gaddr(W15, t.at + 5)
    t.emit(A.add_reg(W15, W15, W16, 'lsl', 1))
    pc_write(t)


@thumb('thumb_ldst_reg')
def ldst_reg(t):
    f, op, tt = t.f, t.f['op'], t.f['t']
    if f['m'] in (13, 15) or tt == 15 and op != 'LDR': return t.undef()
    t.emit(A.add_reg(W16, f['n'], f['m'], 'lsl', f['v']),
           A.ldst_imm(LOADS.get(op) or STORES[op], tt if tt != 15 else W15, W16, 0))
    if tt == 15: pc_write(t)


@thumb('thumb_dual')
def dual(t):
    f = t.f
    n, a, b2, imm = f['n'], f['t'], f['t2'], f['v'] if f['u'] else -f['v']
    if 15 in (a, b2) or (f['load'] and a == b2) or f['w'] and n in (a, b2, 15): return t.undef()
    if n == 15:
        if not f['load']: return t.undef()
        t.gaddr(W17, (t.at + 4 & ~3) + imm)
    elif f['p'] and imm: t.emit(A.add_imm(W17, n, imm) if imm >= 0 else A.sub_imm(W17, n, -imm))
    else: t.emit(A.mov_reg(W17, n))
    fn = A.ldr_imm if f['load'] else A.str_imm
    t.emit(fn(a, W17, 0), fn(b2, W17, 4))
    if f['w']: t.emit(A.mov_reg(n, W17) if f['p'] else A.add_imm(n, n, imm) if imm >= 0 else A.sub_imm(n, n, -imm))


def _ex(t, *regs):
    """the exclusives' address in w16; None after an UNDEF exit"""
    if 15 in regs or 15 == t.f['n']: t.undef(); return None
    v = t.f.get('v', 0)
    t.emit(A.add_imm(W16, t.f['n'], v) if v else A.mov_reg(W16, t.f['n']))
    return W16


@thumb('thumb_ldrex')
def ldrex(t):
    if (n := _ex(t, t.f['d'])) is not None: t.emit(A.ldaxr(t.f['d'], n))


@thumb('thumb_strex')
def strex(t):
    d, m = t.f['d'], t.f['m']
    if d in (m, t.f['n']): return t.undef()
    if (n := _ex(t, d, m)) is not None: t.emit(A.stlxr(W17, m, n), A.mov_reg(d, W17))


@thumb('thumb_ldrexd')
def ldrexd(t):
    if t.f['t'] == t.f['t2']: return t.undef()
    if (n := _ex(t, t.f['t'], t.f['t2'])) is not None: t.emit(A.ldaxp(t.f['t'], t.f['t2'], n))


@thumb('thumb_strexd')
def strexd(t):
    d, a, b2 = t.f['d'], t.f['t'], t.f['t2']
    if d in (a, b2, t.f['n']): return t.undef()
    if (n := _ex(t, d, a, b2)) is not None: t.emit(A.stlxp(W17, a, b2, n), A.mov_reg(d, W17))


FRINT = {'N': 0x0E218800, 'M': 0x0E219800, 'P': 0x0EA18800, 'Z': 0x0EA19800, 'A': 0x2E218800, 'X': 0x2E219800}


def vrint(t):
    """VRINT{N,X,A,Z,M,P}.F32 on a D or Q register"""
    f = t.f
    rr = emit_neon.regs3(t, ('d', 'm'))
    if rr is None: return
    if f['z'] != 2: return t.undef()   # .F16 is ARMv8.2's
    d, m = rr
    emit_neon.vload(t, f['Q'], emit_neon.V1, m)
    emit_neon._standard_fpcr(t)
    t.emit(FRINT[t.insn.name[-1]] | f['Q'] << 30 | emit_neon.V1 << 5 | emit_neon.V0)
    emit_neon._guest_fpcr(t)
    emit_neon.vstore(t, f['Q'], emit_neon.V0, d)


MORE = {f'v8_VRINT{k}': vrint for k in FRINT}


@contextlib.contextmanager
def more():
    """the added emitters, in the a32 translator's table for as long as this lasts"""
    new = {k: v for k, v in MORE.items() if k not in EMITTERS}
    EMITTERS.update(new)
    try: yield
    finally:
        for k in new: del EMITTERS[k]
