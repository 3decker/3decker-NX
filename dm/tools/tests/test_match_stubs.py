"""Stub code a profile's patches.py asks for, run through the whole rewriter on made-up NSOs (no game files):
a FRAME_STEP that never reads the state page is a stub without a clock (Unravel Two's particle readback fix, which Polar names STUBS), and
MATCH_STUBS places a stub by the function it patches (Kirby's Dream Buffet's BaseSystem ordering, from Banana Native via Cherry Native 1.2.0)."""
import os
from pathlib import Path
import same_drive   # noqa: F401  (temporary files on this tree's drive)
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[3]
TOOLS = REPO / 'dm/tools'
sys.path.insert(0, str(TOOLS))
NOP, RET, MOV, ADD = 0xD503201F, 0xD65F03C0, 0xaa1703e0, 0x914012e0


def text_with_functions(size, functions):
    """A text segment of NOPs with MOD0 at 0x10 and an .eh_frame_hdr at 0x3000 naming the functions ({start: words})"""
    t = bytearray(struct.pack('<I', NOP) * (size // 4))
    struct.pack_into('<I', t, 4, 0x10)
    t[0x10:0x14] = b'MOD0'
    n = len(functions)
    struct.pack_into('<iiiii', t, 0x14, size - 0x10, size + 0x2000 - 0x10, size + 0x2000 + 0x9000 - 0x10, 0x3000 - 0x10, 0x300c + n * 8 - 0x10)
    t[0x3000:0x3004] = bytes((1, 0x1b, 3, 0x3b))
    struct.pack_into('<iI', t, 0x3004, 0x3200 - 0x3004, n)
    struct.pack_into('<II', t, 0x3200, 16, 0)
    t[0x3208:0x3211] = b'\x01zR\0\x04\x78\x1e\x01\x1b'
    t[0x3211:0x3218] = bytes(7)
    for i, (start, words) in enumerate(sorted(functions.items())):
        struct.pack_into('<' + 'I' * len(words), t, start, *words)
        fde = 0x3240 + i * 24
        struct.pack_into('<ii', t, 0x300c + i * 8, start - 0x3000, fde - 0x3000)
        struct.pack_into('<IIiI', t, fde, 16, fde + 4 - 0x3200, start - (fde + 8), len(words) * 4)
        t[fde + 16:fde + 24] = bytes(8)
    return t


def nso(build_id, text, bss=0x9000):
    hdr = bytearray(0x100)
    hdr[:4] = b'NSO0'
    hdr[0x40:0x40 + len(build_id)] = build_id
    sizes, mem = [len(text), 0x1000, 0x1000], [0, len(text), len(text) + 0x1000]
    off = 0x100
    for i in range(3):
        struct.pack_into('<III', hdr, 0x10 + i * 0x10, off, mem[i], sizes[i])
        struct.pack_into('<I', hdr, 0x60 + 4 * i, sizes[i])
        off += sizes[i]
    struct.pack_into('<I', hdr, 0x3c, bss)
    return bytes(hdr) + bytes(text) + bytes(0x2000)


def branch_target(img, at):
    w = struct.unpack_from('<I', img, at)[0]
    assert w >> 26 == 0b000101, f'{w:#010x}: no branch at {at:#x}'
    return at + (((w & 0x3ffffff) ^ 0x2000000) - 0x2000000) * 4


class StubRewrite(unittest.TestCase):
    def setUp(self):
        try: import capstone   # noqa: F401
        except ImportError: self.skipTest('no capstone (android/environment.yml)')
        self.tmp = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, self.tmp, True)

    def rewrite(self, gid, build_id, text, patches_py):
        (self.tmp / 'main').write_bytes(nso(build_id, text))
        g = self.tmp / 'games' / gid; g.mkdir(parents=True, exist_ok=True)
        (g / 'patches.py').write_text(patches_py, encoding='utf-8', newline='')
        env = dict(os.environ, DM_REWRITE_NATIVE='0', DM_REWRITE_J='1', DM_GAMES_DIR=str(self.tmp / 'games'), DM_GAME=gid)
        out = self.tmp / 'out'
        if out.exists(): shutil.rmtree(out)
        r = subprocess.run([sys.executable, str(TOOLS / 'patch_nso.py'), str(self.tmp / 'main'), str(out), 'main', '--target', 'android'],
                           env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace')
        self.assertEqual(r.returncode, 0, r.stdout[-3000:])
        fx = {}
        for line in (out / 'main.fixups.tsv').read_text(encoding='utf-8').splitlines():
            if line.startswith('# ') and '\t' in line: k, v = line[2:].split('\t', 1); fx[k] = v
        return fx, (out / 'main.patched.bin').read_bytes(), (out / 'main.cuts.tsv').read_text(encoding='utf-8'), r.stdout

    def test_unravel_two_particle_fix_is_applied_without_a_clock(self):
        # the profile's own patches.py (FRAME_STEP, reads_state False), on a text that holds the original words at its three sites
        bid = bytes.fromhex('f04d4fe8bf580369c4a44a810645ece7')
        t = text_with_functions(0x44000, {})
        for off, word in ((0xec40, 0xd10243ff), (0x37760, 0xb9205a7f), (0x41a90, 0xb9008348)): struct.pack_into('<I', t, off, word)
        src = (REPO / 'dm/games/0100E5D00CC0C000/patches.py').read_text(encoding='utf-8')
        fx, img, cuts, _ = self.rewrite('0100deadbeef2000', bid, t, src)
        self.assertNotIn('FPS_STATE_OFF', fx)
        self.assertNotIn('FPS_LIMIT_STATE_OFF', fx)
        patch_off = int(fx['PATCH_OFF'], 16)
        for site, body in ((0xec40, [0xd10243ff, 0xa9007fff]), (0x37760, [0xb9205a7f, 0xf906327f, 0xf906367f, 0xb90c727f]),
                           (0x41a90, [0x7140411f, 0x1a8823e8, 0xb9008348])):
            to = branch_target(img, site)
            self.assertGreaterEqual(to, patch_off, f'{site:#x}')
            self.assertEqual(list(struct.unpack_from('<' + 'I' * len(body), img, to)), body, f'{site:#x}')
            self.assertEqual(branch_target(img, to + 4 * len(body)), site + 4, f'{site:#x}: no branch back')
        for why in ('zero uninitialized stack slots', 'mBucketCount', 'bogus live count'): self.assertIn(why, cuts)

    def kirby_text(self, add_first=0xd10203ff):
        add = [add_first, MOV, 0x910203ff, RET]                   # sub sp,sp,#0x80 … (Modules' Add)
        execute = [0xa9bd7bfd, MOV, 0xa8c37bfd, RET]              # stp x29,x30,[sp,#-0x30]! … (ExecuteAndWait)
        runner = [ADD, MOV, MOV, RET]
        return text_with_functions(0x8000, {0x1000: add, 0x1100: execute, 0x1200: runner})

    def kirby_rules(self, text):
        # Kirby's Dream Buffet's own patches.py with its rule's fingerprints swapped for the made-up functions' (the stub is the profile's)
        from nso_match import Image
        im = Image(bytes(text), len(text))
        fp = lambda s: {'size': im.functions[s] - s, 'fingerprints': [im.fingerprint(s)]}
        src = (REPO / 'dm/games/0100A8E016236000/patches.py').read_text(encoding='utf-8')
        return src + ('\n_r = MATCH_STUBS["main"][0]\n'
                      f'MATCH_STUBS = {{"main": [dict(_r, **{fp(0x1000)!r}, others={{"execute and wait": {fp(0x1100)!r}, "task runner": {fp(0x1200)!r}}})]}}\n')

    def test_kirby_dream_buffet_match_stub_is_placed_by_its_function(self):
        t = self.kirby_text()
        fx, img, cuts, log = self.rewrite('0100deadbeef3000', bytes.fromhex('11' * 16), t, self.kirby_rules(t))
        self.assertIn("matched the function at 0x1000", log)
        self.assertNotIn('[RED] stub', log)
        to = branch_target(img, 0x1000)
        self.assertGreaterEqual(to, int(fx['PATCH_OFF'], 16))
        self.assertIn(b'Scn.Step.Modules\0', img[to:to + 0x200])
        self.assertIn(b'InitializeBaseSystem\0', img[to:to + 0x200])
        self.assertIn('Modules.InitializeBaseSystem', cuts)
        self.assertIn('[function match]', cuts)
        self.assertNotIn('FPS_STATE_OFF', fx)
        self.assertEqual(struct.unpack_from('<I', img, 0x1100)[0], 0xa9bd7bfd)   # ExecuteAndWait is called, not changed

    def test_a_changed_function_gets_no_stub(self):
        t = self.kirby_text()
        rules = self.kirby_rules(t)
        changed = self.kirby_text(add_first=0xd10183ff)   # sub sp,sp,#0x60: another function
        fx, img, cuts, log = self.rewrite('0100deadbeef3001', bytes.fromhex('22' * 16), changed, rules)
        self.assertIn('[RED] stub', log)
        self.assertEqual(struct.unpack_from('<I', img, 0x1000)[0], 0xd10183ff)
        self.assertNotIn('InitializeBaseSystem', cuts)

    def test_rules_are_checked(self):
        from nso_match import validate_stub
        ok = {'name': 'n', 'size': 16, 'fingerprints': ['0' * 64], 'stub': lambda ctx: None}
        validate_stub(ok)
        for bad in (dict(ok, stub=None), dict(ok, size=6), dict(ok, others={'x': {'size': 16}}), dict(ok, extra=1), {k: v for k, v in ok.items() if k != 'fingerprints'}):
            with self.assertRaises(ValueError): validate_stub(bad)


if __name__ == '__main__':
    unittest.main()
