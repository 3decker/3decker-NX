"""3DECKER-NX: floor_mode() (vka_dev.c), the GPU clock floor's mode by default: automatic (DM_VK_GPU_FLOOR_AUTO 1) on "highest only" kernels, else the fixed
floor; under DM_VK_POWER_SAVE=1 automatic with every floor, except for a profile with gpu_floor fixed; a set switch wins;
no floor at all (neither the queue hint nor a KGSL context) is -1. Both engines: dm/ (Switch 1) and s2/ (Switch 2)."""
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
GAMES = {'dm': ROOT / 'dm/games/game.py', 's2': ROOT / 's2/dm/games/game.py'}
SOURCES = {'dm': ROOT / 'dm/gfx/vk_android/vka_dev.c', 's2': ROOT / 's2/dm/gfx/vk_android/vka_dev.c'}


def floor_mode_text(path):
    src = path.read_text(encoding='utf-8')
    start = src.index('static int floor_mode(void) {')
    return src[start:src.index('\n}\n', start) + 3]


HARNESS = r'''
#include <assert.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
static struct { void *perf_hint; } V;
static int g_kg_n, g_kg_host;
static int VKA_ENV(const char *k, int d) { const char *e = getenv(k); return e && *e ? atoi(e) : d; }
#define VLOG(...) ((void)0)
%(FN)s
int main(void) {
    static int hint;
    assert(floor_mode() == -1);   // no floor: neither the queue hint nor a KGSL context of the device's own
    V.perf_hint = &hint;   // the system driver's VK_QCOM_queue_perf_hint
    printf("hint %%d\n", floor_mode());
    V.perf_hint = NULL; g_kg_n = 1; g_kg_host = 0;   // KGSL, gen8 (GMU DCVS)
    printf("gen8 %%d\n", floor_mode());
    g_kg_host = 1;   // KGSL, "highest only" (8 Gen 2 / 8 Gen 3 with Turnip)
    printf("host %%d\n", floor_mode());
    return 0;
}
'''


class FloorMode(unittest.TestCase):
    def test_both_engines_share_the_rule(self):
        self.assertEqual(floor_mode_text(SOURCES['dm']), floor_mode_text(SOURCES['s2']))
        self.assertIn('!DM_GAME_GPU_FLOOR_FIXED && VKA_ENV("DM_VK_POWER_SAVE", 0) > 0', floor_mode_text(SOURCES['dm']))

    def run_mode(self, fixed, env):
        cc = shutil.which('cc')
        with tempfile.TemporaryDirectory(prefix='floor-mode-') as td:
            src, exe = Path(td) / 'm.c', Path(td) / 'm'
            src.write_text(HARNESS % {'FN': floor_mode_text(SOURCES['dm'])}, encoding='utf-8', newline='')
            r = subprocess.run([cc, '-std=c11', '-Wall', '-Werror', f'-DDM_GAME_GPU_FLOOR_FIXED={fixed}', str(src), '-o', str(exe)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            out = subprocess.run([str(exe)], capture_output=True, text=True, check=True, env={**os.environ, **env}).stdout
            return dict(line.split() for line in out.splitlines())

    @unittest.skipUnless(shutil.which('cc'), 'C compiler required')
    def test_defaults_and_the_switch(self):
        env = {'DM_VK_GPU_FLOOR_AUTO': '', 'DM_VK_POWER_SAVE': ''}
        save = {'DM_VK_GPU_FLOOR_AUTO': '', 'DM_VK_POWER_SAVE': '1'}
        self.assertEqual(self.run_mode(0, env), {'hint': '0', 'gen8': '0', 'host': '1'}, 'the fixed floor except on "highest only" kernels')
        self.assertEqual(self.run_mode(0, save), {'hint': '1', 'gen8': '1', 'host': '1'}, 'power save: automatic with every floor')
        self.assertEqual(self.run_mode(1, save), {'hint': '0', 'gen8': '0', 'host': '1'}, 'gpu_floor fixed does not take it')
        self.assertEqual(self.run_mode(0, {'DM_VK_GPU_FLOOR_AUTO': '0', 'DM_VK_POWER_SAVE': '1'}), {'hint': '0', 'gen8': '0', 'host': '0'}, 'a set switch wins (Always max)')
        self.assertEqual(self.run_mode(1, {'DM_VK_GPU_FLOOR_AUTO': '1'}), {'hint': '1', 'gen8': '1', 'host': '1'}, 'a set switch wins over the profile')

    def header(self, engine, rows):
        gid = '0100000000AB0000' if engine == 'dm' else '04000000000AB000'
        tsv = (f'title_id\t{gid}\nname\tTest\nprogram_id\t{gid}\nmodules\tmain\nromfs_marker\tromfs.img\n'   # as test_game_profile.py's
               'mem_reserve\t0x100000\nmem_alias\t0x100000\nmem_stack\t0x100000\napp_pool\t0x100000\n')
        with tempfile.TemporaryDirectory() as d:
            Path(d, gid).mkdir()
            (Path(d, gid) / 'game.tsv').write_text(tsv + rows, encoding='utf-8', newline='')
            r = subprocess.run([sys.executable, '-I', str(GAMES[engine]), 'header', gid, str(Path(d, gid) / 'game.h')], env={**os.environ, 'DM_GAMES_DIR': d},
                               capture_output=True, text=True)
            return r.returncode, r.stdout + r.stderr, (Path(d, gid) / 'game.h').read_text(encoding='utf-8') if r.returncode == 0 else ''

    def test_profile_key(self):
        for engine in ('dm', 's2'):
            with self.subTest(engine=engine):
                rc, out, h = self.header(engine, '')
                self.assertEqual(rc, 0, out)
                self.assertIn('#define DM_GAME_GPU_FLOOR_FIXED 0', h)
                rc, out, h = self.header(engine, 'gpu_floor\tauto\n')
                self.assertIn('#define DM_GAME_GPU_FLOOR_FIXED 0', h)
                rc, out, h = self.header(engine, 'gpu_floor\tfixed\n')
                self.assertEqual(rc, 0, out)
                self.assertIn('#define DM_GAME_GPU_FLOOR_FIXED 1', h)
                rc, out, _ = self.header(engine, 'gpu_floor\thigh\n')
                self.assertNotEqual(rc, 0)
                self.assertIn('gpu_floor must be auto or fixed', out)


if __name__ == '__main__':
    unittest.main()
