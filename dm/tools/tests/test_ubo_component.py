"""DM_VK_UBO_COMPONENT: ubo_comp makes a pixel module's uniform reads at a computed component loads of the whole vector and OpVectorExtractDynamic, with the same row and component,
and leaves every other read, other stages and malformed modules alone (vka_ubocomp.h)."""  # 3DECKER-NX
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
# Three uniform reads to rewrite (one through a struct's second member, one with memory operands) and five to leave: a constant component, a computed row alone, a chain loaded
# twice, one loaded later, and a storage buffer's
FRAG = '''OpCapability Shader
OpExtension "SPV_KHR_storage_buffer_storage_class"
OpMemoryModel Logical GLSL450
OpEntryPoint Fragment %main "main" %row %comp %out
OpExecutionMode %main OriginUpperLeft
OpDecorate %row Location 0
OpDecorate %row Flat
OpDecorate %comp Location 1
OpDecorate %comp Flat
OpDecorate %out Location 0
OpDecorate %arr ArrayStride 16
OpDecorate %blk Block
OpMemberDecorate %blk 0 Offset 0
OpMemberDecorate %blk 1 Offset 16
OpDecorate %ubo DescriptorSet 0
OpDecorate %ubo Binding 0
OpDecorate %ssbo DescriptorSet 0
OpDecorate %ssbo Binding 1
%void = OpTypeVoid
%fn = OpTypeFunction %void
%uint = OpTypeInt 32 0
%float = OpTypeFloat 32
%v4 = OpTypeVector %float 4
%n = OpConstant %uint 8
%c0 = OpConstant %uint 0
%c1 = OpConstant %uint 1
%c3 = OpConstant %uint 3
%arr = OpTypeArray %v4 %n
%blk = OpTypeStruct %v4 %arr
%pblk = OpTypePointer Uniform %blk
%sblk = OpTypePointer StorageBuffer %blk
%pf = OpTypePointer Uniform %float
%sf = OpTypePointer StorageBuffer %float
%pin = OpTypePointer Input %uint
%pout = OpTypePointer Output %v4
%ubo = OpVariable %pblk Uniform
%ssbo = OpVariable %sblk StorageBuffer
%row = OpVariable %pin Input
%comp = OpVariable %pin Input
%out = OpVariable %pout Output
%main = OpFunction %void None %fn
%l = OpLabel
%r = OpLoad %uint %row
%i = OpLoad %uint %comp
%k = OpBitwiseAnd %uint %i %c3
%p1 = OpAccessChain %pf %ubo %c1 %r %k
%x1 = OpLoad %float %p1
%p2 = OpInBoundsAccessChain %pf %ubo %c0 %k
%x2 = OpLoad %float %p2
%p3 = OpAccessChain %pf %ubo %c1 %c3 %k
%x3 = OpLoad %float %p3 Aligned 4
%q1 = OpAccessChain %pf %ubo %c1 %r %c3
%y1 = OpLoad %float %q1
%q2 = OpAccessChain %pf %ubo %c1 %r %k
%y2 = OpLoad %float %q2
%y3 = OpLoad %float %q2
%q4 = OpAccessChain %pf %ubo %c1 %c0 %k
%q5 = OpAccessChain %sf %ssbo %c1 %r %k
%y5 = OpLoad %float %q5
%y4 = OpLoad %float %q4
%s1 = OpFAdd %float %x1 %x2
%s2 = OpFAdd %float %s1 %x3
%s3 = OpFAdd %float %y1 %y2
%s4 = OpFAdd %float %y3 %y4
%o = OpCompositeConstruct %v4 %s2 %s3 %s4 %y5
OpStore %out %o
OpReturn
OpFunctionEnd
'''
HARNESS = r'''
#include <assert.h>
#include <stdio.h>
#include "vka_ubocomp.h"
enum { DMSH_VK_STAGE_VS, DMSH_VK_STAGE_FS, DMSH_VK_STAGE_CS };
static int g_on, g_logs;
static int VKA_ENV(const char *k, int d) { assert(!strcmp(k, "DM_VK_UBO_COMPONENT") && d == 0); return g_on; }
#define atomic_fetch_add(p, v) __atomic_fetch_add((int *)(p), v, 5)
#define VLOG(...) (g_logs++, (void)snprintf((char[256]){0}, 256, __VA_ARGS__))
@FN@
static uint32_t *copy(const uint32_t *w, size_t nb) { uint32_t *o = malloc(nb ? nb : 1); memcpy(o, w, nb); return o; }
int main(int argc, char **argv) {
    static uint32_t in[4096]; FILE *f = fopen(argv[1], "rb"); size_t nb = fread(in, 1, sizeof in, f), n = nb, on; int sites; fclose(f); assert(argc == 3 && nb > 20);
    uint32_t *w = copy(in, nb);
    ubo_comp(1, DMSH_VK_STAGE_FS, &w, &n); assert(n == nb && !g_logs);   // off
    g_on = 1;
    ubo_comp(1, DMSH_VK_STAGE_VS, &w, &n); ubo_comp(1, DMSH_VK_STAGE_CS, &w, &n); assert(n == nb && !memcmp(w, in, nb) && !g_logs);
    ubo_comp(1, DMSH_VK_STAGE_FS, &w, &n); assert(n > nb && g_logs == 1);
    f = fopen(argv[2], "wb"); fwrite(w, 1, n, f); fclose(f);
    size_t n2 = n; ubo_comp(1, DMSH_VK_STAGE_FS, &w, &n2); assert(n2 == n && g_logs == 1);   // once
    free(w);
    for (size_t cut = 0; cut < nb / 4; cut++) { uint32_t *c = copy(in, cut * 4); free(vka_spv_ubo_component(c, cut, &on, &sites)); free(c); }   // cut short: nothing read past it
    for (size_t at = 3; at < nb / 4; at++) for (int b = 0; b < 3; b++) {   // a word changed: refused or rewritten, nothing read or written outside
        uint32_t *c = copy(in, nb); c[at] = b == 0 ? 0xffffffffu : b == 1 ? 0 : c[at] + 1; free(vka_spv_ubo_component(c, nb / 4, &on, &sites)); free(c);
    }
    return 0;
}
'''
CHAIN, IN_BOUNDS, LOAD, EXTRACT, POINTER = 65, 66, 61, 77, 32


