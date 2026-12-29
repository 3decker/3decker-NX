"""The Android renderer's vka_spv_narrow (dm/gfx/vk_android/vka_spv_narrow.inc, DM_VK_NARROW): the translator's compare-exchange helpers for 16- and 8-bit buffer writes become
single stores of that size. Which helpers are changed, and that the result is valid; what the programs write was compared on two software drivers (not here)."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

VKA = Path(__file__).resolve().parents[1] / 'vk_android'
TOOL = '''#include <stdio.h>
#include <stdlib.h>
#include "vka_spvpatch.h"
int main(int c, char **v) { static uint32_t w[1 << 16]; FILE *f = fopen(v[1], "rb"); size_t n = fread(w, 4, 1 << 16, f), on; fclose(f); int k; uint32_t *o = vka_spv_narrow(w, n, atoi(v[3]), &on, &k);
    if (!o) return puts("0"), 0; f = fopen(v[2], "wb"); fwrite(o, 4, on, f); fclose(f); free(o); printf("%d", k); return 0; }
'''
HELPER = '''
%N = OpFunction %void None %fh
%Na = OpFunctionParameter %int
%Nv = OpFunctionParameter %int
%N0 = OpLabel
%Nl = OpVariable %pf Function
%Nw = OpShiftRightLogical %int %Na %i2
%Nwu = OpBitcast %uint %Nw
%Nr = OpBitwiseAnd %int %Na %i3
%Ns = OpShiftLeftLogical %int %Nr %i3
%Nwi = OpBitcast %int %Nwu
%Np = OpAccessChain %ps %s %i0 %Nwi
%No = OpAtomicIAdd %uint %Np %u1 %u0 %u0
%Noi = OpBitcast %int %No
OpStore %Nl %Noi
OpBranch %N1
%N1 = OpLabel
OpLoopMerge %N9 %N8 None
OpBranch %N2
%N2 = OpLabel
%Nq = OpLoad %int %Nl
%Nqu = OpBitcast %uint %Nq
%Nvu = OpBitcast %uint %Nv
%Nsu = OpBitcast %uint %Ns
%Nn = OpBitFieldInsert %uint %Nqu %Nvu %Nsu %uBITS
%Np2 = OpAccessChain %ps %s %i0 %Nwi
%Nx = OpAtomicCompareExchange %uint %Np2 %u1 %u0 %u0 %Nn %Nqu
%Nxi = OpBitcast %int %Nx
%Nne = OpINotEqual %bool %Nxi %Nq
OpStore %Nl %Nxi
OpBranch %N8
%N8 = OpLabel
OpBranchConditional %Nne %N1 %N9
%N9 = OpLabel
OpReturn
OpFunctionEnd'''


def helper(name, bits):
    return HELPER.replace('BITS', str(bits)).replace('%N', '%' + name)


def module(*bits, late=False):
    """a compute program whose 16 lanes write neighbouring parts of the same words through one helper for each size, twice, and read a word back"""
    calls = ''.join(f'''%ad{b} = OpIMul %uint %i %m{b}
%ai{b} = OpBitcast %int %ad{b}
%q{b} = OpIAdd %int %ai{b} %o{b}
%r{b} = OpFunctionCall %void %h{b} %q{b} %ci
%sh{b} = OpShiftRightLogical %int %ci %i7
%t{b} = OpIAdd %int %q{b} %i20000
%rr{b} = OpFunctionCall %void %h{b} %t{b} %sh{b}
''' for b in bits)
    return f'''OpCapability Shader
OpMemoryModel Logical GLSL450
OpEntryPoint GLCompute %main "main" %gid{" %s %c" if late else ""}
OpExecutionMode %main LocalSize 16 1 1
OpDecorate %gid BuiltIn GlobalInvocationId
OpDecorate %ra ArrayStride 4
OpDecorate %st Block
OpMemberDecorate %st 0 Offset 0
OpDecorate %s DescriptorSet 0
OpDecorate %s Binding 6
OpDecorate %c DescriptorSet 0
OpDecorate %c Binding 5
%void = OpTypeVoid
%bool = OpTypeBool
%int = OpTypeInt 32 1
%uint = OpTypeInt 32 0
%v3 = OpTypeVector %uint 3
%pi = OpTypePointer Input %v3
%gid = OpVariable %pi Input
%ra = OpTypeRuntimeArray %uint
%st = OpTypeStruct %ra
%pb = OpTypePointer StorageBuffer %st
%ps = OpTypePointer StorageBuffer %uint
%pf = OpTypePointer Function %int
%s = OpVariable %pb StorageBuffer
%c = OpVariable %pb StorageBuffer
%fh = OpTypeFunction %void %int %int
%fm = OpTypeFunction %void
{"".join(f"%i{k} = OpConstant %int {k}{chr(10)}" for k in (0, 2, 3, 4, 7, 20000))}{"".join(f"%u{k} = OpConstant %uint {k}{chr(10)}" for k in (0, 1, 8, 16, 32768, 1023))}%m16 = OpConstant %uint 2
%m8 = OpConstant %uint 1
%o16 = OpConstant %int 0
%o8 = OpConstant %int 60001
%main = OpFunction %void None %fm
%e = OpLabel
%g = OpLoad %v3 %gid
%i = OpCompositeExtract %uint %g 0
%k = OpBitwiseAnd %uint %i %u1023
%cp = OpAccessChain %ps %c %i0 %k
%cv = OpLoad %uint %cp
%ci = OpBitcast %int %cv
{calls}%lp = OpAccessChain %ps %s %i0 %k
OpReturn
OpFunctionEnd''' + ''.join(helper(f'h{b}', b) for b in bits)


@unittest.skipUnless(shutil.which('spirv-as') and shutil.which('spirv-val') and shutil.which('cc'), 'needs SPIRV-Tools and a C compiler')
class Narrow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory(); d = Path(cls.dir.name); (d / 't.c').write_text(TOOL)
        subprocess.run(['cc', '-O1', '-fsanitize=address,undefined', '-w', f'-I{VKA}', '-o', d / 't', d / 't.c', VKA / 'vka_spvpatch.c', VKA / 'vka_spv_bcast.c'], check=True)

    @classmethod
    def tearDownClass(cls): cls.dir.cleanup()

    def run_on(self, text, sizes=24, env='vulkan1.1'):
        d = Path(self.dir.name); (d / 'a.s').write_text(text); (d / 'b').unlink(missing_ok=True)
        subprocess.run(['spirv-as', '--target-env', env, d / 'a.s', '-o', d / 'a'], check=True); subprocess.run(['spirv-val', '--target-env', env, d / 'a'], check=True)
        n = int(subprocess.run([d / 't', d / 'a', d / 'b', str(sizes)], capture_output=True, text=True, check=True).stdout)
        if not n: return 0, ''
        subprocess.run(['spirv-val', '--target-env', env, d / 'b'], check=True)
        return n, subprocess.run(['spirv-dis', '--no-color', d / 'b'], capture_output=True, text=True, check=True).stdout

    def test_both_sizes_become_stores(self):
        for late, env in ((False, 'vulkan1.1'), (True, 'vulkan1.2')):   # SPIR-V 1.3, and 1.5 with every global on the entry point
            for bits, types in (((16,), ['ushort']), ((8,), ['uchar']), ((16, 8), ['ushort', 'uchar'])):
                n, t = self.run_on(module(*bits, late=late), env=env)
                self.assertEqual((n, t.count('OpAtomic'), t.count('OpLoopMerge')), (len(bits), 0, 0))
                self.assertEqual([t.count(f'OpUConvert %{x}') for x in types], [1] * len(types))
                self.assertEqual((t.count(' Aliased'), t.count(' Binding 6')), (len(bits) + 1, len(bits) + 1))

    def test_only_the_sizes_the_device_stores(self):
        n, t = self.run_on(module(16, 8), sizes=16); self.assertEqual((n, t.count('OpAtomicCompareExchange'), 'Int8' in t), (1, 1, False))
        self.assertEqual(self.run_on(module(8), sizes=16)[0], 0)

    def test_other_helpers_stay(self):
        good = module(16)
        for old, new in (('%h16r %i3', '%h16r %i2'), ('%h16a %i2', '%h16a %i3'), ('%h16a %i3', '%h16a %i2'), ('%h16su %u16', '%h16su %u1'), ('%h16p %u1 %u0 %u0', '%h16p %u1 %u0 %u1'), ('OpStore %h16l %h16xi', 'OpStore %h16l %h16q'),
                         ('OpINotEqual %bool %h16xi', 'OpIEqual %bool %h16xi'), ('%h16vu %h16su', '%h16qu %h16su'), ('%h16p2 = OpAccessChain %ps %s', '%h16p2 = OpAccessChain %ps %c')):
            self.assertEqual(good.count(old), 1, old); self.assertEqual(self.run_on(good.replace(old, new))[0], 0, new)


if __name__ == '__main__': unittest.main()
