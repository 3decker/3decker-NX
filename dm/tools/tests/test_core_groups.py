"""core_groups.h (Processor cores): Performance does not take the small cores of two-cluster chips for middle ones by their clock; Saver leaves out the one or two fastest, or nothing."""
import shutil, subprocess, tempfile, unittest
from pathlib import Path
REPO = Path(__file__).resolve().parents[3]
CC = shutil.which('clang') or shutil.which('gcc') or shutil.which('cc')
MAIN = """#include <stdio.h>
#include <stdlib.h>
#include "core_groups.h"
int main(int c, char **v) { long k[16], p[16]; unsigned char g[16]; int n = (c - 1) / 2, mid;
    for (int i = 0; i < n; i++) { k[i] = atol(v[1 + i]); p[i] = atol(v[1 + n + i]); }
    int f = core_groups(k, p, n, g, &mid); printf("%d %d ", f, mid); for (int i = 0; i < n; i++) putchar('0' + g[i]);
    int s = core_saver(k, p, n, g); printf(" %d ", s); for (int i = 0; i < n; i++) putchar('0' + g[i]); return 0; }
"""


@unittest.skipUnless(CC, 'no C compiler')
class CoreGroups(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(); d = Path(cls.tmp.name); (d / 'm.c').write_text(MAIN); cls.exe = str(d / 'm.exe')
        subprocess.run([CC, '-std=gnu11', '-Wall', '-Werror', '-I', str(REPO / 'android/app/src/main/cpp'), str(d / 'm.c'), '-o', cls.exe], check=True)

    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()

    def both(self, khz, cap):
        o = subprocess.run([self.exe, *map(str, khz + cap)], check=True, capture_output=True, text=True).stdout.split()
        return ' '.join(o[:3]), ' '.join(o[3:])

    def groups(self, khz, cap): return self.both(khz, cap)[0]

    # name, clocks in MHz, capacities, Performance (fast, middle, kinds), Saver (cores used, which). Clocks: published figures, the 8300's and 9300's not checked again; capacities: read from a phone for the 8 Gen 3
    # (Fold 6), typical figures of the same core types for the others (no phone of theirs here)
    CHIPS = (
        ('Helio G99, 2 + 6', [2000] * 6 + [2200] * 2, [380] * 6 + [1024] * 2, '2 0 00000011', '0 00000000'),
        ('Dimensity 7300, 4 + 4', [2000] * 4 + [2500] * 4, [350] * 4 + [1024] * 4, '4 0 00001111', '0 00000000'),
        ('Dimensity 8300, 4 + 3 + 1', [2200] * 4 + [3200] * 3 + [3350], [330] * 4 + [970] * 3 + [1024], '1 3 00002221', '7 11111110'),
        ('Dimensity 9300, 4 + 3 + 1', [2000] * 4 + [2850] * 3 + [3250], [480] * 4 + [900] * 3 + [1024], '1 3 00002221', '7 11111110'),
        ('Dimensity 9300, its Cortex-A720 rated over half', [2000] * 4 + [2850] * 3 + [3250], [540] * 4 + [900] * 3 + [1024], '1 3 00002221', '7 11111110'),
        ('Exynos 1380, 4 + 4', [2000] * 4 + [2400] * 4, [350] * 4 + [1024] * 4, '4 0 00001111', '0 00000000'),
        ('Snapdragon 8 Gen 3 (Fold 6), 2 + 3 + 2 + 1', [2265] * 2 + [3148] * 3 + [2956] * 2 + [3398], [369] * 2 + [897] * 3 + [842] * 2 + [1024], '1 5 00222221', '7 11111110'),
        ('Snapdragon 8 Elite, 6 + 2', [3530] * 6 + [4320] * 2, [800] * 6 + [1024] * 2, '2 6 22222211', '6 11111100'),
    )

    def test_real_layouts(self):
        for name, mhz, cap, perf, saver in self.CHIPS:
            with self.subTest(name): self.assertEqual(self.both([m * 1000 for m in mhz], cap), (perf, saver))

    def test_saver_never_leaves_only_small_cores(self):
        for name, mhz, cap, perf, saver in self.CHIPS:
            used = saver.split()[1]
            if '1' in used: self.assertGreaterEqual(sum(1 for u, k in zip(used, perf.split()[2]) if u == '1' and k == '2'), 3, name)
        self.assertEqual(self.both([2000000] * 4 + [2500000] * 4, [0] * 8)[1], '0 00000000', 'no capacities: a small core can pass for a middle one, so no Saver')
        self.assertEqual(self.both([0] * 8, [0] * 8)[1], '0 00000000')
        self.assertEqual(self.both([3000000] * 8, [1024] * 8)[1], '0 00000000', 'every core alike')

    def test_choice_keeps_what_the_player_had(self):
        java = (REPO / 'android/app/src/main/java/dev/nxnative/android/Cores.java').read_text(encoding='utf-8')
        self.assertIn('static int of(boolean pin, boolean saver) { return pin ? PERFORMANCE : saver ? SAVER : AUTO; }', java)   # the old switch on: Performance; off: Auto
        self.assertIn('PIN = "pin_threads"', java)   # the old switch's own key

    def test_chips(self):   # as in 2.0.0
        fold = self.groups([2265600] * 2 + [3148800] * 3 + [2956800] * 2 + [3398400], [369] * 2 + [897] * 3 + [842] * 2 + [1024])
        self.assertEqual(fold, '1 5 00222221')
        self.assertEqual(self.groups([2000000] * 6 + [2200000] * 2, [380] * 6 + [1024] * 2), '2 0 00000011', 'Helio G99')
        self.assertEqual(self.groups([2000000] * 4 + [2500000] * 4, [350] * 4 + [1024] * 4), '4 0 00001111', 'Dimensity 7300')
        self.assertEqual(self.groups([3530000] * 6 + [4320000] * 2, [800] * 6 + [1024] * 2), '2 6 22222211', '8 Elite')

    def test_without_capacities(self):   # an older kernel: the clocks decide, as before
        self.assertEqual(self.groups([1800000] * 4 + [2800000] * 4, [0] * 8), '4 0 00001111')
        self.assertEqual(self.groups([2000000] * 4 + [2500000] * 4, [0] * 8), '4 4 22221111')
        self.assertEqual(self.groups([0] * 8, [0] * 8), '0 0 00000000')

    def test_switch_2_copy(self):
        a, b = (REPO / p / 'android/app/src/main/cpp/core_groups.h' for p in ('.', 's2')); self.assertEqual(a.read_bytes(), b.read_bytes())


if __name__ == '__main__': unittest.main()
