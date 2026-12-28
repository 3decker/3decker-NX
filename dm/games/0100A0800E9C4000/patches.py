# The Witcher 3: Wild Hunt - Complete Edition (0100A0800E9C4000) 4.04b (v458752), main d27fd8a515077f340c66cec23b13c0fa, and no other build: the exposure histogram's clear ends before its fill, as code: its place in this main is not known, so it is searched for.
# The game clears the 256 bins of its eye adaptation with one compute dispatch and adds to them with the next, with no nvnCommandBufferBarrier between them. This replay orders two
# dispatches only by the game's own barriers (vka_draw.c "Dispatch order"), so the GPU may run them at once and a late clear erases counts. The game's clear helper now ends in
# the game's own Barrier(0x21) instead of its return.
# From nxnative's dm/tools/engine_patches.py (https://github.com/seedds/nxnative, MIT; seedds, commit 7d04760d). 3DECKER-NX: a stub rule of this profile alone (dm/tools/nso_match.py, `locate`), one word changed. Its
# search for 3.x mains (917dc211) is not taken: this profile is 4.04b. Everything the search expects must hold, or nothing is written. The search is the one of the other edition
# (../01003D100E9C6000/patches.py), whose main is another build.
import bisect

from nso_asm import B
from nso_match import MatchError, _relative, _signed, adrp_add_target

_NAME = 'REDengine 3 luminance histogram clear barrier'
_BUILD = 'd27fd8a515077f340c66cec23b13c0fa'   # the one main this is for: any other keeps its code


def adrp(w, pc):   # (register, page) of an adrp, None for another word
    if w & 0x9f000000 != 0x90000000: return None
    return w & 31, (pc & ~0xfff) + (_signed((w >> 5 & 0x7ffff) << 2 | w >> 29 & 3, 21) << 12)


def ldr64(w): return (w & 31, w >> 5 & 31, (w >> 10 & 0xfff) * 8) if w & 0xffc00000 == 0xf9400000 else None


