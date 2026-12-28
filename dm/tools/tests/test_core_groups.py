"""core_groups.h ("Use fast cores"): the small cores of two-cluster chips are not taken for middle ones by their clock."""
import shutil, subprocess, tempfile, unittest
from pathlib import Path
REPO = Path(__file__).resolve().parents[3]
CC = shutil.which('clang') or shutil.which('gcc') or shutil.which('cc')
MAIN = """#include <stdio.h>
#include <stdlib.h>
#include "core_groups.h"
int main(int c, char **v) { long k[16], p[16]; unsigned char g[16]; int n = (c - 1) / 2, mid;
    for (int i = 0; i < n; i++) { k[i] = atol(v[1 + i]); p[i] = atol(v[1 + n + i]); }
    int f = core_groups(k, p, n, g, &mid); printf("%d %d ", f, mid); for (int i = 0; i < n; i++) putchar('0' + g[i]); return 0; }
"""


@unittest.skipUnless(CC, 'no C compiler')
class CoreGroups(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(); d = Path(cls.tmp.name); (d / 'm.c').write_text(MAIN); cls.exe = str(d / 'm.exe')
        subprocess.run([CC, '-std=gnu11', '-Wall', '-Werror', '-I', str(REPO / 'android/app/src/main/cpp'), str(d / 'm.c'), '-o', cls.exe], check=True)

    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()

    def groups(self, khz, cap):
        return subprocess.run([self.exe, *map(str, khz + cap)], check=True, capture_output=True, text=True).stdout

    def test_chips(self):   # capacities of the Fold 6 as read from the phone; the others' are typical figures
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
