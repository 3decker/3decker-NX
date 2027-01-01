# Immortals Fenyx Rising (01004A600EC0A000): the culling counts are cleared before the culling adds to them, as code, searched for in main.
# Anvil's culling pass zeroes the instance counts of its indirect draws with one compute dispatch (31f233eeb98fea35) and adds the visible instances with the next (c221fd01f1212d68);
# its first nvnCommandBufferBarrier comes after both. This replay orders two dispatches only by the game's own barriers (vka_draw.c "Dispatch order"), so a late clear can erase
# counts and the near ground is not drawn. The stub makes the clear's own call, then the game's nvnCommandBufferBarrier(cmdBuf, 0x11), in that pass only.
# From nxnative's dm/tools/engine_patches.py (https://github.com/seedds/nxnative, MIT; seedds, commit 0f72835f). 3DECKER-NX: a stub rule of this profile alone (dm/tools/nso_match.py, `locate`).
# Everything the search expects must hold, or nothing is written.
import bisect
import struct

from nso_asm import ADRP, BL, BLR, BR, LDP_POST, LDRX, STP_PRE
from nso_match import MatchError, _signed, adrp_add_target

_NAME = 'Anvil indirect culling count barrier'


def adrp(w, pc):   # (register, page) of an adrp, None for another word
    if w & 0x9f000000 != 0x90000000: return None
    return w & 31, (pc & ~0xfff) + (_signed((w >> 5 & 0x7ffff) << 2 | w >> 29 & 3, 21) << 12)


