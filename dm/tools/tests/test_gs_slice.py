"""DM_VK_GS_LAYER (Mali engine): a geometry shader that only picks the layer is told from every other one, the vertex shader that takes its place draws one layer, and draw_layers makes
the draw once per layer (vka_gsslice.h, vka_draw.c)."""  # 3DECKER-NX
import base64
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
import zlib

ROOT = Path(__file__).resolve().parents[3]
MALI = ROOT / 'dm/gfx/vk_android_mali'
# Hand-written Maxwell code of the shape of Unreal's WriteToSlice pair, through the project's translator and its Android passes (the GL depth step included): the vertex shader hands the
# instance on as the bits of output 1.x, the geometry shader makes them the layer
GS = (
    'eNp9lutvFVUUxec+W1ooVQtNSRFaGGJFqxI1JgRNowma8AEl8SOll07p1b5sb0nTNIRE8f1AJYQQQprgC5+ohBBCSBNQ8IECgkIF9c/wi4lnz/x23Z7M5Tan5+611tmzZ89e0+ayK2qCXCaQz19B8rklyAYZ9nvYW9jXsHeyZ9'
    '1eHxSDb9y+fsOmDZ1jld7O+x+4V/I0BLk4n+RaGMyPo9VuDfaUhwS/1a0mt1a61eyWXKPVrTvcanRq0S6Ov+fj75pLuaWGW+KW5C+4n7Nu7x3s3jbQ3RuNVPodUgwWOGxsfGRkeLTSXRrv64tGgxhf7nAn3BiNPh2NVqIJuUYR'
    'PIAbHitXysNDDq2J8Yzi5aHKpvJklJxJuGzCPTpQHnmsPFbpGdoazXE5uPGBgTmu4OpfmeBxU6SmsEpNYZWawpvUFN6kprBKTetdTWfJKR+Jc3E+6XcS1/4vzgV1XOdxdwd1nFvBrlgGrNFgWbDdBsuBTRssD3bEYAWwGYMVwT'
    'YW/sNqwLYUktplFtrNvUncZmKZy9tN3EScIW72+BaPb409EQTz6M1y0xudq3rTG52penbFsmA5g+XA8uQOTe4wJXeYkjtMyR16uRe536LXelcTy7na2KfJTCi22EV59M3uW4E8mqsIlzG55Lk8Qa5atDWcn8ezzMe9rZubnxzP'
    'vQBfS5+T/Pm4fqlH9GuJF4DpdRvII9ddSK4GzjfOva+S8428pzImbiIW/SJT01riZjCNW4hFr++pIvwS3nlaz1Lu2darsyX8srmeyEreU9prObsMXRv91vtqJ0cb123nvZshT5iSR86toraQc6t4Pwt2m6uyI86ZC+50ewdn7u'
    'Y55rkHudfNzJHw3VzX8iUzGxJHpgcS95sejvFdz8t+Jkn/SJM79a37cp9TyC7vsQfdnXXwt0c+UuvfTneX27tcpVLPFvqx2ax15O6BV+1WT1sy2l541fZ52shot8Grtuxp+432Gfgu1w3RPstc+rUOwKlu0OhsnUNwqhtmrv18'
    'I3Cqe66KbhROdPJ8KsyJ6h52z6NCL1Wz3WhKaLbTQ9VMGE2EZoLeqWbSaPrRTNKzLvfsRTOFL7WWKXql/A54rWMHPVJ+Jz7W8zvpzRTz+Tw9EK6VWM6K/8+Z+tbxbvwO/Mn4P4Ag+B4sa7AfwGTWd4H9CC7zPt+9/QQ775b8/7'
    'WGPGfQHXaVCf8TPjgP/5TDpYaf4fS6Uvs58FnnRp3LF5jLUspz3wWv2hc9rZ25l+BV+7Kntd54BV61r3pa643X4HVGX2fmS16tb8Cp7k2js3W+Bae63cy8n+9tONW9U0X3LpzO654Ub+yhl6rZm+KNvfRQNftSvLGP3qlmf4o3'
    '9tMzne0DnjcO0CvlD3reOEiPlJ/2vDFNb9Qbh+iBeuOQ8caFFG9cBFcfXAKz3vgFzHrjMrj1xhXjjUtwl403fsUbV+DVG7/BXTTeuABuvfEecxmleON9eNV+4GntzH0Ir9qPPK31xmF41X7saa03PoHXGf2UmY+8Wj+DU93nRm'
    'fr/AJOdUeYeT/fl3Cq+6qK7ms4ndejKd44Si9VcyzFG8fooWqOp3jjOL1TzYkUb5ygZzrbJz1vnKRXyp/yvHGKHik/43ljht6oN07TA/XGaeONqyneuAauPpgFs974Hcx64zq49cYN441ZuOvGG3/gjRvw6o0/4a4Zb1wFF2/8'
    '49ZDQSb4Fyu4ZnM=')
