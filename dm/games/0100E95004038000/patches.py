# Xenoblade Chronicles 2 (0100E95004038000): the memory region lock, as code: its place is not known in this game's main, so it is searched for.
# From nxnative's dm/tools/engine_patches.py (https://github.com/seedds/nxnative, MIT; seedds with Ricardo Sousa, commit 9215a6dd), where the same search was checked on Xenoblade
# Chronicles: Definitive Edition 1.1.2 and on Torna 1.0.0 and 2.0.1 (the same engine). 3DECKER-NX: a stub rule of this profile alone (dm/tools/nso_match.py, `locate`), one word changed.
# Everything the search expects must hold, or nothing is written and the game is prepared as before.
from nso_match import MatchError, _signed


def adrp(w, pc):   # (register, page) of an adrp, None for another word
    if w & 0x9f000000 != 0x90000000: return None
    return w & 31, (pc & ~0xfff) + (_signed((w >> 5 & 0x7ffff) << 2 | w >> 29 & 3, 21) << 12)


def _find_cstring(image, text_end, text):
    """Unique offset of NUL-terminated ASCII string `text` at or after text_end."""
    needle = text + b'\0'
    hits = []
    pos = text_end
    while True:
        idx = image.find(needle, pos)
        if idx < 0:
            break
        if idx == text_end or image[idx - 1] == 0:
            hits.append(idx)
        pos = idx + 1
    if len(hits) != 1:
        raise MatchError(f'{len(hits)} {text.decode("ascii")!r} strings (need exactly one)')
    return hits[0]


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


def _find_string_refs(words, start_word, end_word, target_va, dst_reg=None):
    """[(start_pc, end_pc), ...] loading target_va via adrp+add or adr (optionally constrained to dst_reg)."""
    page, lo = target_va & ~0xfff, target_va & 0xfff
    refs = []
    for i in range(start_word, end_word):
        w = words[i]
        pc = i * 4
        if (w & 0x9f000000) == 0x10000000:  # adr xD, imm
            immlo = (w >> 29) & 3
            immhi = (w >> 5) & 0x7ffff
            imm = (immhi << 2) | immlo
            if imm & (1 << 20):
                imm -= 1 << 21
            if pc + imm == target_va and (dst_reg is None or (w & 31) == dst_reg):
                refs.append((pc, pc))
            continue
        p = adrp(w, pc)
        if p is None or p[1] != page:
            continue
        rd = p[0]
        for j in range(i + 1, min(i + 9, end_word)):
            u = words[j]
            if ((u & 0xffc00000) == 0x91000000 and ((u >> 5) & 31) == rd
                    and ((u >> 10) & 0xfff) == lo and (dst_reg is None or (u & 31) == dst_reg)):
                refs.append((pc, j * 4))
                break
            # Stop at direct branches / calls or overwrites of the base register.
            if _is_branch_or_ret(u):
                break
            if adrp(u, j * 4) is not None and (u & 31) == rd:
                break
    return refs


def _find_x2_string_refs(words, start_word, end_word, target_va):
    """[(adrp_pc, add_pc), ...] for adrp xR, page; ... add x2, xR, #lo loading target_va into x2."""
    return _find_string_refs(words, start_word, end_word, target_va, dst_reg=2)


