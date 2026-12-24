"""DM_DLSS_FACTOR's values and the DLSS input sizes made from them (dm/gfx/nvn/nvn_dlss.h), and the order of the game's answers in hle_nvn.c."""
import shutil
import subprocess
import tempfile
from pathlib import Path
import unittest

NVN = Path(__file__).resolve().parents[3] / 'dm/gfx/nvn'
MAIN = r'''
#include "nvn_dlss.h"
#include <stdio.h>
int main(int c, char **v) {
    float f[2]; if (!nvn_dlss_factor_parse(v[1], f)) { puts("unset"); return 0; }
    printf("%dx%d %dx%d\n", nvn_dlss_div(1536, f[0]), nvn_dlss_div(864, f[0]), nvn_dlss_div(1536, f[1]), nvn_dlss_div(864, f[1])); return 0;
}
'''


class DlssFactor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cc = shutil.which('clang') or shutil.which('cc') or shutil.which('gcc')
        if not cc: raise unittest.SkipTest('no C compiler')
        cls.tmp = tempfile.TemporaryDirectory(); d = Path(cls.tmp.name); cls.exe = d / 'dlss.exe'; (d / 'main.c').write_text(MAIN)
        subprocess.run([cc, '-O1', '-Wall', '-Werror', f'-I{NVN}', '-o', str(cls.exe), str(d / 'main.c')], check=True)

    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()

    def out(self, v): return subprocess.run([str(self.exe), v], capture_output=True, text=True, check=True).stdout.strip()

    def test_sizes(self):
        for v, want in {'2': '768x432 768x432', '3': '512x288 512x288', '1': '1536x864 1536x864', '4': '384x216 384x216', '2.5': '615x346 615x346',
                        '2,3': '768x432 512x288', '2.4': '640x360 640x360'}.items():
            self.assertEqual(self.out(v), want, v)

    def test_refused(self):   # as if unset: the game's own method
        for v in ('', '0', '0.5', '5', 'x', '3,2', '2,', '2,5', '2x', 'nan'): self.assertEqual(self.out(v), 'unset', v)

    def test_answer_order(self):   # PRAGMATA's main+0x44ece14 raises its size to the second pair and lowers it to the third
        s = (NVN / 'hle_nvn.c').read_text(encoding='utf-8')
        self.assertIn('int *ow, int *oh, int *minw, int *minh, int *maxw, int *maxh, float *sharp', s)


if __name__ == '__main__': unittest.main()
