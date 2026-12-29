#!/usr/bin/env python3
"""vk_android_spv.Module's look-ups against a plain walk of the module, and vk_android_build.py's checker naming an error's ids though it checks without names first."""
import os, shutil, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'tools'))
import vk_android_spv as spv

TEXT = '''OpCapability Shader
%glsl = OpExtInstImport "GLSL.std.450"
OpMemoryModel Logical GLSL450
OpEntryPoint GLCompute %main "main"
OpExecutionMode %main LocalSize 1 1 1
%file = OpString "a.comp"
OpName %value "value"
OpName %helper "helper"
%void = OpTypeVoid
%fn = OpTypeFunction %void
%float = OpTypeFloat 32
%ptr = OpTypePointer Function %float
%fnp = OpTypeFunction %float %float
%one = OpConstant %float 1
%helper = OpFunction %float None %fnp
%arg = OpFunctionParameter %float
%h = OpLabel
OpLine %file 1 1
%a = OpVariable %ptr Function
OpLine %file 2 1
%b = OpVariable %ptr Function
OpStore %a %arg
%x = OpLoad %float %a
OpStore %b %x
%y = OpLoad %float %b
OpReturnValue %y
OpFunctionEnd
OpLine %file 3 1
%main = OpFunction %void None %fn
%m = OpLabel
%value = OpVariable %ptr Function
%r = OpFunctionCall %float %helper %one
OpStore %value %r
%s = OpExtInst %float %glsl FMin %r %one
OpReturn
OpFunctionEnd
'''


def assemble(text):
    with tempfile.TemporaryDirectory() as d:
        src, out = os.path.join(d, 'a.spvasm'), os.path.join(d, 'a.spv')
        with open(src, 'w') as f: f.write(text)
        subprocess.run(['spirv-as', '--target-env', 'vulkan1.3', '-o', out, src], check=True)
        with open(out, 'rb') as f: return f.read()


@unittest.skipUnless(shutil.which('spirv-as'), 'needs spirv-as')
class ModuleLookups(unittest.TestCase):
    def setUp(self): self.m = spv.Module(assemble(TEXT))

    def test_functions_and_variables_as_a_walk_finds_them(self):
        ins = self.m.ins; op = [x[0] & 0xffff for x in ins]
        starts = [k for k, o in enumerate(op) if o == spv.OP_FUNCTION]
        ends = [k for k, o in enumerate(op) if o == spv.OP_FUNCTION_END]
        self.assertEqual(list(self.m.functions()), list(zip(starts, ends)))
        for a, e in zip(starts, ends): self.assertEqual(self.m.function_range(ins[a][2]), (a, e))
        self.assertEqual(self.m.vars, {x[2]: (x[1], x[3]) for x in ins if x[0] & 0xffff == spv.OP_VARIABLE})
        self.assertEqual(len(self.m.vars), 3)
        with self.assertRaises(StopIteration): self.m.function_range(99999)

    def test_what_a_module_held_stays_known_to_its_copy(self):
        self.assertTrue(self.m.had(spv.OP_EXT_INST)); self.assertFalse(self.m.had(95, 103))
        self.assertTrue(self.m.copy().had(spv.OP_EXT_INST))
        self.assertEqual(spv.precise_minmax(self.m), 1)

    def test_locals_go(self):
        spv.promote_locals(self.m)
        self.assertEqual(self.m.vars, {}); self.assertNotIn(spv.OP_LOAD, [x[0] & 0xffff for x in self.m.ins])

    def test_checker_names_the_ids_of_an_error(self):
        lib = os.environ.get('SPIRV_VAL', '/opt/homebrew/lib/libSPIRV-Tools-shared.dylib')
        if not os.path.exists(lib): self.skipTest('needs the SPIRV-Tools library')
        import ctypes, threading
        with open(os.path.join(HERE, '..', 'tools', 'vk_android_build.py')) as f: s = f.read()
        ns = {'ctypes': ctypes, 'threading': threading}
        exec(s[s.index('class SpirvValLib'):s.index('def spirv_validator')], ns)
        check = ns['SpirvValLib'](lib)
        self.assertIsNone(check(self.m.data()))
        store = next(x for x in self.m.ins if x[0] & 0xffff == spv.OP_STORE and self.m.names.get(x[1]) == 'value')
        store[2] = next(x[2] for x in self.m.ins if x[0] & 0xffff == spv.OP_FUNCTION)   # a function is no value
        self.assertIn('%helper', check(self.m.data()))


if __name__ == '__main__': unittest.main()
