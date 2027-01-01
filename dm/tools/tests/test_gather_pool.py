"""A gather whose texture and sampler come from the game's descriptor pools (TLD4 with a handle the shader computes), with the Android build's gather bias.

The bias asks for the texture's size (TexturePass.cs InsertCoordGatherBias). It left the separate sampler out of the question and out of the count of sources before the coordinates, so the
size query loaded the plain image as a combined one ("OpLoad Result Type does not match Pointer's type": spirv-val refuses the module and the library goes without the shader) and the bias went
to the sampler's index, not to the first coordinate. World War Z: 40 compute shaders of a build log.
Synthetic shaders only. Needs the translator built from this source (the one in dm/gfx/tools/dmsh_xlate_bin is from before the fix: dm/third_party/ryujinx/README.md):
  dotnet publish dm/gfx/tools/dmsh_xlate/dmsh_xlate.csproj -c Release -o <folder outside the repo>
  DMSH_TEST_XLATE=<folder>/dmsh_xlate.dll python3 -m unittest discover -s dm/tools/tests -p test_gather_pool.py -v
spirv-val, when it is on PATH, checks each module as well.
"""
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'dm/gfx/tools'))
TABLE = (ROOT / 'dm/third_party/ryujinx/src/Ryujinx.Graphics.Shader/Decoders/InstTable.cs').read_text(encoding='utf-8')
PT = 7 << 16
DIM_2D, DIM_CUBE = 2, 6
OP = dict(TypePointer=32, Variable=59, Load=61, Store=62, AccessChain=65, SampledImage=86, ImageGather=96, CompositeConstruct=80, FAdd=129, IsNan=156, Select=169)
CONVERTS = (124, 111, 112, 109, 110)   # OpBitcast and the conversions, which keep where a value comes from
FROM_POOL = ('cp_t', 'cp_s')             # the translator's names of the pool arrays (textures, samplers)


def base(name):
    match = re.search(r'Add\("([01x]{64})", InstName\.\w+,\s*InstEmit\.' + name + r',', TABLE)
    assert match, f'{name} is not in InstTable.cs'
    return int(match[1].replace('x', '0'), 2)


