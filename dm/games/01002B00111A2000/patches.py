"""Hyrule Warriors: Age of Calamity: a battle that never finishes loading (seen by nxnative's players before the Vah Medoh battle, its issue 4663; no report of ours names it).

From nxnative (https://github.com/seedds/nxnative, MIT; seedds and Rob Young, commit 678b7ebe1f): its two searches and its two stubs, for this game alone. nxnative ran them on a Mac with
update 1.4.1, one of the two builds this app takes. Its rewriter has them for every game of the engine; here 1.3.0 gets them only if the searches prove both places there.

KIDS, Koei Tecmo's resource scheduler, reads compressed files ahead into a graphics heap with no limit on how many. Storage faster than the console's fills that heap before the workers unpack
anything; the buffer a texture is uploaded through then has no room, the texture is dropped and its reader waits for ever.
1. Before a read-ahead buffer is taken, the heap is asked for its size and its largest free block. Without room for the buffer and min(16 MiB, a third of the heap) more, the answer is NULL,
   which the scheduler already handles: it reads that file directly.
2. An upload buffer that finds no room is asked for again every millisecond, a thousand times at most, before the game is told so.

3DECKER-NX: this rewriter takes one stub for a module, so both are one rule: both places are proved, or nothing changes.
"""
import re
import struct

import nso_asm
from nso_match import MatchError, _signed, locator_searches

_RESERVE_MIB, _TRIES = 16, 1000
_SLEEP = '_ZN2nn2os11SleepThreadENS_8TimeSpanE'


