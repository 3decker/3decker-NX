"""METAL GEAR SOLID: Peace Walker (Master Collection Version), the game itself: its render thread wakes only after the frame it draws is complete."""
# From nxnative's dm/tools/engine_patches.py (https://github.com/seedds/nxnative, MIT; seedds). 3DECKER-NX: this rule alone, in both regions' profiles; the 60 fps rule of the same file is left out (README.md).
# The renderer manager drives a dedicated RenderThread (core 2, priority 58) with two manual-clear nn::os events:
#   +0x470 (kick): initialized 0; kick_render (main+0x8ba40 on 1.3.0) signals it; RenderThread (main+0x8bca0) waits and clears it.
#   +0x480 (done): initialized 1; RenderThread signals it after EndFrame (main+0x8bd04); wait_render (main+0x8bbe4) waits and clears it.
#
# Two data races in kick_render / wait_render break on Apple Silicon:
# 1. Premature kick before set_resolve: kick_render signals +0x470 at +0x1c..+0x20, then takes ~90 instructions before calling set_resolve
#    (main+0x9dcc1c at +0x18c) to populate the non-double-buffered MSAA resolve target at [renderer + 0x1210..0x1224], which EndFrame (main+0x9dc694)
#    clears to NULL after every frame. When RenderThread on another core reaches main+0x9d9f08 before set_resolve runs, it dereferences NULL
#    in main+0xf28c (SIGSEGV at addr=0x20). Core preemption does not prevent this because producer (core 0) and RenderThread (core 2) run on different cores.
# 2. Stale done event at boot: +0x480 starts signaled (1), and startup calls kick_render twice without an intervening wait_render (main+0x1f4ae8,
#    then main+0x1f4858). The first wait_render (main+0x1f4864) consumes the stale signal immediately, shifting +0x480 one frame ahead of RenderThread
#    so main+0x1f5e28 returns while RenderThread is still inside frame 4; main thread then enters BeginFrame/EndFrame (main+0x1f863c..+0x1f866c)
#    concurrently with RenderThread, hitting NVN command-buffer re-entry ([RED] BeginRecording re-entered) and concurrent WindowAcquireTexture.
#
# Root-cause synchronization fix (three sites, all position-independent):
# Maintain the invariant "+0x480 == 1 iff RenderThread is idle":
# - wait_render (+0x60..+0x68): return after WaitEvent(+0x480) without clearing +0x480, so repeated waits stay idempotent and +0x480 reflects idle state.
# - kick_render (+0x18): wait for +0x480 (RenderThread idle), clear +0x480 (RenderThread busy), store the do_render flag ([mgr + 0x454]),
#   and skip the premature SignalEvent(+0x470) at +0x1c..+0x20.
# - kick_render (+0x190, after set_resolve and the cbz bypass): signal +0x470 through callee-saved x23 (mgr + 0x180, so [x23, #0x2f0] == mgr + 0x470)
#   so RenderThread only wakes after set_resolve has published [renderer + 0x1210..0x1224].
from nso_asm import B, BL, LDP, LDP_POST, LDRX
from nso_match import MatchError, _signed


