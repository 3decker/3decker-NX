"""A pass of 1x colour targets with a multisampled depth target (Civilization VII, DM_VK_MIXED_DEPTH): what vka_mixdepth.h decides, in C on this computer, and that both Switch 1
engines keep it behind the option, resolve before a pass is over and never drop a shadow's store."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

DM = Path(__file__).resolve().parents[2]
ENGINES = [DM / 'gfx' / d for d in ('vk_android', 'vk_android_mali')]
CC = next((c for c in ('clang', 'cc', 'gcc') if shutil.which(c)), None)
SRC = r'''
#undef NDEBUG
#include <assert.h>
#include "vka_mixdepth.h"
int main(void) {
    vkmd_ext d = {1920, 1080, 1}, half = {960, 540, 1}, two = {1920, 1080, 2}; int im = 0, other = 0;
    assert(vkmd_target_ok(0, 1, 0, d, d));
    assert(!vkmd_target_ok(1, 1, 0, d, d) && !vkmd_target_ok(0, 4, 0, d, d) && !vkmd_target_ok(0, 1, 1, d, d));   /* integer, multisampled already, 3D */
    assert(!vkmd_target_ok(0, 1, 0, half, d) && !vkmd_target_ok(0, 1, 0, two, d));
    assert(vkmd_clear_covers(0, 0, 1920, 1080, 1, d) && !vkmd_clear_covers(1, 0, 1919, 1080, 1, d) && !vkmd_clear_covers(0, 0, 1920, 1079, 1, d) && !vkmd_clear_covers(0, 0, 1920, 1080, 2, d));
    vkmd_own none = {0}, o = {&im, 0x55, 1, 2, 7};
    assert(!vkmd_holds(&none, &im, 0, 0, 0, 1) && !vkmd_holds(&none, 0, 0, 0, 0, 1));
    assert(vkmd_holds(&o, &im, 1, 2, 0x55, 8));                                                                   /* opened again, nothing written between */
    assert(!vkmd_holds(&o, &im, 1, 2, 0x55, 9) && !vkmd_holds(&o, &im, 1, 2, 0x55, 7));                           /* written since */
    assert(!vkmd_holds(&o, &other, 1, 2, 0x55, 8) && !vkmd_holds(&o, &im, 0, 2, 0x55, 8) && !vkmd_holds(&o, &im, 1, 0, 0x55, 8) && !vkmd_holds(&o, &im, 1, 2, 0x56, 8));
    o.gen = 0xffff; assert(vkmd_holds(&o, &im, 1, 2, 0x55, 0));                                                   /* the count wraps */
    return 0;
}
'''


class MixedDepth(unittest.TestCase):
    @unittest.skipUnless(CC, 'no C compiler')
    def test_rules(self):
        for e in ENGINES:
            with tempfile.TemporaryDirectory() as t:
                (Path(t) / 't.c').write_text(SRC, encoding='utf-8')
                r = subprocess.run([CC, '-std=gnu11', '-Wall', '-Werror', '-I', str(e), '-o', str(Path(t) / 't.exe'), str(Path(t) / 't.c')], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertEqual(subprocess.run([str(Path(t) / 't.exe')]).returncode, 0)

    def test_one_header(self):
        self.assertEqual(*[(e / 'vka_mixdepth.h').read_bytes() for e in ENGINES])

    def test_engines(self):
        for e in ENGINES:
            s = (e / 'vka_draw.c').read_text(encoding='utf-8')
            self.assertEqual(s.count('VKA_ENV("DM_VK_MIXED_DEPTH", 0)'), 1)   # off unless asked
            self.assertIn('im->samples == samples || (samples == 1 && VKA_ENV("DM_VK_MIXED_DEPTH", 0))', s)   # and equal counts never reach the new path
            self.assertIn('if (v && samples && im->samples != samples && !msrt_upgrade(', s)
            end = s[s.index('void vka_rp_end(void) {'):]
            end = end[:end.index('\n}\n')]
            self.assertLess(end.index('vkCmdEndRendering'), end.index('msrt_flush()'))
            self.assertLess(end.index('vka_barrier_stages('), end.index('msrt_flush()'))
            up = s[s.index('static int msrt_upgrade('):]
            up = up[:up.index('\n}\n')]
            self.assertIn('R.catt[i] = NULL', up)
            self.assertIn('if (uses != 1) return 0;', up)
            t = (e / 'vka_tex.c').read_text(encoding='utf-8')
            core = re.search(r'\nstatic void img_written_core\(vka_img \*im, int color_level, int bc_mode, const bc_rect \*rc, const char \*file, int line\) \{.*?\n\}\n', t, re.S).group(0)
            self.assertEqual(core.count('im->wgen++'), 1)

    def test_only_civilization(self):
        on = [p.parent.name for p in (DM / 'games').glob('*/game.tsv') if 'DM_VK_MIXED_DEPTH' in p.read_text(encoding='utf-8')]
        self.assertEqual(on, ['0100C3601518C000'])


if __name__ == '__main__':
    unittest.main()
