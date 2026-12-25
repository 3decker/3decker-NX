"""DYNASTY WARRIORS: ORIGINS (dm/games/0400617024E42000/patches.py): the two Katana Engine fixes put into a made-up main of its build by the real rewriter, what each refuses, and
that no other game's rewrite key holds them. No game files: what they find in the game's own main was seen in nxnative only. The made-up reader and worker loop are nxnative's
(https://github.com/seedds/nxnative, MIT; seedds: dm/tools/tests/test_ktgl_inflate_batch.py, test_katana_wake.py)."""
import importlib.util
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'dm/tools')); sys.path.insert(0, str(REPO / 'scripts'))
from nso_asm import ADRP, B, BL, NOP   # noqa: E402
import nso_match   # noqa: E402
import pack_android   # noqa: E402

GAME = '0400617024E42000'
BUILD = 'd411eb5d1f72afc403691bce8256ade8'
spec = importlib.util.spec_from_file_location('patches_dwo', REPO / f'dm/games/{GAME}/patches.py'); dwo = importlib.util.module_from_spec(spec); spec.loader.exec_module(dwo)
MASK64 = (1 << 64) - 1
RET = 0xD65F03C0
MU, CV = 0xB4, 0xBC
LOCK, UNLOCK, WAIT, NOTIFY = PLT = (0x6000, 0x6010, 0x6020, 0x6030)
NAMES = ('_ZNSt3__15mutex4lockEv', '_ZNSt3__15mutex6unlockEv', '_ZNSt3__118condition_variable4waitERNS_11unique_lockINS_5mutexEEE', '_ZNSt3__118condition_variable10notify_oneEv')
TEXT, GOT = 0x8000, 0xB000
LOOP, READER, HELPER = 0x400, 0x2000, 0x3000
BL_SITE, TAIL_SITE, LOCKED_SITE, OTHER_SITE = 0x1004, 0x1104, 0x1208, 0x1304


def _sign_extend(value, bits):
    return value - (1 << bits) if value & (1 << (bits - 1)) else value


def _step_arm64(mem, regs, flags, pc):
    """Execute one instruction from the small AArch64 subset emitted by ktgl_batch_inflate_tasks."""
    w = mem[pc]
    if (w & 0xfc000000) == 0x14000000:  # b target
        return pc + _sign_extend(w & 0x3ffffff, 26) * 4, flags
    if (w & 0xff00001f) == 0x54000009:  # b.ls target (C == 0 or Z == 1)
        off = _sign_extend((w >> 5) & 0x7ffff, 19) * 4
        return (pc + off if (not flags['C'] or flags['Z']) else pc + 4), flags
    if (w & 0xff000000) == 0xb4000000:  # cbz xt, target
        rt = w & 0x1f
        off = _sign_extend((w >> 5) & 0x7ffff, 19) * 4
        return (pc + off if regs[rt] == 0 else pc + 4), flags
    if (w & 0xfffffc00) == 0xd34efc00:  # lsr xd, xn, #14
        rd, rn = w & 0x1f, (w >> 5) & 0x1f
        regs[rd] = (regs[rn] & MASK64) >> 14
        return pc + 4, flags
    if (w & 0xffc0001f) == 0xf100001f:  # cmp xn, #imm12
        rn = (w >> 5) & 0x1f
        imm = (w >> 10) & 0xfff
        a = regs[rn] & MASK64
        res = (a - imm) & MASK64
        return pc + 4, {'Z': res == 0, 'C': a >= imm}
    if (w & 0xffe00000) == 0x52800000:  # movz wd, #imm16
        rd = w & 0x1f
        regs[rd] = (w >> 5) & 0xffff
        return pc + 4, flags
    if (w & 0xffe0fc00) == 0xcb000000:  # sub xd, xn, xm
        rd, rn, rm = w & 0x1f, (w >> 5) & 0x1f, (w >> 16) & 0x1f
        regs[rd] = (regs[rn] - regs[rm]) & MASK64
        return pc + 4, flags
    if (w & 0xffe0fc00) == 0xeb000000:  # subs xd, xn, xm
        rd, rn, rm = w & 0x1f, (w >> 5) & 0x1f, (w >> 16) & 0x1f
        a, b = regs[rn] & MASK64, regs[rm] & MASK64
        regs[rd] = (a - b) & MASK64
        return pc + 4, {'Z': regs[rd] == 0, 'C': a >= b}
    raise AssertionError(f'unexpected instruction {w:#010x} at {pc:#x}')


