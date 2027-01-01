"""DM_VK_DENORM_CMP: denorm_cmp of both engines writes `0.0 < (abs(x) < FLT_MIN ? 0.0 : x)` as `x >= FLT_MIN`, in place, and leaves every compare that is not that one; the two forms
give the same answer for every kind of value (vka_denormcmp.h)."""  # 3DECKER-NX
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
VERT = '''OpCapability Shader
%glsl = OpExtInstImport "GLSL.std.450"
OpMemoryModel Logical GLSL450
OpEntryPoint Vertex %main "main" %pos
OpDecorate %pos BuiltIn Position
OpDecorate %arr ArrayStride 16
OpDecorate %block Block
OpMemberDecorate %block 0 Offset 0
OpDecorate %ubo DescriptorSet 0
OpDecorate %ubo Binding 0
OpDecorate %sarr ArrayStride 16
OpDecorate %sblock BufferBlock
OpMemberDecorate %sblock 0 Offset 0
OpDecorate %ssbo DescriptorSet 0
OpDecorate %ssbo Binding 1
%void = OpTypeVoid
%fn = OpTypeFunction %void
%bool = OpTypeBool
%float = OpTypeFloat 32
%int = OpTypeInt 32 1
%v4 = OpTypeVector %float 4
%c0 = OpConstant %int 0
%c1 = OpConstant %int 1
%c4 = OpConstant %int 4
%arr = OpTypeArray %v4 %c4
%parr = OpTypeArray %v4 %c1
%block = OpTypeStruct %arr
%stype = OpTypeStruct %parr
%pblock = OpTypePointer Uniform %block
%sarr = OpTypeRuntimeArray %v4
%sblock = OpTypeStruct %sarr
%psblock = OpTypePointer Uniform %sblock
%ptype = OpTypePointer Private %stype
%pf = OpTypePointer Uniform %float
%sf = OpTypePointer Private %float
%pv4 = OpTypePointer Output %v4
%pos = OpVariable %pv4 Output
%ubo = OpVariable %pblock Uniform
%ssbo = OpVariable %psblock Uniform
%mem = OpVariable %ptype Private
%zero = OpConstant %float 0
%min = OpConstant %float 0x1p-126
%one = OpConstant %float 1
%main = OpFunction %void None %fn
%l = OpLabel
%p1 = OpAccessChain %pf %ubo %c0 %c1 %c0
%x1 = OpLoad %float %p1
%p2 = OpAccessChain %pf %ubo %c0 %c1 %c0
%x2 = OpLoad %float %p2
%p3 = OpAccessChain %pf %ubo %c0 %c1 %c1
%x3 = OpLoad %float %p3
%q1 = OpAccessChain %sf %mem %c0 %c0 %c0
%y1 = OpLoad %float %q1
%q2 = OpAccessChain %sf %mem %c0 %c0 %c0
%y2 = OpLoad %float %q2
%a1 = OpExtInst %float %glsl FAbs %x1
%l1 = OpFOrdLessThan %bool %a1 %min
%s1 = OpSelect %float %l1 %zero %x1
%r1 = OpFOrdLessThan %bool %zero %s1
%s2 = OpSelect %float %l1 %zero %x2
%r2 = OpFOrdLessThan %bool %zero %s2
%s3 = OpSelect %float %l1 %zero %x3
%r3 = OpFOrdLessThan %bool %zero %s3
%r4 = OpFOrdLessThan %bool %one %s1
%r5 = OpFOrdLessThan %bool %s1 %zero
%s6 = OpSelect %float %l1 %one %x1
%r6 = OpFOrdLessThan %bool %zero %s6
%l7 = OpFOrdLessThan %bool %a1 %one
%s7 = OpSelect %float %l7 %zero %x1
%r7 = OpFOrdLessThan %bool %zero %s7
%a8 = OpExtInst %float %glsl Floor %x1
%l8 = OpFOrdLessThan %bool %a8 %min
%s8 = OpSelect %float %l8 %zero %x1
%r8 = OpFOrdLessThan %bool %zero %s8
%a9 = OpExtInst %float %glsl FAbs %y1
%l9 = OpFOrdLessThan %bool %a9 %min
%s9 = OpSelect %float %l9 %zero %y2
%r9 = OpFOrdLessThan %bool %zero %s9
%t1 = OpAccessChain %pf %ssbo %c0 %c0 %c0
%z1 = OpLoad %float %t1
%a10 = OpExtInst %float %glsl FAbs %z1
%l10 = OpFOrdLessThan %bool %a10 %min
OpStore %t1 %one
%t2 = OpAccessChain %pf %ssbo %c0 %c0 %c0
%z2 = OpLoad %float %t2
%s10 = OpSelect %float %l10 %zero %z2
%r10 = OpFOrdLessThan %bool %zero %s10
%o = OpSelect %float %r1 %one %zero
%v = OpCompositeConstruct %v4 %o %o %o %o
OpStore %pos %v
OpReturn
OpFunctionEnd
'''
HARNESS = r'''
#include <assert.h>
#include <float.h>
#include <math.h>
#include <stdio.h>
#include "vka_denormcmp.h"
static int g_on, g_logs;
static int VKA_ENV(const char *k, int d) { assert(!strcmp(k, "DM_VK_DENORM_CMP") && d == 0); return g_on; }
#define atomic_fetch_add(p, v) __atomic_fetch_add((int *)(p), v, 5)
#define VLOG(...) (g_logs++, (void)snprintf((char[256]){0}, 256, __VA_ARGS__))
static const char *stage_name(int s) { (void)s; return "vertex"; }
@FN@
static uint32_t *copy(const uint32_t *w, size_t nb) { uint32_t *o = malloc(nb ? nb : 1); memcpy(o, w, nb); return o; }
int main(int argc, char **argv) {
    static uint32_t in[4096]; FILE *f = fopen(argv[1], "rb"); size_t nb = fread(in, 1, sizeof in, f); fclose(f); assert(argc == 3 && nb > 20 && nb < sizeof in);
    uint32_t *w = copy(in, nb);
    denorm_cmp(1, 0, w, nb); assert(!memcmp(w, in, nb) && !g_logs);   // off
    g_on = 1; denorm_cmp(1, 0, w, nb); assert(memcmp(w, in, nb) && g_logs == 1);
    f = fopen(argv[2], "wb"); fwrite(w, 1, nb, f); fclose(f);
    denorm_cmp(1, 0, w, nb); assert(g_logs == 1); free(w);   // once
    for (size_t cut = 0; cut < nb / 4; cut++) { uint32_t *c = copy(in, cut * 4); vka_spv_denorm_cmp(c, cut); free(c); }   // cut short: nothing read past it
    for (size_t at = 3; at < nb / 4; at++) for (int b = 0; b < 3; b++) {   // a word changed: refused or rewritten, nothing read or written outside
        uint32_t *c = copy(in, nb); c[at] = b == 0 ? 0xffffffffu : b == 1 ? 0 : c[at] + 1; vka_spv_denorm_cmp(c, nb / 4); free(c);
    }
    for (uint64_t u = 0; u < 1ull << 32; u += 4093) {   // and the edges, below
        uint32_t b = (uint32_t)u; float x; memcpy(&x, &b, 4); assert((0.0f < (fabsf(x) < FLT_MIN ? 0.0f : x)) == (x >= FLT_MIN));
    }
    const uint32_t edge[] = {0, 1, 0x7fffff, 0x800000, 0x800001, 0x3f800000, 0x7f7fffff, 0x7f800000, 0x7fc00000, 0x80000000, 0x80000001, 0x807fffff, 0x80800000, 0xff800000, 0xffc00000};
    for (size_t i = 0; i < sizeof edge / 4; i++) { float x; memcpy(&x, edge + i, 4); assert((0.0f < (fabsf(x) < FLT_MIN ? 0.0f : x)) == (x >= FLT_MIN)); }
    return 0;
}
'''


