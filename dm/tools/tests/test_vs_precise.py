"""DM_VK_VS_PRECISE: vs_precise of both engines marks the multiplies and adds of a module that places vertices NoContraction, once each, and leaves pixel and compute modules and
the program's own fused multiply-add alone (vka_vsprecise.h)."""  # 3DECKER-NX
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
# A position as the translator writes it: FMUL and FADD as OpFMul and OpFAdd, FFMA as a GLSL Fma, one result already NoContraction; an OpLine and a name before the types
VERT = '''OpCapability Shader
%glsl = OpExtInstImport "GLSL.std.450"
OpMemoryModel Logical GLSL450
OpEntryPoint Vertex %main "main" %pos %in
OpName %main "main"
OpDecorate %pos BuiltIn Position
OpDecorate %in Location 0
OpDecorate %sub NoContraction
%void = OpTypeVoid
%fn = OpTypeFunction %void
%float = OpTypeFloat 32
%v4 = OpTypeVector %float 4
%pv4 = OpTypePointer Output %v4
%iv4 = OpTypePointer Input %v4
%pos = OpVariable %pv4 Output
%in = OpVariable %iv4 Input
%one = OpConstant %float 1
%half = OpConstant %float 0.5
%main = OpFunction %void None %fn
%l = OpLabel
%v = OpLoad %v4 %in
%x = OpCompositeExtract %float %v 0
%y = OpCompositeExtract %float %v 1
%mx = OpFMul %float %x %half
%my = OpFMul %float %y %half
%s = OpFAdd %float %mx %my
%sub = OpFSub %float %s %one
%neg = OpFNegate %float %sub
%f = OpExtInst %float %glsl Fma %x %half %neg
%d = OpDot %float %v %v
%q = OpFDiv %float %d %f
%vs = OpVectorTimesScalar %v4 %v %q
OpStore %pos %vs
OpReturn
OpFunctionEnd
'''
HARNESS = r'''
#include <assert.h>
#include <stdio.h>
#include "vka_vsprecise.h"
enum { DMSH_VK_STAGE_VS, DMSH_VK_STAGE_TCS, DMSH_VK_STAGE_TES, DMSH_VK_STAGE_GS, DMSH_VK_STAGE_FS, DMSH_VK_STAGE_CS, DMSH_VK_STAGE_TS, DMSH_VK_STAGE_MS };
static int g_on, g_logs;
static int VKA_ENV(const char *k, int d) { assert(!strcmp(k, "DM_VK_VS_PRECISE") && d == 0); return g_on; }
static const char *stage_name(int s) { (void)s; return "?"; }
#define atomic_fetch_add(p, v) __atomic_fetch_add((int *)(p), v, 5)
#define VLOG(...) (g_logs++, (void)snprintf((char[256]){0}, 256, __VA_ARGS__))
@FN@
static uint32_t *copy(const uint32_t *w, size_t nb) { uint32_t *o = malloc(nb); memcpy(o, w, nb); return o; }
int main(int argc, char **argv) {
    static uint32_t in[4096]; FILE *f = fopen(argv[1], "rb"); size_t nb = fread(in, 1, sizeof in, f), n = nb; fclose(f); assert(argc == 3 && nb > 20);
    uint32_t *w = copy(in, nb);
    vs_precise(1, DMSH_VK_STAGE_VS, &w, &n); assert(n == nb && !memcmp(w, in, nb));   // off
    g_on = 1;
    vs_precise(1, DMSH_VK_STAGE_FS, &w, &n); vs_precise(1, DMSH_VK_STAGE_CS, &w, &n); assert(n == nb && !g_logs);
    vs_precise(1, DMSH_VK_STAGE_VS, &w, &n); assert(n > nb && g_logs == 1);
    f = fopen(argv[2], "wb"); fwrite(w, 1, n, f); fclose(f);
    size_t n2 = n; vs_precise(1, DMSH_VK_STAGE_GS, &w, &n2); assert(n2 == n && g_logs == 1);   // once
    free(w);
    for (size_t cut = 0; cut < nb / 4; cut++) { size_t on; int m; uint32_t *c = copy(in, cut * 4 + 4); free(vka_spv_vs_precise(c, cut, &on, &m)); free(c); }   // cut short: nothing read past it
    return 0;
}
'''


def ops(b):
    w = struct.unpack('<%dI' % (len(b) // 4), b); i = 5; out = []
    while i < len(w): out.append((w[i] & 0xffff, w[i + 1:i + (w[i] >> 16)])); i += w[i] >> 16
    return out


class VsPrecise(unittest.TestCase):
    @unittest.skipUnless(shutil.which('cc') and shutil.which('spirv-as') and shutil.which('spirv-val'), 'C compiler and SPIR-V tools required')
    def test_both_engines(self):
        for engine in ('vk_android', 'vk_android_mali'):
            with self.subTest(engine=engine), tempfile.TemporaryDirectory() as tmp:
                t = Path(tmp); src = (ROOT / 'dm/gfx' / engine / 'vka_shader.c').read_text(encoding='utf-8')
                (t / 'v.spvasm').write_text(VERT)
                subprocess.run(['spirv-as', '--target-env', 'vulkan1.1', str(t / 'v.spvasm'), '-o', str(t / 'v.spv')], check=True)
                fn = re.search(r'^static void vs_precise\(.*?^}$', src, re.M | re.S)[0]
                (t / 't.c').write_text(HARNESS.replace('@FN@', fn), encoding='utf-8')
                subprocess.run(['cc', '-g', '-fsanitize=address,undefined', '-Wall', '-Werror', '-I', str(ROOT / 'dm/gfx/vk_android'), str(t / 't.c'), '-o', str(t / 't')], check=True)
                subprocess.run([str(t / 't'), str(t / 'v.spv'), str(t / 'o.spv')], check=True)
                subprocess.run(['spirv-val', '--target-env', 'vulkan1.1', str(t / 'o.spv')], check=True)
                was, now = ops((t / 'v.spv').read_bytes()), ops((t / 'o.spv').read_bytes())
                want = sorted(a[1] for o, a in was if o in (127, 129, 131, 133, 142, 148))
                self.assertEqual(len(want), 7)
                self.assertEqual(sorted(a[0] for o, a in now if o == 71 and a[1] == 42), want)   # each once, the Fma and the division not
                self.assertEqual([x for x in now if not (x[0] == 71 and x[1][1] == 42)], [x for x in was if not (x[0] == 71 and x[1][1] == 42)])   # and nothing else changed
                # every module from the library's words passes there, before the capture and the other rewrites
                prep = re.search(r'^static void prep_words_raw\(.*?^}$', src, re.M | re.S)[0]
                self.assertLess(prep.index('vs_precise(key, e->stage, w, nb);'), prep.index('vka_tf_prep('))


if __name__ == '__main__':
    unittest.main()