VS = (
    'eNptVllPU0EUntu7FCkgi6ASFBBcEhJUokYDtSCFgqCCDRIXUoEWKelGF0TDgzHx3Z/gq2/+BH+WLyaeM/c79UB6yWTut8y5Z84sxY2MRY3rGH4+mfDpMRHjoL+N/jL6KfST6Fd6jImZwJQIp1bTq5O1enby3v07HKfLuDYexz'
    'pvOuz7DWrF7TzbTTe1XmqXqA1S66c2RG2Mmk9/FeqzxcyHQiabq9T3iQlMJ3G1RqVSrtYzO429vVzVWH6EeDKu5aqvctV67pjjB+ANtHItX8+XS8RGLe8Iny/V0/nPuXBMqEVCbb6QryTztfp2aTfX1FxojUKhqaWMZ/N18D3G'
    'ro0XzpNx2ynsmnZ8Z4lm0I5xY+iFc8B1Ky4C7rviXHA/FOeB+6U4H9xvxQXg1vz/XBTcez/Mnet+Tc2N8ajCnN9VhXuBHeD+MzqveYzaBPAg8HJPiIdOjXeba8L5yZrGVK1kPWPohYuAcxXngvPsnvOsX2JOAPO4Nrsfw3UUbo'
    'CQB/9FevMRR2IF0BwVi2u5jFht8EYx/hzq79n5tjfX3MVa+dB5nHhHyB1DPuyfBu4Ex3oX4vjQu7CHHIV7gdnfp745DdwPjvUBeAPoAzi3jsKDCvfhLLuY9xXMMaLqIuvL+nCzBtzCcyu15bHDyGO0mVP4nVHsU+b6KPq43Zeu'
    'uU79OMbcQr094EfAAXLhfkbVIo54HnTuE3Z3fEmIf1btF9afKMx6Us2V8aKq5RK+peMXw+GJCzSqTC93yc093ykPqBLjuDv54bn9Id9N6udI43wfow4z9t21OGH1wOpz0GfR2DOHvMUzrzwSZ/6MZ0F5kvAsnPGklGcRnlQzH9'
    '/Ofxn7kT1x1OApePGswDOjPKvgxfMMnqTyPAcvnhfwLCrPGnjJeb1FfdaRk3jSLeqTRk7i2WhRnw3kJJ7NFvXZRE6S82ucT12fN+DF8xYeXZ934GVfbOEcy5y2EEf0DHSZTwYx4ti32zjnJ4i/A070XZx70bPgTqDvYYzgfXi+'
    '2l9tY/Lw7KucDnB3zKq4BXg5xwNg9vM9c6jqGcedXAW/TojH18BFFFcHx+fyG7gGeD6PHXTrMndEjf9hmUKcInw/aQasf8Q5PYL+knjO4RiafJdzPwT/l26Ah8Yx/wAW65JQ')
COPY = """#version 450
layout(triangles%s) in; layout(triangle_strip, max_vertices = %d) out;
layout(location = 0) in vec4 a[3]; layout(location = 2) in vec4 b[3]; layout(location = 0) out vec4 x; layout(location = 2) out vec4 y;
void main() { for (int i = 0; i < 1; i++) {} %s EndPrimitive(); }
"""
V = 'gl_Position = gl_in[%d].gl_Position; x = a[%d]; y = b[%d]; gl_Layer = floatBitsToInt(%s); EmitVertex();'
def verts(at=('b[0].y', 'b[1].y', 'b[2].y'), order=(0, 1, 2)): return ' '.join(V % (o, o, o, l) for o, l in zip(order, at))
NO = {'another order': verts(order=(1, 0, 2)), 'a layer of another vertex': verts(('b[0].y', 'b[0].y', 'b[2].y')), 'two components': verts(('b[0].y', 'b[1].x', 'b[2].y')),
      'a layer that is computed': verts(tuple(f'b[{i}].y * 2.0' for i in range(3))), 'a position that is computed': verts().replace('gl_in[1].gl_Position;', 'gl_in[1].gl_Position * 2.0;'),
      'a choice': 'if (b[0].y > 0.0) { ' + verts() + ' }'}
