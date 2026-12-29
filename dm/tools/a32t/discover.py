"""Which bytes of a 32-bit module's text are Thumb code: from the odd targets the a32 discovery found and the BLX words that call a function which saves
lr (a literal can look like a BLX too, so a call the A32 walk did not reach needs that), down the direct branches, the calls and the tbb / tbh tables.
The roots by the prologue and the table's bound from its cmp are after seedds/nxnative's arm32_thumb.py (MIT, see NOTICE)."""
import struct
from typing import NamedTuple

from a32.decode import Insn
from a32.discover import _writes

from .thumb import AL, decode, it_conds, sext

TABLE_LOOKBACK = 40   # instructions before a tbb / tbh searched for its cmp and its table's address


class Item(NamedTuple):
    op: object         # thumb.Op
    cond: int          # the condition it runs under (its IT block's, or a branch's own)
    in_it: bool


class Found(NamedTuple):
    items: dict        # address -> Item
    arm: set           # the A32 addresses its code calls or jumps to
    unbounded: list    # tables whose bound was not found


def saves_lr(img, at):
    """push {.., lr} or stmdb sp!, {.., lr} at at"""
    return img[at + 1] == 0xB5 or img[at:at + 2] == b'\x2d\xe9' and img[at + 3] >> 6 & 1


def blx_target(w, at): return at + 8 + sext((w & 0xFFFFFF) << 2 | w >> 23 & 2, 26)


def blx_words(img, lo, size):
    """(address, Thumb target) of every word in text that is a BLX (immediate)"""
    for i, (w,) in enumerate(struct.iter_unpack('<I', img[lo:lo + size - size % 4])):
        if w >> 25 == 0x7D and lo <= (to := blx_target(w, lo + 4 * i)) <= lo + size - 4: yield lo + 4 * i, to


def roots(img, lo, size, reached, thumb):
    """Thumb addresses, the surest first: a call into a prologue, a call the A32 walk reached, then the odd addresses it met elsewhere"""
    calls = list(blx_words(img, lo, size))
    first = [to for _, to in sorted(calls, key=lambda c: c[0] not in reached) if saves_lr(img, to)]
    return list(dict.fromkeys(first + [to for at, to in calls if at in reached] + sorted(v & ~1 for v in thumb)))


def leaves(name, f):
    """whether nothing after the instruction runs when its condition holds"""
    if name in ('thumb_b', 'thumb_bx', 'thumb_mov_pc', 'thumb_add_pc', 'thumb_tb', 'thumb_udf', 'thumb_undef'): return True
    if name.startswith('arm_LDM'): return bool(f['x'] >> 15 & 1)
    return name.startswith(('arm_LDR', 'thumb_ldst_reg')) and f.get('t') == 15 and name != 'arm_NOP'


def _table(img, lo, hi, at, f, before):
    """the targets of the tbb / tbh at at, or None: its index is bounded by a cmp before it, its table follows it or an adr made its address"""
    base, m, scale = f['n'], f['m'], 1 + f['h']
    table, count, below = at + 4 if base == 15 else None, None, 1
    p = at
    for _ in range(TABLE_LOOKBACK):
        p = before.get(p)
        if p is None: return None
        op, g = p[1].op, p[1].op.f
        if op.name == 'thumb_b' and p[1].cond == 2: below = 0   # bhs to the default: the bound itself is out
        if op.name == 'thumb_adr' and g['d'] == base and table is None: table = g['at']
        elif op.name == 'arm_CMP_imm' and g['n'] == m and count is None: count = g['v'] + below
        elif count is None and _writes(Insn(op.name, g), m) or table is None and _writes(Insn(op.name, g), base): return None
        if table is not None and count is not None: break
        p = p[0]
    if table is None or count is None or not 0 < count <= 4096 or not lo <= table <= hi - count * scale: return None
    return [at + 4 + 2 * v | 1 for v in struct.unpack_from(f'<{count}{"H" if scale == 2 else "B"}', img, table)]


def walk(img, lo, size, starts):
    hi, items, arm, unbounded, before = lo + size, {}, set(), [], {}
    work = list(reversed(starts))
    while work:
        at, conds = work.pop(), []
        while lo <= at <= hi - 2 and at not in items:
            inside = bool(conds)
            op = decode(img, at, inside)
            cond = conds.pop(0) if inside else AL
            name, f = op.name, op.f
            if name == 'thumb_b' and not inside: cond = f['c']
            if inside and (name in ('thumb_it', 'thumb_cbz', 'thumb_svc') or name == 'thumb_b' and f['c'] != AL
                           or conds and (leaves(name, f) or name.startswith('thumb_bl'))):   # only a block's last instruction may leave it
                op = op._replace(name='thumb_undef', f={}); name, f = op.name, op.f
            if name == 'thumb_tb':
                if (to := _table(img, lo, hi, at, f, before)) is None: unbounded.append(at)
                else:
                    op = op._replace(f={**f, 'to': to}); work += [k & ~1 for k in to]
            items[at] = item = Item(op, cond, inside)
            if name == 'thumb_it': conds = it_conds(op.word)
            elif name in ('thumb_b', 'thumb_bl', 'thumb_cbz'): work.append(f['to'])
            elif name == 'thumb_blx': arm.add(f['to'])
            elif name == 'thumb_bx' and f['m'] == 15: arm.add(at + 4 & ~3)
            if leaves(name, f) and cond == AL: break
            before[at + op.size] = (at, item)
            at += op.size
    return Found(items, {a for a in arm if lo <= a < hi and a % 4 == 0}, unbounded)
