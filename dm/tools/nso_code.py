#!/usr/bin/env python3
"""Where an NSO's text segment holds code: function ranges from .eh_frame, and data blocks in the text that no function covers.
patch_nso.py and insn_census.py import it. Also sead's frame-rate controller, found by its code (sead_find, at the end). Usage on its own: nso_code.py <module.nso | decompressed image .bin> (lists the data blocks)

A data block is a stretch of at least DATA_MIN bytes between FDE ranges in which more than a quarter of the words do not decode as instructions. Absolum's main
(.NET NativeAOT on SDK 18) starts its text with 1.7 MB of data that no code references (no adrp, no relocation): 62% of its words do not decode, and 6,858 of the
rest read as instructions that use x18, which a linear sweep would rewrite. Code without unwind information (zlib, libunwind's register restore) stays code: it decodes."""
import os, re, struct

DATA_MIN = 0x1000


def eh_frame_hdr(img):
    """(eh_frame_hdr offset, its end) from the MOD0 header"""
    m0 = struct.unpack_from('<I', img, 4)[0]
    assert img[m0:m0 + 4] == b'MOD0', 'no MOD0'
    return m0 + struct.unpack_from('<i', img, m0 + 16)[0], m0 + struct.unpack_from('<i', img, m0 + 20)[0]


def _read(img, o, enc, ehs):
    fmt, app = enc & 0xF, enc & 0x70
    if fmt == 0x3: v, sz = struct.unpack_from('<I', img, o)[0], 4
    elif fmt == 0xB: v, sz = struct.unpack_from('<i', img, o)[0], 4
    elif fmt in (0x0, 0x4): v, sz = struct.unpack_from('<Q', img, o)[0], 8
    elif fmt == 0xC: v, sz = struct.unpack_from('<q', img, o)[0], 8
    else: raise ValueError(f'pointer encoding {enc:#x} at {o:#x}')
    if app == 0x10: v += o
    elif app == 0x30: v += ehs
    return v, sz


def _uleb(img, o):
    r = sh = 0
    while True:
        b = img[o]; o += 1; r |= (b & 0x7F) << sh; sh += 7
        if not b & 0x80: return r, o


def _cie_encoding(img, cie, ehs):
    """The pointer encoding a CIE gives its FDEs (its 'R')"""
    p = cie + 8; ver = img[p]; p += 1
    aug = img[p:img.index(b'\0', p)]; p += len(aug) + 1
    _, p = _uleb(img, p)                                  # code alignment
    while img[p] & 0x80: p += 1                           # data alignment (sleb)
    p += 1
    p = p + 1 if ver == 1 else _uleb(img, p)[1]           # return address register
    enc = 0
    if aug.startswith(b'z'):
        _, p = _uleb(img, p)
        for ch in aug[1:]:
            if ch == ord('R'): enc = img[p]; p += 1
            elif ch == ord('P'): pe = img[p]; p += 1; p += _read(img, p, pe, ehs)[1]
            elif ch == ord('L'): p += 1
    return enc


def table_omitted(img):
    """Whether the module has an eh_frame_hdr that points to .eh_frame and says it carries no count and no search table (their encodings are 0xff, DW_EH_PE_omit): 8 bytes in all.
    Night in the Woods 1.0.2 (SDK 3.5.2). Such a module stopped the rewrite before (KeyError: 15 on the count), so no build made before reads any other bytes here"""
    ehs, ehe = eh_frame_hdr(img)
    return ehe - ehs >= 8 and img[ehs] == 1 and img[ehs + 1] != 0xFF and img[ehs + 2] == 0xFF


def _frame_entries(img, o, ehs):
    """[(function start, FDE offset)] read from the .eh_frame records themselves, from o to the zero terminator, for a header without a table. The linker leaves records of functions
    it dropped: one whose start is the field itself (a zero displacement), offset 0, or an empty range names no function. After seedds/nxnative 42cb2855 (MIT)"""
    cies, out = {}, []
    while o + 8 <= len(img):
        length, cid = struct.unpack_from('<II', img, o)
        end = o + 4 + length
        if length < 4 or length == 0xFFFFFFFF or end > len(img): break
        if cid == 0: cies[o] = _cie_encoding(img, o, ehs)
        elif cies.get(o + 4 - cid, 0xFF) != 0xFF:
            enc = cies[o + 4 - cid]
            pc, size = _read(img, o + 8, enc, ehs)
            span, _ = _read(img, o + 8 + size, enc & 0xF, ehs)
            if span > 0 and 0 < pc < len(img) and pc != o + 8: out.append((pc, o))
        o = end
    return sorted(out)


