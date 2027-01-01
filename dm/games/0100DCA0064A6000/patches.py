"""Luigi's Mansion 3 1.4.0: the crash in the Ghost Gallery at main+0x4723a0 (report 4636).

From nxnative (https://github.com/seedds/nxnative, MIT; seedds and Eduard Rotaru, commit 089c1e5b10): its analysis, its fingerprints and its stub, for the one build this
app takes. RenderManager::RenderFrame (main+0x464920) projects bones of the models of one component list (glows and halos on the screen). For each it indexes the engine's
handle table (0x20000 pointers by handle & 0x1ffff, then a u16 generation per slot at table + 0xffff8 + slot * 2, matched with handle >> 17) and looks the bone up in the
skeleton it finds. Two faults in this reader:
1. Unlike the other skeleton lookups of main it checks neither the handle's generation nor the pointer. When a ghost's bundle is unloaded while its component is still
   registered, the slot holds a free-list link (next slot | 1), or another object.
2. A bone that is not there, or a skeleton with none, leaves the index at -1, and the matrix is read 256 GiB away.
The stub checks the handle, its generation, the pointer and the bone count, and on any failure takes the loop's own way out for that component: no picture is made from it.

3DECKER-NX: a located rule, because this rewriter's stubs do not read addresses out of the code: the search finds both functions by their fingerprints, reads the table's address
from each, asks that they agree and checks the words of the three places first. Anything else: a red line in the pack's log and no change.
"""
import struct

from nso_asm import ADDI, ADRP, B, LDRX
from nso_match import MatchError

_RENDER_FRAME = (0x144A0, ['e4d34b17afc79741ba32931565877eeaf4ad03e34f5f22a0dac8362888e63e05'])
_HANDLE_FREE = (0xE0, ['f77feb3dc49209cac60bfa2a2cafd4987a7aac6fb35ac82f2f97d439accd7046'])
# offsets in RenderFrame: the handle's load, the b.ne after the bone search, its `index = -1`, and the loop's own way to the next component
_LOOKUP, _BNE, _NOT_FOUND, _NEXT = 0xDA34, 0xDACC, 0xDADC, 0xE790
_FREE_TABLE = 0x24   # the table's address in the function that frees a handle
_WORDS = {_LOOKUP: '080040b9', _BNE: 'a1000054', _NOT_FOUND: '1c008012'}   # ldr w8, [x0]; b.ne +0x14; mov w28, #-1


def _table(image, at):   # adrp xN; add xD, xN, #lo
    a, b = struct.unpack_from('<2I', image, at)
    if a & 0x9f000000 != 0x90000000 or b & 0xffc00000 != 0x91000000 or b >> 5 & 31 != a & 31: raise MatchError(f'no table address at {at:#x}')
    page = (a >> 5 & 0x7ffff) << 2 | a >> 29 & 3
    return (at & ~0xfff) + ((page ^ 0x100000) - 0x100000 << 12) + (b >> 10 & 0xfff)


def _locate(module):
    frame, free = module.locate(*_RENDER_FRAME), module.locate(*_HANDLE_FREE)
    for off, orig in _WORDS.items():
        if module.image[frame + off:frame + off + 4] != bytes.fromhex(orig): raise MatchError(f'other words at {frame + off:#x}')
    table = _table(module.image, frame + _LOOKUP + 8)
    if table != _table(module.image, free + _FREE_TABLE): raise MatchError('the two functions use different handle tables')
    return frame, {'table': table}, {'handle free': free}


def _branch(word, frm, to, bits):   # cbz / b.cond (19 bits) and tbnz (14): the distance goes in at bit 5
    off = to - frm >> 2
    assert -(1 << bits - 1) <= off < 1 << bits - 1
    return word | (off & (1 << bits) - 1) << 5


def skeleton_guard(ctx):
    lookup, bne, not_found, table = ctx.base + _LOOKUP, ctx.base + _BNE, ctx.base + _NOT_FOUND, ctx.found['table']
    for off, orig in _WORDS.items(): ctx.site(ctx.base + off, orig)
    start = ctx.here(); skip = start + 18 * 4
    ctx.emit(_branch(0xB4000000, ctx.here(), skip, 19))        # cbz x0, skip
    ctx.emit(0xB9400008)                                       # ldr w8, [x0]
    ctx.emit(0xD3517D0A)                                       # ubfx x10, x8, #17, #15: the handle's generation
    ctx.emit(_branch(0x3400000A, ctx.here(), skip, 19))        # cbz w10, skip
    ctx.emit(0x92404108)                                       # and x8, x8, #0x1ffff: its slot
    ctx.emit(ADRP(9, ctx.here(), table))
    ctx.emit(ADDI(9, 9, table & 0xfff))
    ctx.emit(0x8B08052B)                                       # add x11, x9, x8, lsl #1
    ctx.emit(0x321D43EC)                                       # mov w12, #0xffff8
    ctx.emit(0x786C696B)                                       # ldrh w11, [x11, x12]: the slot's generation
    ctx.emit(0x6B0B015F)                                       # cmp w10, w11
    ctx.emit(_branch(0x54000001, ctx.here(), skip, 19))        # b.ne skip: freed, or given to another
    ctx.emit(0xF8687929)                                       # ldr x9, [x9, x8, lsl #3]
    ctx.emit(_branch(0xB4000009, ctx.here(), skip, 19))        # cbz x9, skip
    ctx.emit(_branch(0x37000009, ctx.here(), skip, 14))        # tbnz w9, #0, skip: a free-list link
    ctx.emit(0xB940152A)                                       # ldr w10, [x9, #0x14]: its bones
    ctx.emit(_branch(0x3400000A, ctx.here(), skip, 19))        # cbz w10, skip
    ctx.emit(B(ctx.here(), lookup + 0x1C))                     # on with the search
    assert ctx.here() == skip
    ctx.emit(LDRX(16, 31, 0xF0 // 8))                          # the component loop's index, which the bone loop overwrote
    ctx.emit(0xD2C00036)                                       # mov x22, #0x100000000, likewise
    ctx.emit(B(ctx.here(), ctx.base + _NEXT))
    ctx.put(lookup, [B(lookup, start)], 'billboard skeleton lookup: the handle, its generation, the pointer and the bone count are checked')
    ctx.put(bne, [_branch(0x54000001, bne, not_found, 19)], 'billboard skeleton lookup: a bone not found goes to the skip')
    ctx.put(not_found, [B(not_found, skip)], 'billboard skeleton lookup: the component is skipped instead of reading bone -1')


MATCH_STUBS = {'main': [
    {'name': 'billboard skeleton lookup checks its handle and skips missing bones', 'locate': _locate, 'stub': skeleton_guard, 'others': ['handle free'],
     'reviewed': [{'frame': 0x464920, 'table': 0x18868e0}]},   # 1.4.0, by nxnative; not read here
]}

BINDING = [
    {'what': 'billboard skeleton lookup checks its handle and skips missing bones', 'now': 'game', 'goal': 'game', 'purpose': 'runtime',
     'checked': 'nxnative: both functions of 1.4.0 read, the whole rewrite, and a replay of valid, freed, reused, empty and missing-bone handles; not run on a phone here',
     'why': "the game's own pass over the glows on the screen reads a skeleton's handle without its generation check, and bone -1 when a bone is missing (report 4636)"},
]
