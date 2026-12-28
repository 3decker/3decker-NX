# THE LAST REMNANT Remastered (0100AC800D022000): the empty marker at the end of a movie stays out of the picture timing, as code, searched for in main.
# Unreal's Switch movie player keeps one time between pictures to join the loops of a movie. The decoder ends a movie with a marker of time 0 and no picture; taken as a picture
# it makes that time negative, so the first picture of the next movie gets a time far ahead and the movie may never go on. The stub sends the marker down the path the
# player's sound already takes, with the marker's own time.
# From nxnative's dm/tools/engine_patches.py (https://github.com/seedds/nxnative, MIT; seedds, commit f1cc3fd), where every Unreal game is searched for it; 3DECKER-NX: a stub
# rule of this profile alone (dm/tools/nso_match.py, `locate`). Everything the search expects must hold, or nothing is written.
import struct

from nso_asm import B
from nso_match import MatchError, _pc_relative, _relative, _signed

_NAME = 'Unreal movie end marker timing'


def adrp(w, pc):   # (register, page) of an adrp, None for another word
    if w & 0x9f000000 != 0x90000000: return None
    return w & 31, (pc & ~0xfff) + (_signed((w >> 5 & 0x7ffff) << 2 | w >> 29 & 3, 21) << 12)


def ldr64(w): return (w & 31, (w >> 5) & 31, ((w >> 10) & 0xfff) * 8) if (w & 0xffc00000) == 0xf9400000 else None   # (register, base, offset) of ldr xt, [xn, #off]