def fde_table(img):
    """[(function start, FDE offset)] from the eh_frame_hdr binary search table, or from the .eh_frame records when the header omits it (table_omitted);
    empty when the module has no valid eh_frame_hdr (New Super Mario Bros. U Deluxe: a 32-bit module)"""
    ehs, ehe = eh_frame_hdr(img)
    if table_omitted(img): return _frame_entries(img, _read(img, ehs + 4, img[ehs + 1], ehs)[0], ehs)
    if ehe - ehs < 12 or img[ehs] != 1 or img[ehs + 3] in (0xFF, 0): return []
    _, penc, cenc, tenc = img[ehs:ehs + 4]
    o = ehs + 4
    _, s = _read(img, o, penc, ehs); o += s
    n, s = _read(img, o, cenc, ehs); o += s
    out = []
    for _ in range(n):
        a, s = _read(img, o, tenc, ehs); o += s
        f, s = _read(img, o, tenc, ehs); o += s
        out.append((a, f))
    return out


def fde_ranges(img):
    """Sorted [(start, end)] of every function the FDEs describe (pc begin and pc range, in the encoding the FDE's CIE gives)"""
    ehs, _ = eh_frame_hdr(img)
    cies = {}

    def cie_encoding(cie):
        if cie not in cies: cies[cie] = _cie_encoding(img, cie, ehs)
        return cies[cie]

    out = []
    for _, f in fde_table(img):
        cptr = f + 4
        enc = cie_encoding(cptr - struct.unpack_from('<I', img, cptr)[0])
        st, s = _read(img, f + 8, enc, ehs)
        ln, _ = _read(img, f + 8 + s, enc & 0xF, ehs)
        out.append((st, st + ln))
    return sorted(out)


def data_blocks(img, text_end, md, map_pieces=None):   # PEANUTS(upstream-candidate): map_pieces
    """Sorted [(start, end)] of the data blocks in text [0, text_end) (see the module docstring). md: a capstone AArch64 disassembler.
    map_pieces([(s, e)]) → [count_undecodable(img, s, e, md)], optional: counts the pieces elsewhere (patch_nso.py: in worker processes)"""
    # An NRO's text includes its header: the build ID at +0x40 is arbitrary bytes, not instructions. FFX/X-2's magic_0898_2015.nro has a literal ldr x18 there.
    # Keep the entry branch and MOD0 pointer (+0..+8), but never scan the reserved word or NRO0 header (+8..+0x80), even when this gap is shorter than DATA_MIN.
    nro = img[0x10:0x14] == b'NRO0'
    gaps, last = [], 0x80 if nro else 0
    for s, e in fde_ranges(img):
        if s >= text_end: break
        if s > last: gaps.append((last, s))
        last = max(last, e)
    if last < text_end: gaps.append((last, text_end))
    out = [(8, 0x80)] if nro else []
    gaps = [(s, e) for s, e in (((s + 3) & ~3, e & ~3) for s, e in gaps) if e - s >= DATA_MIN and may_be_data(img, s, e)]
    # PEANUTS(upstream-candidate): the gaps in pieces of at most 4 MB, whose counts add up; map_pieces (patch_nso.py in_parallel) counts them in worker processes
    pieces = [(p, min(p + 0x400000, e)) for s, e in gaps for p in range(s, e, 0x400000)]
    counts = map_pieces(pieces) if map_pieces else [count_undecodable(img, p, q, md) for p, q in pieces]
    per = dict.fromkeys(gaps, 0); k = 0
    for s, e in gaps:
        for p in range(s, e, 0x400000): per[(s, e)] += counts[k]; k += 1
    for s, e in gaps:
        if per[(s, e)] * 4 > (e - s) // 4: out.append((s, e))
    return out


