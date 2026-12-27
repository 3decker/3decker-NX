"""3DECKER-NX: the last reading of a `br x18` jump table, for a dispatch none of patch_nso.py's own forms reads (it used to stop the preparation: DREDGE 1.5.3 main+0x1c4a08, reports
#2589 and #2610). prove() runs jump_solver.py over the function: the table's size is what the guards on every path allow, or the dispatch is not proved and the preparation stops as before.
A module every form reads never gets here, so its rewrite is the same with and without this file: that is why neither file is in pack_android.py's REWRITER.

branch_entries, _cie_encodings, _read, _uleb and landing_pads: from seedds/nxnative (MIT, Copyright (c) 2026 nxnative contributors) dm/tools/patch_nso.py and nso_code.py."""
import bisect, re, struct
import jump_solver
from nso_code import eh_frame_hdr, fde_table


def _read(img, o, enc, ehs):
    fmt, app = enc & 0xF, enc & 0x70
    if fmt == 0x1: v, end = _uleb(img, o); sz = end - o
    elif fmt == 0x2: v, sz = struct.unpack_from('<H', img, o)[0], 2
    elif fmt == 0x3: v, sz = struct.unpack_from('<I', img, o)[0], 4
    elif fmt == 0xA: v, sz = struct.unpack_from('<h', img, o)[0], 2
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

def _cie_encodings(img, cie, ehs):
    ver = img[cie + 8]; p = cie + 9
    aug = img[p:img.index(b'\0', p)]; p += len(aug) + 1
    if ver >= 4: p += 2   # address size and segment selector size
    _, p = _uleb(img, p)                                  # code alignment
    while img[p] & 0x80: p += 1                           # data alignment (sleb)
    p += 1
    p = p + 1 if ver == 1 else _uleb(img, p)[1]           # return address register
    enc, lenc = 0, None
    if aug.startswith(b'z'):
        _, p = _uleb(img, p)
        for ch in aug[1:]:
            if ch == ord('R'): enc = img[p]; p += 1
            elif ch == ord('P'): pe = img[p]; p += 1; p += _read(img, p, pe, ehs)[1]
            elif ch == ord('L'): lenc = img[p]; p += 1
    return enc, lenc, aug.startswith(b'z') and b'P' in aug

def landing_pads(img):
    """{landing pad: [(start, end) of the calls it catches]} from every FDE's LSDA (.gcc_except_table, C++ exceptions): the unwinder enters a landing pad from one of those
    calls, with the callee-saved registers as the call left them. Empty for a module without exception tables. Only a CIE with a personality routine ('P') has such an
    LSDA: one with 'L' alone points at the runtime's own data (Absolum main, .NET NativeAOT: 'zLR'), and a table whose records leave its function is not one either"""
    ehs, _ = eh_frame_hdr(img)
    cies, out = {}, {}

    for _, f in fde_table(img):
        try:
            cptr = f + 4
            cie = cptr - struct.unpack_from('<I', img, cptr)[0]
            if cie not in cies: cies[cie] = _cie_encodings(img, cie, ehs)
            enc, lenc, has_personality = cies[cie]
            if lenc is None or lenc == 0xFF or not has_personality: continue
            st, s = _read(img, f + 8, enc, ehs); p = f + 8 + s
            ln, s = _read(img, p, enc & 0xF, ehs); p += s
            _, p = _uleb(img, p)   # augmentation length
            lsda, _ = _read(img, p, lenc, ehs)
            if not lsda: continue
            p = lsda; lpe = img[p]; p += 1
            lpstart = st
            if lpe != 0xFF: lpstart, s = _read(img, p, lpe, ehs); p += s
            tte = img[p]; p += 1
            if tte != 0xFF: _, p = _uleb(img, p)
            cse = img[p]; p += 1
            n, p = _uleb(img, p); end = p + n; got = []
            while p < end:
                cs, s = _read(img, p, cse & 0xF, ehs); p += s
                cl, s = _read(img, p, cse & 0xF, ehs); p += s
                lp, s = _read(img, p, cse & 0xF, ehs); p += s
                _, p = _uleb(img, p)   # action
                if cs + cl > ln or (lp and not st <= lpstart + lp < st + ln): raise ValueError('a call site outside its function')
                if lp: got.append((lpstart + lp, (st + cs, st + cs + cl)))
            for pad, r in got: out.setdefault(pad, []).append(r)
        except (ValueError, IndexError, struct.error): continue   # a table this reader does not know: its pads stay unseen, as without exception tables
    return out

def branch_entries(IMG, CODE_RANGES, ranges):
    """Direct branches (b, bl, b.cond, cbz / cbnz, tbz / tbnz) from anywhere in the module's code into each range from outside it: {range: {target}}. A data word that
    decodes as a branch only adds an entry, which makes a proof stricter. Only the words whose top byte is a branch's are decoded (found with bytes.translate and re, in
    C): b / bl in the whole text, the conditional branches, which reach 1 MB, only near the ranges (2.9 s for the 130 MB text of Sonic Superstars' main)"""
    out = {r: set() for r in ranges}
    if not ranges: return out
    lo_ = [a for a, _ in ranges]
    def marks(tops):
        b = bytearray(256)
        for t in tops: b[t] = 1
        return bytes(b)
    far, near = marks([*range(0x14, 0x18), *range(0x94, 0x98)]), marks([0x54, 0x34, 0x35, 0xB4, 0xB5, 0x36, 0x37, 0xB6, 0xB7])
    def scan(start, end, mark):
        n = (end - start) // 4
        if n <= 0: return
        data = bytes(IMG[start:start + 4 * n]); words = memoryview(data).cast('I')
        for m_ in re.finditer(b'\x01', data[3::4].translate(mark)):
            i = m_.start(); w = words[i]; t = w >> 24
            if t == 0x54 or t & 0x7E == 0x34:
                if t == 0x54 and w & 0x10: continue
                d = (w >> 5) & 0x7FFFF; d -= (d & 0x40000) << 1
            elif t & 0x7E == 0x36: d = (w >> 5) & 0x3FFF; d -= (d & 0x2000) << 1
            else: d = w & 0x3FFFFFF; d -= (d & 0x2000000) << 1
            at = start + 4 * i; dest = at + 4 * d
            k = bisect.bisect_right(lo_, dest) - 1
            if k >= 0 and dest < ranges[k][1] and not ranges[k][0] <= at < ranges[k][1]: out[ranges[k]].add(dest)
    windows = []
    for a, b in ranges:   # merged windows a conditional branch can reach the ranges from
        a, b = max(0, a - (1 << 20)) & ~3, b + (1 << 20)
        if windows and a <= windows[-1][1]: windows[-1][1] = max(windows[-1][1], b)
        else: windows.append([a, b])
    for start, end in CODE_RANGES:
        scan(start, end, far)
        for a, b in windows:
            if max(start, a) < min(end, b): scan(max(start, a), min(end, b), near)
    return out


def prove(img, code_ranges, insl, fa, fb, unwound, outside=()):
    """({br address: targets}, {br address: why not}) of the function or piece [fa, fb), whose instructions are insl. unwound: an FDE describes exactly it. outside: targets of tables elsewhere"""
    code_ok = lambda a: any(s <= a < e for s, e in code_ranges)
    landing = {a: c for a, c in landing_pads(img).items() if fa <= a < fb}
    return jump_solver.solve(insl, img, code_ok, branch_entries(img, code_ranges, [(fa, fb)])[(fa, fb)], outside, landing, unwound, jump_solver.CalleeAnalyzer(img, code_ok))
