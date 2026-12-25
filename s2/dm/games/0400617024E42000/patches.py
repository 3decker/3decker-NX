# DYNASTY WARRIORS: ORIGINS (0400617024E42000) 1.0.6, main d411eb5d1f72afc403691bce8256ade8: two faults of Koei Tecmo's Katana Engine / KTGL in main.
# From nxnative (https://github.com/seedds/nxnative, MIT; seedds):
#   fd590c60 dm/tools/patch_nso.py katana_worker_wake_sites: a worker could sleep on with work in its queue and the picture froze (2 of 4 runs at 120 fps on a Mac, none in 4 with it);
#   581e6f8b and 93b9ff3e dm/tools/engine_patches.py ktgl_batch_inflate_tasks (co-author Daniel Rijavec): the crash while starting it fixes was seen on Hyrule Warriors: Age of
#   Imprisonment, not on this game, whose profile there names the same reader (main+0xa5cba0).
# 3DECKER-NX: there the rewriter does it for every game with this engine. Here it is this profile's, so that no other game's rewrite key changes (pack_android.py rewrite_key takes
# only the profile's own patches.py): only this game asks for its code again, and its shaders stay. Each fix is searched for in main; one that is not found exactly once prints a red
# line and leaves the code as it is. Not run on a phone yet.
import bisect
import struct

from nso_asm import B, BL
from nso_match import Function, Image, MatchError, _relative, _signed

_WAKE_LOOP = 0xa3e898   # what nxnative found in this main: the workers' mutex::lock before the sleep, 208 notify_one callers
_WAKE_SITES = 208
_INFLATE = 0xa5cba0     # the compressed stream reader


