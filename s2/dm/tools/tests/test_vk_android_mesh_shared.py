"""Shared pixel shaders keep their vertex variants and gain matching native mesh variants."""
import ast
import collections
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / 'gfx/tools'
sys.path.insert(0, str(TOOLS))
import dmsh_abi as abi
import vk_android_delta as delta
import vk_android_spv as spv

KEY = '0000000000000001'


@contextlib.contextmanager
def closed_file(suffix='', dir=None):
    fd, name = tempfile.mkstemp(suffix, dir=dir)
    os.close(fd)

    def write(data): Path(name).write_bytes(data)
    try: yield types.SimpleNamespace(name=name, write=write, flush=lambda: None)
    finally: os.unlink(name)


FS = '''OpCapability Shader
OpMemoryModel Logical GLSL450
OpEntryPoint Fragment %main "main" %i0 %i1 %unused %o0 %o1
OpExecutionMode %main OriginUpperLeft
OpDecorate %i0 Location 0
OpDecorate %i0 Flat
OpDecorate %i1 Location 1
OpDecorate %unused Location 2
OpDecorate %unused Flat
OpDecorate %o0 Location 0
OpDecorate %o1 Location 1
%void = OpTypeVoid
%fn = OpTypeFunction %void
%f32 = OpTypeFloat 32
%u32 = OpTypeInt 32 0
%v4 = OpTypeVector %f32 4
%in = OpTypePointer Input %v4
%scalar = OpTypePointer Input %f32
%out = OpTypePointer Output %v4
%component = OpTypePointer Output %f32
%i0 = OpVariable %in Input
%i1 = OpVariable %in Input
%unused = OpVariable %in Input
%o0 = OpVariable %out Output
%o1 = OpVariable %out Output
%zero = OpConstant %u32 0
%main = OpFunction %void None %fn
%label = OpLabel
%p = OpAccessChain %scalar %i0 %zero
%x = OpLoad %f32 %p
%y = OpLoad %v4 %i1
%z = OpVectorTimesScalar %v4 %y %x
OpStore %o0 %z
%u = OpBitcast %u32 %x
%a = OpBitcast %f32 %u
%dest = OpAccessChain %component %o1 %zero
OpStore %dest %a
OpReturn
OpFunctionEnd
'''


def builder(*partners, vertex=True):
    # The builder is a command-line script. Run its actual pair classification and finish functions.
    src = (TOOLS / 'vk_android_build.py').read_text()
    facts = {i: {'pair': [KEY], 'mesh': [3, 1, 0, -1, *codes, -2, 1]} for i, codes in enumerate(partners)}
    ns = dict(collections=collections, json=json, os=os, subprocess=subprocess, tempfile=tempfile, abi=abi, delta=delta, spv=spv,
              FACTS=facts, PAIRS={'vs': [KEY]} if vertex else {}, VK=delta.VK, PS_INPUTS={},
              loc={KEY: ('ps.bin', 7)}, pc_of={KEY: 'pc'}, DUAL_WANT={KEY}, zstd=None, PS_BINDINGS=125, POOL_WINDOWS=None)
    exec(src[src.index('VS_OF ='):src.index('def sampler_half')], ns)
    nodes = [n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) or
             isinstance(n, ast.Assign) and any(getattr(t, 'id', None) == 'CAP_FLAGS' for t in n.targets)]
    exec(compile(ast.Module(body=nodes, type_ignores=[]), 'vk_android_build.py', 'exec'), ns)
    if os.name == 'nt':   # an open temporary file cannot be read by another program there: it goes at the end of the with instead
        ns['tempfile'] = types.SimpleNamespace(TemporaryDirectory=tempfile.TemporaryDirectory, NamedTemporaryFile=closed_file)
    ns['VALIDATE'] = ns['spirv_validator']('spirv-val')
    return ns


@unittest.skipUnless(shutil.which('spirv-as') and shutil.which('spirv-val'), 'needs SPIRV-Tools')
class SharedMesh(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)
        (self.root / (KEY + '.res.json')).write_text('{"sbufs":[],"notes":["fixture"]}')
        subprocess.run(['spirv-as', '--target-env', 'spv1.3', '-o', self.root / (KEY + '.spv'), '-'], input=FS, text=True, check=True)

    def build(self, ns):
        status, error, result = ns['finish'](KEY, self.root, {'stage': 'ps'}, b'abc')
        self.assertEqual((status, error), ('ok', ''))
        refl, mods = result
        return refl, {v: data for v, _, data, _, _ in mods}

    def test_shared(self):
        ordinary, base = self.build(builder())
        ns = builder([4, 12], [4])
        refl, mods = self.build(ns)
        self.assertEqual(refl['variants'], [0, 1, 2, 3, 8, 9, 10, 11])
        self.assertEqual((refl['ps_prim'], refl['ps_mesh_prim']), ([], [0]))
        self.assertEqual(refl['flags'], ordinary['flags'] | 16384)
        self.assertFalse(refl['flags'] & delta.VK['F_MESH_PRIM'])
        self.assertEqual((refl['source'], refl['pc_paired'], refl['notes']), ('ps.bin#7', 'pc', ['fixture']))
        self.assertEqual(ns['PS_INPUTS'][KEY], {0, 1, 2})
        entry, _, c1 = ns['entry_parts'](KEY, refl, len(mods))
        self.assertEqual((len(entry), delta.MOD.size, c1), (64, 16, b'abc'))
        self.assertEqual(delta.ENTRY.unpack(entry)[3:5], (8, refl['flags']))
        for v, data in base.items():
            self.assertEqual(mods[v], data)
            expected = spv.Module(data)
            self.assertNotIn(spv.CAP_MESH_SHADING, expected.caps)
            spv.per_primitive_inputs(expected, [0])
            self.assertEqual(mods[v | 8], expected.data())

    def test_split_location(self):
        ns = builder([4])
        m = spv.Module((self.root / (KEY + '.spv')).read_bytes())
        # Component-packed inputs are ambiguous for the single-variable decoration helper.
        v = m.io(spv.SC_INPUT)[2][0]
        m.decos[v][spv.DEC_LOCATION] = [0]
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(ns['shared_mesh_inputs'](KEY, m), [])

    def test_no_shared_copy(self):
        ordinary = self.build(builder())
        for partners in (([4], []), ([4], [8]), ([4, 8],), ([12],)):
            with self.subTest(partners=partners), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(self.build(builder(*partners)), ordinary)

    def test_mesh_only(self):
        refl, mods = self.build(builder([4], vertex=False))
        self.assertTrue(refl['flags'] & delta.VK['F_MESH_PRIM'])
        self.assertFalse(refl['flags'] & delta.VK['F_MESH_SHARED'])
        self.assertEqual(refl['ps_prim'], [0])
        self.assertEqual(list(mods), [0, 1, 2, 3])

    def test_validate_alternates(self):
        ns = builder([4])
        ns['VALIDATE'] = lambda data: 'invalid mesh' if spv.CAP_MESH_SHADING in spv.Module(data).caps else None
        self.assertEqual(ns['finish'](KEY, self.root, {'stage': 'ps'}, b''), ('spirv-val failed', 'invalid mesh', {'vk_module': 8}))


if __name__ == '__main__':
    unittest.main()
