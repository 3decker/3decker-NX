"""3DECKER-NX: Outlast: Bundle of Terror and Outlast 2. Unreal Engine 3's FMallocAnsi on the host heap with a made-up main (dm/host/tests/t_ue3_ansi.c), the sdk word changed at load
(dm/host/sdk_word.h, t_sdk_word.c), and both profiles: each ue_malloc row names the cut and the gate that prepared games already have, and the alias region holds what the SDK asks.
No game file is read."""
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
ARM = sys.platform == 'linux' and platform.machine() == 'aarch64'
CC = 'cc' if ARM else 'aarch64-linux-gnu-gcc'
TESTS = ROOT / 'dm/host/tests'
sys.path.insert(0, str(ROOT / 'dm/tools'))
SDK = '9f834fc45b7849a9472b28f7167698f1'
GAMES = {'01008D4007A1E000': ('c3d46bb3c7059db1b2127371f6603ddd', 0xb6f948), '0100DE70085E8000': ('f18acda7a11cb2875beda73d69d915a1', 0xf66374)}   # main, the store of GMalloc

LAYOUT = r'''
#include <stdio.h>
#include "guest_layout.h"
// SDK 4's VammManager: the first 1 GB of the alias region is its own, then a region of 1 GB or more at the next 1 GB boundary past a 4 KB guard. 1: size bytes fit
static int fits(uint64_t alias, uint64_t size) { uint64_t at = (0x3fe00000 + 0x1000 + 0x3fffffffull) & ~0x3fffffffull; return at + size <= alias; }
int main(void) {
    const uint64_t ask = 0xC9000000;   // 3.14 GB
    guest_alias_t was = guest_alias(0x140000000, 0x20000000, 0, 0, NULL, 0x4000), now = guest_alias(0x140000000, 0x20000000, 39, 0, NULL, 0x4000);
    printf("%d %d %d\n", fits(was.alias, ask) || fits(was.alias, 0xC000000), fits(now.alias, ask), now.reserve - now.alias == was.reserve - was.alias);
    return 0;
}
'''


def rows(g, name, key):
    return [l.split('\t')[1:] for l in (ROOT / 'dm/games' / g / name).read_text(encoding='utf-8').splitlines() if l.startswith(key + '\t')]


class Outlast(unittest.TestCase):
    @unittest.skipUnless(shutil.which(CC) and (ARM or shutil.which('qemu-aarch64')), 'needs an ARM64 compiler, and qemu-aarch64 elsewhere than on ARM64 Linux')
    def test_host(self):
        with tempfile.TemporaryDirectory() as d:
            h = subprocess.run([sys.executable, str(ROOT / 'dm/games/game.py'), 'header', '0100DE70085E8000', str(Path(d, 'game_profile.h'))], capture_output=True, text=True, encoding='utf-8')
            self.assertEqual(h.returncode, 0, h.stderr)
            Path(d, 'layout.c').write_text(LAYOUT, encoding='utf-8', newline='')
            for src, want in ((TESTS / 't_sdk_word.c', 'ok'), (TESTS / 't_ue3_ansi.c', 'ok'), (Path(d, 'layout.c'), '0 1 1')):
                with self.subTest(src=src.name):
                    exe = str(Path(d, src.stem))
                    b = subprocess.run([CC, '-std=gnu11', '-O1', '-w', '-D_GNU_SOURCE', '-D__ANDROID__=1', '-include', 'stdbool.h', '-ffunction-sections', '-fdata-sections', '-I', d, '-I', str(ROOT / 'dm/host'), str(src), '-o', exe, '-Wl,--gc-sections', '-lpthread', '-lm'],
                                       capture_output=True, text=True)
                    self.assertEqual(b.returncode, 0, b.stderr[-3000:])
                    r = subprocess.run([exe] if ARM else ['qemu-aarch64', '-L', '/usr/aarch64-linux-gnu', exe], capture_output=True, text=True, timeout=60)
                    self.assertEqual((r.returncode, r.stdout.strip().splitlines()[-1:]), (0, [want]), r.stdout + r.stderr)

    def test_profiles(self):
        for g, (main, store) in GAMES.items():
            with self.subTest(game=g):
                self.assertEqual(rows(g, 'game.tsv', 'address_space'), [['39']])
                (row,), (build,) = rows(g, 'game.tsv', 'ue_malloc'), rows(g, 'game.tsv', 'build')
                self.assertEqual((row[0], row[1], row[2]), (main, 'UE3_ANSI', '0x0'))
                self.assertIn('sdk=' + SDK, build)
                cut = [c for c in rows(g, 'patches.tsv', 'cut') if c[0] == main and int(c[1], 16) == int(row[4], 16)]
                self.assertEqual([int.from_bytes(bytes.fromhex(c[3]), 'little') for c in cut], [int(row[5], 16)], 'the cut that prepared games have')
                self.assertEqual([c[2:4] for c in rows(g, 'patches.tsv', 'obs') if c[0] == main and int(c[1], 16) == store], [['0x15', 'f9000100']], 'the gate, the object in x0')


if __name__ == '__main__':
    unittest.main()
