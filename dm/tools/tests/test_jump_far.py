"""3DECKER-NX: a byte jump table whose br x18 comes far after its add (patch_nso.py jump_bytes_far straight=512): EA SPORTS FC 24's main, 162 vector instructions. The shape alone, built here;
the game's own code was not read."""
import os
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_jump_solver import ADDR, BR, B, RET, TOOLS, add_lsl2, adr, bl, ldrb_reg
from test_nso_match import image

FMUL = 0x6e22dc20   # fmul v0.4s, v1.4s, v2.4s


def table(fill, at=0x100, extra=()):   # adr x18,#end; ldrb w0,[x3,x17]; add x18,x18,x0,lsl #2; fill; br x18; then landing places
    end = at + 4 * (4 + len(fill))
    return [adr(18, at, end), ldrb_reg(0, 3, 17), add_lsl2(18, 18, 0), *fill, BR(18), *[RET] * 260, *extra]


class Far(unittest.TestCase):
    def rewrite(self, words):
        raw = image({0x100: words})
        raw[0x1100:0x111c] = raw[0x20:0x3c]; struct.pack_into('<I', raw, 4, 0x1100)
        struct.pack_into('<ii', raw, 0x1110, 0x3000 - 0x1100, 0x3014 - 0x1100)
        raw[0x10:0x14] = b'NRO0'; struct.pack_into('<I', raw, 0x18, len(raw))
        struct.pack_into('<6I', raw, 0x20, 0, 0x1000, 0x1000, 0x2000, 0x3000, 0x1000); struct.pack_into('<I', raw, 0x38, 0)
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / 'input.nro'; src.write_bytes(raw)
            return subprocess.run([sys.executable, str(TOOLS / 'patch_nso.py'), str(src), tmp, 'nro0'], env=os.environ | {'DM_GAME': '010015100B514000', 'DM_REWRITE_J': '1'}, capture_output=True, text=True)

    def test_a_straight_run(self):
        for n in (4, 20, 40, 162, 400):
            with self.subTest(n): r = self.rewrite(table([FMUL] * n)); self.assertEqual(r.returncode, 0, r.stdout[-600:] + r.stderr[-900:])

    def test_what_is_not_straight_still_stops(self):
        br = 0x100 + 4 * (3 + 162)
        call, out = [FMUL] * 162, [FMUL] * 162
        call[80] = bl(0x100 + 4 * 83, 0x100); out[80] = ADDR(18, 18, 1)
        for what, words in (('a call', table(call)), ('x18 written', table(out)), ('a branch into it', table([FMUL] * 162, extra=[B(0x100 + 4 * (4 + 162 + 260), br - 40)])), ('too far', table([FMUL] * 600))):
            with self.subTest(what): r = self.rewrite(words); self.assertNotEqual(r.returncode, 0); self.assertIn('jump table', r.stderr)


if __name__ == '__main__': unittest.main()