# PEANUTS(upstream-candidate): the words capstone cannot decode in [s, e), counted in runs. An AArch64 word decodes on its own, so a run of disasm_lite over the
# range stops exactly at the next undecodable word: the same count as asking word by word, with one call per undecodable word instead of one per word. Before,
# the per-word calls were 83 % of the rewriter's load phase on Minecraft Dungeons II's main (115 MB of text, 51.7 million calls: 388 of 469 s under cProfile)
# 3DECKER-NX: whether capstone decodes a word does not depend on its address or its neighbours, so the words that are a valid instruction whatever their open bits say (SURE: about
# three quarters of a game's code) are left out first, on the bytes at once, and only the others are decoded. The idea is hidayat077/polar's pns_count_sure_valid (MIT), here
# without a native library. DM_REWRITE_SURE=0: every word is decoded, as before (dm/tools/tests/test_nso_code_sure.py compares both)
def _sure_tables():
    """One table for each byte of a word, a bit for each class below: the word is of a class when all its four bytes have the class's bit"""
    top = [0] * 256; b2 = [0] * 256; b1 = [0] * 256; b0 = [0] * 256
    for t in range(256):
        if t & 0x7C == 0x14 or t & 0x7C == 0x34 or t & 0x1F == 0x10 or t in (0x8A, 0xAA, 0xCA, 0xEA): top[t] |= 1   # b bl, cbz cbnz tbz tbnz, adr adrp, 64-bit and orr eor ands (shifted register)
        if t == 0x54: top[t] |= 2                                   # b.cond: bit 4 clear
        if t & 0x3B == 0x39 or t & 0x1F == 0x11: top[t] |= 4        # str ldr (unsigned offset); add sub (immediate): bit 23 clear
        if t in (0x0A, 0x2A, 0x4A, 0x6A): top[t] |= 8               # 32-bit and orr eor ands: bit 15 clear
        if t in (0x8B, 0xAB, 0xCB, 0xEB): top[t] |= 16              # 64-bit add sub (shifted register): bit 21 clear, no ror
        if t in (0x0B, 0x2B, 0x4B, 0x6B): top[t] |= 32              # the same, 32-bit: bit 15 clear too
        if t in (0x92, 0xD2, 0xF2): top[t] |= 64                    # 64-bit movn movz movk: bit 23 set
        if t in (0x12, 0x52, 0x72): top[t] |= 128                   # the same, 32-bit: bit 22 clear too
        shifted = t & 0x20 == 0 and t < 0xC0
        b2[t] = 1 | 2 | 8 | (4 if t < 0x80 else 0) | (48 if shifted else 0) | (64 if t & 0x80 else 0) | (128 if t & 0xC0 == 0x80 else 0)
        b1[t] = 0xFF if t < 0x80 else 0xFF & ~(8 | 32)
        b0[t] = 0xFF & ~(0 if t & 0x10 == 0 else 2)
    return bytes(b0), bytes(b1), bytes(b2), bytes(top)
def _sure_tables_2():
    """The same for eight more classes"""
    top = [0] * 256; b2 = [0] * 256; b1 = [0] * 256; b0 = [0] * 256
    for t in range(256):
        if t in (0x29, 0xA9, 0x2D, 0x6D, 0xAD): top[t] |= 1         # stp (signed offset); an ldp of one register twice is no instruction to capstone
        if t & 0x3F == 0x1A: top[t] |= 2                            # csel csinc csinv csneg
        if t == 0xD6: top[t] |= 4                                   # br blr ret
        if t == 0xD5: top[t] |= 8                                   # nop
        if t in (0x38, 0x78, 0xB8, 0xF8): top[t] |= 16              # stur ldur of an integer register
        if t in (0x1B, 0x9B): top[t] |= 32                          # madd msub
        if t in (0x93, 0xB3, 0xD3): top[t] |= 64                    # 64-bit sbfm bfm ubfm (sxtw, lsl, ...)
        b2[t] = (1 if t < 0x40 else 0) | (2 if t & 0xE0 == 0x80 else 0) | (4 if t in (0x1F, 0x3F, 0x5F) else 0) | (8 if t == 0x03 else 0) \
            | (16 if t & 0xA0 == 0 else 0) | (32 if t & 0xE0 == 0 else 0) | (64 if t & 0xC0 == 0x40 else 0)
        b1[t] = 1 | 32 | 64 | (2 if not t & 8 else 0) | (4 if t < 4 else 0) | (8 if t == 0x20 else 0) | (16 if not t & 0x0C else 0)
        b0[t] = 0xFF & ~((0 if t & 31 == 0 else 4) | (0 if t == 0x1F else 8))
    return bytes(b0), bytes(b1), bytes(b2), bytes(top)