def _bcond_rel(from_i, to_i, cond):
    return 0x54000000 | (((to_i - from_i) & 0x7ffff) << 5) | cond


def _cbz_w_rel(from_i, to_i, rt):
    return 0x34000000 | (((to_i - from_i) & 0x7ffff) << 5) | rt


def _build_synthetic_reader(
    *,
    r_chunks=26,
    r_rem=24,
    r_total=23,
    r_done=19,
    r_self=20,
    r_sync=24,
    r_idx=25,
    sync_off=0x4030,
    cnt_off=0x34,
    pad_before_cap=0,
    pad_before_loop=0,
    use_llsc=False,
    add_udiv=False,
    variable_stride=False,
    flag_read_after_cap=False,
    clobber_total=False,
    clobber_sp=False,
    rem_live_at_loop=False,
    chunks_live_after_next=False,
    rem_live_after_next=False,
):
    """Build a synthetic ARM64 KTGL compressed-stream reader function for locator tests."""
    nop = 0xd503201f
    words = []
    # Prologue + setup: mov xSelf, x0; mov xTotal, x3; subs xRem, x3, xDone
    words.extend((
        0xaa0003e0 | r_self,                                   # mov xSelf, x0
        0xaa0303e0 | r_total,                                  # mov xTotal, x3
        0xeb000000 | (r_done << 16) | (3 << 5) | r_rem,        # subs xRem, x3, xDone
    ))
    words.extend([nop] * pad_before_cap)

    cap_i = len(words)
    words.append(0xd34efc00 | (r_rem << 5) | r_chunks)         # lsr xChunks, xRem, #14
    if flag_read_after_cap:
        words.append(0x9a800008)                               # csel x8, x0, x0, eq (reads NZCV!)
    else:
        words.append(nop)
    cbz_i = len(words)
    words.append(0)                                            # cbz wChunks, next_i (patched below)
    words.append(0x7100041f | (r_chunks << 5))                 # cmp wChunks, #1
    bne_loop_i = len(words)
    words.append(0)                                            # b.ne loop_i (patched below)

    # Single-chunk path placeholder
    words.extend([nop] * (3 + pad_before_loop))
    b_single_done_i = len(words)
    words.append(0)                                            # b ret_i

    # Parallel dispatch entry
    loop_i = len(words)
    if rem_live_at_loop:
        words.append(0xaa0003e8 | (r_rem << 16))               # mov x8, xRem (reads xRem before overwrite!)
    words.append(0xf9400000 | ((sync_off // 8) << 10) | (r_self << 5) | r_sync)  # ldr xSync, [xSelf, #sync_off]
    words.append(0x11000400 | (r_chunks << 5) | 8)             # add w8, wChunks, #1
    words.append(0x2a1f03e0 | r_idx)                           # mov wIdx, wzr
    words.append(0x91000000 | (cnt_off << 10) | (r_sync << 5) | 9)  # add x9, xSync, #cnt_off
    if use_llsc:
        words.append(0x885ffd2a)                               # ldaxr w10, [x9]
        words.append(0x880afd28)                               # stlxr w10, w8, [x9]
    else:
        words.append(0xb8e88128)                               # swpal w8, w8, [x9]
    if add_udiv:
        words.append(0x1ac90908)                               # udiv w8, w8, w9
    if clobber_total:
        words.append(0x91000400 | (r_total << 5) | r_total)    # add xTotal, xTotal, #1
    if clobber_sp:
        words.append(0xd10043ff)                               # sub sp, sp, #0x10

    disp_body_i = len(words)
    words.append(0xf9400000 | (r_self << 5) | 8)               # ldr x8, [xSelf]
    words.append(0xf9402000 | (8 << 5) | 8)                    # ldr x8, [x8, #0x40]
    words.append(0xd63f0100)                                   # blr x8
    if variable_stride:
        words.append(0x8b003800 | (r_chunks << 16) | (r_done << 5) | r_done)  # add xDone, xDone, xChunks, lsl #14
    else:
        words.append(0x91401000 | (r_done << 5) | r_done)      # add xDone, xDone, #4, lsl #12
    words.append(0x11000400 | (r_idx << 5) | r_idx)            # add wIdx, wIdx, #1
    words.append(0x6b00001f | (r_chunks << 16) | (r_idx << 5)) # cmp wIdx, wChunks
    words.append(_bcond_rel(len(words), disp_body_i, 1))       # b.ne disp_body

    # Drain loop
    words.append(0x91000000 | (cnt_off << 10) | (r_sync << 5) | 10)  # add x10, xSync, #cnt_off
    words.append(BL(len(words) * 4, (len(words) + 40) * 4))  # bl steal_helper
    words.append(0xb8e80148)                                   # ldaddal w8, w8, [x10]

    next_i = len(words)
    words.append(0xeb000000 | (r_done << 16) | (r_total << 5) | r_total)  # subs xTotal, xTotal, xDone
    bhi_tail_i = len(words)
    words.append(0)                                            # b.hi tail_i
    b_done_i = len(words)
    words.append(0)                                            # b ret_i

    tail_i = len(words)
    if rem_live_after_next:
        words.append(0xaa0003e8 | (r_rem << 16))               # mov x8, xRem (reads xRem!)
    elif chunks_live_after_next:
        words.append(0xaa0003e8 | (r_chunks << 16))            # mov x8, xChunks (reads xChunks!)
    else:
        words.append(0x52800000 | r_rem)                       # mov wRem, #0 (overwrites)
        words.append(0x52800000 | r_chunks)                    # mov wChunks, #0 (overwrites)

    ret_i = len(words)
    words.append(0xd65f03c0)                                   # ret

    words[cbz_i] = _cbz_w_rel(cbz_i, next_i, r_chunks)
    words[bne_loop_i] = _bcond_rel(bne_loop_i, loop_i, 1)
    words[b_single_done_i] = B(b_single_done_i * 4, ret_i * 4)
    words[bhi_tail_i] = _bcond_rel(bhi_tail_i, tail_i, 8)      # b.hi
    words[b_done_i] = B(b_done_i * 4, ret_i * 4)
    return words, {'cap_off': cap_i * 4, 'loop_off': loop_i * 4, 'next_off': next_i * 4}


def worker_loop(at, use_ldar=False):
    return [0x910002F4 | MU << 10, 0x910002F5 | CV << 10, 0xAA1403E0, NOP, BL(at + 0x10, LOCK),   # add x20, x23, #mu; add x21, x23, #cv; mov x0, x20
            0x9100B2EA, 0x88DFFD48 if use_ldar else 0x88E8FD5F, 0x9100C2EA, 0x88DFFD49 if use_ldar else 0x88E9FD5F,   # the queue's head and tail, +0x2c and +0x30
            0x6B09011F, 0x540000A1, 0xAA1503E0, NOP, BL(at + 0x34, WAIT), B(at + 0x38, at + 0x14), 0xAA1403E0, BL(at + 0x40, UNLOCK), RET]


def made_up_main(loops=1, reader=None, use_ldar=False):
    """An NSO of the game's build: a PLT for the four functions, worker loops, four notify_one callers and the reader"""
    fns = {LOOP + 0x100 * i: worker_loop(LOOP + 0x100 * i, use_ldar) for i in range(loops)}
    fns[0x1000] = [0x91000100 | CV << 10, BL(BL_SITE, NOTIFY), RET]
    fns[0x1100] = [0x910002C0 | CV << 10, B(TAIL_SITE, NOTIFY)]
    fns[0x1200] = [BL(0x1200, LOCK), 0x91000100 | CV << 10, BL(LOCKED_SITE, NOTIFY), RET]   # holds the mutex already
    fns[0x1300] = [0x91000100 | 0xC4 << 10, BL(OTHER_SITE, NOTIFY), RET]                    # another condition variable
    fns[READER] = _build_synthetic_reader(**(reader or {}))[0]
    fns[HELPER] = [RET] * 4
    out = bytearray(0xC000)
    struct.pack_into('<I', out, 4, 0x20); out[0x20:0x24] = b'MOD0'
    dyn, rela, syms, strs = 0xA000, 0xA100, 0xA200, 0xA300
    struct.pack_into('<ii', out, 0x24, dyn - 0x20, 0xC000 - 0x20); struct.pack_into('<i', out, 0x2C, 0xC000 - 0x20)
    struct.pack_into('<ii', out, 0x30, 0x8000 - 0x20, 0x800C + len(fns) * 8 - 0x20)
    out[0x8000:0x8004] = bytes((1, 0x1b, 3, 0x3b)); struct.pack_into('<iI', out, 0x8004, 0x8200 - 0x8004, len(fns))
    struct.pack_into('<II', out, 0x8200, 16, 0); out[0x8208:0x8211] = b'\x01zR\0\x04\x78\x1e\x01\x1b'
    for i, (start, words) in enumerate(sorted(fns.items())):
        struct.pack_into(f'<{len(words)}I', out, start, *words)
        fde = 0x8240 + i * 24
        struct.pack_into('<ii', out, 0x800C + i * 8, start - 0x8000, fde - 0x8000)
        struct.pack_into('<IIiI', out, fde, 16, fde + 4 - 0x8200, start - (fde + 8), len(words) * 4)
    for i, (tag, v) in enumerate(((20, 7), (23, rela), (2, 24 * 4), (6, syms), (5, strs), (0, 0))): struct.pack_into('<qQ', out, dyn + 16 * i, tag, v)
    at = 1
    for i, (plt, name) in enumerate(zip(PLT, NAMES)):
        slot = GOT + 8 * i
        struct.pack_into('<QQq', out, rela + 24 * i, slot, (i + 1) << 32 | 1026, 0)
        struct.pack_into('<I', out, syms + 24 * (i + 1), at)
        out[strs + at:strs + at + len(name)] = name.encode(); at += len(name) + 1
        struct.pack_into('<4I', out, plt, ADRP(16, plt, slot), 0xF9400211 | (slot & 0xFFF) // 8 << 10, 0x91000210 | (slot & 0xFFF) << 10, 0xD61F0220)
    head = bytearray(0x100); head[:4] = b'NSO0'
    for i, (o, n) in enumerate(((0, TEXT), (0x8000, 0x3000), (0xB000, 0x1000))): struct.pack_into('<III', head, 0x10 + 16 * i, 0x100 + o, o, n)
    struct.pack_into('<I', head, 0x3C, 0x1000); head[0x40:0x50] = bytes.fromhex(BUILD)
    struct.pack_into('<III', head, 0x60, TEXT, 0x3000, 0x1000)
    return bytes(head + out), bytes(out)


def branch(w, at):
    assert w & 0x7C000000 == 0x14000000, hex(w)
    return at + _sign_extend(w & 0x3FFFFFF, 26) * 4, w >> 31


class Rewrite(unittest.TestCase):
    def rewrite(self, **kw):
        src, before = made_up_main(**kw)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'main.nso'; p.write_bytes(src)
            r = subprocess.run([sys.executable, str(REPO / 'dm/tools/patch_nso.py'), str(p), tmp, 'main', '--target', 'android'],
                               env=dict(os.environ, DM_GAME=str(REPO / 'dm/games' / GAME), DM_REWRITE_J='1', PYTHONIOENCODING='utf-8'), capture_output=True, text=True, encoding='utf-8')
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            return before, (Path(tmp) / 'main.patched.bin').read_bytes(), r.stdout, (Path(tmp) / 'main.fixups.tsv').read_text()

    def assertWake(self, before, after):
        rd = lambda at: struct.unpack_from('<I', after, at)[0]
        stub, link = branch(rd(BL_SITE), BL_SITE); self.assertEqual(link, 1)
        self.assertEqual(branch(rd(TAIL_SITE), TAIL_SITE), (stub, 0))   # a tail call stays one: the stub's ret goes to the caller's caller
        self.assertGreater(stub, TEXT)
        for at in (LOCKED_SITE, OTHER_SITE): self.assertEqual(rd(at), struct.unpack_from('<I', before, at)[0])
        # run it on a worker at W: the mutex is taken and given back, then the wake, and x19, x29, x30 and sp come back
        regs = {i: 0x1000 + i for i in range(31)}; sp0 = sp = 0x9000; mem = {}; W = 0x5000; regs[0] = W + CV; calls = []; kept = {i: regs[i] for i in (19, 29, 30)}; pc = stub
        for _ in range(32):
            w = rd(pc)
            if w == 0xA9BE7BFD: sp -= 0x20; mem[sp], mem[sp + 8] = regs[29], regs[30]
            elif w == 0xF9000BF3: mem[sp + 0x10] = regs[19]
            elif w == 0x910003FD: regs[29] = sp
            elif w & 0xFFC003FF == 0xD1000013: regs[19] = regs[0] - (w >> 10 & 0xFFF)
            elif w == 0xAA1303E0: regs[0] = regs[19]
            elif w & 0xFFC003FF == 0x91000260: regs[0] = regs[19] + (w >> 10 & 0xFFF)
            elif w >> 26 == 0x25: calls.append((branch(w, pc)[0], regs[0])); regs.update({i: 0xDEAD for i in range(19)}); regs[30] = pc + 4
            elif w == 0xF9400BF3: regs[19] = mem[sp + 0x10]
            elif w == 0xA8C27BFD: regs[29], regs[30] = mem[sp], mem[sp + 8]; sp += 0x20
            elif w == RET: break
            else: self.fail(hex(w))
            pc += 4
        self.assertEqual(calls, [(LOCK, W + MU), (UNLOCK, W + MU), (NOTIFY, W + CV)])
        self.assertEqual(({i: regs[i] for i in kept}, sp), (kept, sp0))

    def assertBatches(self, after, kw):
        offs = _build_synthetic_reader(**kw)[1]
        cap, loop, nxt = (READER + offs[k] for k in ('cap_off', 'loop_off', 'next_off'))
        rc, rr, rt, rd = (kw.get(k, d) for k, d in (('r_chunks', 26), ('r_rem', 24), ('r_total', 23), ('r_done', 19)))
        mem = {4 * i: w for i, w in enumerate(struct.unpack(f'<{len(after) // 4}I', after))}
        def run(pc, stops, flags):
            for _ in range(32):
                pc, flags = _step_arm64(mem, regs, flags, pc)
                if pc in stops: return pc, flags
            self.fail('the stub does not come back')
        for total, batches, rest in ((0x100, [], 0x100), (512 * 0x4000, [512], 0), (1025 * 0x4000 + 0x1234, [512, 512, 1], 0x1234), (0x91CB548, [512] * 18 + [114], 0x3548)):
            regs = {rd: 0, rt: total, rr: total, rc: 0}; got = []
            _, flags = run(cap, {cap + 4}, {'Z': False, 'C': False})
            pc = loop
            while pc == loop:
                if regs[rc]: got.append(regs[rc])
                regs[rd] += regs[rc] * 0x4000
                pc, flags = run(nxt, {nxt + 4, loop}, flags)
            self.assertEqual((got, regs[rt], flags['C'] and not flags['Z']), (batches, rest, rest > 0))

    def test_both_fixes_go_in(self):
        other = dict(r_chunks=25, r_rem=22, r_total=21, r_done=20, r_self=19, r_sync=22, r_idx=27, sync_off=0x4038, cnt_off=0x40, pad_before_cap=5, pad_before_loop=7, use_llsc=True)
        for ldar, kw in ((False, {}), (True, other)):
            with self.subTest(ldar=ldar):
                before, after, log, fix = self.rewrite(use_ldar=ldar, reader=kw)
                self.assertNotIn('[RED]', log)
                self.assertIn('Katana worker wake fix at 2 of 2 notify_one callers (mutex +0xb4, condition variable +0xbc, loop main+0x410)', log)
                self.assertIn(f'KTGL inflate batching at main+{READER:#x}', log)
                self.assertIn(f'# BUILD_ID\t{BUILD}', fix)
                self.assertWake(before, after); self.assertBatches(after, kw)

    def test_one_left_out_keeps_the_other(self):
        before, after, log, _ = self.rewrite(loops=2)   # two worker loops: which one the callers wake is not known
        self.assertIn('[RED] main: Katana worker wake left out: 2 worker sleep loops', log)
        for at in (BL_SITE, TAIL_SITE): self.assertEqual(after[at:at + 4], before[at:at + 4])
        self.assertBatches(after, {})
        before, after, log, _ = self.rewrite(reader={'add_udiv': True})   # a reader that already batches
        self.assertIn('[RED] main: KTGL inflate batching left out', log)
        n = 4 * len(_build_synthetic_reader(add_udiv=True)[0]); self.assertNotIn('KTGL inflate batching at', log)
        self.assertEqual(after[READER:READER + 0x20], before[READER:READER + 0x20]); self.assertGreater(n, 0x20)
        self.assertWake(before, after)


class Reader(unittest.TestCase):
    def test_changed_readers_are_refused(self):
        for kw in ('add_udiv', 'variable_stride', 'flag_read_after_cap', 'clobber_total', 'clobber_sp', 'rem_live_at_loop', 'chunks_live_after_next', 'rem_live_after_next'):
            with self.subTest(kw):
                m = nso_match.Image(made_up_main(reader={kw: True})[1], TEXT); m.text = memoryview(m.image)[:TEXT].cast('I')
                with self.assertRaises(nso_match.MatchError): dwo._locate_ktgl_batch_inflate_tasks(m)


class Key(unittest.TestCase):
    """What pack_android.py hashes into a module's rewrite key (the launcher's RewriteKey does the same): the rewriter's files, the module, the profile's own patches.py and build rows"""
    def keys(self, gid, folder=None):
        with tempfile.TemporaryDirectory() as t:
            src = Path(t) / 'main'; src.write_bytes(b'a module')
            return pack_android.rewrite_keys(src, SimpleNamespace(dir=folder or REPO / 'dm/games' / gid))

    def test_only_this_game_reads_these_patches(self):
        read, real = [], Path.open
        def spy(p, *a, **k): read.append(Path(p)); return real(p, *a, **k)
        for d in sorted((REPO / 'dm/games').iterdir()):
            if not (d / 'game.tsv').is_file(): continue
            read.clear()
            Path.open = spy
            try: self.keys(d.name)
            finally: Path.open = real
            mine = REPO / f'dm/games/{GAME}'
            self.assertEqual(any(mine in p.parents for p in read), d.name == GAME, d.name)
        self.assertNotIn('patches.py', pack_android.REWRITER)

    def test_a_pack_made_without_them_is_out_of_date(self):   # 1.8.2 shipped the profile with no patches.py
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / 'game.tsv').write_bytes((REPO / f'dm/games/{GAME}/game.tsv').read_bytes())
            self.assertNotIn(self.keys(GAME, Path(t))[0], self.keys(GAME))


if __name__ == '__main__': unittest.main()