def katana_worker_wake_sites(img, text_end, ranges, import_slots):
    """Find Katana Engine's worker-pool condvar sleep loop (AppDefaultWorker / AppHighPrioWorker) and all unlocked
    std::condition_variable::notify_one(worker + cv_off) callers. The worker locks worker+mu_off, checks atomic
    head == tail at worker+off / worker+off+4, and calls condition_variable::wait(worker+cv_off, lock), while
    producers advance tail and call notify_one(worker+cv_off) without locking worker+mu_off: a classic lost-wakeup
    race that deadlocks KIDSTaskScheduler0 in wait-for-job-count loops under high frame rates (120 fps).
    Returns (matches, plan) where plan is (plt_lock, plt_unlock, plt_notify, mu_off, cv_off, [(off, is_bl), ...])
    when exactly one worker loop matches, else None."""
    WANT = {
        '_ZNSt3__15mutex4lockEv': 'lock',
        '_ZNSt3__15mutex6unlockEv': 'unlock',
        '_ZNSt3__118condition_variable4waitERNS_11unique_lockINS_5mutexEEE': 'wait',
        '_ZNSt3__118condition_variable10notify_oneEv': 'notify',
    }
    def s26(v): return v - 0x4000000 if v & 0x2000000 else v
    def s21(v): return v - 0x200000 if v & 0x100000 else v
    def s19(v): return v - 0x80000 if v & 0x40000 else v
    plts = {}
    br_x17 = struct.pack('<I', 0xD61F0220)
    pos = img.find(br_x17, 12, text_end)
    while pos >= 0:
        t = pos - 12
        if t % 4 == 0:
            a, b, c, _ = struct.unpack_from('<4I', img, t)
            if (a & 0x9F00001F) == 0x90000010 and (b & 0xFFC003FF) == 0xF9400211 and (c & 0xFFC003FF) == 0x91000210:
                page = (t & ~0xFFF) + (s21(((a >> 29) & 3) | (((a >> 5) & 0x7FFFF) << 2)) << 12)
                lo = ((b >> 10) & 0xFFF) * 8
                if ((c >> 10) & 0xFFF) == lo:
                    k = WANT.get(import_slots.get(page + lo))
                    if k: plts[k] = t
        pos = img.find(br_x17, pos + 4, text_end)
    if len(plts) != 4: return [], None
    plt_lock, plt_unlock, plt_wait, plt_notify = plts['lock'], plts['unlock'], plts['wait'], plts['notify']

    def branch_target(at, w):
        if (w & 0xFC000000) in (0x94000000, 0x14000000): return at + s26(w & 0x3FFFFFF) * 4, (w >> 26) == 0x25
        return None, False

    def mov_x0_src(lo, hi):
        for p in range(hi - 4, lo - 4, -4):
            w = struct.unpack_from('<I', img, p)[0]
            if (w & 0xFFE0FFFF) == 0xAA0003E0: return (w >> 16) & 31
        return None

    def find_add_imm(lo, hi, rd, base=None):
        for p in range(hi - 4, lo - 4, -4):
            w = struct.unpack_from('<I', img, p)[0]
            if w in (0xD65F03C0, 0xD65F0FFF): break
            if (w & 0xFFC0001F) == (0x91000000 | rd):
                rn, imm = (w >> 5) & 31, (w >> 10) & 0xFFF
                if rn != 31 and (base is None or rn == base): return rn, imm
        return None, None

    matches = []
    # every branch to wait and notify_one, in one pass over the text (upstream reads it twice)
    text = memoryview(img)[:text_end // 4 * 4].cast('I')
    waits, notifies = [], []
    for s, e in ranges:
        for i in range(s // 4, e // 4):
            w = text[i]
            if w & 0x7C000000 != 0x14000000: continue   # b or bl
            tgt, is_bl = branch_target(4 * i, w)
            if tgt == plt_wait and is_bl: waits.append((s, e, 4 * i))
            elif tgt == plt_notify and 4 * i > s: notifies.append((s, e, 4 * i, is_bl))
    for s, e, at in waits:
        lock_at = unlock_at = None
        for p in range(at - 4, max(s, at - 96) - 4, -4):
            pw = struct.unpack_from('<I', img, p)[0]
            if pw in (0xD65F03C0, 0xD65F0FFF): break
            pt, pbl = branch_target(p, pw)
            if pbl and pt == plt_lock: lock_at = p; break
        if lock_at is None: continue
        for p in range(at + 4, min(e, at + 48), 4):
            pw = struct.unpack_from('<I', img, p)[0]
            if pw in (0xD65F03C0, 0xD65F0FFF): break
            pt, pbl = branch_target(p, pw)
            if pbl and pt == plt_unlock: unlock_at = p; break
        if unlock_at is None: continue
        # Between lock_at and wait_at: two adjacent 32-bit atomic loads from base Rb, cmp, b.ne past wait_at
        loads = []
        has_cmp = has_bne = False
        for p in range(lock_at + 4, at, 4):
            pw = struct.unpack_from('<I', img, p)[0]
            is_casal_load = (pw & 0xFFE0FC1F) == 0x88E0FC1F
            is_ldar = (pw & 0xFFFFFC00) in (0x88DFFC00, 0xB8BFC000)
            if is_casal_load or is_ldar:
                addr_r = (pw >> 5) & 31
                rb, off = find_add_imm(max(lock_at + 4, p - 16), p, addr_r)
                if rb is not None: loads.append((rb, off))
            elif (pw & 0x7FE0FC1F) == 0x6B00001F:
                has_cmp = True
            elif (pw & 0xFF00001F) == 0x54000001 and has_cmp:
                if p + s19((pw >> 5) & 0x7FFFF) * 4 > at: has_bne = True
        if len(loads) < 2 or not has_bne: continue
        pair = next(((a[0], a[1], b[1]) for a, b in zip(loads, loads[1:]) if a[0] == b[0] and b[1] == a[1] + 4), None)
        if not pair: continue
        rb = pair[0]
        rm = mov_x0_src(max(s, lock_at - 24), lock_at)
        rc = mov_x0_src(max(lock_at + 4, at - 16), at)
        if rm is None or rc is None: continue
        _, mu_off = find_add_imm(max(s, lock_at - 320), lock_at, rm, base=rb)
        _, cv_off = find_add_imm(max(s, lock_at - 320), lock_at, rc, base=rb)
        if mu_off is not None and cv_off is not None and cv_off == mu_off + 8:
            matches.append((lock_at, mu_off, cv_off))

    if len(matches) != 1: return matches, None
    _, mu_off, cv_off = matches[0]
    sites = []
    for s, e, at, is_bl in notifies:
        prev = struct.unpack_from('<I', img, at - 4)[0]
        if (prev & 0xFFC0001F) != 0x91000000 or ((prev >> 10) & 0xFFF) != cv_off or ((prev >> 5) & 31) == 31: continue
        locked = False
        for p in range(at - 4, max(s, at - 80) - 4, -4):
            pw = struct.unpack_from('<I', img, p)[0]
            if pw in (0xD65F03C0, 0xD65F0FFF): break
            pt, _ = branch_target(p, pw)
            if pt == plt_lock: locked = True; break
        if not locked: sites.append((at, is_bl))
    if not sites: return matches, None
    return matches, (plt_lock, plt_unlock, plt_notify, mu_off, cv_off, sites)


_ktgl_flag_only_ops = frozenset(('cmp', 'cmn', 'tst', 'fcmp', 'fcmpe', 'ccmp', 'ccmn'))


_ktgl_flag_readers = frozenset((
    'b.eq', 'b.ne', 'b.cs', 'b.hs', 'b.cc', 'b.lo', 'b.mi', 'b.pl',
    'b.vs', 'b.vc', 'b.hi', 'b.ls', 'b.ge', 'b.lt', 'b.gt', 'b.le',
    'csel', 'csinc', 'csinv', 'csneg', 'cset', 'csetm', 'cinc', 'cinv', 'cneg',
    'ccmp', 'ccmn', 'fcsel', 'fccmp', 'fccmpe', 'adc', 'adcs', 'sbc', 'sbcs',
    'ngc', 'ngcs', 'mrs',
))


def _ktgl_gpr_num(name):
    if len(name) >= 2 and name[0] in ('x', 'w') and name[1:].isdigit():
        return int(name[1:])
    return None


def _ktgl_op_gprs(op):
    rd, wr = op.regs_access()
    rset = {n for r in rd if (n := _ktgl_gpr_num(op.reg_name(r))) is not None}
    if op.mnemonic in _ktgl_flag_only_ops:
        wset = set()
    else:
        wset = {n for r in wr if (n := _ktgl_gpr_num(op.reg_name(r))) is not None}
    return rset, wset


def _ktgl_reg_dead_at(fn, ops, start_idx, reg_num):
    """True when no intra-function path from start_idx reads x/w<reg_num> before overwriting it or returning."""
    n = len(ops)
    seen, stack = set(), [start_idx]
    while stack:
        i = stack.pop()
        if i in seen or not 0 <= i < n:
            continue
        seen.add(i)
        op = ops[i]
        rset, wset = _ktgl_op_gprs(op)
        if reg_num in rset:
            return False
        if reg_num in wset:
            continue
        mn = op.mnemonic
        if mn in ('ret', 'retaa', 'retab'):
            continue
        if mn == 'br':
            return False
        if mn in ('bl', 'blr') and reg_num < 19:
            continue
        br = _relative(fn.words[i])
        if br:
            tgt = (op.address + br[1] - fn.start) // 4
            if mn == 'b':
                if not 0 <= tgt < n:
                    return False
                stack.append(tgt)
            else:
                if 0 <= tgt < n:
                    stack.append(tgt)
                stack.append(i + 1)
        else:
            stack.append(i + 1)
    return True


def _locate_ktgl_batch_inflate_tasks(module):
    """Locate KTGL's unbatched 16 KiB parallel compressed-stream inflate reader structurally."""
    ws = module.text
    starts = sorted(module.functions)
    hits = []
    seen_fns = set()

    def fn_of(addr):
        i = bisect.bisect_right(starts, addr) - 1
        if i >= 0 and starts[i] <= addr < module.functions[starts[i]]:
            return starts[i]
        return None

    for idx_abs, w_cap in enumerate(ws):
        if (w_cap & 0xfffffc00) != 0xd34efc00:  # lsr xChunks, xRem, #14
            continue
        r_chunks, r_rem = w_cap & 31, (w_cap >> 5) & 31
        if not (19 <= r_chunks <= 28) or r_rem == 31 or r_chunks == r_rem:
            continue
        fn_start = fn_of(idx_abs * 4)
        if fn_start is None or fn_start in seen_fns:
            continue
        fn_end = module.functions[fn_start]
        fws = ws[fn_start // 4:fn_end // 4]
        # Fast pre-filter: KTGL's compressed stream reader holds its sync/queue pointer past the 16 KiB inline buffer.
        if not any((u & 0xffc00000) == 0xf9400000 and 0x4000 <= (((u >> 10) & 0xfff) * 8) < 0x4100 for u in fws):
            continue
        seen_fns.add(fn_start)
        fn = Function(module, fn_start, [])
        ops = fn._decoded()
        targets = fn.branch_targets()
        cap_idx = idx_abs - fn_start // 4

        # 1. Straight-line from cap_site (lsr xChunks, xRem, #14) -> cbz w/xChunks -> cmp wChunks, #1 -> b.ne loop_entry.
        zero_idx = cmp_idx = loop_idx = None
        cap_ok = True
        for j in range(cap_idx + 1, min(len(fws) - 1, cap_idx + 10)):
            if fn_start + j * 4 in targets:
                cap_ok = False
                break
            u = fws[j]
            if zero_idx is None and (u & 0x7f00001f) == (0x34000000 | r_chunks):  # cbz w/xChunks, zero_tgt
                zero_idx = j + _signed((u >> 5) & 0x7ffff, 19)
                continue
            if u == (0x7100041f | (r_chunks << 5)):  # cmp wChunks, #1
                nxt = fws[j + 1]
                if (nxt & 0xff00001f) == 0x54000001 and fn_start + (j + 1) * 4 not in targets:  # b.ne loop_entry
                    cmp_idx = j
                    loop_idx = (j + 1) + _signed((nxt >> 5) & 0x7ffff, 19)
                break
            op = ops[j]
            if op.mnemonic in _ktgl_flag_readers or _relative(u) or op.mnemonic in ('bl', 'br', 'blr', 'ret', 'retaa', 'retab'):
                cap_ok = False
                break
        if not cap_ok or zero_idx is None or cmp_idx is None or loop_idx is None:
            continue
        if not (cap_idx < loop_idx < len(fws)):
            continue

        # 2. At loop_entry: load [xSelf, #0x40xx], compute chunks + 1 (unbatched), and atomically publish to [xSync, #cnt_off].
        r_self = r_sync = cnt_off = add1_reg = pub_idx = None
        for j in range(loop_idx, min(len(fws), loop_idx + 14)):
            u = fws[j]
            if r_sync is None and (u & 0xffc00000) == 0xf9400000:
                off = ((u >> 10) & 0xfff) * 8
                rs, rb = u & 31, (u >> 5) & 31
                if 0x4000 <= off < 0x4100 and 19 <= rb <= 28 and rs != 31:
                    r_sync, r_self = rs, rb
            if add1_reg is None and (u & 0xffffffe0) == (0x11000400 | (r_chunks << 5)):  # add wT, wChunks, #1
                add1_reg = u & 31
            if r_sync is not None and cnt_off is None and (u & 0xffc003e0) == (0x91000000 | (r_sync << 5)):
                cand_off = (u >> 10) & 0xfff
                r_cnt = u & 31
                if cand_off > 0:
                    for k in range(j + 1, min(len(fws), j + 6)):
                        uk = fws[k]
                        is_swpal = (uk & 0xffe0fc00) == 0xb8e08000 and ((uk >> 5) & 31) == r_cnt
                        is_stlxr = (uk & 0xffe0fc00) == 0x8800fc00 and ((uk >> 5) & 31) == r_cnt
                        if is_swpal or is_stlxr:
                            cnt_off, pub_idx = cand_off, k
                            break
        if r_self is None or r_sync is None or cnt_off is None or add1_reg is None or pub_idx is None:
            continue

        # 3. Per-chunk dispatch loop: vtable +0x40 call on xSelf, fixed +0x4000 stride on xDone, loop count == wChunks.
        disp_back_idx = r_done = add_done_idx = None
        for j in range(pub_idx + 1, len(fws)):
            u = fws[j]
            if (u & 0xff00001f) != 0x54000001:  # b.ne disp_body
                continue
            disp_body = j + _signed((u >> 5) & 0x7ffff, 19)
            if not (pub_idx < disp_body < j):
                continue
            seg = fws[disp_body:j]
            # Confirm vtable +0x40 call on xSelf: ldr xVt, [xSelf]; ldr xFn, [xVt, #0x40]; blr xFn.
            vt_regs = {s & 31 for s in seg if (s & 0xffffffe0) == (0xf9400000 | (r_self << 5))}
            fn_regs = {s & 31 for s in seg if (s & 0xfffffc00) == 0xf9402000 and ((s >> 5) & 31) in vt_regs}
            has_vcall = any(s in {(0xd63f0000 | (r << 5)) for r in fn_regs} for s in seg)
            if not has_vcall:
                continue
            # Confirm fixed 16 KiB increment: add xDone, xDone, #4, lsl #12 (not variable lsl #14 batching).
            done_hits = [
                (disp_body + k, s & 31) for k, s in enumerate(seg)
                if (s & 0xfffffc00) == 0x91401000 and (s & 31) == ((s >> 5) & 31)
                and 19 <= (s & 31) <= 28 and (s & 31) != r_self
            ]
            if len(done_hits) != 1:
                continue
            cand_done_idx, cand_done = done_hits[0]
            # Confirm loop counter compares against wChunks right before b.ne.
            if j < 2:
                continue
            w_cmp = fws[j - 1]
            r_idx = None
            if (w_cmp & 0xffe0fc1f) == 0x6b00001f:  # cmp wA, wB
                a, b = (w_cmp >> 5) & 31, (w_cmp >> 16) & 31
                if a == r_chunks:
                    r_idx = b
                elif b == r_chunks:
                    r_idx = a
            if r_idx is None or not any(s == (0x11000400 | (r_idx << 5) | r_idx) for s in seg[-6:]):
                continue
            disp_back_idx, r_done, add_done_idx = j, cand_done, cand_done_idx
            break
        if disp_back_idx is None or r_done is None or add_done_idx is None:
            continue

        # 4. Drain loop -> next_site: subs xTotal, xTotal, xDone; b.hi tail_inflate.
        next_idx = r_total = None
        for j in range(disp_back_idx + 1, min(len(fws) - 1, disp_back_idx + 48)):
            u = fws[j]
            if (u & 0xffe0fc00) != 0xeb000000:  # subs xD, xN, xM
                continue
            rd, rn, rm = u & 31, (u >> 5) & 31, (u >> 16) & 31
            if rd != rn or rm != r_done or not (19 <= rd <= 28) or rd in (r_self, r_done, r_chunks, r_rem):
                continue
            nxt = fws[j + 1]
            if (nxt & 0xff00001f) != 0x54000008:  # b.hi tail
                continue
            tail_idx = (j + 1) + _signed((nxt >> 5) & 0x7ffff, 19)
            if not (j + 1 < tail_idx < len(fws)):
                continue
            next_idx, r_total = j, rd
            break
        if next_idx is None or r_total is None or zero_idx < next_idx:
            continue

        # Confirm drain loop checks/decrements [xSync, #cnt_off] and calls a work-stealing helper, with no udiv batching.
        parallel_seg = fws[loop_idx:next_idx]
        if any((u & 0xffe0fc00) == 0x1ac00800 for u in parallel_seg):  # udiv (already batched, e.g. Pokopia)
            continue
        drain_seg = fws[disp_back_idx + 1:next_idx]
        has_drain_cnt = any((u & 0xffffffe0) == (0x91000000 | (cnt_off << 10) | (r_sync << 5)) for u in drain_seg)
        has_drain_bl = any((u & 0xfc000000) == 0x94000000 for u in drain_seg)
        if not (has_drain_cnt and has_drain_bl):
            continue

        # 5. Confirm xRem before cap_site was computed as xTotal - xDone (or x3 - xDone with mov xTotal, x3).
        has_mov_x3 = any(u == (0xaa0303e0 | r_total) for u in fws[:cap_idx])
        valid_srcs = {r_total} | ({3} if has_mov_x3 else set())
        if not any(
            (u & 0xdfe0fc00) == 0xcb000000 and (u & 31) == r_rem
            and ((u >> 16) & 31) == r_done and ((u >> 5) & 31) in valid_srcs
            for u in fws[max(0, cap_idx - 24):cap_idx]
        ):
            continue

        # 6. Verify loop-invariant preservation (sp, xSelf, xTotal untouched; xDone updated only by +0x4000)
        #    and scratch liveness (xRem dead at loop_entry and next_site+4; xChunks dead at next_site+4).
        preserved_ok = True
        for j in range(loop_idx, next_idx):
            op = ops[j]
            _, wr = op.regs_access()
            wnames = {op.reg_name(r) for r in wr}
            if 'sp' in wnames:
                preserved_ok = False
                break
            _, wset = _ktgl_op_gprs(op)
            if r_self in wset or r_total in wset:
                preserved_ok = False
                break
            if r_done in wset and j != add_done_idx:
                preserved_ok = False
                break
        if not preserved_ok:
            continue
        if not _ktgl_reg_dead_at(fn, ops, loop_idx, r_rem):
            continue
        if not (_ktgl_reg_dead_at(fn, ops, next_idx + 1, r_rem) and _ktgl_reg_dead_at(fn, ops, next_idx + 1, r_chunks)):
            continue

        hits.append((fn_start, {
            'cap_off': cap_idx * 4,
            'loop_off': loop_idx * 4,
            'next_off': next_idx * 4,
            'r_chunks': r_chunks,
            'r_rem': r_rem,
            'r_total': r_total,
            'r_done': r_done,
            'loop_word': struct.pack('<I', fws[loop_idx]).hex(),
        }))

    if len(hits) != 1:
        raise MatchError(f'expected 1 KTGL unbatched parallel inflate reader, found {len(hits)}')
    return hits[0]


def ktgl_batch_inflate_tasks(ctx):
    f = getattr(ctx, 'found', None) or {
        'cap_off': 0x84,
        'loop_off': 0x140,
        'next_off': 0x2a0,
        'r_chunks': 26,
        'r_rem': 24,
        'r_total': 23,
        'r_done': 19,
        'loop_word': '981a60f9',
    }
    r_chunks, r_rem, r_total, r_done = f['r_chunks'], f['r_rem'], f['r_total'], f['r_done']
    cap_site = ctx.base + f['cap_off']
    loop_entry = ctx.base + f['loop_off']
    next_site = ctx.base + f['next_off']

    batch = 512
    lsr_chunks = 0xd34efc00 | (r_rem << 5) | r_chunks                # lsr xChunks, xRem, #14
    cmp_batch = 0xf100001f | (batch << 10) | (r_chunks << 5)         # cmp xChunks, #512
    bls_skip_mov = 0x54000049                                        # b.ls +8
    mov_batch = 0x52800000 | (batch << 5) | r_chunks                 # mov wChunks, #512
    sub_rem = 0xcb000000 | (r_done << 16) | (r_total << 5) | r_rem   # sub xRem, xTotal, xDone
    subs_total = 0xeb000000 | (r_done << 16) | (r_total << 5) | r_total  # subs xTotal, xTotal, xDone

    ctx.site(cap_site, struct.pack('<I', lsr_chunks).hex())
    ctx.site(loop_entry, f['loop_word'])
    ctx.site(next_site, struct.pack('<I', subs_total).hex())

    # Cap the initial batch size before deciding between 0, 1, or parallel chunks.
    cap_stub = ctx.here()
    ctx.emit(lsr_chunks)
    ctx.emit(cmp_batch)
    ctx.emit(bls_skip_mov)
    ctx.emit(mov_batch)
    ctx.emit(B(ctx.here(), cap_site + 4))

    # After draining a batch, loop while at least one full 16 KiB chunk remains.
    next_stub = ctx.here()
    ctx.emit(sub_rem)
    ctx.emit(lsr_chunks)
    cbz_at = ctx.here()
    ctx.emit(0xb4000000 | (5 << 5) | r_chunks)  # cbz xChunks, +20 (done)
    ctx.emit(cmp_batch)
    ctx.emit(bls_skip_mov)
    ctx.emit(mov_batch)
    ctx.emit(B(ctx.here(), loop_entry))
    assert ctx.here() == cbz_at + 20
    ctx.emit(subs_total)
    ctx.emit(B(ctx.here(), next_site + 4))

    ctx.put(cap_site, [B(cap_site, cap_stub)], 'KTGL: cap parallel CInflateTask batch to 512 chunks')
    ctx.put(next_site, [B(next_site, next_stub)], 'KTGL: loop remaining 16 KiB chunks after draining CInflateTask batch')


def _original(ctx):
    """The rewriter's own view of this main: (an nso_match.Image of it with its text as the file has it, the code ranges in it, a function that points the emitter at the patch area
    a site reaches). Its stubs are handed no image, only functions of the rewriter; their globals are the rewriter's, as good a place to read it as a parameter that would
    change patch_nso.py, one of the files every game's rewrite key holds"""
    g = ctx.here.__globals__
    with memoryview(g['IMG']) as now: module = Image(b''.join((g['ORIG_TEXT'], now[g['TEXT_END']:])), g['TEXT_END'])
    module.text = memoryview(module.image)[:module.text_end // 4 * 4].cast('I')
    return module, g['CODE_RANGES'], g['use_area']


def wake_workers(ctx, image):
    """Every notify_one of a worker's condition variable that does not hold the worker's mutex goes through a stub that takes and gives back the mutex first, so the wake cannot
    fall between the worker's look at its empty queue and its sleep"""
    module, ranges, use_area = image
    img = module.image
    matches, plan = katana_worker_wake_sites(img, module.text_end, ranges, module._import_slots())
    if len(matches) != 1: raise MatchError(f'{len(matches)} worker sleep loops (need exactly one)')
    if plan is None: raise MatchError('no notify_one caller without the mutex')
    lock, unlock, notify, mu, cv, sites = plan
    free = []
    for off, is_bl in sites:
        try: ctx.site(off, img[off:off + 4].hex())
        except AssertionError: continue   # the rewriter's own site
        free.append((off, is_bl))
    delta, stubs = cv - mu, {}
    for off, is_bl in free:
        use_area(off)
        area = ctx.here.__globals__['PATCH_BASE']
        if area not in stubs:
            stubs[area] = ctx.here()
            for w in (0xA9BE7BFD,                       # stp x29, x30, [sp, #-0x20]!
                      0xF9000BF3,                       # str x19, [sp, #0x10]
                      0x910003FD,                       # mov x29, sp
                      0xD1000013 | delta << 10,         # sub x19, x0, #(cv - mu): the mutex
                      0xAA1303E0): ctx.emit(w)          # mov x0, x19
            ctx.emit(BL(ctx.here(), lock))
            ctx.emit(0xAA1303E0)                        # mov x0, x19
            ctx.emit(BL(ctx.here(), unlock))
            ctx.emit(0x91000260 | delta << 10)          # add x0, x19, #(cv - mu)
            ctx.emit(BL(ctx.here(), notify))
            for w in (0xF9400BF3,                       # ldr x19, [sp, #0x10]
                      0xA8C27BFD,                       # ldp x29, x30, [sp], #0x20
                      0xD65F03C0): ctx.emit(w)          # ret
        ctx.put(off, [(BL if is_bl else B)(off, stubs[area])], f'Katana worker wake: lock and unlock +{mu:#x} before notify_one +{cv:#x}')
    use_area(0)
    print(f'main: Katana worker wake fix at {len(free)} of {len(sites)} notify_one callers (mutex +{mu:#x}, condition variable +{cv:#x}, loop main+{matches[0][0]:#x})'
          + ('' if (matches[0][0], len(sites)) == (_WAKE_LOOP, _WAKE_SITES) else f'; nxnative found {_WAKE_SITES} and main+{_WAKE_LOOP:#x}'))


def batch_inflate(ctx, image):
    """The compressed stream reader hands out at most 512 chunks at a time, so two large archives cannot run its 16,000 task slots out"""
    module, _, use_area = image
    start, found = _locate_ktgl_batch_inflate_tasks(module)
    use_area(start)
    ctx.base, ctx.found = start, found
    ktgl_batch_inflate_tasks(ctx)
    use_area(0)
    print(f'main: KTGL inflate batching at main+{start:#x}' + ('' if start == _INFLATE else f'; nxnative found main+{_INFLATE:#x}'))


def katana_fixes(ctx):
    try: image = _original(ctx)
    except MatchError as e: print(f'[RED] main: the Katana Engine fixes left out: {e}'); return
    for what, fix in (('Katana worker wake', wake_workers), ('KTGL inflate batching', batch_inflate)):
        try: fix(ctx, image)
        except (MatchError, AssertionError) as e: print(f'[RED] main: {what} left out: {e}')


STUBS = {'d411eb5d1f72afc403691bce8256ade8': katana_fixes}

BINDING = [
    {'what': 'Katana worker threads: the wake takes the mutex the sleeper holds', 'now': 'build', 'goal': 'engine', 'purpose': 'race',
     'why': 'a producer signals without the mutex, between the worker seeing its queue empty and its sleep the signal is lost, and the worker sleeps on with work in the queue',
     'blocked': "kept to this game so that no other game's rewrite key changes",
     'checked': '1.0.6 main in nxnative (208 callers; 2 of 4 runs froze at 120 fps without it on a Mac, none with it); not run here'},
    {'what': 'KTGL compressed stream reader: at most 512 inflate tasks at a time', 'now': 'build', 'goal': 'engine', 'purpose': 'race',
     'why': 'it takes a task slot for every 16 KB up front and does not check for none left; two large archives at once ask for more than the 16,000 there are',
     'blocked': "kept to this game so that no other game's rewrite key changes",
     'checked': 'the crash and the fix on Hyrule Warriors: Age of Imprisonment in nxnative; this main by its reader only; not run here'},
]