def ops(b):
    w = struct.unpack('<%dI' % (len(b) // 4), b); i = 5; out = []
    while i < len(w): out.append((w[i] & 0xffff, w[i + 1:i + (w[i] >> 16)])); i += w[i] >> 16
    return out


class DenormCmp(unittest.TestCase):
    @unittest.skipUnless(shutil.which('cc') and shutil.which('spirv-as') and shutil.which('spirv-val'), 'C compiler and SPIR-V tools required')
    def test_compares(self):
        got = []
        for engine in ('vk_android', 'vk_android_mali'):
            src = (ROOT / 'dm/gfx' / engine / 'vka_shader.c').read_text(encoding='utf-8')
            self.assertEqual(src.count('denorm_cmp(key, e->stage, *w, *nb);'), 1, engine)
            with tempfile.TemporaryDirectory() as tmp:
                t = Path(tmp); (t / 'f.spvasm').write_text(VERT)
                subprocess.run(['spirv-as', '--target-env', 'vulkan1.1', str(t / 'f.spvasm'), '-o', str(t / 'f.spv')], check=True)
                fn = re.search(r'^static void denorm_cmp\(.*?^}$', src, re.M | re.S)[0]
                (t / 't.c').write_text(HARNESS.replace('@FN@', fn), encoding='utf-8')
                subprocess.run(['cc', '-g', '-fsanitize=address,undefined', '-Wall', '-Wextra', '-Werror', '-I', str(ROOT / 'dm/gfx/vk_android'), str(t / 't.c'), '-lm', '-o', str(t / 't')], check=True)
                subprocess.run([str(t / 't'), str(t / 'f.spv'), str(t / 'o.spv')], check=True)
                subprocess.run(['spirv-val', '--target-env', 'vulkan1.1', str(t / 'o.spv')], check=True)
                got.append((ops((t / 'f.spv').read_bytes()), ops((t / 'o.spv').read_bytes())))
        was, now = got[0]; self.assertEqual(got[0], got[1])
        changed = [(a, b) for a, b in zip(was, now) if a != b]
        self.assertEqual(len(was), len(now)); self.assertEqual(len(changed), 2)   # r1 (one id) and r2 (two loads of one uniform-block word); r3 to r10 stay, r10 a storage buffer's word written between its loads
        least = next(a[1] for o, a in was if o == 43 and a[2] == 0x00800000)
        select = {a[1]: a for o, a in was if o == 169}
        for (o, a), (p, b) in changed:
            self.assertEqual((o, p), (184, 190)); self.assertEqual(a[:2], b[:2]); self.assertEqual(b[2:], (select[a[3]][4], least))


if __name__ == '__main__':
    unittest.main()