def _locate_redengine_histogram_clear_barrier_404(module):
    """Locate REDengine 3 4.04's ClearBuffer helper and nvnCommandBufferBarrier(0x21) tail-call wrapper."""
    img, text_end, ws = module.image, module.text_end, module.text
    needle = b'nvnCommandBufferBarrier\x00'
    s_off = img.find(needle, text_end)
    if s_off < 0 or img.find(needle, s_off + 1) >= 0:
        raise MatchError('expected unique nvnCommandBufferBarrier string')
    refs = [i for i in range(len(ws) - 1)
            if (ws[i] & 0x9f00001f) == 0x90000001 and adrp_add_target(img, i * 4) == s_off]
    if len(refs) != 1:
        raise MatchError(f'expected 1 nvnCommandBufferBarrier string reference, found {len(refs)}')

    # Follow the GetProcAddress call after the string load to find where the function pointer is stored.
    ref_i = refs[0]
    call_i = None
    for k in range(ref_i + 2, min(len(ws), ref_i + 14)):
        w = ws[k]
        if (w & 0xfffffc1f) == 0xd63f0000 or (w & 0xfc000000) == 0x94000000:
            call_i = k
            break
        if _relative(w) or w in (0xd65f03c0, 0xd65f0bff, 0xd65f0fff) or (w & 0xfffffc1f) == 0xd61f0000:
            break
    if call_i is None:
        raise MatchError('no GetProcAddress call after nvnCommandBufferBarrier string load')

    bar_slot = None
    is_got = False
    adrp_page, got_addr = {}, {}
    for k in range(call_i + 1, min(len(ws), call_i + 18)):
        w = ws[k]
        if _relative(w) or (w & 0xfffffc1f) in (0xd63f0000, 0xd61f0000) or w in (0xd65f03c0, 0xd65f0bff, 0xd65f0fff):
            break
        if (ad := adrp(w, k * 4)) is not None:
            r, pg = ad
            adrp_page[r] = pg
            got_addr.pop(r, None)
        elif (ld := ldr64(w)) is not None:
            rd, rn, off = ld
            if rn in adrp_page:
                got_addr[rd] = adrp_page[rn] + off
            else:
                got_addr.pop(rd, None)
            adrp_page.pop(rd, None)
        elif (w & 0xffc0001f) == 0xf9000000:  # str x0, [xRn, #imm]
            rn = (w >> 5) & 31
            off = ((w >> 10) & 0xfff) * 8
            if off == 0 and rn in got_addr:
                bar_slot, is_got = got_addr[rn], True
                break
            if rn in adrp_page:
                bar_slot, is_got = adrp_page[rn] + off, False
                break
    if bar_slot is None:
        raise MatchError('cannot locate nvnCommandBufferBarrier proc-pointer slot')

    # Locate Barrier0x21: sole 0-arg void 1-bl tail-call wrapper invoking nvnCommandBufferBarrier(cmd, 0x21).
    barriers = []
    for fn, end in sorted(module.functions.items()):
        if not (0x18 <= end - fn <= 0x50):
            continue
        fws = ws[fn // 4:end // 4]
        if (fws[-1] & 0xfffffc1f) != 0xd61f0000:  # tail br xT
            continue
        tail_reg = (fws[-1] >> 5) & 31
        if tail_reg == 31 or 0x52800421 not in fws:  # mov w1, #0x21
            continue
        if not any((w & 0xfffffc1f) == 0x91010000 and ((w >> 5) & 31) != 31 for w in fws[:-1]):  # add x0, xR, #0x40
            continue
        bl_count = 0
        bad = False
        b_adrp, b_got, b_fn = {}, set(), set()
        for k, w in enumerate(fws[:-1]):
            if (w & 0xfc000000) == 0x94000000:
                bl_count += 1
                for r in range(19):
                    b_adrp.pop(r, None)
                    b_got.discard(r)
                    b_fn.discard(r)
                continue
            if _relative(w) or (w & 0xfffffc1f) in (0xd63f0000, 0xd61f0000) or w in (0xd65f03c0, 0xd65f0bff, 0xd65f0fff):
                bad = True
                break
            if (ad := adrp(w, fn + k * 4)) is not None:
                r, pg = ad
                b_adrp[r] = pg
                b_got.discard(r)
                b_fn.discard(r)
            elif (ld := ldr64(w)) is not None:
                rd, rn, off = ld
                if is_got:
                    if off == 0 and rn in b_got:
                        b_fn.add(rd)
                        b_got.discard(rd)
                    elif rn in b_adrp and b_adrp[rn] + off == bar_slot:
                        b_got.add(rd)
                        b_fn.discard(rd)
                    else:
                        b_got.discard(rd)
                        b_fn.discard(rd)
                else:
                    if rn in b_adrp and b_adrp[rn] + off == bar_slot:
                        b_fn.add(rd)
                    else:
                        b_fn.discard(rd)
                b_adrp.pop(rd, None)
        if not bad and bl_count == 1 and tail_reg in b_fn:
            barriers.append(fn)
    if len(barriers) != 1:
        raise MatchError(f'expected 1 REDengine 3 4.04 Barrier0x21 wrapper, found {len(barriers)}')
    barrier_fn = barriers[0]

    def has_vtable68_dispatch_1d(seq):
        if not any(w in (0x52800022, 0x320003e2) for w in seq):  # mov w2, #1
            return False
        if not any(w in (0x52800023, 0x320003e3) for w in seq):  # mov w3, #1
            return False
        for k in range(len(seq) - 2):
            w0, w1, w2 = seq[k], seq[k + 1], seq[k + 2]
            if (w0 & 0xffffffe0) == 0xf9400000:  # ldr xD, [x0]
                d = w0 & 31
                if d != 31 and w1 == (0xf9403400 | (d << 5) | d) and w2 == (0xd63f0000 | (d << 5)):
                    return True
        return False

    def is_clear_buffer(fn):
        end = module.functions.get(fn)
        if end is None or not (0x40 <= end - fn <= 0x200):
            return False
        fws = ws[fn // 4:end // 4]
        if fws[-1] != 0xd65f03c0:  # single final ret
            return False
        for k, w in enumerate(fws[:-1]):
            if w in (0xd65f03c0, 0xd65f0bff, 0xd65f0fff) or (w & 0xfffffc1f) == 0xd61f0000:
                return False
            if (w & 0xfc000000) == 0x94000000:
                continue
            rel = _relative(w)
            if rel and not (fn <= fn + k * 4 + rel[1] < end):
                return False
        if not has_vtable68_dispatch_1d(fws):
            return False
        # Verify 64-thread 1D uint32-word workgroup calculation: ((bytes >> 2) + 0x3f) >> 6 -> w1.
        for i, w in enumerate(fws):
            if (w & 0xfffffc00) != 0x53027c00:  # lsr wA, wB, #2
                continue
            ra = w & 31
            for j in range(i + 1, min(len(fws), i + 6)):
                wj = fws[j]
                if (wj & 0xfffffc00) == 0x1100fc00 and ((wj >> 5) & 31) == ra:  # add wC, wA, #0x3f
                    rc = wj & 31
                    for m in range(j + 1, min(len(fws), j + 6)):
                        wm = fws[m]
                        if (wm & 0xfffffc1f) == 0x53067c01 and ((wm >> 5) & 31) == rc:  # lsr w1, wC, #6
                            return True
        return False

    # Find ClearBuffer as the callee called before Barrier0x21 (with a 1D compute fill dispatch between them).
    starts = sorted(module.functions)

    def fn_of(addr):
        i = bisect.bisect_right(starts, addr) - 1
        if i >= 0 and starts[i] <= addr < module.functions[starts[i]]:
            return starts[i]
        return None

    bar_calls = []
    for i, w in enumerate(ws):
        if (w & 0xfc000000) == 0x94000000 and i * 4 + _signed(w & 0x3ffffff, 26) * 4 == barrier_fn:
            cfn = fn_of(i * 4)
            if cfn is not None:
                bar_calls.append((cfn, i * 4))

    clear_hits = set()
    for cfn, bar_at in bar_calls:
        for i in range(cfn // 4, bar_at // 4):
            w = ws[i]
            if (w & 0xfc000000) != 0x94000000:
                continue
            callee = i * 4 + _signed(w & 0x3ffffff, 26) * 4
            if is_clear_buffer(callee) and has_vtable68_dispatch_1d(ws[i + 1:bar_at // 4]):
                clear_hits.add(callee)
    if len(clear_hits) != 1:
        raise MatchError(f'expected 1 REDengine 3 4.04 ClearBuffer helper, found {len(clear_hits)}')
    clear_fn = next(iter(clear_hits))
    ret_off = (module.functions[clear_fn] - 4) - clear_fn
    if abs(barrier_fn - (clear_fn + ret_off)) >= 0x8000000:
        raise MatchError('REDengine 3 4.04 Barrier0x21 out of direct branch range from ClearBuffer')
    return clear_fn, {'ret_off': ret_off}, {'barrier': barrier_fn}


def redengine_histogram_clear_barrier_404(ctx):
    barrier = ctx.others.get('barrier')
    if barrier is None:
        return
    ret_off = ctx.base + ctx.found['ret_off']
    ctx.site(ret_off, 'c0035fd6')
    ctx.put(ret_off, [B(ret_off, barrier)],
            'REDengine 3 ClearBuffer: tail-call nvnCommandBufferBarrier(0x21) after compute clear')


def whole_or_nothing(stub):   # a site that does not hold the words the search saw, or that the rewriter needs itself: a red line and the game's code as it is, never the end of Prepare
    def run(ctx):
        if ctx.build_id[:32] != _BUILD: print(f'[RED] {_NAME}: not applied: main is {ctx.build_id[:32]}, not {_BUILD}'); return
        try: stub(ctx)
        except AssertionError as e: print(f'[RED] {_NAME}: not applied: {e}')
    return run


MATCH_STUBS = {'main': [
    {'name': 'REDengine 3 luminance histogram clear barrier', 'locate': _locate_redengine_histogram_clear_barrier_404, 'stub': whole_or_nothing(redengine_histogram_clear_barrier_404), 'others': ('barrier',),
     'reviewed': ['nxnative: The Witcher 3 4.04b (0100E67012924000), ret_off 0xb8; this edition: its place not seen, not run yet']},
]}

BINDING = [
    {'what': 'REDengine 3 luminance histogram clear barrier', 'now': 'game', 'goal': 'engine', 'purpose': 'race',
     'why': 'the engine clears its exposure histogram and adds to it in two compute dispatches with no barrier between them, which the replay may run side by side'},
]
