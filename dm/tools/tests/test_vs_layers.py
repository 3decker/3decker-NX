"""DM_VK_VS_LAYERS (Mali engine): a vertex module stores its layer less the push constant base, a pixel module that reads the layer adds it back, every other module stays as it is, and
draw_layers makes the draw again over the targets from each later group's first layer on (vka_vslayers.h, vka_draw.c)."""  # 3DECKER-NX
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
MALI = ROOT / 'dm/gfx/vk_android_mali'
HEAD = {'vs': 'OpCapability Shader\nOpCapability ShaderLayer\n', 'fs': 'OpCapability Shader\nOpCapability Geometry\n'}
VERT = '''OpMemoryModel Logical GLSL450
OpEntryPoint Vertex %main "main" %pos %layer %idx
OpDecorate %pos BuiltIn Position
OpDecorate %layer BuiltIn Layer
OpDecorate %idx BuiltIn InstanceIndex
%void = OpTypeVoid
%fn = OpTypeFunction %void
%float = OpTypeFloat 32
%int = OpTypeInt 32 1
%v4 = OpTypeVector %float 4
%pv4 = OpTypePointer Output %v4
%pint = OpTypePointer Output %int
%iint = OpTypePointer Input %int
%pos = OpVariable %pv4 Output
%layer = OpVariable %pint Output
%idx = OpVariable %iint Input
%one = OpConstant %float 1
%p = OpConstantComposite %v4 %one %one %one %one
%main = OpFunction %void None %fn
%l = OpLabel
%i = OpLoad %int %idx
OpStore %pos %p
OpStore %layer %i
OpReturn
OpFunctionEnd
'''
FRAG = '''OpMemoryModel Logical GLSL450
OpEntryPoint Fragment %main "main" %layer %col
OpExecutionMode %main OriginUpperLeft
OpDecorate %layer BuiltIn Layer
OpDecorate %layer Flat
OpDecorate %col Location 0
%void = OpTypeVoid
%fn = OpTypeFunction %void
%float = OpTypeFloat 32
%int = OpTypeInt 32 1
%iint = OpTypePointer Input %int
%pf = OpTypePointer Output %float
%layer = OpVariable %iint Input
%col = OpVariable %pf Output
%main = OpFunction %void None %fn
%l = OpLabel
%i = OpLoad %int %layer
%f = OpConvertSToF %float %i
OpStore %col %f
OpReturn
OpFunctionEnd
'''
HARNESS = r'''
#include <assert.h>
#include <stdio.h>
#include "vka_vslayers.h"
enum { DMSH_VK_STAGE_VS, DMSH_VK_STAGE_TCS, DMSH_VK_STAGE_TES, DMSH_VK_STAGE_GS, DMSH_VK_STAGE_FS, DMSH_VK_STAGE_CS, NVN_X };
static int g_on, g_logs;
static int VKA_ENV(const char *k, int d) { assert(!strcmp(k, "DM_VK_VS_LAYERS") && d == 0); return g_on; }
static const char *stage_name(int s) { (void)s; return "?"; }
#define atomic_fetch_add(p, v) __atomic_fetch_add((int *)(p), v, 5)
#define VLOG(...) (g_logs++, (void)snprintf((char[256]){0}, 256, __VA_ARGS__))
typedef struct { int x; } tex_t, vka_dstate, p_scissor, p_draw, p_draw_idx;
@VIEW@
@RT@
static void draw_body(vka_dstate *d, const p_set_rt *rt, int has_rt, const p_scissor *sc, int has_sc, const p_draw *dw, const p_draw_idx *di);
#define _Atomic
@LAYER@
@DRAW@
static struct { int32_t base; p_set_rt rt; } g_d[16]; static int g_n, g_layers;
static void draw_body(vka_dstate *d, const p_set_rt *rt, int has_rt, const p_scissor *sc, int has_sc, const p_draw *dw, const p_draw_idx *di) {
    (void)d; (void)sc; (void)has_sc; (void)dw; (void)di; assert(has_rt); g_d[g_n].base = g_lbase; g_d[g_n++].rt = *rt; g_lg_step = (uint32_t)g_on; g_lg_left = g_layers > g_on ? (uint32_t)g_layers : 0; }
int main(int argc, char **argv) {
    assert(argc == 4); int st = argv[1][0] == 'v' ? DMSH_VK_STAGE_VS : DMSH_VK_STAGE_FS;
    static uint32_t in[4096]; FILE *f = fopen(argv[2], "rb"); size_t nb = fread(in, 1, sizeof in, f), n = nb; fclose(f); assert(nb > 20);
    uint32_t *w = malloc(nb); memcpy(w, in, nb);
    layer_base(1, st, &w, &n); assert(n == nb && !memcmp(w, in, nb));   // off
    g_on = 8; layer_base(1, DMSH_VK_STAGE_GS, &w, &n); layer_base(1, DMSH_VK_STAGE_CS, &w, &n); assert(n == nb);
    assert(vka_spv_layer_reads_base(w, n / 4));
    layer_base(1, st, &w, &n); assert(n > nb && g_logs == 1);
    f = fopen(argv[3], "wb"); fwrite(w, 1, n, f); fclose(f);
    size_t n2 = n; layer_base(1, st, &w, &n2); assert(n2 == n && !vka_spv_layer_reads_base(w, n / 4)); free(w);   // once: the block is there
    for (size_t cut = 0; cut < nb / 4; cut++) { size_t on; uint32_t *c = malloc(cut * 4 + 4); memcpy(c, in, cut * 4); free(vka_spv_layer_base(c, cut, &on)); free(c); }
    // the draws: 32 layers from the target's 4th, a colour target with its own view and one without, a depth target of 32
    tex_t a, b, z; p_set_rt rt; memset(&rt, 0, sizeof rt); rt.n = 3; rt.color[0] = &a; rt.color[2] = &b; rt.depth = &z;
    rt.has_cview[0] = 1; rt.cview[0].set_layers = 1; rt.cview[0].min_layer = 4; rt.cview[0].nlayers = 32; rt.cview[0].set_format = 1; rt.cview[0].format = 7;
    g_layers = 20; draw_layers(NULL, &rt, 1, NULL, 0, NULL, NULL); assert(g_n == 3 && !g_lbase && !g_lg_left);
    for (int i = 0; i < 3; i++) {
        p_set_rt *r = &g_d[i].rt; assert(g_d[i].base == 8 * i); if (!i) { assert(!memcmp(r, &rt, sizeof rt)); continue; }
        assert(r->cview[0].min_layer == 4 + 8 * i && r->cview[0].nlayers == 32 - 8 * i && r->cview[0].format == 7 && r->cview[0].set_format);
        assert(!r->has_cview[1] && r->has_cview[2] && r->cview[2].set_layers && r->cview[2].min_layer == 8 * i && !r->cview[2].nlayers && !r->cview[2].set_format && !r->cview[2].set_levels);
        assert(r->has_dview && r->dview.min_layer == 8 * i);
    }
    g_n = 0; g_layers = 8; draw_layers(NULL, &rt, 1, NULL, 0, NULL, NULL); assert(g_n == 1);   // within reach: once
    return 0;
}
'''