SURE = _sure_tables(), _sure_tables_2()


def _unsure(t):
    """A byte for each word of t, 0 where no class of SURE takes the word"""
    both = 0; lanes = [t[k::4] for k in range(4)]
    for tables in SURE:
        m = -1
        for k in range(4): m &= int.from_bytes(lanes[k].translate(tables[k]), 'little')
        both |= m
    return both.to_bytes(len(t) // 4, 'little')


def unsure_words(img, s, e):
    """The words of [s, e) that no class of SURE takes, one after the other"""
    t = bytes(img[s:e])
    return b''.join([t[4 * k.start():4 * k.end()] for k in re.finditer(b'\0+', _unsure(t))])


def may_be_data(img, s, e):
    """False when three quarters of the words of [s, e) are of SURE's classes: no more than a quarter can be undecodable then, whatever the others are"""
    if os.environ.get('DM_REWRITE_SURE') == '0': return True
    return sum(_unsure(bytes(img[p:min(p + 0x400000, e)])).count(0) for p in range(s, e, 0x400000)) * 4 > (e - s) // 4


def count_undecodable(img, s, e, md):
    if os.environ.get('DM_REWRITE_SURE') != '0' and (e - s) % 4 == 0:
        img = unsure_words(img, s, e); s, e = 0, len(img)
    n, a = 0, s
    while a < e:
        end = min(e, a + 0x10000)   # 64 KB at a time: a run's copy of the bytes stays small where data words are dense
        last = a - 4
        for last, _, _, _ in md.disasm_lite(bytes(img[a:end]), a): pass
        a = last + 4
        if a < end: n += 1; a += 4
    return n


if __name__ == '__main__':
    import sys
    from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
    p = sys.argv[1]; raw = open(p, 'rb').read()
    if raw[:4] == b'NSO0':
        import nso
        try: m = nso.load(raw, p)
        except nso.Error as e: sys.exit(f'[RED] {e}')
        img, text_end = m.image, m.text_end
    else:
        img = raw; text_end = int(sys.argv[2], 0)
    blocks = data_blocks(img, text_end, Cs(CS_ARCH_ARM64, CS_MODE_ARM))
    print(f'{p}: {len(blocks)} data blocks in text, {sum(e - s for s, e in blocks)} bytes')
    for s, e in blocks: print(f'  {s:#x}..{e:#x} ({e - s} bytes)')


def out_store(img, start, size, md):
    """(offset, register) of the one store through a function's second argument, an out pointer (x1, copied once in the prologue: mov xB, x1 ... str xA, [xB]):
    where the SDK's VammManager::AllocateAddressRegion hands the new region's address back (patch_nso.py "Address regions"). ValueError when that shape is not there"""
    import re
    ins = list(md.disasm(bytes(img[start:start + size]), start))
    out = [i for i in ins[:16] if i.mnemonic == 'mov' and re.fullmatch(r'x\d+, x1', i.op_str)]
    if len(out) != 1: raise ValueError('no single copy of the out pointer in the prologue')
    xb = out[0].op_str.split(',')[0]
    st = [i for i in ins if i.mnemonic == 'str' and re.fullmatch(rf'x\d+, \[{xb}\]', i.op_str)]
    if len(st) != 1: raise ValueError(f'{len(st)} stores through the out pointer')
    return st[0].address, int(st[0].op_str.split(',')[0][1:])

# ---- sead's frame-rate controller (patch_nso.py "sead's frame-rate controller") ----
# sead's dynamic present interval controller in main, found by its own code, without a build ID: for a game whose profile opts in (fps_decouple sead) patch_nso.py puts
# observation gate OBS_SEAD_RATE on the one instruction where
# the controller turns the interval it picked into the frame rate it hands the framework (60 / interval, an sdiv), and the host makes that the measured frame rate there
# (dm/host/hle_fpslock.c "sead_rate"): the game steps its world by that rate, so with it the game keeps its speed at any frame rate (docs/reference/frame-rate.md, "A game whose
# speed follows its present interval runs slow when frames come late").
#
# The controller (Donkey Kong Bananza v458752 main+0x204a18, called once a frame from the framework's main+0x203674 with the controller in x0 and the framework in x1): each frame it takes the last frame's time in vsyncs (ticks / frequency * 60.0f,
# plus a bias), picks the interval from it (fcvtzs, + 1), clamps it to the two int32 at the controller's start (ldp wMin, wMax, [xC]), stores it in the controller, then
#     mov  wN, #60            (straight-line, at most four instructions before the sdiv; what lies between only loads or stores through xC)
#     ...  str wM, [xC, #i]   (the interval into the controller)
#     sdiv wD, wN, wM         (the frame rate: the gate goes here)
#     ...  str wD, [xC, #r]   (the rate into the controller, within four straight-line instructions, wD not written before it; when D is not N, wN is written again
#                              before anything reads it)
# and hands the rate to the framework. A site has all of that (sead_site()); the function around it, as the FDEs give it, also has the clamp's ldp of [xC] at offset 0, the
# 60.0f constant (movz wX, #0x4270, lsl #16) and an fcvtzs of a float into a w register (sead_controller()). Exactly one function of main may have exactly one such site, else
# nothing is gated. Found (each checked by disassembly, 2026-11-10): Donkey Kong Bananza v0 (main+0x1eadf0) and v458752 (main+0x204b20), The Legend of Zelda: Ocarina of
# Time v65536 (main+0x3af19ec) and v131072 (main+0x3b4f05c), Splatoon Raiders (main+0x3df0e28). Not in Mario Kart World 1.8.0, whose framework has no dynamic interval
# controller (a fixed interval, framework+0x88, and its own wait), nor in Mario Tennis Fever, the Welcome Tour or Pokemon Pokopia (KTGL). Only a profile that opts in gets
# the gate: a game's speed follows the rate only if its framework steps by it, which is checked per game (Ocarina of Time's turns it back into a present interval and sets
# its own rate from that: docs/reference/frame-rate.md). For the others the rewriter logs the site and leaves the code as it is.
#
# A build's own OBS row for the gate (the profile's patches.py: OBS = {build ID: [(offset, OBS_SEAD_RATE | sead_param() << 8, the sdiv's word, why)]}) names the site for that build: the
# place the gate goes, after sead_site()'s checks (sead_check()), whether the search finds it, another place or none (an override, and a fallback for a build whose function the search
# does not take; Donkey Kong Bananza v458752 has one; the search covers its other builds). Each OBS row is in the pack's rewrite key, as patches.py is.
#
# The gate passes the registers in its number's upper bits (N, M, C, five bits each: sead_param()); the callback writes N = rate * M, so the sdiv yields the rate (wN is the
# dividend, and dead after the sdiv unless it is also its destination, so the write changes nothing else). Two forms: sdiv w8, w8, w21 (Donkey Kong Bananza), and the quotient in
# another register, sdiv w1, w8, w21 then ldr w8 (The Legend of Zelda: Ocarina of Time) or sdiv w2, w8, w20 then mov w8, w2 (Splatoon Raiders).
OBS_SEAD_RATE = 27   # dm/host/dm.h

SDIV_W, SDIV_M = 0x1AC00C00, 0xFFE0FC00          # sdiv wd, wn, wm
MOV60 = 0x52800780                               # movz wd, #60
STRW, LDRW, UIMM_M = 0xB9000000, 0xB9400000, 0xFFC00000   # str / ldr wt, [xn, #imm12 * 4]
LDPW0_M, LDPW0 = 0xFFFF8000, 0x29400000         # ldp wt, wt2, [xn] (signed offset 0)
F60, F60_M = 0x52A84E00, 0xFFFFFFE0              # movz wd, #0x4270, lsl #16 (60.0f)
FCVTZS_WS, FCVTZS_M = 0x1E380000, 0xFFFFFC00     # fcvtzs wd, sn


def _sead_rn(w): return (w >> 5) & 31


def _sead_md():
    from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM); md.detail = True
    return md


