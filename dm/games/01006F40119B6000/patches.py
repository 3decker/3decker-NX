# Cultist Simulator: Initiate Edition (01006F40119B6000): a frame's culling jobs end before its renderers are freed, as code, searched for in main.
# Unity 2019.3's render loop starts the cameras' culling jobs, then trims the camera list and frees the renderers of the cameras it drops, while a culling job may still read
# them; the frame's own clean-up, which waits for those jobs, comes later. On the console the jobs are done by then; here they may not be: a random crash while drawing. The
# stub makes the render call, waits for every culling result of the frame with Unity's own wait, and goes on.
# From nxnative's dm/tools/engine_patches.py (https://github.com/seedds/nxnative, MIT; seedds, commit f1cc3fd), where every Unity game is searched for it; 3DECKER-NX: a stub
# rule of this profile alone (dm/tools/nso_match.py, `locate`). Everything the search expects must hold, or nothing is written.
from nso_asm import ADDI, B, BEQ, BL, CMPR, LDP, LDP_POST, LDRX, STP, STP_PRE, SUBI
from nso_match import MatchError, _signed, adrp_add_target

_NAME = 'Unity renderer cleanup after culling'


def mov_x(dd, m): return 0xAA0003E0 | (m << 16) | dd   # mov xd, xm


_unity_srp_recursive_str = b'Recursive rendering is not supported in SRP'