def _functions_with(module, *patterns):
    """(function start, its words, index of the word) for each word that matches one of the patterns (regular expressions over its four bytes, little endian)"""
    fn_of, _ = locator_searches(module)
    for m in re.finditer(b'(?s)(?=' + b'|'.join(patterns) + b')', module.text.cast('B')):   # looked at from every byte: a match across two words hides none
        if m.start() % 4: continue
        bounds = fn_of(m.start())
        if bounds: yield bounds[0], module.text[bounds[0] // 4:bounds[1] // 4], (m.start() - bounds[0]) // 4


def _virtual_allocate(fws, first, last, gap):
    """The blr xF of a heap->Allocate (vtable +0x30) in [first, last) with a cbz x0 in the `gap` words after it: (index of blr, F, where cbz goes), or None"""
    for k in range(first, min(last, len(fws) - 1)):
        u = fws[k]; reg = u >> 5 & 31
        if u & 0xfffffc1f != 0xd63f0000 or reg in (0, 1, 2, 31) or not any(w & 0xfffffc1f == 0xf9401800 | reg for w in fws[max(0, k - 6):k]): continue
        z = next((j for j in range(k + 1, min(len(fws), k + 1 + gap)) if fws[j] & 0xff00001f == 0xb4000000), None)
        if z is not None: return k, reg, z + _signed(fws[z] >> 5 & 0x7ffff, 19)
    return None


def _read_ahead(module):
    hits = {}
    for start, fws, i in _functions_with(module, rb'.[\x7c-\x7f]\x1a\x53', rb'[\x1f\x3f\x5f\x7f\x9f\xbf\xdf\xff][\x14-\x17]\x06\x72'):   # lsr wD, wN, #26; tst wN, #0xfc000000
        out = next((k for k in range(i + 1, min(len(fws), i + 5)) if fws[k] & 0xff000000 == 0x35000000 or fws[k] & 0xfff80000 == 0x37000000), None)   # cbnz / tbnz #0
        if out is None or start in hits: continue
        # the count of reads in flight and its limit: two words side by side in the scheduler
        adds = [(k, w & 31, w >> 5 & 31, w >> 10 & 0xfff) for k, w in enumerate(fws[out + 1:out + 15], out + 1) if w & 0xffc00000 == 0x91000000 and w & 31 != 31 and w >> 5 & 31 != 31 and w >> 10 & 0xfff >= 0x40]
        pair = next(((a, b) for n, a in enumerate(adds) for b in adds[n + 1:] if a[2] == b[2] and b[3] == a[3] + 4 and a[1] != b[1]), None)
        if pair is None: continue
        (ka, count, _, _), (kb, limit, _, _) = pair
        atoms = fws[ka + 1:kb + 14]
        if not (any(w & 0xffffffe0 == 0x885ffc00 | count << 5 for w in atoms) and any(w & 0xffe0ffe0 == 0x8800fc00 | count << 5 for w in atoms)
                and any(w & 0xffffffe0 == 0x885ffc00 | limit << 5 for w in atoms)): continue
        cmp_ = next((k for k in range(kb + 1, min(len(fws) - 1, kb + 16)) if fws[k] & 0xffe0fc1f == 0x6b00001f and fws[k + 1] & 0xff00001f in (0x5400000c, 0x5400000d)), None)   # b.gt / b.le
        if cmp_ is None: continue
        call = _virtual_allocate(fws, cmp_ + 3, cmp_ + 34, 1)
        if call is None or not 0 <= call[2] < len(fws): continue
        back = fws[call[2]:call[2] + 8]   # no buffer: one read fewer in flight, and the file is read directly
        if any(w & 0xffffffe0 == 0x885ffc00 | count << 5 for w in back) and any(w & 0xfffffc00 == 0x51000400 for w in back): hits[start] = call[0] * 4, call[1]
    if len(hits) != 1: raise MatchError(f'{len(hits)} read-ahead buffers of KIDS (need exactly one)')
    return hits.popitem()


def _upload(module):
    hits = {}
    for start, fws, i in _functions_with(module, rb'[\x01\x21\x41\x61\x81\xa1\xc1\xe1][\x20-\x23]\x07\x91'):   # add x1, xN, #0x1c8: the buffer and its header
        if not 0x100 <= len(fws) * 4 <= 0x480: continue
        before = fws[max(0, i - 16):i]
        if 0x910003e2 not in list(before) or not any(w & 0xffffffe0 == 0x528000a0 for w in before): continue   # mov x2, sp; mov wN, #5
        call = _virtual_allocate(fws, i + 1, i + 6, 2)
        if call is None: continue
        after = list(fws[call[0] + 1:])
        if any(w & 0xfffffc00 == 0x91071c00 for w in after[:24]) and any(w & 0xffffffe0 == 0x52800440 for w in after): hits[start] = call[0] * 4, call[1]   # add #0x1c7; mov wN, #0x22
    if len(hits) != 1: raise MatchError(f'{len(hits)} texture upload buffers of KTGL (need exactly one)')
    return hits.popitem()


def _sleep_thread(module):   # main's own stub for the import: adrp x16; ldr x17; add x16; br x17
    found = set()
    for m in re.finditer(re.escape(struct.pack('<I', 0xd61f0220)), module.text.cast('B')):
        at = m.start() - 12
        if at < 0 or at % 4: continue
        try:
            if module._callee(at) == ('import', _SLEEP): found.add(at)
        except MatchError: continue
    if len(found) != 1: raise MatchError(f'{len(found)} stubs of nn::os::SleepThread (need exactly one)')
    return found.pop()


def _locate(module):
    (ahead, (ahead_off, ahead_reg)), (upload, (upload_off, upload_reg)) = _read_ahead(module), _upload(module)
    return ahead, {'ahead': (ahead_off, ahead_reg), 'upload': (upload_off, upload_reg), 'sleep': _sleep_thread(module)}, {'upload buffer': upload}


def _frame(ctx, reg):   # the call's arguments and its function kept: x0 and x1 (heap, size) at +0x10, x2 and the function at +0x20
    for w in (0xa9bc7bfd, 0x910003fd, 0xa90107e0, 0xa90203e2 | reg << 10): ctx.emit(w)


def room_for_uploads(ctx):
    here, emit = ctx.here, ctx.emit
    (ahead_off, ahead_reg), (upload_off, upload_reg) = ctx.found['ahead'], ctx.found['upload']
    ahead, upload = ctx.base + ahead_off, ctx.others['upload buffer'] + upload_off
    for at, reg in ((ahead, ahead_reg), (upload, upload_reg)): ctx.site(at, struct.pack('<I', 0xd63f0000 | reg << 5).hex())

    start = here(); _frame(ctx, ahead_reg)
    for w in (
        0xf9400008, 0xf9401508, 0xd63f0100,   # heap->GetTotalSize() (vtable +0x28)
        0xb4000000 | 17 << 5,                 # cbz x0, allocate: a heap that does not say
        0x52800069, 0x9ac90809,               # x9 = total / 3
        0xd2a0000a | _RESERVE_MIB << 4 << 5,  # mov x10, #16 MiB
        0xeb0a013f, 0x9a898149,               # x9 = min(x9, x10)
        0xf9400fea, 0xab09014a,               # x10 = size + x9
        0x54000002 | 14 << 5,                 # b.cs none
        0xf9001bea, 0xf9400be0,               # kept; x0 = heap
        0xf9400008, 0xf9400908, 0xd63f0100,   # heap->GetMaxAllocatableSize() (vtable +0x10)
        0xf9401be9, 0xeb09001f,               # cmp x0, what is needed
        0x54000003 | 6 << 5,                  # b.lo none
        0xa94107e0, 0xa94223e2, 0xd63f0100,   # allocate: the game's own call
        0xa8c47bfd, 0xd65f03c0,
        0xaa1f03e0, 0xa8c47bfd, 0xd65f03c0,   # none: NULL
    ): emit(w)
    ctx.put(ahead, [nso_asm.BL(ahead, start)], f'KIDS read-ahead: room for texture uploads is left in the heap ({_RESERVE_MIB} MiB, a third of it at most)')

    start = here(); _frame(ctx, upload_reg)
    for w in (0xd63f0000 | upload_reg << 5,   # the game's own call
              0xb5000000 | 14 << 5,           # cbnz x0, out
              0x52800008 | _TRIES << 5, 0xb90033e8): emit(w)
    loop = here()
    for w in (0x52884800, 0x72a001e0): emit(w)   # mov w0, #1000000 (1 ms)
    emit(nso_asm.BL(here(), ctx.found['sleep']))
    for w in (0xa94107e0, 0xa94223e2, 0xd63f0100, 0xb5000000 | 5 << 5, 0xb94033e8, 0x71000508, 0xb90033e8): emit(w)   # again; cbnz x0, out; one try fewer
    emit(0x54000001 | ((loop - here()) // 4 & 0x7ffff) << 5)   # b.ne loop
    emit(0xa8c47bfd); emit(0xd65f03c0)
    ctx.put(upload, [nso_asm.BL(upload, start)], f'KTGL texture upload buffer: asked for again every 1 ms, {_TRIES} times at most')


MATCH_STUBS = {'main': [
    {'name': 'KTGL read-ahead leaves room for texture uploads', 'locate': _locate, 'stub': room_for_uploads, 'others': ['upload buffer'],
     'reviewed': [{'ahead': (0x26c, 8), 'upload': (0x118, 8)}]},   # 1.4.1, by nxnative; not read here
]}

BINDING = [
    {'what': 'KTGL read-ahead leaves room for texture uploads', 'now': 'game', 'goal': 'engine', 'purpose': 'race',
     'checked': 'nxnative: run on a Mac with 1.4.1 up to the battle that did not load; not run on a phone here, and 1.3.0 not known',
     'why': "the engine reads files ahead without a limit, and storage faster than the console's fills the heap its texture uploads need; the texture is dropped and its reader waits for ever"},
]
