# World War Z (010099F013898000): its visibility pass waits for its own writes, as code, searched for in main.
# Saber's engine clears a visibility bitset with one compute dispatch, sets bits in it with the next two and reads it with the one after, with no nvnCommandBufferBarrier between
# them. This replay orders two dispatches only by the game's own barriers (vka_draw.c "Dispatch order"), so a late clear can erase bits, and characters or whole scenery go for a
# frame. Two calls of that pass now make the original call and then the game's own barrier (ORDER_PRIMITIVES | INVALIDATE_SHADER).
# From nxnative's dm/tools/engine_patches.py (https://github.com/seedds/nxnative, MIT; seedds, commit c6c1bad5cf). 3DECKER-NX: a stub rule of this profile alone (dm/tools/nso_match.py,
# `locate`). Everything the search expects must hold, or nothing is written.
import bisect
import struct

from nso_asm import ADDI, ADRP, BL, BR, LDP_POST, LDRX, STP_PRE
from nso_match import MatchError, _signed


def adrp(w, pc):   # (register, page) of an adrp, None for another word
    if w & 0x9f000000 != 0x90000000: return None
    return w & 31, (pc & ~0xfff) + (_signed((w >> 5 & 0x7ffff) << 2 | w >> 29 & 3, 21) << 12)


def ldr64(w): return (w & 31, w >> 5 & 31, (w >> 10 & 0xfff) * 8) if w & 0xffc00000 == 0xf9400000 else None


def _bl_target(w, pc): return pc + _signed(w & 0x3ffffff, 26) * 4 if w & 0xfc000000 == 0x94000000 else None


def _locate_saber_visibility_barrier(module):
    """Locate Saber's visibility clear/compact pass and NVN barrier dispatcher structurally."""
    img, text_end = module.image, module.text_end
    starts = sorted(module.functions)
    pat6 = bytes.fromhex('e0071f32e103182ae2030032')  # mov w0, #6; mov w1, w24; mov w2, #1
    hits, pos = [], 0
    while True:
        idx = img.find(pat6, pos, text_end)
        if idx < 0:
            break
        hits.append(idx)
        pos = idx + 4
    if len(hits) != 1:
        raise MatchError(f'expected 1 Saber visibility pass-6 dispatch, found {len(hits)}')
    clear_setup = hits[0]
    fn_idx = bisect.bisect_right(starts, clear_setup) - 1
    if fn_idx < 0 or clear_setup >= module.functions[starts[fn_idx]]:
        raise MatchError(f'Saber visibility pass at {clear_setup:#x} is outside unwind functions')
    vis = starts[fn_idx]
    vis_end = module.functions[vis]
    clear = clear_setup + 12
    direct = _bl_target(struct.unpack_from('<I', img, clear)[0], clear)
    if direct not in module.functions:
        raise MatchError('Saber visibility pass clear target missing')

    pass0_at = clear + 0x40
    if pass0_at + 12 > vis_end or img[pass0_at:pass0_at + 12] != bytes.fromhex('e0031f2ae103182ae203152a'):
        raise MatchError('Saber visibility pass 0 dispatch mismatch')
    # Scan for pass 2 indirect dispatch (`ldr x1, [x20, #0xab0]; mov w0, #2; bl indirect; mov w0, #3; mov w1, w24; mov w2, #1`).
    test = indirect = renderer_off = None
    for p in range(clear + 0x80, min(vis_end - 28, clear + 0x100), 4):
        if img[p:p + 8] != bytes.fromhex('815a45f9e0031f32'):
            continue
        tgt = _bl_target(struct.unpack_from('<I', img, p + 8)[0], p + 8)
        if tgt not in module.functions:
            continue
        if img[p + 12:p + 24] != bytes.fromhex('e0070032e103182ae2030032'):
            continue
        w_ren = struct.unpack_from('<I', img, p + 28)[0]
        if (w_ren & 0xffc003ff) != 0xf9400320:  # ldr x0, [x25, #renderer_off]
            continue
        test, indirect = p + 8, tgt
        renderer_off = ((w_ren >> 10) & 0xfff) * 8
        break
    if test is None or renderer_off is None or renderer_off % 8:
        raise MatchError('Saber visibility pass 2/3 compaction pattern mismatch')

    # Locate the unique NVN command-buffer barrier GOT slot used with `ldr x8, [x19, #0x29e0]; adrp x9; mov w1, #8; ldr x9; add x0, x8, #0xa0; blr x9`.
    pat_call = bytes.fromhex('0081029120013fd6')
    barrier_gots, barrier_cand = set(), None
    pos = 0
    while True:
        idx = img.find(pat_call, pos, text_end)
        if idx < 0:
            break
        if idx >= 16:
            w_ctx, w_adrp, w_mov, w_ldr = struct.unpack_from('<4I', img, idx - 16)
            if w_ctx == 0xf954f268 and w_mov == 0x321d03e1:
                page = adrp(w_adrp, idx - 12)
                ld = ldr64(w_ldr)
                if page is not None and ld is not None and page[0] == 9 and ld[:2] == (9, 9):
                    barrier_gots.add(page[1] + ld[2])
                    bi = bisect.bisect_right(starts, idx - 16) - 1
                    if bi >= 0 and idx + 8 <= module.functions[starts[bi]] and barrier_cand is None:
                        barrier_cand = (starts[bi], idx - 16 - starts[bi])
        pos = idx + 4
    if len(barrier_gots) != 1 or barrier_cand is None:
        raise MatchError(f'expected 1 Saber NVN barrier GOT slot, found {len(barrier_gots)}')
    (barrier_fn, barrier_off), (barrier_got,) = barrier_cand, barrier_gots
    return vis, {
        'clear_off': clear - vis,
        'pass0_off': pass0_at - vis,
        'test_off': test - vis,
        'renderer_off': renderer_off,
        'barrier_off': barrier_off,
        'barrier_got': barrier_got,
    }, {'direct': direct, 'indirect': indirect, 'barrier': barrier_fn}


