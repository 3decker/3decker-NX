"""3DECKER-NX: dm/host/guest_fix.h, the corrections of CryEngine's own code made as main is loaded, on a made-up main run on ARM64 (dm/host/tests/t_guest_fix.c), and the profiles that
have the switch: each names a build of the header's table, so nobody who has the game prepared needs to prepare it again. No game file is read."""
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
ARM = sys.platform == 'linux' and platform.machine() == 'aarch64'
CC = 'cc' if ARM else 'aarch64-linux-gnu-gcc'
GAMES = ('0100E66010ADE000', '0100582010AE0000', '0100CD3010AE2000')


class GuestFix(unittest.TestCase):
    @unittest.skipUnless(shutil.which(CC) and (ARM or shutil.which('qemu-aarch64')), 'needs an ARM64 compiler, and qemu-aarch64 elsewhere than on ARM64 Linux')
    def test_host(self):
        with tempfile.TemporaryDirectory() as d:
            exe = str(Path(d, 't_guest_fix'))
            b = subprocess.run([CC, '-std=gnu11', '-O1', '-Wall', '-Wextra', '-Werror', '-D_GNU_SOURCE', str(ROOT / 'dm/host/tests/t_guest_fix.c'), '-o', exe], capture_output=True, text=True)
            self.assertEqual(b.returncode, 0, b.stderr[-3000:])
            r = subprocess.run([exe] if ARM else ['qemu-aarch64', '-L', '/usr/aarch64-linux-gnu', exe], capture_output=True, text=True, timeout=60)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stdout + r.stderr)

    def test_profiles(self):
        table = set(re.findall(r'^    \{ "([0-9a-f]{32})"', (ROOT / 'dm/host/guest_fix.h').read_text(encoding='utf-8'), re.M))
        mains = set()
        for g in GAMES:
            rows = [l.split('\t') for l in (ROOT / 'dm/games' / g / 'game.tsv').read_text(encoding='utf-8').splitlines()]
            self.assertEqual([r[3:] for r in rows if r[:2] == ['option', 'DM_CRYENGINE_FIX']][0][-1:], ['restart'], g)
            self.assertIn(['recommend', 'any', 'option.DM_CRYENGINE_FIX=on'], rows, g)
            self.assertFalse((ROOT / 'dm/games' / g / 'patches.py').exists(), g)   # its words would be in the rewrite key
            mains |= {c.split('=', 1)[1] for r in rows if r[0] == 'build' for c in r if c.startswith('main=')}
        self.assertEqual(table, mains)


if __name__ == '__main__':
    unittest.main()