def _unity_direct_calls(module, start):
    """Return [(addr, target, kind)] for all direct b/bl instructions in unwind function `start`."""
    end = module.functions[start]
    words = module.text
    out = []
    for idx in range(start // 4, end // 4):
        w = words[idx]
        if (w & 0x7c000000) == 0x14000000:
            addr = idx * 4
            out.append((addr, addr + _signed(w & 0x3ffffff, 26) * 4, 'bl' if (w >> 31) else 'b'))
    return out


def _unity_direct_callers(module, target):
    """Return [(fn_start, call_addr, kind)] for every direct b/bl to `target`."""
    words = module.text
    out = []
    for fs, fe in module.functions.items():
        for idx in range(fs // 4, fe // 4):
            w = words[idx]
            if (w & 0x7c000000) == 0x14000000:
                addr = idx * 4
                if addr + _signed(w & 0x3ffffff, 26) * 4 == target:
                    out.append((fs, addr, 'bl' if (w >> 31) else 'b'))
    return out


def _unity_parse_base_wrapper(module, base, render_cameras):
    """Verify the Unity 2019.3 render-cameras wrapper and return (render_call_off, get_manager, release_renderers)."""
    end = module.functions[base]
    if not (0x20 <= end - base <= 0xc0):
        raise MatchError(f'Unity SRP wrapper {base:#x} has unexpected size {end - base:#x}')
    bls = [(addr, tgt) for addr, tgt, kind in _unity_direct_calls(module, base) if kind == 'bl']
    if len(bls) != 3 or bls[0][1] != render_cameras:
        raise MatchError(f'Unity SRP wrapper {base:#x} does not have the 3 expected bl calls')
    render_call, get_mgr_call, release_call = bls
    words = module.text
    # Before `bl render_cameras`, x0 must remain the caller's frame context and x1 must be saved to a callee-saved reg.
    saved_x1 = None
    for idx in range(base // 4, render_call[0] // 4):
        w = words[idx]
        if (w & 0xffe0ffe0) == 0xaa0003e0:  # mov xRd, xRm
            rd, rm = w & 31, (w >> 16) & 31
            if rd == 0 and rm != 0:
                raise MatchError(f'Unity SRP wrapper {base:#x} overwrites x0 before render_cameras')
            if rm == 1 and 19 <= rd <= 28:
                saved_x1 = rd
        elif (w & 0x1f) == 0 and (w & 0xffc003e0) not in (0xa90003e0, 0xa98003e0, 0xf90003e0) and (w & 0xffe00fe0) != 0xf8000fe0:
            raise MatchError(f'Unity SRP wrapper {base:#x} clobbers x0 before render_cameras')
    if saved_x1 is None:
        raise MatchError(f'Unity SRP wrapper {base:#x} does not save camera-list pointer x1')
    # Between get_manager and release_renderers: check count load `[xSavedX1, #0x10]` and `mov x2, xzr` before `bl release`.
    lo, hi = get_mgr_call[0] // 4 + 1, release_call[0] // 4
    has_cnt_load = any((words[i] & 0xffffffe0) == (0xf9400800 | (saved_x1 << 5)) for i in range(lo, hi))
    has_x2_zero = any(words[i] in (0xaa1f03e2, 0xd2800002, 0x2a1f03e2, 0x52800002) for i in range(max(lo, hi - 4), hi))
    if not (has_cnt_load and has_x2_zero):
        raise MatchError(f'Unity SRP wrapper {base:#x} missing camera-trim loop before release_renderers')
    return render_call[0] - base, get_mgr_call[1], release_call[1]


def _unity_parse_cleanup_frame(module, cleanup, release_renderers):
    """Derive (arr_off, cnt_off, free_cull_results) from Unity's cleanup_frame function."""
    end = module.functions[cleanup]
    words = module.text
    lo, hi = cleanup // 4, end // 4
    ctx_regs = {0: 0}
    imm_vals = {}
    loaded_ctx_offs = set()
    hits = []
    for idx in range(lo, hi):
        w = words[idx]
        if (w & 0xfffffc00) == 0xf9400000:  # ldr xRt, [xRn]
            rt, rn = w & 31, (w >> 5) & 31
            if rn in ctx_regs:
                loaded_ctx_offs.add(ctx_regs[rn])
            ctx_regs.pop(rt, None)
            imm_vals.pop(rt, None)
            continue
        if (w & 0x9f000000) == 0x90000000:  # adrp xRd, page
            rd = w & 31
            ctx_regs.pop(rd, None)
            imm_vals.pop(rd, None)
            continue
        if (w & 0xffe0ffe0) == 0xaa0003e0:  # mov xRd, xRm
            rd, rm = w & 31, (w >> 16) & 31
            if rd != 31:
                if rm in ctx_regs:
                    ctx_regs[rd] = ctx_regs[rm]
                else:
                    ctx_regs.pop(rd, None)
                imm_vals.pop(rd, None)
        elif (w & 0xff800000) == 0x52800000:  # movz wRd, #imm16{, lsl #16}
            rd = w & 31
            shift = ((w >> 21) & 3) * 16
            if rd != 31:
                imm_vals[rd] = ((w >> 5) & 0xffff) << shift
                ctx_regs.pop(rd, None)
        elif (w & 0xff800000) == 0x72800000:  # movk wRd, #imm16, lsl #shift
            rd = w & 31
            shift = ((w >> 21) & 3) * 16
            if rd in imm_vals:
                imm_vals[rd] = (imm_vals[rd] & ~(0xffff << shift)) | (((w >> 5) & 0xffff) << shift)
        elif (w & 0xff20fc00) == 0x8b000000:  # add xRd, xRn, xRm (unshifted)
            rd, rn, rm = w & 31, (w >> 5) & 31, (w >> 16) & 31
            if rd != 31:
                if rn in ctx_regs and rm in imm_vals:
                    ctx_regs[rd] = ctx_regs[rn] + imm_vals[rm]
                elif rm in ctx_regs and rn in imm_vals:
                    ctx_regs[rd] = ctx_regs[rm] + imm_vals[rn]
                else:
                    ctx_regs.pop(rd, None)
                imm_vals.pop(rd, None)
        elif (w & 0xff800000) == 0x91000000:  # add xRd, xRn, #imm12{, lsl #12}
            rd, rn = w & 31, (w >> 5) & 31
            if rd != 31:
                if rn != 31 and rn in ctx_regs:
                    imm = ((w >> 10) & 0xfff) << (12 if (w >> 22) & 1 else 0)
                    ctx_regs[rd] = ctx_regs[rn] + imm
                else:
                    ctx_regs.pop(rd, None)
                imm_vals.pop(rd, None)
        elif (w & 0xfc000000) == 0x94000000:  # bl
            tgt = idx * 4 + _signed(w & 0x3ffffff, 26) * 4
            if tgt == release_renderers:
                for j in range(idx + 1, min(hi, idx + 8)):
                    wj = words[j]
                    if (wj & 0xfc000000) == 0x94000000:
                        fcr = j * 4 + _signed(wj & 0x3ffffff, 26) * 4
                        if fcr in module.functions and j >= lo + 2:
                            w_arr, w_elem = words[j - 2], words[j - 1]
                            if (w_arr & 0xfffffc00) == 0xf9400000 and (w_elem & 0xffe04c1f) == 0xf8604800:
                                arr_ptr_reg, arr_reg = w_arr & 31, (w_arr >> 5) & 31
                                if ((w_elem >> 5) & 31) == arr_ptr_reg and arr_reg in ctx_regs:
                                    hits.append((ctx_regs[arr_reg], fcr))
                        break
                    if (wj & 0x7c000000) == 0x14000000 or (wj & 0xfe000000) == 0x54000000 or (wj & 0x7e000000) == 0x34000000:
                        break
            ctx_regs = {r: off for r, off in ctx_regs.items() if 19 <= r <= 28}
            imm_vals.clear()

    if len(hits) != 1:
        raise MatchError(f'Unity cleanup_frame {cleanup:#x}: expected 1 cull-results free site, found {len(hits)}')
    arr_off, free_cull_results = hits[0]
    cnt_off = arr_off + 0x10
    if cnt_off not in loaded_ctx_offs:
        raise MatchError(f'Unity cleanup_frame {cleanup:#x}: missing results-count load at +{cnt_off:#x}')
    page = arr_off & ~0xfff
    if arr_off <= 0 or arr_off % 8 != 0 or page > 0xfff000 or cnt_off - page > 0x7ff8:
        raise MatchError(f'Unity cleanup_frame {cleanup:#x}: unencodable results offsets {arr_off:#x}/{cnt_off:#x}')
    return arr_off, cnt_off, free_cull_results


def _unity_verify_cull_wait_chain(module, free_cull_results):
    """Walk free_cull_results -> destroy_cull_state -> wait_for_culling and verify the fence-drain pairs."""
    f_end = module.functions[free_cull_results]
    if not (0x20 <= f_end - free_cull_results <= 0x100):
        raise MatchError(f'Unity free_cull_results {free_cull_results:#x} has unexpected size {f_end - free_cull_results:#x}')
    words = module.text
    f_lo, f_hi = free_cull_results // 4, f_end // 4
    if (words[f_lo] & 0xff00001f) != 0xb4000000:  # cbz x0, ret
        raise MatchError(f'Unity free_cull_results {free_cull_results:#x} missing null guard')
    saved = None
    for idx in range(f_lo + 1, min(f_hi, f_lo + 8)):
        w = words[idx]
        if (w & 0xffe0ffe0) == 0xaa0003e0 and ((w >> 16) & 31) == 0 and 19 <= (w & 31) <= 28:
            saved = w & 31
            break
    if saved is None:
        raise MatchError(f'Unity free_cull_results {free_cull_results:#x} does not save x0')
    mov_x0_saved = 0xaa0003e0 | (saved << 16)
    destroy_hits = []
    for idx in range(f_lo + 1, f_hi):
        w = words[idx]
        if (w & 0xfc000000) == 0x94000000 and any(words[k] == mov_x0_saved for k in range(max(f_lo, idx - 2), idx)):
            tgt = idx * 4 + _signed(w & 0x3ffffff, 26) * 4
            if tgt in module.functions:
                destroy_hits.append(tgt)
    if len(destroy_hits) != 1:
        raise MatchError(f'Unity free_cull_results {free_cull_results:#x}: expected 1 destroy_cull_state call, found {len(destroy_hits)}')
    destroy = destroy_hits[0]

    # Inside destroy_cull_state, the first bl receives unmodified x0 and is wait_for_culling.
    d_end = module.functions[destroy]
    d_lo, d_hi = destroy // 4, d_end // 4
    wait = None
    for idx in range(d_lo, min(d_hi, d_lo + 16)):
        w = words[idx]
        if (w & 0xfc000000) == 0x94000000:
            tgt = idx * 4 + _signed(w & 0x3ffffff, 26) * 4
            if tgt in module.functions:
                wait = tgt
            break
        if (w & 0xffe0ffe0) == 0xaa0003e0 and (w & 31) == 0 and ((w >> 16) & 31) != 0:
            break
    if wait is None:
        raise MatchError(f'Unity destroy_cull_state {destroy:#x}: missing initial wait_for_culling call')

    # Verify wait_for_culling drains >= 3 alternating (SyncFence(fence, 0), ClearFence(fence)) pairs.
    w_bls = [(addr, tgt) for addr, tgt, kind in _unity_direct_calls(module, wait) if kind == 'bl']
    if len(w_bls) < 6 or len(w_bls) % 2 != 0:
        raise MatchError(f'Unity wait_for_culling {wait:#x}: expected >=3 fence-drain pairs, found {len(w_bls)} calls')
    sync_fn, clear_fn = w_bls[0][1], w_bls[1][1]
    if sync_fn == clear_fn:
        raise MatchError(f'Unity wait_for_culling {wait:#x}: sync and clear callees are identical')
    for k, (addr, tgt) in enumerate(w_bls):
        if tgt != (sync_fn if k % 2 == 0 else clear_fn):
            raise MatchError(f'Unity wait_for_culling {wait:#x}: call {k} breaks alternating sync/clear pattern')
        if k % 2 == 0:
            cidx = addr // 4
            if not any(words[j] in (0x2a1f03e1, 0x52800001) for j in range(max(wait // 4, cidx - 3), cidx)):
                raise MatchError(f'Unity wait_for_culling {wait:#x}: sync call at {addr:#x} missing w1 = 0')
    return destroy, wait


def _locate_unity_renderer_cleanup(module):
    """Locate Unity 2019.3 SRP render-cameras wrapper, cleanup_frame layout, and cull-fence drain structurally."""
    pos = module.image.find(_unity_srp_recursive_str)
    if pos == -1 or module.image.find(_unity_srp_recursive_str, pos + 1) != -1:
        raise MatchError('Unity SRP recursive-rendering diagnostic string not found uniquely')
    rc_hits = []
    for s, e in module.functions.items():
        for a in range(s, e - 4, 4):
            if adrp_add_target(module.image, a) == pos:
                rc_hits.append(s)
                break
    if len(rc_hits) != 1:
        raise MatchError(f'expected 1 Unity SRP render_cameras function, found {len(rc_hits)}')
    render_cameras = rc_hits[0]

    rc_callers = _unity_direct_callers(module, render_cameras)
    if len(rc_callers) != 1 or rc_callers[0][2] != 'bl':
        raise MatchError(f'expected 1 Unity SRP render_cameras wrapper caller, found {len(rc_callers)}')
    base = rc_callers[0][0]
    render_call_off, get_manager, release_renderers = _unity_parse_base_wrapper(module, base, render_cameras)

    base_callers = _unity_direct_callers(module, base)
    if not base_callers:
        raise MatchError(f'Unity SRP wrapper {base:#x} has no callers')
    post_callees = set()
    for fs, call_addr, _ in base_callers:
        for addr, tgt, kind in _unity_direct_calls(module, fs):
            if kind == 'bl' and addr > call_addr and tgt in module.functions:
                post_callees.add(tgt)
    cleanup_cands = []
    for cand in sorted(post_callees):
        targets = {tgt for _, tgt, kind in _unity_direct_calls(module, cand) if kind == 'bl'}
        if get_manager in targets and release_renderers in targets:
            cleanup_cands.append(cand)
    if len(cleanup_cands) != 1:
        raise MatchError(f'expected 1 Unity SRP cleanup_frame callee, found {len(cleanup_cands)}')
    cleanup_frame = cleanup_cands[0]

    arr_off, cnt_off, free_cull_results = _unity_parse_cleanup_frame(module, cleanup_frame, release_renderers)
    destroy_cull_state, wait_for_culling = _unity_verify_cull_wait_chain(module, free_cull_results)
    return (
        base,
        {'render_call_off': render_call_off, 'arr_off': arr_off, 'cnt_off': cnt_off},
        {
            'render cameras': render_cameras,
            'release renderers': release_renderers,
            'cleanup frame': cleanup_frame,
            'free cull results': free_cull_results,
            'destroy cull state': destroy_cull_state,
            'wait for culling': wait_for_culling,
        },
    )


def unity_wait_before_renderer_release(ctx):
    render = ctx.others['render cameras']
    release = ctx.others['release renderers']
    cleanup = ctx.others['cleanup frame']
    free_results = ctx.others['free cull results']
    destroy = ctx.others['destroy cull state']
    wait = ctx.others['wait for culling']
    if None in (render, release, cleanup, free_results, destroy, wait):
        return

    f = ctx.found
    site = ctx.base + f['render_call_off']
    arr_off, cnt_off = f['arr_off'], f['cnt_off']
    page = arr_off & ~0xfff
    arr_lo, cnt_lo = arr_off - page, cnt_off - page
    ctx.site(site, BL(site, render).to_bytes(4, 'little').hex())

    # Rendering queues culling jobs in this frame context. Drain the whole
    # results array before the first camera trim can release their renderers.
    entry = ctx.here()
    ctx.emit(STP_PRE(21, 30, 31, -32))
    ctx.emit(STP(22, 23, 31, 16))
    ctx.emit(ADDI(21, 0, page >> 12, sh=1))  # frame context + page
    ctx.emit(BL(ctx.here(), render))
    ctx.emit(LDRX(22, 21, arr_lo // 8))      # results array
    ctx.emit(LDRX(23, 21, cnt_lo // 8))      # results count
    ctx.emit(mov_x(21, 0))                    # preserve render call's return value
    loop = ctx.here()
    ctx.emit(CMPR(23, 31))
    ctx.emit(BEQ(ctx.here(), ctx.here() + 0x18))  # skip the five loop-body instructions
    ctx.emit(LDRX(0, 22))
    ctx.emit(BL(ctx.here(), wait))
    ctx.emit(ADDI(22, 22, 8))
    ctx.emit(SUBI(23, 23, 1))
    ctx.emit(B(ctx.here(), loop))
    ctx.emit(mov_x(0, 21))
    ctx.emit(LDP(22, 23, 31, 16))
    ctx.emit(LDP_POST(21, 30, 31, 32))
    ctx.emit(0xD65F03C0)  # ret
    ctx.put(site, [BL(site, entry)], 'Unity: join camera culling jobs before releasing renderer caches')


def whole_or_nothing(stub):   # a site that does not hold the words the search saw, or that the rewriter needs itself: a red line and the game's code as it is, never the end of Prepare
    def run(ctx):
        try: stub(ctx)
        except AssertionError as e: print(f'[RED] {_NAME}: not applied: {e}')
    return run


MATCH_STUBS = {'main': [
    {'name': 'Unity renderer cleanup after culling', 'locate': _locate_unity_renderer_cleanup, 'stub': whole_or_nothing(unity_wait_before_renderer_release),
     'others': ('render cameras', 'release renderers', 'cleanup frame', 'free cull results', 'destroy cull state', 'wait for culling'),
     'reviewed': ['nxnative: this game (Unity 2019.3.15f1), render_call_off 0x14, arr_off 0x10138, cnt_off 0x10148']},
]}

BINDING = [
    {'what': 'Unity renderer cleanup after culling', 'now': 'game', 'goal': 'engine', 'purpose': 'race',
     'why': "Unity 2019.3 frees a dropped camera's renderers while the culling jobs of the same frame may still read them, and waits for those jobs only afterwards"},
]