# Saber clears the visibility bitset (6), sets bits with atomic ORs (0 and 2),
# then compacts it (3). Order both dependencies for static and dynamic objects.
# Keep the barriers in this pass, outside the shared dispatchers.
def saber_visibility_barrier(ctx):
    direct, indirect, barrier_path = ctx.others['direct'], ctx.others['indirect'], ctx.others['barrier']
    f = ctx.found
    clear, test = ctx.base + f['clear_off'], ctx.base + f['test_off']
    pass0 = ctx.base + f['pass0_off']
    renderer_off, barrier_off = f['renderer_off'], f['barrier_off']
    ldr_ren_hex = (0xf9400320 | ((renderer_off // 8) << 10)).to_bytes(4, 'little').hex()
    ctx.site(clear - 12, 'e0071f32e103182ae2030032')  # pass 6, group count, 1
    ctx.site(pass0, 'e0031f2ae103182ae203152a')       # pass 0, group count, views
    ctx.site(test - 8, '815a45f9e0031f32')            # indirect buffer and pass 2
    ctx.site(test + 4, 'e0070032e103182ae2030032')    # pass 3, group count, 1
    ctx.site(test + 0x14, ldr_ren_hex)                # renderer from the global slot on x25
    ctx.site(barrier_path + barrier_off, '68f254f9')  # current context at renderer + 0x29e0
    ctx.site(barrier_path + barrier_off + 0x10, '0081029120013fd6')  # command buffer at +0xa0, blr x9
    barrier = f['barrier_got']
    for call, target, why in ((clear, direct, 'order visibility clear before atomic writes'),
                              (test, indirect, 'order visibility writes before compaction')):
        ctx.site(call, BL(call, target).to_bytes(4, 'little').hex())
        entry = ctx.here()
        ctx.emit(STP_PRE(31, 30, 31, -16))
        ctx.emit(BL(ctx.here(), target))
        ctx.emit(LDRX(8, 25, renderer_off // 8))
        ctx.emit(LDRX(8, 8, 0x29e0 // 8))
        ctx.emit(ADDI(0, 8, 0xa0))
        ctx.emit(0x52800421)  # mov w1, #0x21 (ORDER_PRIMITIVES | INVALIDATE_SHADER)
        ctx.emit(ADRP(9, ctx.here(), barrier))
        ctx.emit(LDRX(9, 9, (barrier & 0xfff) // 8))
        ctx.emit(LDP_POST(31, 30, 31, 16))
        ctx.emit(BR(9))
        ctx.put(call, [BL(call, entry)], 'Saber: ' + why)


MATCH_STUBS = {'main': [
    {'name': 'Saber visibility barrier',
     'locate': _locate_saber_visibility_barrier,
     'stub': saber_visibility_barrier,
     'others': ['direct', 'indirect', 'barrier'],
     'reviewed': [
         {'clear_off': 0x40c, 'pass0_off': 0x44c, 'test_off': 0x4b8, 'renderer_off': 0x638, 'barrier_off': 0x70},   # 1.0.8, by nxnative; not seen here
     ]},
]}

BINDING = [
    {'what': 'Saber visibility barrier', 'now': 'game', 'goal': 'engine', 'purpose': 'race',
     'why': "the engine clears, sets and reads its visibility bits in compute dispatches with no barrier between them, which the replay may run side by side"},
]
