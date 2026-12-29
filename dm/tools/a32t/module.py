"""A 32-bit module with its Thumb code: a32.module's translation of the A32 code, then the Thumb code's behind it in the same code blob, and at the blob's
end the list that says where each Thumb instruction's translation is:

    (u32 guest offset with bit 0 set, u32 code offset) * n, ascending; u32 n; u32 0; MAGIC (8 bytes)

The files' format is a32's own (dm/host/a32/a32_rt.c reads the list when the magic is there; its words are no A64 instruction, and a translation always
ends in a branch, so a blob without Thumb code never has it). Calls between the two kinds of code go straight to the translation when it is there."""
import struct
from typing import NamedTuple

from a32 import a64 as A
from a32.decode import Insn
from a32.discover import discover_report
from a32.module import JUMP, Translation, translate_module
from a32.nso32 import read_module32
from a32.translate import EMITTERS, _Out

from .discover import blx_target, leaves, roots, walk
from .emit import THUMB, TT, more

MAGIC = struct.pack('<II', 0x00544854, 0x00323354)


class Result(NamedTuple):
    tr: Translation
    entries: list        # (guest offset, code offset) of each Thumb instruction the code can be entered at
    undefs: list         # (guest offset | 1, word) of each one that stops at run time
    unbounded: list      # the tables read at run time


def emit(img, found, base, host_of_arm):
    """the Thumb code's translation, for host code offset base -> (_Out, {address: code offset})"""
    items = found.items
    out = _Out(0, 0, base, 0, None, JUMP)
    out.known = {a | 1 for a, i in items.items() if not i.in_it}
    out.host = lambda target: None if target & 1 else host_of_arm(target)
    at_host, order = {}, sorted(items)
    for k, at in enumerate(order):
        op, cond, _ = items[at]
        at_host[at] = 4 * len(out.words)
        arm = 'arm' in op.f
        t = TT(out, at, op, Insn(op.name, op.f), aligned=arm)
        fn = THUMB.get(op.name) or EMITTERS.get(op.name) or THUMB['thumb_undef']
        if arm: t.word = op.f['arm']
        skip = len(out.words)
        if cond != 14: t.emit(A.nop())
        if fn is THUMB['thumb_undef']: t.word = op.word
        fn(t)
        if cond != 14: out.words[skip] = A.b_cond(cond ^ 1, base + 4 * skip, t.here)
        after = at + op.size
        if (k + 1 == len(order) or order[k + 1] != after) and not (cond == 14 and leaves(op.name, op.f)): t.branch_to(after | 1)   # what falls through goes on where its translation is
    for at, target in out.fixups: out.words[at] = A.b(base + 4 * at, base + at_host[target & ~1])
    return out, at_host


def translate(img, segments, mod=None, progress=None) -> Result:
    mod = mod or read_module32(img)
    lo, size = segments[0]
    if progress: progress('discover')
    known = set()
    while True:   # A32 code that only Thumb code calls is walked too, and may call more Thumb code
        rep = discover_report(mod, img, (lo, size))
        found = walk(img, lo, size, roots(img, lo, size, rep.reached, rep.thumb))
        new = found.arm - rep.reached - known
        if not new: break
        known |= new
        mod = mod._replace(exidx_functions=list(mod.exidx_functions) + sorted(new))
    with more():
        tr = translate_module(img, segments, mod, progress)
        if not found.items: return Result(tr, [], [], [])
        table = struct.unpack(f'<{len(tr.table) // 4}I', tr.table)
        arm = lambda g: table[(g - lo) // 4] or None if lo <= g < lo + size and g % 4 == 0 and (g - lo) // 4 < len(table) else None
        out, at_host = emit(img, found, len(tr.code), arm)
    entries = [(at, len(tr.code) + at_host[at]) for at in sorted(at_host) if not found.items[at].in_it]
    code = bytearray(tr.code) + b''.join(w.to_bytes(4, 'little') for w in out.words)
    relocs = set(tr.relocs)
    at_code = dict(entries)
    for k, host in enumerate(table):   # an A32 call into Thumb: movz/movk w14, then the exit, whose first word becomes a branch to the translation
        if not host: continue
        w, = struct.unpack_from('<I', img, lo + 4 * k)
        if w >> 25 != 0x7D: continue
        to = at_code.get(blx_target(w, lo + 4 * k))
        if to is None or host + 8 not in relocs: continue
        relocs.discard(host + 8)
        struct.pack_into('<I', code, host + 8, A.b(host + 8, to))
    relocs |= {len(tr.code) + r for r in out.relocs}
    for at, host in entries: code += struct.pack('<II', at | 1, host)
    code += struct.pack('<II', len(entries), 0) + MAGIC
    return Result(tr._replace(code=bytes(code), relocs=sorted(relocs)), entries, out.undefs, found.unbounded)