def movc(rd, offset): return base('MovC') | (15 << 39) | (3 << 34) | ((offset // 4) << 20) | PT | rd   # MOV Rd, c[3][offset]


def iadd(rd, ra, rb): return base('IaddR') | (rb << 20) | PT | (ra << 8) | rd   # the handle is the sum of two words: no slot of a table


def sts(rd, offset): return base('Sts') | (4 << 48) | (offset << 20) | PT | (255 << 8) | rd              # STS.B32 [offset], Rd


def gather(emit, dim, extra=0): return base(emit) | (0xf << 31) | (dim << 28) | (20 << 20) | PT | (4 << 8) | 8 | extra   # TLD4 R8..R11, coordinates from R4, handle in R20 (TLD4.B)


def shader(inst):
    insts = [movc(4, 0x10), movc(5, 0x14), movc(6, 0x18), movc(20, 0x20), movc(21, 0x24), iadd(20, 20, 21), inst, *(sts(8 + i, 4 * i) for i in range(4)), base('Exit') | PT | 15]
    words = []
    for i, x in enumerate(insts):
        if i % 3 == 0: words.append(0)   # Maxwell scheduling word
        words.append(x)
    return struct.pack('<%dQ' % len(words), *words)


class Module:
    """The instructions of a SPIR-V module, and where a value comes from"""
    def __init__(self, data):
        w = struct.unpack('<%dI' % (len(data) // 4), data)
        self.ins, i = [], 5
        while i < len(w):
            n = w[i] >> 16; self.ins.append((w[i] & 0xffff, w[i + 1:i + n])); i += n
        self.names = {a[0]: struct.pack('<%dI' % (len(a) - 1), *a[1:]).split(b'\0')[0].decode() for op, a in self.ins if op == 5}
        self.pointee = {a[0]: a[2] for op, a in self.ins if op == OP['TypePointer']}
        self.by_id = {a[1]: (op, a) for op, a in self.ins if len(a) > 1 and op not in (5, 6, 62, 71, 72) and not 19 <= op <= 39}
        self.stores = {}
        for op, a in self.ins:
            if op == OP['Store']: self.stores.setdefault(a[0], []).append(a[1])

    def of(self, name): return [a for op, a in self.ins if op == OP[name]]

    def bad_loads(self):
        """The OpLoad whose result type is not what its pointer points to"""
        return [a[1] for a in self.of('Load') if self.pointee[self.by_id[a[2]][1][0]] != a[0]]

    def value(self, x):
        """x through the conversions and the function variables written once"""
        while x in self.by_id:
            op, a = self.by_id[x]
            if op == OP['Load'] and len(self.stores.get(a[2], ())) == 1: x = self.stores[a[2]][0]
            elif op in CONVERTS: x = a[2]
            else: break
        return self.by_id.get(x, (None, ()))

    def pool_indices(self):
        """[(pool array's name, what its index is made with)] of each element read from a pool"""
        return [(self.names.get(a[2], ''), self.value(a[3])[0]) for a in self.of('AccessChain') if self.names.get(a[2], '').startswith(FROM_POOL)]

    def coordinates(self):
        """What makes each coordinate of the only gather"""
        (g,) = [a for op, a in self.ins if op in (96, 97)]
        op, a = self.by_id[g[3]]
        while op == OP['Select']: op, a = self.by_id[a[4]]   # a NaN coordinate reads as 0: the coordinate is the other value
        assert op == OP['CompositeConstruct'], op
        return [self.value(x)[0] for x in a[2:]]


def compiled_before():
    """tools/tests/run_all.py starts the tree's compiled translator through a small script: that one is from before the fix"""
    tool = os.environ.get('DMSH_TEST_XLATE', '')
    return 'dmsh_xlate_bin' in tool or (bool(tool) and Path(tool).is_file() and b'dmsh_xlate_bin' in Path(tool).read_bytes()[:4096])


@unittest.skipUnless(os.environ.get('DMSH_TEST_XLATE'), 'set DMSH_TEST_XLATE to the translator built from this source')
@unittest.skipIf(compiled_before(), 'the compiled translator of the tree is from before the fix: build it from this source')
class GatherPool(unittest.TestCase):
    def module(self, inst, bias=8):
        tool = os.environ['DMSH_TEST_XLATE']; cmd = ['dotnet', tool] if tool.endswith('.dll') else [tool]
        with tempfile.TemporaryDirectory(prefix='gather_pool_') as d:
            work = Path(d); (work / 'k.bin').write_bytes(shader(inst))
            job = dict(key='k', stage='cs', code=str(work / 'k.bin'), local=[8, 8, 1], shared=64, ssbo_align=64, subgroup_size=64, shared_max=32768, gather_bias=bias, debug=False)
            (work / 'jobs.json').write_text(json.dumps([job]), encoding='utf-8', newline='')
            r = subprocess.run([*cmd, str(work / 'jobs.json'), d], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            if shutil.which('spirv-val'):
                v = subprocess.run(['spirv-val', '--target-env', 'vulkan1.3', str(work / 'k.spv')], capture_output=True, text=True)
                self.assertEqual(v.returncode, 0, v.stdout + v.stderr)
            return Module((work / 'k.spv').read_bytes())

    def pooled(self, inst, coordinates, biased):
        m = self.module(inst)
        self.assertEqual(m.bad_loads(), [], "OpLoad Result Type does not match Pointer's type")
        pools = m.pool_indices()
        self.assertEqual({n[:4] for n, _ in pools}, {'cp_t', 'cp_s'}, 'the texture and the sampler are not both read from the pools')
        self.assertNotIn(OP['FAdd'], [op for _, op in pools], 'the bias was added to a descriptor index')
        got = m.coordinates()
        self.assertEqual(len(got), coordinates)
        self.assertEqual([op == OP['FAdd'] for op in got], [i < biased for i in range(coordinates)], 'the bias is not on the coordinates')

    def test_2d(self): self.pooled(gather('Tld4B', DIM_2D), 2, 2)

    def test_cube(self): self.pooled(gather('Tld4B', DIM_CUBE), 3, 2)   # Ryujinx's rule: two coordinates of a cube

    def test_a_bound_texture_as_before(self):
        m = self.module(gather('Tld4', DIM_2D, 8 << 36))
        self.assertEqual((m.bad_loads(), m.pool_indices()), ([], []))
        self.assertEqual([op == OP['FAdd'] for op in m.coordinates()], [True, True])

    def test_no_bias_without_the_answer(self):   # the Apple builds' answer: no size query, nothing added
        m = self.module(gather('Tld4B', DIM_2D), bias=0)
        self.assertEqual(m.bad_loads(), [])
        self.assertNotIn(OP['FAdd'], m.coordinates())


if __name__ == '__main__':
    unittest.main()
