"""A pixel shader's second blend source made while the game runs (dm/gfx/vk_android/vka_dualsrc.h, for both Android engines): colour output 1 moved to Location 0, Index 1 as the packer's
vk_android_spv.py dual_source does for an output it moves whole, a module that has it already left as it is, and both engines asking for it where the library has no such module."""
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'dm/gfx/tools'))
MAIN = r'''
#include "vka_dualsrc.h"
#include <stdio.h>
int main(int c, char **v) {
    if (c == 4) { printf("%d\n", vka_dual_shape((uint32_t)atoi(v[1]), (uint32_t)atoi(v[2]), (uint32_t)atoi(v[3]))); return 0; }
    FILE *f = fopen(v[1], "rb"); static uint32_t b[4096]; size_t n = fread(b, 4, 4096, f); fclose(f);
    uint32_t *w = malloc(n * 4); memcpy(w, b, n * 4); int r = vka_spv_dual_source(&w, &n);
    f = fopen(v[2], "wb"); fwrite(w, 4, n, f); fclose(f); free(w); return r ? 0 : 10;
}
'''


def module(locations):
    """A pixel shader writing one float vec2 output at each location"""
    def op(o, *w): return [(len(w) + 1) << 16 | o, *w]
    ids = [20 + i for i in range(len(locations))]
    name = struct.unpack('<2I', b'main\0\0\0\0')
    w = op(17, 1) + op(14, 0, 1) + op(15, 4, 1, *name, *ids) + op(16, 1, 7)
    for i, l in zip(ids, locations): w += op(71, i, 30, l)
    w += op(19, 2) + op(33, 3, 2) + op(22, 4, 32) + op(23, 5, 4, 2) + op(32, 6, 3, 5) + op(43, 4, 7, 0x3f800000) + op(44, 5, 8, 7, 7)
    for i in ids: w += op(59, 6, i, 3)
    w += op(54, 2, 1, 0, 3) + op(248, 9)
    for i in ids: w += op(62, i, 8)
    w += op(253) + op(56)
    return struct.pack(f'<{len(w) + 5}I', 0x07230203, 0x10300, 0, 40, 0, *w)


class DualSource(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cc = shutil.which('cc') or shutil.which('clang')
        if not cc: raise unittest.SkipTest('no C compiler')
        cls.tmp = tempfile.TemporaryDirectory(); cls.d = Path(cls.tmp.name); cls.exe = cls.d / 'dual'
        (cls.d / 'm.c').write_text(MAIN, encoding='utf-8')
        r = subprocess.run([cc, '-std=c11', '-O1', '-Wall', '-I', str(REPO / 'dm/gfx/vk_android'), str(cls.d / 'm.c'), '-o', str(cls.exe)], capture_output=True, text=True)
        if r.returncode: raise AssertionError(r.stderr)

    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()

    def made(self, data):
        (self.d / 'in').write_bytes(data); r = subprocess.run([str(self.exe), str(self.d / 'in'), str(self.d / 'out')])
        self.assertIn(r.returncode, (0, 10)); return r.returncode == 0, (self.d / 'out').read_bytes()

    def test_output_1_becomes_the_second_source(self):
        import vk_android_spv as spv
        for order in ([0, 1], [1, 0]):
            data = module(order); done, out = self.made(data); self.assertTrue(done)
            m = spv.Module(data); self.assertTrue(spv.dual_source(m)); self.assertEqual(out, m.data())   # the same words as the packer's

    def test_a_module_that_has_it_or_has_no_output_1_is_left(self):
        _, once = self.made(module([0, 1])); self.assertEqual(self.made(once), (False, once))
        one = module([0]); self.assertEqual(self.made(one), (False, one))
        self.assertEqual(self.made(b'not a shader at all.'), (False, b'not a shader at all.'))

    def test_only_float_colours_0_and_1(self):
        for a, want in (((3, 0, 0), 1), ((1, 0, 0), 0), ((7, 0, 0), 0), ((3, 4, 0), 0), ((3, 0, 2), 0)):
            self.assertEqual(int(subprocess.run([str(self.exe), *map(str, a)], capture_output=True, text=True).stdout), want, a)

    def test_on_for_the_six_games_and_off_for_the_others(self):
        on = {p.parent.name for p in (REPO / 'dm/games').glob('*/game.tsv') if 'option.DM_VK_DUAL_MAKE=on' in p.read_text(encoding='utf-8')}
        self.assertEqual(on, {'0100C56010FD8000', '010054E01D878000', '010099F013898000', '0100C49025D3E000', '010026501B4C6000', '0100BDB01A0E6000'})
        for e in ('vk_android', 'vk_android_mali'): self.assertIn('VKA_ENV("DM_VK_DUAL_MAKE", 0)', (REPO / 'dm/gfx' / e / 'vka_shader.c').read_text(encoding='utf-8'))

    def test_world_war_z_lists_the_fog_its_logs_name(self):
        rows = [l.split()[0] for l in (REPO / 'dm/games/010099F013898000/dual_want.tsv').read_text(encoding='utf-8').splitlines() if l.strip() and not l.startswith('#')]
        self.assertEqual(rows, ['380b1265ab53544a', '4a45dc284df83913'])

    def test_both_engines_ask_for_it(self):
        for e in ('vk_android', 'vk_android_mali'):
            d = REPO / 'dm/gfx' / e; s = (d / 'vka_shader.c').read_text(encoding='utf-8'); dr = (d / 'vka_draw.c').read_text(encoding='utf-8')
            self.assertIn('(amask == 1 && vka_shader_dual_made(fs))', dr, e)
            can = re.search(r'static int dual_can\(.*?^}', s, re.M | re.S).group(0)
            self.assertIn('!V.qcom_old', can, e)   # its compiler refuses an output 1 written one component at a time
            after = s[s.index('VkShaderModule vka_shader_module('):]
            self.assertNotRegex(after, r'vka_shlib_module\(s->lib, s->e, (k\.)?variant', e)   # every maker of a pipeline's module goes through fs_module


if __name__ == '__main__':
    unittest.main()
