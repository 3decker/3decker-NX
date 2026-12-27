# The Legend of Zelda: Breath of the Wild (01007EF00011E000): the model command pool, as code (its other patches are patches.tsv's rows).
# From nxnative's dm/tools/engine_patches.py (https://github.com/seedds/nxnative, MIT; seedds, commits f2b1d20f and a35c55fd). 3DECKER-NX: a stub rule of this profile alone
# (dm/tools/nso_match.py, `locate`); the sites are proven in the code, or nothing is written.
import bisect
import struct

from nso_asm import ADRP, B, LDRX
from nso_match import MatchError, _relative, _signed


def adrp(w, pc):   # (register, page) of an adrp, None for another word
    if w & 0x9f000000 != 0x90000000: return None
    return w & 31, (pc & ~0xfff) + (_signed((w >> 5 & 0x7ffff) << 2 | w >> 29 & 3, 21) << 12)


def ldr64(w): return (w & 31, w >> 5 & 31, (w >> 10 & 0xfff) * 8) if w & 0xffc00000 == 0xf9400000 else None


def _adrp_ldr_target(words, adrp_at, ldr_at): return adrp(words[adrp_at // 4], adrp_at)[1] + ldr64(words[ldr_at // 4])[2]


def _branch_targets(module, start):   # nxnative's nso_match.Function.branch_targets: the places in the function a direct branch of it goes to
    end, out = module.functions[start], set()
    for at in range(start, end, 4):
        branch = _relative(module.text[at // 4])
        if branch and start <= at + branch[1] < end: out.add(at + branch[1])
    return out


def _bl_target(w, pc):
    if (w & 0xfc000000) != 0x94000000:
        return None
    imm = w & 0x3ffffff
    if imm & (1 << 25):
        imm -= 1 << 26
    return pc + imm * 4


def _is_branch_or_ret(w):
    if (w & 0x7c000000) == 0x14000000:  # b / bl
        return True
    if (w & 0xff000010) == 0x54000000:  # b.cond
        return True
    if (w & 0x7e000000) in (0x34000000, 0x36000000):  # cbz/cbnz/tbz/tbnz
        return True
    if w in (0xd65f03c0, 0xd65f0bff, 0xd65f0fff):  # ret / retaa / retab
        return True
    return (w & 0xfffffc1f) in (0xd61f0000, 0xd63f0000)  # br / blr


def _locate_gsys_model_cmd_pool(module):
    """Locate gsys::ModelResource::create's command-pool allocation and agl::GPUMemMgr::alloc structurally."""
    ws = module.text
    starts = sorted(module.functions)

    def fn_of(pc):
        i = bisect.bisect_right(starts, pc) - 1
        if i >= 0 and starts[i] <= pc < module.functions[starts[i]]:
            return starts[i]
        return None

    def parse_alloc_impl(fn_s):
        fn_e = module.functions[fn_s]
        if fn_e - fn_s > 0x100:
            return None
        fws = ws[fn_s // 4:fn_e // 4]
        if not any((u & 0xffffffe0) == 0x3940a000 for u in fws):   # ldrb w*, [x0, #0x28]
            return None
        if 0x7900541f not in fws or 0xf900181f not in fws:        # strh wzr, [x0, #0x2a]; str xzr, [x0, #0x30]
            return None
        adrps, got_pair, mgr_alloc = {}, None, None
        for idx, u in enumerate(fws):
            pc = fn_s + idx * 4
            p = adrp(u, pc)
            if p is not None:
                adrps[p[0]] = pc
                continue
            ld = ldr64(u)
            if got_pair is None and ld is not None and ld[1] in adrps:
                got_pair = (adrps.pop(ld[1]) - fn_s, pc - fn_s, ld[0])
            elif (t2 := _bl_target(u, pc)) is not None and t2 in module.functions:
                mgr_alloc = t2
        if got_pair is None or mgr_alloc is None:
            return None
        if not any(u == (0xf9400000 | (got_pair[2] << 5)) for u in fws[got_pair[1] // 4 + 1:]):   # ldr x0, [xG]
            return None
        return fn_s, got_pair[0], got_pair[1], mgr_alloc

    hits = []
    for k, w in enumerate(ws):
        if (w & 0xfffffc00) != 0x91080c00:   # add xTmp, xSize, #0x203
            continue
        r_tmp, r_size = w & 31, (w >> 5) & 31
        if r_tmp == 31 or r_size == 31 or r_tmp == r_size:
            continue
        s = fn_of(k * 4)
        if s is None:
            continue
        end_k = module.functions[s] // 4
        and_k = bl_k = None
        has_w3_4 = has_w4_1 = False
        alloc_fn = None
        for j in range(k + 1, min(end_k, k + 12)):
            u = ws[j]
            if u == (0x927ef401 | (r_tmp << 5)):   # and x1, xTmp, #~3
                and_k = j
            elif u in (0x52800083, 0x321e03e3):    # mov w3, #4
                has_w3_4 = True
            elif u in (0x52800024, 0x320003e4):    # mov w4, #1
                has_w4_1 = True
            elif (t := _bl_target(u, j * 4)) is not None:
                bl_k, alloc_fn = j, t
                break
            elif _is_branch_or_ret(u):
                break
        if and_k is None or bl_k is None or alloc_fn is None or not (has_w3_4 and has_w4_1) or alloc_fn not in module.functions:
            continue
        # Confirm add xSize, xSize, #0x200 follows after bl GPUMemBlockBase::alloc.
        if not any(ws[j] == (0x91080000 | (r_size << 5) | r_size) for j in range(bl_k + 1, min(end_k, bl_k + 28))):
            continue
        # Verify no branch target enters k..bl_k, stub scratch (x8, x9, x10, NZCV) is dead, and x1 survives to bl.
        targets = _branch_targets(module, s)
        if any(j * 4 in targets for j in range(k + 1, bl_k + 1)):
            continue
        mid_bytes = bytes(module.image[(and_k + 1) * 4:bl_k * 4])
        mid_ins = list(module.md.disasm(mid_bytes, (and_k + 1) * 4))
        if len(mid_ins) * 4 != len(mid_bytes):
            continue
        scratch = {'x8', 'w8', 'x9', 'w9', 'x10', 'w10', 'nzcv'}
        if any(({op.reg_name(r) for r in op.regs_access()[0]} & scratch)
               or ({op.reg_name(r) for r in op.regs_access()[1]} & {'x1', 'w1'})
               for op in mid_ins):
            continue

        impl_info = parse_alloc_impl(alloc_fn)
        if impl_info is None and module.functions[alloc_fn] - alloc_fn <= 0xa0:
            for p in range(alloc_fn, module.functions[alloc_fn], 4):
                t2 = _bl_target(ws[p // 4], p)
                if t2 is not None and t2 in module.functions:
                    impl_info = parse_alloc_impl(t2)
                    if impl_info is not None:
                        break
        if impl_info is None:
            continue
        alloc_impl, adrp_off, ldr_off, mgr_alloc = impl_info

        # Verify GPUMemMgr::alloc layout: align4K(x3), single-block #0x108, flags_off (tbz #0 + ubfx #1,#1), min_pool_off.
        me = module.functions[mgr_alloc]
        mws = ws[mgr_alloc // 4:me // 4]
        if not any((u & 0xffffffe0) == 0x913ffc60 for u in mws):   # add x*, x3, #0xfff
            continue
        if not any((u & 0xffffffe0) == 0x52802100 for u in mws):   # mov w*, #0x108
            continue
        flags_cands = set()
        for idx in range(len(mws) - 1):
            u, u1 = mws[idx], mws[idx + 1]
            if (u & 0xffc00000) == 0x39400000:
                rd, rn, off = u & 31, (u >> 5) & 31, (u >> 10) & 0xfff
                if 19 <= rn <= 28 and u1 == (0x53010400 | (rd << 5) | rd):   # ubfx wR, wR, #1, #1
                    if any((mws[j] & 0xffffffe0) == (0x39400000 | (off << 10) | (rn << 5))
                           and any((mws[j2] & 0xfff8001f) == (0x36000000 | (mws[j] & 31))
                                   for j2 in range(j + 1, min(len(mws), j + 4)))
                           for j in range(idx)):
                        flags_cands.add((rn, off))
        if len(flags_cands) != 1:
            continue
        mgr_reg, flags_off = next(iter(flags_cands))
        pool_cands = set()
        for idx, u in enumerate(mws):
            if (u & 0xffc003e0) == (0xf9400000 | (mgr_reg << 5)):
                rp = u & 31
                poff = ((u >> 10) & 0xfff) * 8
                for j in range(idx + 1, min(len(mws) - 1, idx + 12)):
                    if mws[j] == (0x913ffc00 | (rp << 5) | rp) and mws[j + 1] == (0x9274cc06 | (rp << 5)):
                        pool_cands.add(poff)
        if len(pool_cands) != 1:
            continue
        min_pool_off = next(iter(pool_cands))
        if min_pool_off % 8 or min_pool_off >= 0x8000 or flags_off >= 0x1000:
            continue
        hits.append((
            s,
            {'site_off': and_k * 4 - s, 'src_reg': r_tmp, 'adrp_off': adrp_off,
             'ldr_off': ldr_off, 'got': _adrp_ldr_target(ws, alloc_impl + adrp_off, alloc_impl + ldr_off), 'flags_off': flags_off, 'min_pool_off': min_pool_off},
            {'GPUMemBlockBase::allocImpl': alloc_impl, 'GPUMemMgr::alloc': mgr_alloc},
        ))

    if len(hits) != 1:
        raise MatchError(f'expected 1 gsys ModelResource::create cmd pool site, found {len(hits)}')
    return hits[0]


def gsys_model_cmd_pool_round(ctx):
    """Round gsys::ModelResource::create's one-shot command-memory pool request up to the
    backing pool size so agl::GPUMemMgr does not allocate unused sub-allocator free-list
    metadata when compact host NVN recordings are smaller than Switch NVN1 pushbuffers.

    agl::GPUMemMgr::createPool sizes a new pool to pool_size = max(align4K(req), min_pool_size)
    (min_pool_size at [GPUMemMgr + min_pool_off], 0x4000 in Breath of the Wild) and allocates
    32 * min(pool_size >> 9, 0x80) + 0x240 bytes of sub-allocator metadata before the 4 KB-aligned
    pool whenever pool_size - req >= 0x200, against 0x260 bytes (1 node) when slack < 0x200.
    Compact host records are smaller than Switch NVN1's fixed 16-slot vertex attrib/stream writes
    (0x2678 vs 0x3e54 on BotW's FldObj_RuinStatueKnight_A-03), turning slack < 0x200 into
    slack >= 0x200 in the same 0x4000 pool and jumping metadata 0x260 -> 0x640 (+0x3e0 B), which
    pushes the 4 KB-aligned pool up a page and overflows the model's RSTB resource heap.
    ModelResource::create allocates this mem_type=1 command pool once right before the model's
    FrameHeap is sealed (x19 for recording is untouched), so rounding req to pool_size uses zero
    extra GPU memory and keeps metadata at 0x260 without changing GPUMemPool's lifetime.
    """
    f = ctx.found
    gpumem_got = f['got']
    site = ctx.base + f['site_off']
    orig_word = 0x927ef401 | (f['src_reg'] << 5)   # and x1, x<src_reg>, #0xfffffffffffffffc
    try: ctx.site(site, struct.pack('<I', orig_word).hex())
    except AssertionError as e:   # 3DECKER-NX: the rewriter needs the place itself: the game is prepared as before
        print(f'[RED] model command pool rounded to its pool size: not applied: {e}'); return

    # x8, x9, x10 and NZCV are verified dead before bl GPUMemBlockBase::alloc.
    start = ctx.here()
    ctx.emit(orig_word)   # and  x1, x<src_reg>, #~3 (original req_size; kept if mgr is null or single-block mode)
    ctx.emit(0x913ffc28)  # add  x8, x1, #0xfff
    ctx.emit(0x9274cd08)  # and  x8, x8, #~0xfff (align4K(req_size))
    ctx.emit(ADRP(9, ctx.here(), gpumem_got))
    ctx.emit(LDRX(9, 9, (gpumem_got & 0xfff) // 8))
    ctx.emit(0xf9400129)  # ldr  x9, [x9] (agl::GPUMemMgr::sInstance)
    cbz_at = ctx.here()
    ctx.emit(0xb4000109)  # cbz  x9, done (+32)
    ctx.emit(0x3940012a | (f['flags_off'] << 10))         # ldrb w10, [x9, #flags_off] (GPUMemMgr flags)
    tbnz_at = ctx.here()
    ctx.emit(0x370000ca)  # tbnz w10, #0, done (+24: single-block pool mode uses align4K(req) + 0x108)
    ctx.emit(0xf9400129 | ((f['min_pool_off'] // 8) << 10))  # ldr  x9, [x9, #min_pool_off] (GPUMemMgr min_pool_size)
    ctx.emit(0x913ffd29)  # add  x9, x9, #0xfff
    ctx.emit(0x9274cd29)  # and  x9, x9, #~0xfff (align4K(min_pool_size))
    ctx.emit(0xeb09011f)  # cmp  x8, x9
    ctx.emit(0x9a898101)  # csel x1, x8, x9, hi (max(align4K(req_size), align4K(min_pool_size)))
    assert ctx.here() == cbz_at + 32 and ctx.here() == tbnz_at + 24
    ctx.emit(B(ctx.here(), site + 4))
    ctx.put(site, [B(site, start)],
            'gsys::ModelResource::create: round one-shot command pool request to pool size to avoid unused GPUMemMgr free-list metadata')


MATCH_STUBS = {'main': [
    {'name': 'model command pool rounded to its pool size', 'locate': _locate_gsys_model_cmd_pool, 'stub': gsys_model_cmd_pool_round,
     'others': ['GPUMemBlockBase::allocImpl', 'GPUMemMgr::alloc'],
     'reviewed': [{'site_off': 0xc1c, 'src_reg': 8, 'adrp_off': 0x2c, 'ldr_off': 0x34, 'flags_off': 0x80, 'min_pool_off': 0x78}]},   # nxnative, 1.9.0
]}

# 3DECKER-NX: the pause of a job queue's poll that takes its lock with ldxr / cbnz / stxr / cbnz and gives it back with dmb ish / str wzr (patch_nso.py "Spin waits", spin_bare; after
# peanuts-native #3957). Only here, not for every game: the rule is in the rewriter, and a game that does not name it keeps the code it has. The full poll of 1.6.0 was not seen
RULES = {'spin_short_lock': "1.6.0's job workers poll their queue behind this lock (412 of them in its main, peanuts-native's threads.md): at full speed they keep it from the main thread"}

BINDING = [
    {'what': 'model command pool rounded to its pool size', 'now': 'game', 'goal': 'engine', 'purpose': 'memory',
     'why': "the host's command records are smaller than the console's, so gsys's allocator adds bookkeeping the model's exactly sized heap has no room for",
     'checked': '1.9.0 main in nxnative (a Mac probe with the model that crashed)'},
    {'what': "a pause in polls behind the short spin lock form", 'now': 'game', 'goal': 'engine', 'purpose': 'race',
     'why': 'the poll is found by its shape in any module; named by one game so that only its packs are written again'},
]
