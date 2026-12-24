# Mario + Rabbids Sparks of Hope (0100317013770000): the exposure histogram's clear ends before its fill, as code, searched for in main.
# Snowdrop's Gfx_Histogram::Compute zeroes its 1,024 brightness bins with one compute dispatch and adds to them with the next, with no nvnCommandBufferBarrier between them. This
# replay orders two dispatches only by the game's own barriers (vka_draw.c "Dispatch order"), so a late clear can erase counts and the automatic exposure turns the picture white.
# The stub makes the clear's own call, then the game's nvnCommandBufferBarrier(cmdBuf, 0x31).
# From nxnative's dm/tools/engine_patches.py (https://github.com/seedds/nxnative, MIT; seedds, commit 1cfd0499 with EltonGu). 3DECKER-NX: a stub rule of this profile alone (dm/tools/nso_match.py, `locate`).
# Everything the search expects must hold, or nothing is written.
import bisect
import struct

from nso_asm import ADDR, ADRP, BL, BLR, BR, LDP_POST, LDRX, STP_PRE
from nso_match import MatchError, _signed

_NAME = 'Snowdrop luminance histogram clear barrier'


def adrp(w, pc):   # (register, page) of an adrp, None for another word
    if w & 0x9f000000 != 0x90000000: return None
    return w & 31, (pc & ~0xfff) + (_signed((w >> 5 & 0x7ffff) << 2 | w >> 29 & 3, 21) << 12)