def _sead_regs(ins, which):
    """The x-register numbers (w and x alike) an instruction reads (0) or writes (1)"""
    out = set()
    for r in ins.regs_access()[which]:
        nm = ins.reg_name(r)
        if nm[0] in 'wx' and nm[1:].isdigit(): out.add(int(nm[1:]))
    return out


def sead_site(w, i, md=None):
    """(N, M, C) when word index i is the controller's sdiv with its surroundings (the comment above), else None. w: the text's words"""
    v = w[i]
    if v & SDIV_M != SDIV_W: return None
    d, n, m = v & 31, _sead_rn(v), (v >> 16) & 31
    if m == n or n > 28 or m > 28 or d > 28: return None
    base = interval = None
    for k in range(i - 1, max(i - 5, -1), -1):   # back to mov wN, #60 through loads and stores of the controller only
        u = w[k]
        if u == MOV60 | n: break
        if u & UIMM_M not in (STRW, LDRW): return None
        if base is None: base = _sead_rn(u)
        if _sead_rn(u) != base or (u & UIMM_M == LDRW and u & 31 in (n, m, base)): return None
        if u & UIMM_M == STRW and u & 31 == m: interval = k
    else: return None
    if base is None or interval is None or base in (n, m, d) or base > 28: return None
    # After it, straight-line: the rate (wD) into the controller before anything writes wD, and wN, when it is not wD, written again before anything reads it (the callback's
    # write to it then changes nothing but the quotient)
    md = md or _sead_md()
    stored, dead = False, d == n
    for k in range(i + 1, min(i + 5, len(w))):
        ins = next(md.disasm(struct.pack('<I', w[k]), k * 4), None)
        if ins is None: return None
        u = w[k]
        if u & UIMM_M == STRW and u & 31 == d and _sead_rn(u) == base: stored = True
        rd, wr = _sead_regs(ins, 0), _sead_regs(ins, 1)
        if not dead and n in rd: return None
        if not dead and n in wr: dead = True
        if d in wr and not stored: return None
        if stored and dead: return n, m, base
        if any(ins.group(g) for g in (1, 2, 3, 7)): return None   # a jump, a call or a return: the window ends
    return None