def ops(b):
    w = struct.unpack('<%dI' % (len(b) // 4), b); i = 5; out = []
    while i < len(w): out.append((w[i] & 0xffff, w[i + 1:i + (w[i] >> 16)])); i += w[i] >> 16
    return out


class VsLayers(unittest.TestCase):
    def test_wired(self):   # the base is pushed before the draw, the layouts hold it, and no instanced run swallows such a draw
        draw, pso = ((MALI / f).read_text(encoding='utf-8') for f in ('vka_draw.c', 'vka_pso.c'))
        self.assertIn('int icand = !lay.lbase && ', draw)
        self.assertLess(draw.index('vk.vkCmdPushConstants(g_cb, lay.layout, lay.lbase, 0, 4, &g_lbase);'), draw.index('    // The draw\n'))
        self.assertIn('if (sh[st] && sh[st]->lbase) k.pc |=', pso)

    @unittest.skipUnless(shutil.which('cc') and shutil.which('spirv-as') and shutil.which('spirv-val'), 'C compiler and SPIR-V tools required')
    def test_modules_and_draws(self):
        cut = lambda p, rx: re.search(rx, p.read_text(encoding='utf-8'), re.M | re.S)[0]
        obj = ROOT / 'dm/gfx/nvn/nvn_obj.h'
        c = HARNESS.replace('@VIEW@', cut(obj, r'^typedef struct \{ uint8_t set_levels.*?\} view_t;')).replace('@RT@', cut(obj, r'^typedef struct \{ int32_t n; const tex_t \*color.*?\} p_set_rt;'))
        c = c.replace('@LAYER@', cut(MALI / 'vka_shader.c', r'^static void layer_base\(.*?^}$')).replace('@DRAW@', cut(MALI / 'vka_draw.c', r'^static int32_t g_lbase;.*?(?=^void vka_draw\()'))
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp); (t / 't.c').write_text(c, encoding='utf-8')
            subprocess.run(['cc', '-g', '-fsanitize=address,undefined', '-Wall', '-Werror', '-Wno-unused-variable', '-I', str(MALI), str(t / 't.c'), '-o', str(t / 't')], check=True)
            for st, asm in (('vs', VERT), ('fs', FRAG)):
                for env in ('vulkan1.1', 'vulkan1.2'):   # SPIR-V 1.3, and 1.5 with every global in the interface
                    if env == 'vulkan1.1' and st == 'vs': head = 'OpCapability Shader\nOpCapability ShaderViewportIndexLayerEXT\nOpExtension "SPV_EXT_shader_viewport_index_layer"\n'
                    else: head = HEAD[st]
                    with self.subTest(stage=st, env=env):
                        (t / 'i.spvasm').write_text(head + asm)
                        subprocess.run(['spirv-as', '--target-env', env, str(t / 'i.spvasm'), '-o', str(t / 'i.spv')], check=True)
                        subprocess.run(['spirv-val', '--target-env', env, str(t / 'i.spv')], check=True)
                        subprocess.run([str(t / 't'), st, str(t / 'i.spv'), str(t / 'o.spv')], check=True)
                        subprocess.run(['spirv-val', '--target-env', env, str(t / 'o.spv')], check=True)
                        was, now = ops((t / 'i.spv').read_bytes()), ops((t / 'o.spv').read_bytes())
                        layer = next(a[0] for o, a in was if o == 71 and a[1:] == (11, 9))
                        pc = next(a[1] for o, a in now if o == 59 and a[2] == 9); loads = {a[1]: a[2] for o, a in now if o == 61}; chain = {a[1]: a[2] for o, a in now if o == 65}
                        if st == 'vs':
                            val = next(a[1] for o, a in was if o == 62 and a[0] == layer); new = next(a[1] for o, a in now if o == 62 and a[0] == layer)
                            _, r, x, y = next(a for o, a in now if o == 130); self.assertEqual((r, x), (new, val))
                        else:
                            old = next(a[1] for o, a in was if o == 61 and a[2] == layer); _, r, x, y = next(a for o, a in now if o == 128)
                            self.assertEqual((r, loads[x]), (old, layer))
                        self.assertEqual(chain[loads[y]], pc)


if __name__ == '__main__':
    unittest.main()
