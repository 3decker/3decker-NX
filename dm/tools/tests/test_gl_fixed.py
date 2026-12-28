"""OpenGL 1.x's fixed pipeline over OpenGL ES 3 (UnMetal, DM_GL_FIXED): the matrices, the environment's table and the quads of vka_glff.h in C on this computer, its two shaders
through the NDK's glslc when there is one, and that no other game gets one of these names."""
import glob
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

DM = Path(__file__).resolve().parents[2]
VKA = DM / 'gfx/vk_android'
CC = next((c for c in ('clang', 'cc', 'gcc') if shutil.which(c)), None)
SRC = r'''
#undef NDEBUG
#include <assert.h>
#include <stdio.h>
#include "vka_glff.h"
static int near_(float a, float b) { return fabsf(a - b) < 1e-5f; }
static void at(const float *m, float x, float y, float z, float *o) { for (int k = 0; k < 4; k++) o[k] = m[k] * x + m[4 + k] * y + m[8 + k] * z + m[12 + k]; }
int main(int argc, char **argv) {
    if (argc > 1) { fputs(argv[1][0] == 'v' ? FF_VS : FF_FS, stdout); return 0; }
    static ff_state f; ff_init(&f); float o[4], mvp[16];
    assert(f.color[3] == 1 && f.afunc == 0x207 && f.env[7] == FF_MODULATE && ff_cur(&f, 0) == &f.mv);
    /* a 1600x900 picture with its first row on top, turned a quarter about its middle */
    f.mode = FF_PROJECTION; assert(ff_ortho(ff_top(ff_cur(&f, 0)), 0, 1600, 900, 0, -1, 1));
    f.mode = FF_MODELVIEW; float *m = ff_top(ff_cur(&f, 0)); ff_translate(m, 800, 450, 0); ff_rotate(m, 90, 0, 0, 2);
    ff_mul(mvp, ff_top(&f.pr), ff_top(&f.mv));
    at(mvp, 0, 0, 0, o); assert(near_(o[0], 0) && near_(o[1], 0) && near_(o[3], 1));
    at(mvp, 450, 0, 0, o); assert(near_(o[0], 0) && near_(o[1], -1));        /* x to y: down, where y grows downwards */
    assert(!ff_ortho(mvp, 1, 1, 0, 1, 0, 1) && !ff_frustum(mvp, -1, 1, -1, 1, 0, 1));
    float p[16]; ff_ident(p); assert(ff_frustum(p, -1, 1, -1, 1, 1, 3));
    at(p, 0, 0, -1, o); assert(near_(o[2] / o[3], -1)); at(p, 0, 0, -3, o); assert(near_(o[2] / o[3], 1));   /* GL's clip space, as OpenGL ES's */
    assert(ff_push(&f.mv)); ff_ident(ff_top(&f.mv)); ff_scale(ff_top(&f.mv), 2, 3, 4); at(ff_top(&f.mv), 1, 1, 1, o); assert(o[0] == 2 && o[1] == 3 && o[2] == 4);
    assert(ff_pop(&f.mv) && near_(ff_top(&f.mv)[12], 800) && !ff_pop(&f.mv));
    int n = 0; while (ff_push(&f.mv)) n++; assert(n == FF_DEPTH - 1);
    f.mode = FF_TEXTURE; assert(ff_cur(&f, 3) == &f.tx[3] && ff_cur(&f, 40) == &f.tx[0]);
    assert(ff_env_index(FF_MODULATE) == 0 && ff_env_index(FF_ADD) == 4 && ff_env_index(0x8570) == -1);
    assert(ff_base(0x1906) == 2 && ff_base(0x1907) == 1 && ff_base(0x1908) == 3 && ff_base(0x8058) == 3 && ff_es_ifmt(0x8040) == 0x1909 && ff_es_ifmt(0x1908) == 0x1908);
    int q; assert(ff_prim(7, &q) == 4 && q && ff_prim(8, &q) == 5 && !q && ff_prim(9, &q) == 6 && ff_prim(4, &q) == 4 && !q);
    uint32_t ix[12]; const uint16_t s[9] = {5, 6, 7, 8, 1, 2, 3, 4, 9};
    assert(ff_quads(ix, 10, 7, NULL, 0) == 6 && ix[0] == 10 && ix[2] == 12 && ix[3] == 10 && ix[5] == 13);
    assert(ff_quads(ix, 0, 9, s, 2) == 12 && ix[1] == 6 && ix[5] == 8 && ix[6] == 1 && ix[11] == 4);
    return 0;
}
'''


def glslc():
    hit = shutil.which('glslc')
    if hit: return hit
    for r in (os.environ.get('ANDROID_NDK_HOME'), os.path.join(os.environ.get('ANDROID_HOME') or os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Android', 'Sdk'), 'ndk', '*')):
        for f in sorted(glob.glob(os.path.join(r, 'shader-tools', '*', 'glslc*'))) if r else []: return f


class GlFixed(unittest.TestCase):
    @unittest.skipUnless(CC, 'no C compiler')
    def test_tables_and_shaders(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t); (t / 't.c').write_text(SRC, encoding='utf-8')
            r = subprocess.run([CC, '-std=gnu11', '-Wall', '-Wno-unused-function', '-Werror', '-I', str(VKA), '-o', str(t / 't.exe'), str(t / 't.c'), '-lm'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(subprocess.run([str(t / 't.exe')]).returncode, 0)
            tool = glslc()
            if not tool: self.skipTest('no glslc: the shaders were not compiled')
            for stage, arg in (('vertex', 'v'), ('fragment', 'f')):
                src = subprocess.run([str(t / 't.exe'), arg], capture_output=True, text=True).stdout
                self.assertTrue(src.startswith('#version 300 es\n'))
                (t / 's.glsl').write_text(src.replace('#version 300 es', '#version 310 es', 1), encoding='utf-8')   # glslc's lowest for SPIR-V; the same language here
                r = subprocess.run([tool, f'-fshader-stage={stage}', '--target-env=opengl', '-fauto-map-locations', '-fauto-bind-uniforms', '-o', str(t / 's.spv'), str(t / 's.glsl')], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stderr)

    def test_names_only_with_the_option(self):
        s = (VKA / 'vka_glff.inc').read_text(encoding='utf-8'); w = (VKA / 'vka_glwin.inc').read_text(encoding='utf-8')
        self.assertNotIn('PLAT_TABLE(', s)   # nothing in the table every game sees
        self.assertEqual(w.count('g_glff[i].fn'), 1)
        self.assertIn('ff_on() && i < sizeof g_glff', w)
        names = re.findall(r'\bEF?\((\w+)[,)]', s[s.index('static const glw_ent g_glff[]'):s.index('#undef E\n')])
        self.assertEqual(len(names), len(set(names)))
        for n in ('glVertexPointer', 'glColorPointer', 'glTexCoordPointer', 'glEnableClientState', 'glMatrixMode', 'glLoadIdentity', 'glRotatef', 'glTexEnvi', 'glTexEnvf', 'glDrawArrays'): self.assertIn(n, names)

    def test_only_unmetal(self):
        on = [p.parent.name for p in (DM / 'games').glob('*/game.tsv') if 'DM_GL_FIXED' in p.read_text(encoding='utf-8')]
        self.assertEqual(on, ['01008F4014A74000'])


if __name__ == '__main__':
    unittest.main()