def _locate_unreal_movie_end_marker(module):
    """Locate UE4's Switch movie output handler that folds empty end-of-stream markers into its shared video frame interval."""
    img, ws = module.image, module.text
    if b'_ZN5movie7Decoder' not in img:
        raise MatchError('module does not reference movie::Decoder')

    def base_reg_num(op, reg_id):
        name = op.reg_name(reg_id)
        if len(name) >= 2 and name[0] in 'wx' and name[1:].isdigit():
            return int(name[1:])
        return None

    hits = []
    for fn, end in sorted(module.functions.items()):
        if not (0xa0 <= end - fn <= 0x400):
            continue
        fws = ws[fn // 4:end // 4]
        if 0xd5033bbf not in fws:  # dmb ish (TQueue enqueue barrier)
            continue
        if not any((w & 0xfffffc00) == 0xf9403000 for w in fws):  # ldr xT, [xV, #0x60] (AcquireOutputBufferIndex)
            continue

        # 1. Locate `blr xT` for AcquireOutputBufferIndex (vtable +0x60, 4 stack-slot out pointers in x1..x4) + `cbnz w0, exit`.
        call_k = None
        dec_reg = idx_sp = ts_sp = flags_sp = rem_sp = None
        for k in range(6, len(fws) - 4):
            w = fws[k]
            if (w & 0xfffffc1f) != 0xd63f0000:  # blr xT
                continue
            treg = (w >> 5) & 31
            if treg == 31 or (fws[k + 1] & 0xff00001f) != 0x35000000:  # cbnz w0, exit
                continue
            sp_args = {}
            vt_src = vt_60 = x0_src = None
            for j in range(k - 1, max(-1, k - 12), -1):
                wj = fws[j]
                if _relative(wj) or (wj & 0xfffffc1f) in (0xd63f0000, 0xd61f0000) or wj in (0xd65f03c0, 0xd65f0bff, 0xd65f0fff):
                    break
                if (wj & 0xffc003e0) == 0x910003e0 and (wj & 31) in (1, 2, 3, 4):  # add x1..x4, sp, #imm
                    sp_args.setdefault(wj & 31, (wj >> 10) & 0xfff)
                elif vt_60 is None and (wj & 0xfffffc00) == 0xf9403000 and (wj & 31) == treg:
                    vt_60 = (wj >> 5) & 31
                elif vt_60 is not None and vt_src is None and (wj & 0xfffffc00) == 0xf9400000 and (wj & 31) == vt_60:
                    vt_src = (wj >> 5) & 31
                elif x0_src is None and (wj & 0xffe0ffff) == 0xaa0003e0:  # mov x0, xDec
                    x0_src = (wj >> 16) & 31
            if (len(sp_args) == 4 and len(set(sp_args.values())) == 4
                    and vt_src is not None and (x0_src == vt_src or (x0_src is None and vt_src == 0))):
                if sp_args[2] % 8 == 0 and sp_args[3] % 4 == 0 and sp_args[4] % 4 == 0:
                    call_k = k
                    dec_reg = vt_src
                    idx_sp, ts_sp, flags_sp, rem_sp = sp_args[1], sp_args[2], sp_args[3], sp_args[4]
                    break
        if call_k is None or dec_reg is None or idx_sp is None or ts_sp is None or flags_sp is None or rem_sp is None:
            continue

        # 2. Locate the video-vs-audio decoder check right after `cbnz w0, exit`:
        #    ldr xTmp, [xThis, #off]; cmp xTmp, xDec; b.eq video_timing (or b.ne raw_path)
        br_k = None
        for k in range(call_k + 2, min(len(fws) - 2, call_k + 8)):
            w = fws[k]
            if (w & 0xff00001e) == 0x54000000:  # b.eq (0) or b.ne (1)
                if k >= call_k + 4 and (fws[k - 1] & 0xffe0fc1f) == 0xeb00001f:  # cmp xN, xM
                    rn, rm = (fws[k - 1] >> 5) & 31, (fws[k - 1] >> 16) & 31
                    if dec_reg in (rn, rm):
                        other = rm if rn == dec_reg else rn
                        if (fws[k - 2] & 0xffc0001f) == (0xf9400000 | other) and ((fws[k - 2] >> 5) & 31) != 31:
                            br_k = k
                            break
        if br_k is None:
            continue

        br_w = fws[br_k]
        br_tgt = fn + br_k * 4 + _signed((br_w >> 5) & 0x7ffff, 19) * 4
        if not (fn < br_tgt < end):
            continue
        if (br_w & 1) == 0:  # b.eq video_timing; raw_path immediately follows
            raw_k, video_k = br_k + 1, (br_tgt - fn) // 4
        else:  # b.ne raw_path; video_timing immediately follows
            video_k, raw_k = br_k + 1, (br_tgt - fn) // 4
        if not (raw_k + 1 < len(fws) and video_k < len(fws)):
            continue

        # 3. Verify raw_path is `ldr xTsOut, [sp, #ts_sp]; b enqueue`.
        raw_ldr, raw_b = fws[raw_k], fws[raw_k + 1]
        ldr_ts_sp = 0xf94003e0 | ((ts_sp // 8) << 10)
        if (raw_ldr & 0xffffffe0) != ldr_ts_sp or (raw_b & 0xfc000000) != 0x14000000:
            continue
        ts_out_reg = raw_ldr & 31
        if ts_out_reg == 31:
            continue
        enq_addr = fn + (raw_k + 1) * 4 + _signed(raw_b & 0x3ffffff, 26) * 4
        if not (fn + video_k * 4 < enq_addr < end):
            continue
        enq_k = (enq_addr - fn) // 4

        # 4. Verify video_timing..enqueue updates a static global with a timestamp difference (`sub`)
        #    and does NOT inspect `outFlags` (fail closed if a newer UE4 build already skips EOS).
        ldr_flags_sp = 0xb94003e0 | ((flags_sp // 4) << 10)
        ldr_rem_sp = 0xb94003e0 | ((rem_sp // 4) << 10)
        vseq = fws[video_k:enq_k]
        if any((w & 0xffffffe0) == ldr_flags_sp for w in vseq):
            continue
        if not any((w & 0xffffffe0) == ldr_ts_sp for w in vseq):
            continue
        if not any((w & 0xff20fc00) == 0xcb000000 for w in vseq):  # 64-bit sub (delta = ts - prev_ts)
            continue

        # Track adrp pages defined before or inside video_timing and verify the same global slot is both stored and loaded.
        adrp_pages = {}
        for j in range(enq_k):
            if (ad := adrp(fws[j], fn + j * 4)) is not None:
                adrp_pages[ad[0]] = ad[1]
        g_stores, g_loads = set(), set()
        for w in vseq:
            if (w & 0xffc00000) == 0xf9000000:  # str xRt, [xRn, #imm]
                rn = (w >> 5) & 31
                if rn in adrp_pages:
                    g_stores.add(adrp_pages[rn] + ((w >> 10) & 0xfff) * 8)
            elif (ld := ldr64(w)) is not None:
                _, rn, off = ld
                if rn in adrp_pages:
                    g_loads.add(adrp_pages[rn] + off)
        if not (g_stores & g_loads):
            continue

        # 5. Verify enqueue..end performs TQueue enqueue (`dmb ish`), checks `outFlags == 4` (EndOfStream),
        #    and loops back on `outRemaining > 0` (`cmp wR, #0; b.gt`).
        eseq = fws[enq_k:]
        if 0xd5033bbf not in eseq:
            continue
        eos_ok = False
        for j in range(len(eseq) - 1):
            if (eseq[j] & 0xffffffe0) == ldr_flags_sp:
                freg = eseq[j] & 31
                if any(eseq[m] == (0x7100101f | (freg << 5)) for m in range(j + 1, min(len(eseq), j + 4))):
                    eos_ok = True
                    break
        if not eos_ok:
            continue
        loop_ok = False
        for j in range(len(eseq) - 2):
            if (eseq[j] & 0xffffffe0) == ldr_rem_sp:
                rreg = eseq[j] & 31
                if eseq[j + 1] == (0x7100001f | (rreg << 5)) and (eseq[j + 2] & 0xff00001f) == 0x5400000c:  # b.gt
                    tgt = fn + (enq_k + j + 2) * 4 + _signed((eseq[j + 2] >> 5) & 0x7ffff, 19) * 4
                    if fn < tgt <= fn + call_k * 4:
                        loop_ok = True
                        break
        if not loop_ok:
            continue

        # 6. Verify displaced instruction at `video_k` is a non-PC-relative load writing a scratch register (x0..x17)
        #    that is dead on entry to `raw_path -> enqueue`.
        site_word = fws[video_k]
        if _pc_relative(site_word):
            continue
        # Accept unsigned-offset load (ldrb/ldrh/ldr w/ldr x) into caller-saved scratch_reg (0..17), with rd != rn.
        if (site_word & 0x3fc00000) != 0x39400000:
            continue
        scratch_reg = site_word & 31
        base_rn = (site_word >> 5) & 31
        if scratch_reg > 17 or scratch_reg == base_rn or scratch_reg == ts_out_reg:
            continue
        md = getattr(module, 'md', None)
        if md is None:
            from capstone import CS_ARCH_ARM64, CS_MODE_ARM, Cs
            md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
            md.detail = True
        enq_bytes = struct.pack('<' + 'I' * len(eseq), *eseq)
        dead = False
        for op in md.disasm(enq_bytes, enq_addr):
            if op.mnemonic == 'bl':
                dead = True
                break
            reads, writes = op.regs_access()
            if any(base_reg_num(op, r) == scratch_reg for r in reads):
                dead = False
                break
            if any(base_reg_num(op, r) == scratch_reg for r in writes):
                dead = True
                break
            if op.mnemonic.startswith(('b', 'cb', 'tb')) or op.mnemonic == 'ret':
                break
        if not dead:
            continue

        hits.append((
            fn,
            {
                'site_off': video_k * 4,
                'raw_off': raw_k * 4,
                'flags_sp': flags_sp,
                'scratch_reg': scratch_reg,
                'site_word': site_word,
            },
        ))
    if len(hits) != 1:
        raise MatchError(f'expected 1 Unreal movie end marker handler, found {len(hits)}')
    return hits[0]


def unreal_movie_end_marker(ctx):
    # UE4's Switch player uses a shared frame interval to join loops. A zero-time end
    # marker after the last picture makes that interval negative, so the next movie's
    # first timestamp wraps. Keep the SDK marker and queue it through the existing
    # raw-timestamp path, without running the video timing code (reference/movies.md).
    f = ctx.found
    site = ctx.base + f['site_off']
    raw = ctx.base + f['raw_off']
    flags_sp = f['flags_sp']
    scratch = f['scratch_reg']
    site_word = f['site_word']
    ctx.site(site, struct.pack('<I', site_word).hex())
    start = ctx.here()
    ctx.emit(0xb94003e0 | ((flags_sp // 4) << 10) | scratch)  # ldr w<scratch>, [sp, #flags_sp]
    ctx.emit(0x37100060 | scratch)                             # tbnz w<scratch>, #2, +12 (BufferFlags_EndOfStream)
    ctx.emit(site_word)                                        # displaced first instruction of video timing
    ctx.emit(B(ctx.here(), site + 4))
    ctx.emit(B(ctx.here(), raw))
    ctx.put(site, [B(site, start)], 'Unreal movie player: exclude end markers from video frame timing')


def whole_or_nothing(stub):   # a site that does not hold the words the search saw, or that the rewriter needs itself: a red line and the game's code as it is, never the end of Prepare
    def run(ctx):
        try: stub(ctx)
        except AssertionError as e: print(f'[RED] {_NAME}: not applied: {e}')
    return run


MATCH_STUBS = {'main': [
    {'name': 'Unreal movie end marker timing', 'locate': _locate_unreal_movie_end_marker, 'stub': whole_or_nothing(unreal_movie_end_marker),
     'reviewed': ['nxnative: 1.0.1 (this package), the function placed at main+0x31de120']},
]}

BINDING = [
    {'what': 'Unreal movie end marker timing', 'now': 'game', 'goal': 'engine', 'purpose': 'runtime',
     'why': "the engine's movie player takes the empty end marker of a movie as a picture, which makes the time between pictures negative and the next movie's first time wrong"},
]