class Function:   # the part of nxnative's nso_match.Function the search reads: a function's start and its instruction words
    def __init__(self, module, start, calls=()): self.start, self.words = start, list(module.text[start // 4:module.functions[start] // 4])


def _anvil_nvn_global(img, text, text_end, sym):
    """Resolve an Anvil NVN proc pointer global initialized via nvnDeviceGetProcAddress(sym)."""
    needle = sym + b'\x00'
    pos = img.find(needle, text_end)
    if pos < 0 or img.find(needle, pos + 1) >= 0:
        raise MatchError(f'Anvil: expected unique {sym.decode()} string')
    refs = [4 * i for i in range(len(text) - 1)
            if (text[i] & 0x9f000000) == 0x90000000 and adrp_add_target(img, 4 * i) == pos]
    if len(refs) != 1:
        raise MatchError(f'Anvil: expected 1 reference to {sym.decode()}, found {len(refs)}')
    ri = refs[0] // 4
    # Advance past the first call (nvnDeviceGetProcAddress) and capture its store before the next call.
    call_i = next((j for j in range(ri + 1, min(len(text) - 2, ri + 10))
                   if (text[j] & 0xfc000000) == 0x94000000 or (text[j] & 0xfffffc1f) == 0xd63f0000), None)
    if call_i is None:
        raise MatchError(f'Anvil: no GetProcAddress call after {sym.decode()}')
    stores = []
    for j in range(call_i + 1, min(len(text) - 1, call_i + 10)):
        if (text[j] & 0xfc000000) == 0x94000000 or (text[j] & 0xfffffc1f) == 0xd63f0000:
            break
        p = adrp(text[j], 4 * j)
        if p is None:
            continue
        rd, page = p
        for k in range(j + 1, min(len(text), j + 6)):
            u = text[k]
            if (u & 0xffc0001f) == 0xf9000000 and ((u >> 5) & 31) == rd:  # str x0, [xR, #lo]
                stores.append(page + ((u >> 10) & 0xfff) * 8)
                break
    if len(stores) != 1:
        raise MatchError(f'Anvil: expected 1 global store for {sym.decode()}, found {len(stores)}')
    return stores[0]


def _anvil_loads_global(words, fn_start, target_addr, idx):
    """If words[idx] is adrp + ldr xR, [xR, #lo] loading target_addr, return (lo_idx, rd), else None."""
    p = adrp(words[idx], fn_start + 4 * idx)
    if p is None or p[1] != (target_addr & ~0xfff):
        return None
    rd, lo = p[0], (target_addr & 0xfff) // 8
    for j in range(idx + 1, min(len(words), idx + 6)):
        u = words[j]
        if (u & 0xffc00000) == 0xf9400000 and ((u >> 5) & 31) == rd and ((u >> 10) & 0xfff) == lo:
            return j, u & 31
        if (u & 0x7c000000) == 0x14000000 or (u & 0xfe000000) == 0xd6000000:
            break
    return None


def _anvil_1d_dispatch_info(fn, disp_g, bar_g):
    """Verify an Anvil 1D compute binder (w2=1, w3=1) with conditional nvnCommandBufferBarrier; return (ctx_reg, cmd_off, cbuf_off) or None."""
    words, start = fn.words, fn.start
    hits = []
    for i in range(6, len(words) - 6):
        res = _anvil_loads_global(words, start, disp_g, i)
        if res is None:
            continue
        lo_j, fn_reg = res
        win = words[i:min(len(words), lo_j + 6)]
        if not ((0x320003e2 in win or 0x52800022 in win) and (0x320003e3 in win or 0x52800023 in win)):
            continue
        if (0xd63f0000 | (fn_reg << 5)) not in win:  # blr x<fn_reg>
            continue
        # Command buffer load `ldr x0, [xW, #cbuf_off]` in the dispatch window.
        cbuf_loads = [u for u in win if (u & 0xffc0001f) == 0xf9400000 and ((u >> 5) & 31) != fn_reg]
        if len(cbuf_loads) != 1:
            continue
        wrap_reg = (cbuf_loads[0] >> 5) & 31
        cbuf_off = ((cbuf_loads[0] >> 10) & 0xfff) * 8
        # Preceding `ldr xT, [xCtx, #cmd_off]; ldr xW, [xT]; ... ldp wA, wB, [xW, #0x20]; orr w1, wA, wB; cbnz w1, bar; str xzr, [xW, #0x20]`.
        if words[i - 1] != (0xf900101f | (wrap_reg << 5)):  # str xzr, [xW, #0x20]
            continue
        cbnz_w = words[i - 2]
        if (cbnz_w & 0xff00001f) != 0x35000001:  # cbnz w1, bar_target
            continue
        bar_i = (i - 2) + _signed((cbnz_w >> 5) & 0x7ffff, 19)
        if not (0 <= bar_i <= len(words) - 4):
            continue
        # Verify barrier path loads bar_g and x0 = [xW, #cbuf_off] and calls blr.
        bar_res = _anvil_loads_global(words, start, bar_g, bar_i)
        if bar_res is None:
            continue
        bar_lo, bar_reg = bar_res
        bar_win = words[bar_i:min(len(words), bar_lo + 3)]
        if (0xf9400000 | ((cbuf_off // 8) << 10) | (wrap_reg << 5)) not in bar_win:
            continue
        if (0xd63f0000 | (bar_reg << 5)) not in bar_win:
            continue
        # Locate `ldr xT, [xCtx, #cmd_off]; ldr xW, [xT]` before `ldp [xW, #0x20]`.
        pre = words[max(0, i - 9):i - 3]
        wrap_ldr = next((k for k, u in enumerate(pre) if (u & 0xfffffc1f) == (0xf9400000 | wrap_reg)), None)
        if wrap_ldr is None or wrap_ldr == 0:
            continue
        t_reg = (pre[wrap_ldr] >> 5) & 31
        cmd_ldr = pre[wrap_ldr - 1]
        if (cmd_ldr & 0xffc0001f) != (0xf9400000 | t_reg):
            continue
        ctx_reg = (cmd_ldr >> 5) & 31
        cmd_off = ((cmd_ldr >> 10) & 0xfff) * 8
        hits.append((ctx_reg, cmd_off, cbuf_off))
    return hits[0] if len(hits) == 1 else None


def _locate_anvil_indirect_count_barrier(module):
    """Locate Anvil's indirect culling pass (clear + cull binders and NVN barrier pointer) structurally."""
    img, text_end, text = module.image, module.text_end, module.text
    layout_needle = b'FillBatchInstanceBufferLayout\x00'
    layout_pos = img.find(layout_needle, text_end)
    if layout_pos < 0 or img.find(layout_needle, layout_pos + 1) >= 0:
        raise MatchError('Anvil: FillBatchInstanceBufferLayout string not found uniquely')

    bar_g = _anvil_nvn_global(img, text, text_end, b'nvnCommandBufferBarrier')
    disp_g = _anvil_nvn_global(img, text, text_end, b'nvnCommandBufferDispatchCompute')

    starts = sorted(module.functions)

    def fn_of(addr):
        pos = bisect.bisect_right(starts, addr) - 1
        if pos >= 0:
            s = starts[pos]
            if s <= addr < module.functions[s]:
                return s
        return None

    # 1. Locate FillBatchInstanceBufferLayout constructor.
    layout_refs = [4 * i for i in range(len(text) - 1)
                   if (text[i] & 0x9f000000) == 0x90000000 and adrp_add_target(img, 4 * i) == layout_pos]
    if len(layout_refs) != 1:
        raise MatchError(f'Anvil: expected 1 FillBatchInstanceBufferLayout reference, found {len(layout_refs)}')
    ctor = fn_of(layout_refs[0])
    if ctor is None:
        raise MatchError('Anvil: FillBatchInstanceBufferLayout reference outside unwind function')

    # 2. Among callers of ctor, find the unique 1D compute clear binder taking graphics context in x1.
    ctor_caller_fns = sorted({s for i, w in enumerate(text)
                              if (w & 0xfc000000) == 0x94000000
                              and 4 * (i + _signed(w & 0x3ffffff, 26)) == ctor
                              and (s := fn_of(4 * i)) is not None})
    clear_hits = []
    for s in ctor_caller_fns:
        fn = Function(module, s, [])
        info = _anvil_1d_dispatch_info(fn, disp_g, bar_g)
        if info is None:
            continue
        binder_ctx, cmd_off, cbuf_off = info
        # Confirm x1 (the clear binder's second argument) is saved into binder_ctx in the prologue.
        if not (19 <= binder_ctx <= 28) or (0xaa0103e0 | binder_ctx) not in fn.words[:24]:
            continue
        clear_hits.append((s, cmd_off, cbuf_off))
    if len(clear_hits) != 1:
        raise MatchError(f'Anvil: expected 1 clear compute binder, found {len(clear_hits)}')
    (clear_start, cmd_off, cbuf_off), = clear_hits

    # 3. Among callers of clear, find the unique culling pass calling clear (x5=x6=0) then a second 1D cull binder with no barrier between.
    pass_hits = []
    for i, w in enumerate(text):
        if (w & 0xfc000000) != 0x94000000 or 4 * (i + _signed(w & 0x3ffffff, 26)) != clear_start:
            continue
        caller_start = fn_of(4 * i)
        if caller_start is None:
            continue
        cfn = Function(module, caller_start, [])
        ci = (4 * i - caller_start) // 4
        pre = cfn.words[max(0, ci - 8):ci]
        if 0xaa1f03e5 not in pre or 0xaa1f03e6 not in pre:  # mov x5, xzr; mov x6, xzr
            continue
        ctx_moves = [(u >> 16) & 31 for u in pre if (u & 0xffe0ffff) == 0xaa0003e1 and 19 <= ((u >> 16) & 31) <= 28]
        if len(ctx_moves) != 1:
            continue
        ctx_reg = ctx_moves[0]
        # Verify clear_call + 4 does not consume a return value in x0 or trampoline scratch (x1, x8).
        if ci + 1 >= len(cfn.words):
            continue
        post_w = cfn.words[ci + 1]
        if (post_w & 0x7e00001f) in (0x34000000, 0x36000000):  # cbz/cbnz/tbz/tbnz x0/w0
            continue
        md = getattr(module, 'md', None)
        if md is not None:
            post_ins = list(md.disasm(struct.pack('<I', post_w), caller_start + 4 * (ci + 1)))
            if len(post_ins) != 1:
                continue
            post_rd = {post_ins[0].reg_name(r) for r in post_ins[0].regs_access()[0]}
            if post_rd & {'x0', 'w0', 'x1', 'w1', 'x8', 'w8'}:
                continue
        # Scan forward within 24 instructions for the cull 1D compute binder call passing x2 = x<ctx_reg>.
        cull_matches = []
        for k in range(ci + 1, min(len(cfn.words), ci + 24)):
            if _anvil_loads_global(cfn.words, caller_start, bar_g, k) is not None:
                break  # An existing barrier between clear and cull means this pass is already ordered.
            wk = cfn.words[k]
            if (wk & 0xfc000000) != 0x94000000:
                continue
            tgt = caller_start + 4 * k + 4 * _signed(wk & 0x3ffffff, 26)
            if tgt == clear_start or tgt not in module.functions:
                continue
            if (0xaa0003e2 | (ctx_reg << 16)) not in cfn.words[max(ci + 1, k - 6):k]:  # mov x2, x<ctx_reg>
                continue
            cinfo = _anvil_1d_dispatch_info(Function(module, tgt, []), disp_g, bar_g)
            if cinfo is not None and cinfo[1:] == (cmd_off, cbuf_off):
                cull_matches.append((4 * k, tgt))
        if len(cull_matches) == 1:
            cull_call_off, cull_start = cull_matches[0]
            pass_hits.append((
                caller_start,
                {
                    'clear_call': 4 * ci,
                    'cull_call': cull_call_off,
                    'ctx_reg': ctx_reg,
                    'cmd_off': cmd_off,
                    'cbuf_off': cbuf_off,
                    'barrier': bar_g - caller_start,
                },
                {'clear': clear_start, 'cull': cull_start},
            ))
    if len(pass_hits) != 1:
        raise MatchError(f'Anvil: expected 1 indirect culling pass, found {len(pass_hits)}')
    return pass_hits[0]


def anvil_indirect_count_barrier(ctx):
    clear = ctx.others['clear']
    cull = ctx.others['cull']
    if clear is None or cull is None:
        return
    f = ctx.found
    clear_call = ctx.base + f['clear_call']
    cull_call = ctx.base + f['cull_call']
    ctx_reg, cmd_off, cbuf_off = f['ctx_reg'], f['cmd_off'], f['cbuf_off']
    barrier = ctx.base + f['barrier']
    ctx.site(clear_call, BL(clear_call, clear).to_bytes(4, 'little').hex())
    ctx.site(cull_call, BL(cull_call, cull).to_bytes(4, 'little').hex())
    entry = ctx.here()
    ctx.emit(STP_PRE(31, 30, 31, -16))
    ctx.emit(BL(ctx.here(), clear))
    ctx.emit(LDRX(8, ctx_reg, cmd_off // 8))
    ctx.emit(LDRX(8, 8))
    ctx.emit(LDRX(0, 8, cbuf_off // 8))
    ctx.emit(0x52800221)  # mov w1, #0x11 (ORDER_PRIMITIVES | INVALIDATE_TEXTURE)
    ctx.emit(ADRP(8, ctx.here(), barrier))
    ctx.emit(LDRX(8, 8, (barrier & 0xfff) // 8))
    ctx.emit(BLR(8))
    ctx.emit(LDP_POST(31, 30, 31, 16))
    ctx.emit(BR(30))
    ctx.put(clear_call, [BL(clear_call, entry)], 'Anvil: order the indirect count clear before culling')


def whole_or_nothing(stub):   # a site that does not hold the words the search saw, or that the rewriter needs itself: a red line and the game's code as it is, never the end of Prepare
    def run(ctx):
        try: stub(ctx)
        except AssertionError as e: print(f'[RED] {_NAME}: not applied: {e}')
    return run


MATCH_STUBS = {'main': [
    {'name': 'Anvil indirect culling count barrier', 'locate': _locate_anvil_indirect_count_barrier, 'stub': whole_or_nothing(anvil_indirect_count_barrier), 'others': ('clear', 'cull'),
     'reviewed': ['nxnative: 1.3.4 (this package), clear_call 0x4c, cull_call 0x7c, ctx_reg 19, cmd_off 0x258, cbuf_off 0x18']},
]}

BINDING = [
    {'what': 'Anvil indirect culling count barrier', 'now': 'game', 'goal': 'engine', 'purpose': 'race',
     'why': 'the engine clears the instance counts of its indirect draws and adds to them in two compute dispatches with no barrier between them, which the replay may run side by side'},
]