class Function:   # the part of nxnative's nso_match.Function the search reads: a function's start and its instruction words
    def __init__(self, module, start, calls=()): self.start, self.words = start, list(module.text[start // 4:module.functions[start] // 4])


def _locate_snowdrop_histogram_clear_barrier(module):
    """Locate Snowdrop's Gfx_Histogram clear->fill dispatch pair and NVN barrier GOT structurally."""
    img, text, text_end = module.image, module.text, module.text_end
    syms = (
        b'shaders/modules/graphics/postfx/hdr/histogram_compute_clear.mshader',
        b'shaders/modules/graphics/postfx/hdr/histogram_compute.mshader',
        b'Gfx_Histogram/ComputeBuffer',
        b'Gfx_Histogram/Staging',
        b'nvnCommandBufferBarrier',
        b'nvnCommandBufferDispatchCompute',
    )
    pos_map = {}
    for sym in syms:
        needle = sym + b'\x00'
        pos = img.find(needle, text_end)
        if pos < 0 or img.find(needle, pos + 1) >= 0:
            raise MatchError(f'Snowdrop: expected unique {sym.decode()} string')
        pos_map[sym] = pos

    # Single scan over .text for adrp + add references to all six strings.
    pg_to_targets = {}
    for sym, pos in pos_map.items():
        pg_to_targets.setdefault(pos & ~0xfff, []).append((sym, pos & 0xfff))
    refs = {sym: [] for sym in syms}
    for i, w in enumerate(text):
        p = adrp(w, 4 * i)
        if p is None:
            continue
        rd, pg = p
        tlist = pg_to_targets.get(pg)
        if not tlist:
            continue
        for j in range(i + 1, min(len(text), i + 8)):
            u = text[j]
            if (u & 0xffc00000) == 0x91000000 and ((u >> 5) & 31) == rd:
                lo = (u >> 10) & 0xfff
                for sym, tlo in tlist:
                    if lo == tlo:
                        refs[sym].append(4 * i)
                if (u & 31) == rd:
                    break
            elif ((u & 0x9f00001f) == (0x90000000 | rd)
                  or (u & 0xfc000000) == 0x94000000
                  or (u & 0xfffffc1f) == 0xd63f0000):
                break
    for sym in syms:
        if len(refs[sym]) != 1:
            raise MatchError(f'Snowdrop: expected 1 reference to {sym.decode()}, found {len(refs[sym])}')

    starts = sorted(module.functions)

    def fn_of(addr):
        pos = bisect.bisect_right(starts, addr) - 1
        if pos >= 0 and starts[pos] <= addr < module.functions[starts[pos]]:
            return starts[pos]
        return None

    def nvn_got_from_ref(ref_pc, sym):
        ri = ref_pc // 4
        call_i = next((j for j in range(ri + 1, min(len(text) - 2, ri + 10))
                       if (text[j] & 0xfc000000) == 0x94000000 or (text[j] & 0xfffffc1f) == 0xd63f0000), None)
        if call_i is None:
            raise MatchError(f'Snowdrop: no GetProcAddress call after {sym.decode()}')
        stores = []
        for j in range(call_i + 1, min(len(text) - 2, call_i + 10)):
            if (text[j] & 0xfc000000) == 0x94000000 or (text[j] & 0xfffffc1f) == 0xd63f0000:
                break
            p = adrp(text[j], 4 * j)
            if p is None:
                continue
            rd, page = p
            u1, u2 = text[j + 1], text[j + 2]
            if (u1 & 0xffc00000) == 0xf9400000 and ((u1 >> 5) & 31) == rd:
                rptr = u1 & 31
                got = page + ((u1 >> 10) & 0xfff) * 8
                if (u2 & 0xfffffc1f) == 0xf9000000 and ((u2 >> 5) & 31) == rptr:  # str x0, [xPtr]
                    stores.append(got)
        if len(stores) != 1:
            raise MatchError(f'Snowdrop: expected 1 GOT store for {sym.decode()}, found {len(stores)}')
        return stores[0]

    bar_got = nvn_got_from_ref(refs[b'nvnCommandBufferBarrier'][0], b'nvnCommandBufferBarrier')
    disp_got = nvn_got_from_ref(refs[b'nvnCommandBufferDispatchCompute'][0], b'nvnCommandBufferDispatchCompute')
    if bar_got % 8 != 0:
        raise MatchError('Snowdrop: unaligned nvnCommandBufferBarrier GOT slot')

    # Derive the NVNcommandBuffer offset inside Snowdrop's command context from the unique DispatchCompute wrapper.
    disp_init_fn = fn_of(refs[b'nvnCommandBufferDispatchCompute'][0])
    disp_pg, disp_lo = disp_got & ~0xfff, (disp_got & 0xfff) // 8
    disp_fns = set()
    for i, w in enumerate(text):
        p = adrp(w, 4 * i)
        if p is None or p[1] != disp_pg or i + 1 >= len(text):
            continue
        u = text[i + 1]
        if (u & 0xffc00000) == 0xf9400000 and ((u >> 5) & 31) == p[0] and ((u >> 10) & 0xfff) == disp_lo:
            f = fn_of(4 * i)
            if f is not None and f != disp_init_fn:
                disp_fns.add(f)
    if len(disp_fns) != 1:
        raise MatchError(f'Snowdrop: expected 1 DispatchCompute wrapper, found {len(disp_fns)}')
    df = Function(module, next(iter(disp_fns)), [])
    cbuf_offs = []
    for k, u in enumerate(df.words[:12]):
        if (u & 0xff800000) == 0x52800000:  # movz wR, #imm16
            r = u & 31
            imm = (u >> 5) & 0xffff
            for kk in range(k + 1, min(len(df.words), k + 5)):
                v = df.words[kk]
                if (v & 0xffffffe0) == (0x8b000000 | (r << 16)):  # add xD, x0, xR
                    cbuf_offs.append(imm)
    if len(cbuf_offs) != 1 or not (0 <= cbuf_offs[0] < 0x10000):
        raise MatchError(f'Snowdrop: expected 1 NVNcommandBuffer offset in DispatchCompute wrapper, found {cbuf_offs}')
    cbuf_off = cbuf_offs[0]

    # Resolve Gfx_Histogram::ComputeShared shader and buffer field offsets from its initializer.
    clr_ref = refs[b'shaders/modules/graphics/postfx/hdr/histogram_compute_clear.mshader'][0]
    fil_ref = refs[b'shaders/modules/graphics/postfx/hdr/histogram_compute.mshader'][0]
    buf_ref = refs[b'Gfx_Histogram/ComputeBuffer'][0]
    init_fn = fn_of(clr_ref)
    if init_fn is None or fn_of(fil_ref) != init_fn or fn_of(buf_ref) != init_fn:
        raise MatchError('Snowdrop: Gfx_Histogram::ComputeShared strings not in one function')
    ifn = Function(module, init_fn, [])

    def find_store_off(ref_pc, base_reg=None):
        start_k = (ref_pc - init_fn) // 4
        for k in range(start_k, min(len(ifn.words), start_k + 45)):
            u = ifn.words[k]
            if (u & 0xffc0001f) == 0xf9000000:  # str x0, [xN, #off]
                rn = (u >> 5) & 31
                if 19 <= rn <= 28 and (base_reg is None or rn == base_reg):
                    return rn, ((u >> 10) & 0xfff) * 8
        raise MatchError(f'Snowdrop: field store not found after {ref_pc:#x}')

    base_reg, clear_sh_off = find_store_off(clr_ref)
    _, fill_sh_off = find_store_off(fil_ref, base_reg)
    _, buf_off = find_store_off(buf_ref, base_reg)

    # Locate the clear->fill dispatch pair in Gfx_Histogram::Compute (anchored by Gfx_Histogram/Staging).
    stg_ref = refs[b'Gfx_Histogram/Staging'][0]
    comp_fn = fn_of(stg_ref)
    if comp_fn is None:
        raise MatchError('Snowdrop: Gfx_Histogram/Staging outside unwind function')
    cfn = Function(module, comp_fn, [])
    stg_k = (stg_ref - comp_fn) // 4
    bar_pg = bar_got & ~0xfff
    hits = []
    for k in range(stg_k):
        u = cfn.words[k]
        if (u & 0xfffffc1f) != (0xf9400001 | ((clear_sh_off // 8) << 10)):  # ldr x1, [xS, #clear_sh_off]
            continue
        blrs = [j for j in range(k + 1, min(stg_k, k + 16)) if (cfn.words[j] & 0xfffffc1f) == 0xd63f0000]
        if len(blrs) < 2:
            continue
        set1, disp1 = blrs[0], blrs[1]
        win1 = cfn.words[set1 + 1:disp1]
        # Verify DispatchCompute(ctx, 1, 1, 1, barrier=0).
        if not (any(w in (0x52800021, 0x320003e1) for w in win1)
                and any(w in (0x52800022, 0x320003e2) for w in win1)
                and any(w in (0x52800023, 0x320003e3) for w in win1)
                and any(w in (0x2a1f03e4, 0xaa1f03e4, 0x52800004) for w in win1)):
            continue
        ctx_moves = [(w >> 16) & 31 for w in win1 if (w & 0xffe0ffff) == 0xaa0003e0 and 19 <= ((w >> 16) & 31) <= 28]
        if len(ctx_moves) != 1:
            continue
        ctx_reg = ctx_moves[0]
        disp_reg = (cfn.words[disp1] >> 5) & 31
        if disp_reg in (0, 1, 2, 3, 4) or disp_reg >= 16:
            continue
        vt_loads = [((w >> 10) & 0xfff) * 8 for w in win1 if (w & 0xffc0001f) == (0xf9400000 | disp_reg)]
        if not vt_loads:
            continue
        disp_vt_off = vt_loads[-1]
        # Verify post-call instruction does not read trampoline scratch (x0/w0, x1/w1, x8/w8).
        if disp1 + 1 >= stg_k:
            continue
        post_w = cfn.words[disp1 + 1]
        if (post_w & 0x7e00001f) in (0x34000000, 0x36000000):  # cbz/cbnz/tbz/tbnz x0/w0
            continue
        md = getattr(module, 'md', None)
        if md is not None:
            post_ins = list(md.disasm(struct.pack('<I', post_w), comp_fn + 4 * (disp1 + 1)))
            if len(post_ins) != 1:
                continue
            post_rd = {post_ins[0].reg_name(r) for r in post_ins[0].regs_access()[0]}
            if post_rd & {'x0', 'w0', 'x1', 'w1', 'x8', 'w8'}:
                continue
        # Verify the immediately following bind of ComputeBuffer + fill shader + DispatchCompute with no barrier between.
        sub = cfn.words[disp1 + 1:min(stg_k, disp1 + 26)]
        has_buf = any((w & 0xfffffc1f) == (0xf9400002 | ((buf_off // 8) << 10)) for w in sub)
        has_fil = any((w & 0xfffffc1f) == (0xf9400001 | ((fill_sh_off // 8) << 10)) for w in sub)
        sub_blrs = [j for j, w in enumerate(sub) if (w & 0xfffffc1f) == 0xd63f0000]
        if not (has_buf and has_fil and len(sub_blrs) >= 2):
            continue
        fill_disp_k = disp1 + 1 + sub_blrs[1]
        win2 = cfn.words[disp1 + 1 + sub_blrs[0] + 1:fill_disp_k]
        fill_disp_reg = (cfn.words[fill_disp_k] >> 5) & 31
        same_vt = any((w & 0xffc0001f) == (0xf9400000 | fill_disp_reg) and ((w >> 10) & 0xfff) * 8 == disp_vt_off for w in win2)
        same_ctx = (0xaa0003e0 | (ctx_reg << 16)) in win2
        if not (same_vt and same_ctx):
            continue
        if any((adrp(cfn.words[j], comp_fn + 4 * j) or (None, None))[1] == bar_pg for j in range(disp1 + 1, fill_disp_k)):
            continue
        hits.append((
            comp_fn,
            {
                'clear_call': 4 * disp1,
                'fill_call': 4 * fill_disp_k,
                'ctx_reg': ctx_reg,
                'disp_reg': disp_reg,
                'fill_disp_reg': fill_disp_reg,
                'cbuf_off': cbuf_off,
                'bar_got': bar_got - comp_fn,
            },
        ))
    if len(hits) != 1:
        raise MatchError(f'Snowdrop: expected 1 Gfx_Histogram clear->fill site, found {len(hits)}')
    return hits[0]


def snowdrop_histogram_clear_barrier(ctx):
    f = ctx.found
    clear_call = ctx.base + f['clear_call']
    fill_call = ctx.base + f['fill_call']
    ctx_reg, disp_reg, fill_disp_reg = f['ctx_reg'], f['disp_reg'], f['fill_disp_reg']
    cbuf_off = f['cbuf_off']
    bar_got = ctx.base + f['bar_got']
    ctx.site(clear_call, BLR(disp_reg).to_bytes(4, 'little').hex())
    ctx.site(fill_call, BLR(fill_disp_reg).to_bytes(4, 'little').hex())
    entry = ctx.here()
    ctx.emit(STP_PRE(31, 30, 31, -16))
    ctx.emit(BLR(disp_reg))
    ctx.emit(0x52800008 | (cbuf_off << 5))  # movz w8, #cbuf_off
    ctx.emit(ADDR(0, ctx_reg, 8))   # add x0, x<ctx_reg>, x8 (&cmdContext->nvnCmdBuf)
    ctx.emit(0x52800621)                    # movz w1, #0x31 (ORDER_PRIMITIVES | INVALIDATE_TEXTURE | INVALIDATE_SHADER)
    ctx.emit(ADRP(8, ctx.here(), bar_got))
    ctx.emit(LDRX(8, 8, (bar_got & 0xfff) // 8))
    ctx.emit(LDRX(8, 8))
    ctx.emit(BLR(8))
    ctx.emit(LDP_POST(31, 30, 31, 16))
    ctx.emit(BR(30))
    ctx.put(clear_call, [BL(clear_call, entry)],
            'Snowdrop histogram: wait for luminance histogram clear before dispatching atomic fill')


def whole_or_nothing(stub):   # a site that does not hold the words the search saw, or that the rewriter needs itself: a red line and the game's code as it is, never the end of Prepare
    def run(ctx):
        try: stub(ctx)
        except AssertionError as e: print(f'[RED] {_NAME}: not applied: {e}')
    return run


MATCH_STUBS = {'main': [
    {'name': 'Snowdrop luminance histogram clear barrier', 'locate': _locate_snowdrop_histogram_clear_barrier, 'stub': whole_or_nothing(snowdrop_histogram_clear_barrier),
     'reviewed': ['nxnative: 1.6.2225577 main+0x8a02a4 (this package) and 1.0.2011220 main+0x894c94, cbuf_off 0x2828']},
]}

BINDING = [
    {'what': 'Snowdrop luminance histogram clear barrier', 'now': 'game', 'goal': 'engine', 'purpose': 'race',
     'why': 'the engine clears its exposure histogram and adds to it in two compute dispatches with no barrier between them, which the replay may run side by side'},
]