def _plt_import(module, target):
    """The imported symbol whose PLT entry is at target, else None: adrp x16, page; ldr x17, [x16, #lo]; add x16, x16, #lo; br x17"""
    if not 0 <= target <= module.text_end - 16: return None
    a, b, c, d = module.text[target // 4:target // 4 + 4]
    if a & 0x9f00001f != 0x90000010 or b & 0xffc003ff != 0xf9400211 or c & 0xffc003ff != 0x91000210 or d != 0xd61f0220: return None
    lo = ((b >> 10) & 0xfff) * 8
    if (c >> 10) & 0xfff != lo: return None
    return module._import_slots().get((target & ~0xfff) + (_signed(((a >> 29) & 3) | ((a >> 5) & 0x7ffff) << 2, 21) << 12) + lo)


def _locate_peace_walker_render_thread_sync(module):
    """Locate Peace Walker's render-thread handshake structurally without whole-function hashes."""
    text_end = module.text_end
    words = module.text

    def resolve_thunk(sym):
        hits = []
        for off in range(0, text_end, 4):
            w = words[off // 4]
            if (w & 0xfc000000) == 0x14000000:
                tgt = off + _signed26(w) * 4
                if _plt_import(module, tgt) == sym:
                    hits.append(off)
        return hits

    def _signed26(w):
        v = w & 0x3ffffff
        return v - (1 << 26) if v & (1 << 25) else v

    def branch_target(off):
        w = words[off // 4]
        if (w & 0x7c000000) == 0x14000000:
            return off + _signed26(w) * 4
        return None

    sig_thunks = resolve_thunk('_ZN2nn2os11SignalEventEPNS0_9EventTypeE')
    wait_thunks = resolve_thunk('_ZN2nn2os9WaitEventEPNS0_9EventTypeE')
    clr_thunks = resolve_thunk('_ZN2nn2os10ClearEventEPNS0_9EventTypeE')
    if len(clr_thunks) != 1 or not sig_thunks or not wait_thunks:
        raise MatchError('missing unique nn::os event thunks for Peace Walker handshake')
    clr_thunk = clr_thunks[0]

    # Locate the unique `ldr x0, [x0]; b nn::os::ClearEvent` wrapper.
    clr_wraps = [
        s for s, e in module.functions.items()
        if e - s == 8 and words[s // 4] == 0xf9400000
        and (words[(s + 4) // 4] & 0xfc000000) == 0x14000000
        and branch_target(s + 4) == clr_thunk
    ]
    if len(clr_wraps) != 1:
        raise MatchError(f'expected 1 ClearEvent wrapper, found {len(clr_wraps)}')
    clr_wrap = clr_wraps[0]

    # 1. wait_render: caller of clr_wrap tail-calling it after wait_wrap(done_event) and 4 slot resets.
    wait_cands = []
    for s, e in module.functions.items():
        if e - s < 0x40 or (words[(e - 4) // 4] & 0xfc000000) != 0x14000000 or branch_target(e - 4) != clr_wrap:
            continue
        epi = e - 16
        if words[epi // 4:(epi + 12) // 4].tolist() != [0xaa1303e0, 0xa9414ff4, 0xa8c27bfd]:
            continue
        bl_wait = e - 20
        add_done = e - 32
        w_add = words[add_done // 4]
        # add x19, x19, #done_off; mov w1, wzr; mov x0, x19; bl wait_wrap
        if ((w_add & 0xffc003ff) != 0x91000273 or words[(add_done + 4) // 4] != 0x2a1f03e1
                or words[(add_done + 8) // 4] != 0xaa1303e0 or (words[bl_wait // 4] & 0xfc000000) != 0x94000000):
            continue
        wait_wrap = branch_target(bl_wait)
        if wait_wrap is None or wait_wrap not in module.functions:
            continue
        # Verify wait_wrap contains `ldr x0, [x0]; bl wait_thunk; mov w0, #1`.
        we = module.functions[wait_wrap]
        found_wait_thunk = None
        for p in range(wait_wrap, we - 8, 4):
            if words[p // 4] == 0xf9400000 and (words[(p + 4) // 4] & 0xfc000000) == 0x94000000 and words[(p + 8) // 4] == 0x52800020:
                t = branch_target(p + 4)
                if t in wait_thunks:
                    found_wait_thunk = t
        if found_wait_thunk is None:
            continue
        # Verify umaddl x20, w8, w9, x0 with w9=#0x48 and parity load in wait_render.
        if 0x52800909 not in words[s // 4:add_done // 4] or 0x9ba90114 not in words[s // 4:add_done // 4]:
            continue
        done_off = (w_add >> 10) & 0xfff
        wait_cands.append((s, epi - s, done_off, wait_wrap, found_wait_thunk))
    if len(wait_cands) != 1:
        raise MatchError(f'expected 1 Peace Walker wait_render, found {len(wait_cands)}')
    wait_fn, wait_epi_off, done_off, wait_wrap, wait_thunk = wait_cands[0]

    # 2. render_thread: calls wait_wrap, clr_wrap, sig_wrap; sets up kick_event = done_event - 0x10 and reads do_render.
    render_cands = []
    for s, e in module.functions.items():
        if s == wait_fn or e - s < 0x80:
            continue
        calls_clr = any((words[p // 4] & 0xfc000000) == 0x94000000 and branch_target(p) == clr_wrap for p in range(s, e, 4))
        calls_wait = any((words[p // 4] & 0xfc000000) == 0x94000000 and branch_target(p) == wait_wrap for p in range(s, e, 4))
        if not (calls_clr and calls_wait):
            continue
        kick_off = done_off - 0x10
        # add x20, x0, #kick_off (`0x91000014 | (kick_off << 10)`) and add x21, x19, #done_off (`0x91000275 | (done_off << 10)`)
        if (0x91000014 | (kick_off << 10)) not in words[s // 4:e // 4] or (0x91000275 | (done_off << 10)) not in words[s // 4:e // 4]:
            continue
        sig_wrap = found_sig_thunk = do_render_off = None
        for p in range(s, e - 4, 4):
            w = words[p // 4]
            if (w & 0xfc000000) == 0x94000000:
                t = branch_target(p)
                if t is not None and t in module.functions and module.functions[t] - t == 8 and words[t // 4] == 0xf9400000:
                    st = branch_target(t + 4) if (words[(t + 4) // 4] & 0xfc000000) == 0x14000000 else None
                    if st in sig_thunks:
                        sig_wrap, found_sig_thunk = t, st
            if (w & 0xffc003ff) == 0x39400268:  # ldrb w8, [x19, #do_render_off]
                if p + 4 < e and words[(p + 4) // 4] == 0x7100011f:  # cmp w8, #0
                    do_render_off = (w >> 10) & 0xfff
        if sig_wrap is not None and do_render_off is not None:
            render_cands.append((s, sig_wrap, found_sig_thunk, kick_off, do_render_off))
    if len(render_cands) != 1:
        raise MatchError(f'expected 1 Peace Walker render_thread, found {len(render_cands)}')
    render_fn, sig_wrap, sig_thunk, kick_off, do_render_off = render_cands[0]

    # 3. kick_render: caller of sig_wrap matching the exact prologue, strb w1,[x0,#do_render_off], add x0,x0,#kick_off, bl sig_wrap, and x23 slot base.
    kick_cands = []
    for s, e in module.functions.items():
        if e - s < 0x140:
            continue
        # Prologue: stp x29, x30, [sp, #-0x40]!; stp x24, x23, [sp, #0x10]; stp x22, x21, [sp, #0x20]; stp x20, x19, [sp, #0x30]; mov x29, sp; mov x19, x0
        if words[s // 4:(s + 0x18) // 4].tolist() != [0xa9bc7bfd, 0xa9015ff8, 0xa90257f6, 0xa9034ff4, 0x910003fd, 0xaa0003f3]:
            continue
        if (words[(s + 0x18) // 4] != (0x39000001 | (do_render_off << 10))
                or words[(s + 0x1c) // 4] != (0x91000000 | (kick_off << 10))):  # add x0, x0, #kick_off
            continue
        if (words[(s + 0x20) // 4] & 0xfc000000) != 0x94000000 or branch_target(s + 0x20) != sig_wrap:
            continue
        # x20 must be overwritten at +0x2c (`and x20, x8, #1`), with +0x24..+0x28 touching only w8/x0/x19.
        if (words[(s + 0x24) // 4] & 0xffc003ff) != 0xb9400268 or words[(s + 0x28) // 4] != 0xaa1303e0 or words[(s + 0x2c) // 4] != 0x92400114:
            continue
        add_x23 = [p for p in range(s + 0x30, min(s + 0x60, e), 4) if (words[p // 4] & 0xffc003ff) == 0x91000277]
        if len(add_x23) != 1:
            continue
        slot_base = (words[add_x23[0] // 4] >> 10) & 0xfff
        x23_kick_off = kick_off - slot_base
        if x23_kick_off < 0 or x23_kick_off % 8:
            continue
        ends = [
            p for p in range(s + 0x40, e - 16, 4)
            if words[p // 4:(p + 16) // 4].tolist() == [0xa9434ff4, 0xa94257f6, 0xa9415ff8, 0xa8c47bfd]
            and (words[(p + 16) // 4] & 0x7c000000) == 0x14000000
        ]
        if len(ends) != 1 or ends[0] + 20 != e:
            continue
        kick_cands.append((s, {'do_render_off': do_render_off, 'done_off': done_off,
                               'x23_kick_off': x23_kick_off, 'end_off': ends[0] - s, 'wait_epilogue_off': wait_epi_off}))
    if len(kick_cands) != 1:
        raise MatchError(f'expected 1 Peace Walker kick_render, found {len(kick_cands)}')
    kick_fn, found = kick_cands[0]
    if done_off % 8:
        raise MatchError(f'Peace Walker done_event offset {done_off:#x} is not 8-byte aligned')
    found = dict(found, nn_signal_event=sig_thunk, nn_wait_event=wait_thunk, nn_clear_event=clr_thunk)
    return kick_fn, found, {'wait_render': wait_fn, 'render_thread': render_fn}


def peace_walker_render_thread_sync_stub(ctx):
    f = ctx.found
    wait_fn = ctx.others['wait_render']
    sig_ev, wait_ev, clr_ev = f['nn_signal_event'], f['nn_wait_event'], f['nn_clear_event']
    do_render = f['do_render_off']
    done_off = f['done_off']
    x23_kick = f['x23_kick_off']
    end_off = f['end_off']
    wait_epi = f['wait_epilogue_off']
    kick = ctx.base
    strb_w1_orig = (0x39000001 | (do_render << 10)).to_bytes(4, 'little').hex()
    ctx.site(kick + 0x18, strb_w1_orig)                                        # strb w1, [x0, #do_render]
    ctx.site(kick + end_off, 'f44f43a9')                                      # ldp x20, x19, [sp, #0x30]
    ctx.site(wait_fn + wait_epi, 'e00313aaf44f41a9fd7bc2a8')                  # mov x0, x19; ldp x20, x19, [sp, #0x10]; ldp x29, x30, [sp], #0x20

    begin = ctx.here()
    ctx.emit(0xaa0103f4)                                             # mov x20, x1: save do_render flag (x20 is callee-saved, dead until kick + 0x2c)
    ctx.emit(LDRX(0, 19, done_off // 8))                              # ldr x0, [x19, #done_off] (done EventType*)
    ctx.emit(BL(ctx.here(), wait_ev))                                 # wait until RenderThread is idle
    ctx.emit(LDRX(0, 19, done_off // 8))                              # ldr x0, [x19, #done_off]
    ctx.emit(BL(ctx.here(), clr_ev))                                  # mark RenderThread busy
    ctx.emit(0x39000274 | (do_render << 10))                                  # strb w20, [x19, #do_render] (original instruction while RenderThread is idle)
    ctx.emit(B(ctx.here(), kick + 0x24))                              # skip original add x0, x0, #kick_off; bl sig_wrap

    end = ctx.here()
    ctx.emit(LDRX(0, 23, x23_kick // 8))                              # ldr x0, [x23, #x23_kick] (x23 == mgr + slot_base -> kick EventType*)
    ctx.emit(BL(ctx.here(), sig_ev))                                  # wake RenderThread after set_resolve has published resolve target
    ctx.emit(LDP(20, 19, 31, 0x30))                                   # ldp x20, x19, [sp, #0x30] (original instruction)
    ctx.emit(B(ctx.here(), kick + end_off + 4))

    ctx.put(kick + 0x18, [B(kick + 0x18, begin)], f'kick_render: wait+clear done event (+{done_off:#x}) before writing frame state, defer kick (+{done_off - 0x10:#x})')
    ctx.put(kick + end_off, [B(kick + end_off, end)], f'kick_render: signal RenderThread (+{done_off - 0x10:#x}) after set_resolve')
    ctx.put(wait_fn + wait_epi, [LDP(20, 19, 31, 0x10), LDP_POST(29, 30, 31, 0x20), 0xD65F03C0],
            f'wait_render: keep done event (+{done_off:#x}) signaled while RenderThread is idle')


MATCH_STUBS = {'main': [
    {'name': 'render-thread synchronization', 'locate': _locate_peace_walker_render_thread_sync, 'stub': peace_walker_render_thread_sync_stub,
     'others': ['wait_render', 'render_thread'],
     'reviewed': [
         {'do_render_off': 0x454, 'done_off': 0x480, 'x23_kick_off': 0x2f0, 'end_off': 0x190, 'wait_epilogue_off': 0x60},  # 1.3.0 (nxnative's run)
         {'do_render_off': 0x44c, 'done_off': 0x478, 'x23_kick_off': 0x2f0, 'end_off': 0x188, 'wait_epilogue_off': 0x60},  # 1.0.0 (nxnative's rewrite)
     ]},
]}

BINDING = [
    {'what': 'render-thread synchronization', 'now': 'game', 'goal': 'game', 'purpose': 'race',
     'why': "two data races in the game's own render-thread handshake (the thread is woken before its resolve target is set, and a start-up frame nobody waits for), not a host or SDK bug",
     'checked': "nxnative: 10 of 10 starts under load on a Mac with 1.3.0 and 6 of 6 with the Japanese release; not run in this app"},
]
