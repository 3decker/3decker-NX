"""3DECKER-NX: the rewriter's shortcuts against the slow way they replace, on synthetic code (no game files): the words nso_code.py counts as valid without
decoding them, the code pieces of a long function, and the functions patch_nso.py leaves out of its analysis. DM_REWRITE_SURE=0 / DM_REWRITE_SKIP=0 are the slow way."""
import os
from pathlib import Path
import random
import struct
import subprocess
import sys
import tempfile
import unittest

import capstone

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_nso import make_nso  # noqa: E402
from test_nso_match import image, RET  # noqa: E402

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
import nso_code  # noqa: E402

NOP = 0xD503201F
MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
def raw(words): return struct.pack(f'<{len(words)}I', *words)


class SureWords(unittest.TestCase):
    def test_a_sure_word_always_decodes(self):
        r = random.Random(1920)
        for top in range(256):
            if not any(t[3][top] for t in nso_code.SURE): continue
            ws = [top << 24 | r.getrandbits(24) for _ in range(6000)]
            ws += [top << 24 | hi << 10 | n << 5 | d for d in (0, 1, 17, 18, 30, 31) for n in (0, 1, 30, 31) for hi in range(0, 1 << 14, 131)]
            code = raw(ws); sure = nso_code._unsure(code)
            left = b''.join(code[4 * i:4 * i + 4] for i in range(len(ws)) if sure[i])
            n = sum(1 for _ in MD.disasm_lite(left, 0))
            self.assertEqual(n, len(left) // 4, f'top byte {top:#x}: a word taken as valid is {left[4 * n:4 * n + 4][::-1].hex()}')

    def test_the_count_is_the_slow_count(self):
        r = random.Random(7); real = [NOP, RET, 0x94000010, 0xF9400261, 0xA9BF7BFD, 0x54000041, 0x1E201800, 0xAA0003F2]
        for share in (0.0, 0.1, 0.25, 0.6, 1.0):
            code = raw([r.getrandbits(32) if r.random() < share else r.choice(real) for _ in range(20000)])
            slow = sum(1 for i in range(0, len(code), 4) if not any(True for _ in MD.disasm_lite(code[i:i + 4], 0)))
            self.assertEqual(nso_code.count_undecodable(code, 0, len(code), MD), slow, share)
            if slow * 4 > len(code) // 4: self.assertTrue(nso_code.may_be_data(code, 0, len(code)), share)
        self.assertFalse(nso_code.may_be_data(raw([NOP, RET] * 5000), 0, 40000))


X18_USE = [0xAA0003F2, 0xF9400641, 0xF9000252, RET]          # mov x18, x0; ldr x1, [x18, #8]; str x18, [x18]; ret
WINDOW = [0x885FFC48, 0x0B120108, 0x8809FC48, 0x35FFFFA9, RET]   # ldaxr w8, [x2]; add w8, w8, w18; stlxr w9, w8, [x2]; cbnz; ret
FAR_USE = [0x885FFC48, 0x8809FC48, 0x35FFFFC9] + [NOP] * 30 + X18_USE   # the exclusive pair has no x18 near it
AFTER = [0x885FFC48, 0x8809FC48, 0xAA0003F2, RET]            # the word after the store names x18 and is no cbz: not in the window
GAP = [0x885FFC48] + [0xFFFFFFFF] * 20 + [0x0B120108, 0x8809FC48, RET]   # words that are no instruction between: the window reaches past them
SWITCH = [0x7100101F, 0x540000C8, 0x10000092, 0x38A06A40, 0x8B200A52, 0xD61F0240]   # used below only as a br x18 no form reads


class SkippedFunctions(unittest.TestCase):
    def rewrite(self, fns, **env):
        r = image(fns); out = {}
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / 'main'; src.write_bytes(make_nso((r[:0x1000], r[0x1000:0x3000], r[0x3000:])))
            p = subprocess.run([sys.executable, str(TOOLS / 'patch_nso.py'), str(src), tmp, 'main', '--target', 'android'],
                               env=dict(os.environ, DM_GAME='', PYTHONIOENCODING='utf-8', **{'DM_REWRITE_J': '1', **env}), capture_output=True, text=True, encoding='utf-8')
            for f in Path(tmp).glob('main.*'): out[f.name] = f.read_bytes()
        return p.returncode, out, p.stdout + p.stderr

    def same(self, fns):
        slow = self.rewrite(fns, DM_REWRITE_SKIP='0', DM_REWRITE_SURE='0')
        for j in ('1', '3'):
            fast = self.rewrite(fns, DM_REWRITE_J=j)
            self.assertEqual((fast[0], fast[1]), (slow[0], slow[1]), fast[2] + slow[2])
        return slow

    def test_every_shape_comes_out_the_same(self):
        fns = {0x100: X18_USE, 0x200: WINDOW, 0x300: FAR_USE, 0x400: AFTER, 0x500: GAP, 0x700: [NOP, RET]}
        code, out, log = self.same(fns)
        self.assertEqual(code, 0, log)
        self.assertIn("'window': 2", log)   # WINDOW and GAP: the shortcut may leave neither out

    def test_an_unread_switch_still_stops_the_rewrite(self):
        r = [self.rewrite({0x100: SWITCH, 0x200: X18_USE}, DM_REWRITE_SKIP=s) for s in ('0', '1')]
        for code, _, log in r:
            self.assertNotEqual(code, 0); self.assertIn('jump table', log)

    def test_random_functions(self):
        r = random.Random(5); pool = X18_USE[:3] + WINDOW[:4] + [NOP, 0x885F7C48, 0x88097C48, 0xC85FFE41, 0x14000001, 0xD5033F5F, 0xFFFFFFFF, 0xF9400261]
        for n in range(6):
            fns = {0x100 + 0x80 * i: [r.choice(pool) for _ in range(28)] + [RET] for i in range(20)}
            slow, fast = self.rewrite(fns, DM_REWRITE_SKIP='0', DM_REWRITE_SURE='0'), self.rewrite(fns)
            self.assertEqual((fast[0], fast[1]), (slow[0], slow[1]), f'round {n}: {fast[2][-600:]}\n{slow[2][-600:]}')


if __name__ == '__main__':
    unittest.main()