def sead_controller(w, lo, hi, base):
    """Whether the function [lo, hi) (word indices) has the clamp's ldp of [xC], the 60.0f constant and an fcvtzs into a w register"""
    seg = w[lo:hi]
    return (any(u & LDPW0_M == LDPW0 and _sead_rn(u) == base for u in seg) and any(u & F60_M == F60 for u in seg)
            and any(u & FCVTZS_M == FCVTZS_WS for u in seg))


def sead_param(regs):
    n, m, c = regs
    return n | m << 5 | c << 10


def sead_check(img, text_end, off):
    """sead_site()'s registers for a given offset (a profile row), or a reason it is not the controller's sdiv"""
    if off % 4 or not 0 <= off < text_end: return None, f'{off:#x} is not in the text'
    w = struct.unpack_from(f'<{text_end // 4}I', img, 0)
    r = sead_site(w, off // 4)
    return (r, None) if r else (None, f'{off:#x} ({w[off // 4]:08x}) is not the controller\'s sdiv of 60 by its interval')


def sead_find(img, text_end):
    """(offset, (N, M, C), why): the controller's sdiv, or None and why not (a why starting [RED] when the search found a controller it could not take; '' for a main without one)"""
    import bisect
    w = struct.unpack_from(f'<{text_end // 4}I', img, 0)
    try: fns = fde_ranges(img)
    except (AssertionError, ValueError, struct.error, IndexError): return None, None, ''   # no unwind table: no function bounds to check a controller by
    starts = [s for s, _ in fns]
    hits, md = {}, _sead_md()
    for i, v in enumerate(w):
        if v & SDIV_M != SDIV_W: continue
        r = sead_site(w, i, md)
        if not r: continue
        j = bisect.bisect_right(starts, i * 4) - 1
        if j < 0 or i * 4 >= fns[j][1]: continue
        lo, hi = fns[j]
        if sead_controller(w, lo // 4, hi // 4, r[2]): hits.setdefault(lo, []).append((i * 4, r))
    if not hits: return None, None, ''
    if len(hits) > 1: return None, None, '[RED] sead\'s frame-rate controller: ' + ', '.join(f'{f:#x}' for f in hits) + ' all look like it'
    (fn, sites), = hits.items()
    if len(sites) > 1: return None, None, f'[RED] sead\'s frame-rate controller at {fn:#x}: ' + ', '.join(f'{o:#x}' for o, _ in sites) + ' all look like its sdiv'
    off, r = sites[0]
    return off, r, f'sead\'s frame-rate controller at {fn:#x}: 60 / interval at {off:#x} (w{r[0]} / w{r[1]}, the controller in x{r[2]})'
