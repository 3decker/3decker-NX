"""3DECKER-NX: ranges the GPU is given that go on past the end of the memory segment they start in (DM_VK_SHORT_RANGE; vka_short.h, vka_draw.c short_fix, vka_mem.c vka_mem_short,
the Mali engine's join_shadow). The functions as they are in the Vulkan hosts, compiled with stand-ins for what they call.

With a Vulkan device (Linux: lavapipe is enough) short_ranges.c also runs a compute shader over a storage buffer across two segments, bound as before and as now.
SHORT_RANGES_BENCH=1 prints what a binding costs."""
import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import hostcc

REPO = Path(__file__).resolve().parents[3]
CC = shutil.which('clang') or shutil.which('gcc') or shutil.which('cc')
HOSTS = {'std': 'dm/gfx/vk_android', 'mali': 'dm/gfx/vk_android_mali', 's2': 's2/dm/gfx/vk_android'}


def function(src, head):
    """The function whose definition starts a line with head: that line alone when it closes there, else up to the first line that is a brace"""
    m = re.search('^' + head + r'[^\n;]*\{', src, re.M)
    assert m, head
    line = src[m.start():src.index('\n', m.start()) + 1]
    return line if re.search(r'\}\s*(//.*)?$', line) else src[m.start():src.index('\n}\n', m.start()) + 3]


def pieces(host):
    d = REPO / HOSTS[host]
    draw, mem = ((d / f).read_text(encoding='utf-8') for f in ('vka_draw.c', 'vka_mem.c'))
    out = ['#include "%s"\n' % (d / 'vka_short.h').as_posix()]
    out.append('static uint64_t g_late_left; static inline int nvn_pool_missed(uint64_t a, uint64_t *left) { (void)a; (void)left; (void)g_late_left; return 0; }\n' if host == 's2' else
               'static inline int nvn_pool_missed(uint64_t a) { (void)a; return 0; }\n')   # 3DECKER-NX: a pool not registered, which only the log asks for; Switch 2's also places it late (DM_VK_PLACE_LATE, off)
    out.append(re.search(r'^static struct \{ int n, at; struct .*\} g_srt;[^\n]*\n', draw, re.M)[0])
    out += [function(draw, h) for h in (r'static void short_reset\(void\) ', r'static int short_copy\(', r'static int short_fix\(')]
    out.append(function(draw, r'static int ssbo_desc\('))
    if host == 'mali': out.append(function(mem, r'static int join_shadow_on\('))
    out.append(function(mem, r'int vka_mem_short\('))
    if host == 'mali':
        out += [function(mem, r'static void join_finish\(seg_t \*sp, seg_t \*old, int cnt, seglist \*l\) '), function(mem, r'static int join_shadow\(')]
    return ''.join(out)


@unittest.skipUnless(CC, 'no C compiler')
class ShortRanges(unittest.TestCase):
    def build(self, host, t, *more):
        (Path(t) / 'engine.inc').write_text(pieces(host), encoding='utf-8', newline='\n')
        exe = Path(t) / 't.exe'
        r = hostcc.run([str(CC), '-std=gnu11', '-O2', '-Wno-unused-function', '-DHOST_' + host, '-I', t, '-I', str(REPO / 'dm/third_party/vulkan-headers/include'), *more,
                        '-o', str(exe), str(REPO / 'dm/tools/tests/short_ranges.c'), *(['-ldl'] if more else [])], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return exe

    def test_the_functions_of_each_engine(self):
        for host in HOSTS:
            with self.subTest(host=host), tempfile.TemporaryDirectory() as t:
                r = hostcc.subprocess.run([str(self.build(host, t))], capture_output=True, text=True, timeout=120)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                if os.environ.get('SHORT_RANGES_BENCH'): print(host, r.stdout)

    def test_the_games_whose_copy_mode_joins(self):
        on = {p.parent.name for p in (REPO / 'dm/games').glob('*/game.tsv') if re.search(r'^mali_copy_join\ton$', p.read_text(encoding='utf-8'), re.M)}
        self.assertEqual(on, {'01008FE00E2F6000', '010055D009F78000', '01004D300C5AE000', '010089C00DA6A000'})   # those with reports it explains, and the Asian release of the first
        for gid, want in (('01008FE00E2F6000', '1'), ('010085500130A000', '0')):
            with tempfile.TemporaryDirectory() as t:
                h = Path(t) / 'game.h'
                hostcc.subprocess.run([sys.executable, '-X', 'utf8', '-I', str(REPO / 'dm/games/game.py'), 'header', gid, str(h)], check=True, capture_output=True, timeout=120)
                self.assertRegex(h.read_text(encoding='utf-8'), r'(?m)^#define DM_GAME_MALI_COPY_JOIN %s\b' % want)

    def test_one_header(self):
        h = {(REPO / d / 'vka_short.h').read_text(encoding='utf-8') for d in HOSTS.values()}
        self.assertEqual(len(h), 1)

    @unittest.skipUnless(sys.platform.startswith('linux'), 'a Vulkan device is looked for on Linux')
    def test_on_a_device(self):
        with tempfile.TemporaryDirectory() as t:
            r = hostcc.subprocess.run([str(self.build('std', t, '-DWITH_VK'))], capture_output=True, text=True, timeout=120)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            if os.environ.get('SHORT_RANGES_BENCH'): print(r.stdout)
            if 'skipped' in r.stdout: self.skipTest(r.stdout.strip().splitlines()[-1])


if __name__ == '__main__': unittest.main()