def locate_monolith_region_lock(module):
    """Enable the recursive mutex on Monolith's ml::Memory::Region heaps.

    Monolith creates several regions (including CloudData and LayerData) through its
    Region::create wrapper with isThreadSafe=0 (w3=wzr), then immediately queues multiple
    concurrent async DevFileThread loads into them (five cloud assets into CloudData;
    shd_layout.wishp, layer_lut.witx and lay_noise.witx into LayerData). On Horizon OS
    all four DevFileThread workers share Core 1 at equal priority 46 and never preempt
    each other during mspace_malloc; on nxnative they run on separate cores and corrupt
    dlmalloc's treebin or loaded buffers (GitHub issue #796; 9/25 unpatched XCDE 1.1.2
    Mac boots crashed: 2/25 in CloudData mspace_malloc, 7/25 in LayerData FlushDataCache).
    Every ml::Memory::Region slot already initializes its recursive nn::os::MutexType, so
    rewriting `and w3, w3, #1` to `mov w3, #1` in Region::create's wrapper serializes
    Region::allocate and Region::free across all regions created through it (0/30 crashes).
    """
    img, text_end = module.image, module.text_end
    data_va = _find_cstring(img, text_end, b'CloudData')
    top_va = _find_cstring(img, text_end, b'CloudTop')
    work_va = _find_cstring(img, text_end, b'CloudWork')

    words = module.text
    data_refs = _find_x2_string_refs(words, 0, len(words), data_va)
    if len(data_refs) != 1:
        raise MatchError(f'{len(data_refs)} x2 references to CloudData (need exactly one)')
    data_adrp, data_add = data_refs[0]
    owners = [(s, e) for s, e in module.functions.items() if s <= data_adrp and data_add < e]
    if len(owners) != 1:
        raise MatchError(f'{len(owners)} unwind functions own CloudData reference at {data_adrp:#x}')
    start, end = owners[0]

    top_refs = _find_x2_string_refs(words, start // 4, end // 4, top_va)
    work_refs = _find_x2_string_refs(words, start // 4, end // 4, work_va)
    if len(top_refs) != 1 or len(work_refs) != 1:
        raise MatchError(f'expected unique CloudTop/CloudWork refs in {start:#x} (got {len(top_refs)}/{len(work_refs)})')
    if not (top_refs[0][1] < data_adrp and data_add < work_refs[0][0]):
        raise MatchError(f'CloudTop/CloudData/CloudWork order mismatch in {start:#x}')

    def next_bl_after(add_pc):
        for pc in range(add_pc + 4, min(add_pc + 68, end), 4):
            w = words[pc // 4]
            target = _bl_target(w, pc)
            if target is not None:
                return pc, target
            if (w & 0xfc000000) == 0x14000000 or (w & 0xff000010) == 0x54000000 or (w & 0x7e000000) in (0x34000000, 0x36000000) or w == 0xd65f03c0:
                break
        raise MatchError(f'no straight-line bl after string load at {add_pc:#x}')

    _, top_callee = next_bl_after(top_refs[0][1])
    _, wrap = next_bl_after(data_add)
    _, work_callee = next_bl_after(work_refs[0][1])
    if not (top_callee == wrap == work_callee):
        raise MatchError(f'CloudTop/CloudData/CloudWork call different functions ({top_callee:#x}, {wrap:#x}, {work_callee:#x})')
    if wrap not in module.functions:
        raise MatchError(f'Region::create wrapper at {wrap:#x} has no unwind entry')

    wrap_end = module.functions[wrap]
    wrap_size = wrap_end - wrap
    if not (0x20 <= wrap_size <= 0x80):
        raise MatchError(f'Region::create wrapper at {wrap:#x} has unexpected size {wrap_size:#x}')
    wrap_pcs = list(range(wrap, wrap_end, 4))
    wrap_words = [words[pc // 4] for pc in wrap_pcs]
    and_pcs = [pc for pc, w in zip(wrap_pcs, wrap_words) if w == 0x12000063]  # and w3, w3, #1
    if len(and_pcs) != 1:
        raise MatchError(f'Region::create wrapper at {wrap:#x} has {len(and_pcs)} `and w3, w3, #1` instructions (need 1)')
    if not any(w in (0x320003e4, 0x52800024) for w in wrap_words):  # mov w4, #1
        raise MatchError(f'Region::create wrapper at {wrap:#x} does not set w4=#1')
    if not any(w in (0x321c03e5, 0x52800205) for w in wrap_words):  # mov w5, #0x10
        raise MatchError(f'Region::create wrapper at {wrap:#x} does not set w5=#0x10')
    wrap_bls = [(pc, t) for pc, w in zip(wrap_pcs, wrap_words) if (t := _bl_target(w, pc)) is not None]
    if len(wrap_bls) != 1 or wrap_bls[0][1] not in module.functions:
        raise MatchError(f'Region::create wrapper at {wrap:#x} does not call a single unwind function')
    and_pc, bl_pc = and_pcs[0], wrap_bls[0][0]
    if not (and_pc < bl_pc):
        raise MatchError(f'Region::create wrapper `and w3, w3, #1` at {and_pc:#x} is not before bl at {bl_pc:#x}')

    # Confirm no branch or later write to w3/x3 occurs between `and w3, w3, #1` and `bl`.
    between = bytes(img[and_pc + 4:bl_pc])
    ins = list(module.md.disasm(between, and_pc + 4))
    if len(ins) * 4 != len(between):
        raise MatchError(f'undecodable instruction in Region::create wrapper at {wrap:#x}')
    for op in ins:
        if op.mnemonic in ('b', 'bl', 'br', 'blr', 'ret', 'cbz', 'cbnz', 'tbz', 'tbnz') or op.mnemonic.startswith('b.'):
            raise MatchError(f'branch {op.mnemonic} inside Region::create wrapper at {op.address:#x}')
        _, written = op.regs_access()
        if {'x3', 'w3'} & {op.reg_name(r) for r in written}:
            raise MatchError(f'w3 overwritten at {op.address:#x} before Region::create bl')

    return wrap, and_pc, {}


def region_lock(ctx):
    site = ctx.found
    try: ctx.site(site, '63000012')   # and w3, w3, #1
    except AssertionError as e:
        print(f'[RED] Monolith memory regions keep their lock: not applied: {e}'); return
    ctx.put(site, [0x52800023], 'Region::create: isThreadSafe always 1 (and w3,w3,#1 becomes mov w3,#1)')


MATCH_STUBS = {'main': [
    {'name': 'Monolith memory regions keep their lock', 'locate': locate_monolith_region_lock, 'stub': region_lock,
     'reviewed': ['nxnative: Xenoblade Chronicles: Definitive Edition 1.1.2 main+0x6f6758, Torna 1.0.0 main+0x893c20 and 2.0.1 main+0x6e8eec; this game: not run yet']},
]}

BINDING = [
    {'what': 'Monolith memory regions keep their lock', 'now': 'game', 'goal': 'engine', 'purpose': 'race',
     'why': 'the engine makes its memory regions without a lock and fills them from four loader threads, which share one core on the Switch and run side by side here'},
]