HARNESS = r'''
#include "vka_gsslice.h"
static uint32_t *rd(const char *f, size_t *n) { FILE *h = fopen(f, "rb"); if (!h) exit(3); uint32_t *b = malloc(1 << 18); *n = fread(b, 1, 1 << 18, h) / 4; fclose(h); return b; }
int main(int c, char **v) {   // <gs> ...: each answer; "-" <vs> <slice> <out>: the vertex shader for that slice
    char e[200]; size_t n, on;
    if (c == 5 && v[1][0] == '-') {
        uint32_t *w = rd(v[2], &n), *o = vka_spv_vs_slice(w, n, atoi(v[3]), &on, e, sizeof e);
        for (size_t k = 0; k < n; k++) { size_t x; char f[200]; uint32_t *s = malloc(k * 4 + 4); memcpy(s, w, k * 4); free(vka_spv_vs_slice(s, k, 5, &x, f, sizeof f)); free(s); }   // (cut short: no read past the end)
        free(w); if (!o) { puts(e); return 1; }
        size_t x; if (vka_spv_vs_slice(o, on, 5, &x, e, sizeof e)) return 4;   // once: the block is there
        FILE *h = fopen(v[4], "wb"); fwrite(o, 4, on, h); fclose(h); free(o); return 0;
    }
    for (int i = 1; i < c; i++) {
        uint32_t *w = rd(v[i], &n); int s = vka_spv_gs_slice(w, n, e, sizeof e); printf("%d %s\\n", s, s ? "" : e);
        for (size_t k = 0; k < n; k++) { char f[200]; uint32_t *t = malloc(k * 4 + 4); memcpy(t, w, k * 4); if (vka_spv_gs_slice(t, k, f, sizeof f) && k < n - 1) return 5; free(t); }
        free(w);
    }
    return 0;
}
'''.replace('\\\\n', '\\n')


def unpack(s): return zlib.decompress(base64.b64decode(s))


class GsSlice(unittest.TestCase):
    def test_wired(self):   # off by default, only on a device without the stage; the stand-in's layer is pushed and each layer drawn; no pipeline list takes the shader that has no module
        draw, shader, pso = ((MALI / f).read_text(encoding='utf-8') for f in ('vka_draw.c', 'vka_shader.c', 'vka_pso.c'))
        self.assertIn('(!V.geom && VKA_ENV("DM_VK_GS_LAYER", 0))) { draw_layers(', draw)
        self.assertLess(draw.index('if (sh[2] && sh[2]->slice)'), draw.index('int prim = dw ? dw->prim : di->prim, expand = 0;'))
        self.assertIn('(g_lg_step = vka_vsl_of(sh[0]->key, sh[0]->e->key) ? 1 :', draw)
        self.assertIn('if (sl && VKA_ENV("DM_VK_GS_LAYER", 0)) {', shader)
        self.assertIn('if (slice) vs_slice(key, slice, w, nb);', shader)
        self.assertEqual(pso.count('|| sh[s]->slice'), 2)
        self.assertIn('"DM_VK_GS_LAYER"', (MALI / 'vka_ctl.c').read_text(encoding='utf-8'))

    def build(self, d):
        cc = shutil.which('clang') or shutil.which('gcc')
        if not cc: self.skipTest('no C compiler')
        (d / 't.c').write_text(HARNESS, encoding='utf-8')
        subprocess.run([cc, '-std=gnu11', '-Wall', '-Wextra', '-Werror', '-O1', '-I', str(MALI), str(d / 't.c'), '-o', str(d / 't')], check=True)
        return lambda *a: subprocess.run([str(d / 't'), *map(str, a)], capture_output=True, text=True)

    def test_translated_pair(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t); run = self.build(d); (d / 'g').write_bytes(unpack(GS)); (d / 'v').write_bytes(unpack(VS))
            r = run(d / 'g'); self.assertEqual((r.returncode, r.stdout.strip()), (0, '5'))   # 1 + 4 * 1 + 0
            r = run('-', d / 'v', 5, d / 'o'); self.assertEqual(r.returncode, 0, r.stdout)
            r2 = run('-', d / 'v', 5 + 8, d / 'o2'); self.assertEqual(r2.returncode, 1); self.assertIn('no output at location 3', r2.stdout)
            r = run('-', d / 'g', 5, d / 'o2'); self.assertEqual(r.returncode, 1)   # not a vertex shader
            if shutil.which('spirv-val'): subprocess.run(['spirv-val', '--target-env', 'vulkan1.1', str(d / 'o')], check=True)

    @unittest.skipUnless(shutil.which('glslangValidator'), 'no glslangValidator')
    def test_other_geometry_shaders_are_refused(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t); run = self.build(d)
            def ask(body, mode='', n=3):
                (d / 'x.geom').write_text((COPY % (mode, n, body)).replace('for (int i = 0; i < 1; i++) {} ', '')); subprocess.run(['glslangValidator', '-V', str(d / 'x.geom'), '-o', str(d / 'x')], check=True, capture_output=True)
                r = run(d / 'x'); self.assertEqual(r.returncode, 0, r.stderr); return r.stdout.strip()
            self.assertEqual(ask(verts()), str(1 + 4 * 2 + 1))   # whole vectors, as another compiler writes them
            for name, body in NO.items():
                with self.subTest(name): self.assertTrue(ask(body).startswith('0 '), name)
            self.assertTrue(ask(verts(), ', invocations = 2').startswith('0 '))
            self.assertTrue(ask(verts() + ' EndPrimitive(); ' + verts(), n=6).startswith('0 '))   # a cube shadow's second triangle


if __name__ == '__main__': unittest.main()