def ops(b):
    w = struct.unpack('<%dI' % (len(b) // 4), b); i = 5; out = []
    while i < len(w): out.append((w[i] & 0xffff, w[i + 1:i + (w[i] >> 16)])); i += w[i] >> 16
    return out


class UboComponent(unittest.TestCase):
    @unittest.skipUnless(shutil.which('cc') and shutil.which('spirv-as') and shutil.which('spirv-val'), 'C compiler and SPIR-V tools required')
    def test_reads(self):
        src = (ROOT / 'dm/gfx/vk_android/vka_shader.c').read_text(encoding='utf-8')
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp); (t / 'f.spvasm').write_text(FRAG)
            subprocess.run(['spirv-as', '--target-env', 'vulkan1.1', str(t / 'f.spvasm'), '-o', str(t / 'f.spv')], check=True)
            fn = re.search(r'^static void ubo_comp\(.*?^}$', src, re.M | re.S)[0]
            (t / 't.c').write_text(HARNESS.replace('@FN@', fn), encoding='utf-8')
            subprocess.run(['cc', '-g', '-fsanitize=address,undefined', '-Wall', '-Wextra', '-Werror', '-I', str(ROOT / 'dm/gfx/vk_android'), str(t / 't.c'), '-o', str(t / 't')], check=True)
            subprocess.run([str(t / 't'), str(t / 'f.spv'), str(t / 'o.spv')], check=True)
            subprocess.run(['spirv-val', '--target-env', 'vulkan1.1', str(t / 'o.spv')], check=True)
            was, now = ops((t / 'f.spv').read_bytes()), ops((t / 'o.spv').read_bytes())
        loads = [a for o, a in was if o == LOAD]; chains = {a[1]: a for o, a in was if o in (CHAIN, IN_BOUNDS)}
        new_chains = {a[1]: a for o, a in now if o in (CHAIN, IN_BOUNDS)}; new_loads = {a[1]: a for o, a in now if o == LOAD}
        got = {a[1]: a for o, a in now if o == EXTRACT}
        want = [a for a in loads if a[2] in chains][:3]   # x1, x2 and x3: the first three reads through a chain
        self.assertEqual(sorted(got), sorted(a[1] for a in want))
        for a in want:   # the same value: the vector at the same indices, and the same last index taken from it
            old = chains[a[2]]; ext = got[a[1]]; load = new_loads[ext[2]]; chain = new_chains[load[2]]
            self.assertEqual((ext[0], ext[3]), (a[0], old[-1])); self.assertEqual(chain[2:], old[2:-1]); self.assertEqual(load[3:], a[3:])
        kept = [x for x in was if not (x[0] in (CHAIN, IN_BOUNDS) and x[1][1] in {a[2] for a in want}) and not (x[0] == LOAD and x[1][1] in got)]
        made = {load for a in want for load in (got[a[1]][2], new_loads[got[a[1]][2]][2])}
        rest = [x for x in now if x[0] != EXTRACT and not (x[0] in (CHAIN, IN_BOUNDS, LOAD) and x[1][1] in made)]
        pointers = [x for x in rest if x not in kept]
        self.assertEqual([(o, a[1]) for o, a in pointers], [(POINTER, 2)])   # one new type: a Uniform pointer to the vector
        self.assertEqual([x for x in rest if x not in pointers], kept)       # and nothing else changed
        prep = re.search(r'^static void prep_words_raw\(.*?^}$', src, re.M | re.S)[0]   # every module from the library's words passes there
        self.assertLess(prep.index('ubo_vec(key, e->stage, w, nb);'), prep.index('ubo_comp(key, e->stage, w, nb);'))
        self.assertLess(prep.index('ubo_comp(key, e->stage, w, nb);'), prep.index('vka_tf_prep('))


if __name__ == '__main__':
    unittest.main()
