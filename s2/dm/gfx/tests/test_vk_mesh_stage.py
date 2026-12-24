#!/usr/bin/env python3
"""The Vulkan library's mesh stage forms the translator does not take (vk_android_build.py mesh_code, vk_android_spv.py mesh_primitive_id, mesh_plane_loads, mesh_packed_indices):
hand-encoded mesh programs go through mesh_code, the offline translator and the SPIR-V rewrites, must pass spirv-val, and are run on the CPU (Run below: every invocation of the
workgroup, in step at the barriers) for the outputs they write. Needs DMSH_TEST_XLATE like the other translator tests; SPIRV_VAL (default spirv-val on PATH) is optional."""
import ast, collections, json, os, struct, subprocess, sys, tempfile, unittest
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[1] / 'tools'
sys.path[:0] = [str(TOOLS), str(Path(__file__).resolve().parent)]
import dmsh_ampere, vk_android_spv as spv
from test_dmsh_ampere_mesh import (stage, program, STAGE_LOAD, STAGE_STORE, HEADER, PLANES, INDICES, COUNTS, RZ, VAL)
SCRATCH = 0xb800


def mesh_code():
    """vk_android_build.py's function (the file is a script: it builds when it runs)"""
    src = (TOOLS / 'vk_android_build.py').read_text(encoding='utf-8')
    nodes = [n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name in ('mesh_id_passed', 'mesh_code')]
    ns = {'struct': struct, 'collections': collections, 'dmsh_ampere': dmsh_ampere, 'spv': spv}
    exec(compile(ast.Module(nodes, []), 'vk_android_build.py', 'exec'), ns)
    return ns['mesh_code']


def record(code, scratch=0, primitive_id=False):
    """A package record of a mesh program: its code, then its second header, and an NVN2 control section"""
    ctl = bytearray(0x100); struct.pack_into('<II', ctl, 0, dmsh_ampere.CTL_MAGIC, dmsh_ampere.CTL_VERSION)
    second = bytearray(0x80); second[0x35] = int(primitive_id)
    struct.pack_into('<I', ctl, 0x38, len(code)); struct.pack_into('<H', ctl, 0x5c, scratch); struct.pack_into('<I', ctl, 0x64, len(code))
    return b'BTCDBTCD' + bytes(0x30) + code + bytes(second) + bytes(ctl)


class Run:
    """The module's entry point on the CPU: 32-bit words, every invocation up to each control barrier in turn. mem[variable, *indices] = word; group: the workgroup's index"""
    def __init__(self, m, threads, group=0, mem=()):
        self.m, self.mem, self.group = m, dict(mem), group
        self.code, self.labels = [x for x in m.ins], {}
        for k, x in enumerate(self.code):
            if x[0] & 0xffff == 248: self.labels[x[1]] = k
        self.fn = {x[2]: k for k, x in enumerate(self.code) if x[0] & 0xffff == 54}
        self.const = {i: v[0] if len(v) == 1 else v for i, (_, v) in m.consts.items()}
        for x in self.code:
            op = x[0] & 0xffff
            if op == 44: self.const[x[2]] = [self.const[i] for i in x[3:]]
            elif op in (41, 48): self.const[x[2]] = 1   # true
            elif op in (42, 49): self.const[x[2]] = 0   # false (the GL depth constant too)
            elif op == 46: self.const[x[2]] = 0
        self.builtin = {v: d[spv.DEC_BUILTIN][0] for v, d in m.decos.items() if spv.DEC_BUILTIN in d}
        lanes = [self.call(m.entry_function(), [], t) for t in range(threads)]
        while lanes: lanes = [g for g in lanes if next(g, 'end') != 'end']

    def load(self, p, lane):
        b = self.builtin.get(p[0])
        if b is not None and self.m.vars[p[0]][1] == spv.SC_INPUT:
            v = {spv.BUILTIN_LOCAL_INVOCATION_INDEX: lane, 41: lane, 26: [self.group, 0, 0]}.get(b, 0)
            return v[p[1]] if len(p) > 1 and isinstance(v, list) else v
        return self.mem.get(p if self.m.vars.get(p[0], (0, 7))[1] != 7 else (lane, *p), 0)

    def store(self, p, v, lane):
        if isinstance(v, list):
            for i, w in enumerate(v): self.store((*p, i), w, lane)
        else: self.mem[p if self.m.vars.get(p[0], (0, 7))[1] != 7 else (lane, *p)] = v

    def call(self, fn, args, lane):
        k, v = self.fn[fn] + 1, dict(self.const); M = 0xffffffff
        while True:
            x = self.code[k]; op = x[0] & 0xffff; k += 1
            g = lambda i: v[x[i]] if x[i] in v else (x[i],)   # a variable: its pointer path
            two = {128: lambda a, b: a + b & M, 130: lambda a, b: a - b & M, 132: lambda a, b: a * b & M, 134: lambda a, b: a // b, 137: lambda a, b: a % b, 174: lambda a, b: a >= b,
                   176: lambda a, b: a < b, 170: lambda a, b: a == b, 194: lambda a, b: a >> b, 196: lambda a, b: a << b & M, 199: lambda a, b: a & b, 197: lambda a, b: a | b}
            if op == 55: v[x[2]] = args.pop(0) if args else 0
            elif op in (248, 246, 247, 8, 225, 5295, 59): pass   # label, merges, line, memory barrier, OpSetMeshOutputsEXT, a Function variable
            elif op == 224: yield 'barrier'
            elif op == 249: k = self.labels[x[1]]
            elif op == 250: k = self.labels[x[2] if g(1) else x[3]]
            elif op in (56, 253): return
            elif op == 254: v['ret'] = g(1); return v['ret']
            elif op == 57: v[x[2]] = yield from self.call(x[3], [g(i) for i in range(4, len(x))], lane)
            elif op in (65, 66): v[x[2]] = (*g(3), *(g(i) for i in range(4, len(x))))
            elif op == 61: v[x[2]] = self.load(g(3), lane)
            elif op == 62: self.store(g(1), g(2), lane)
            elif op in two: v[x[2]] = int(two[op](g(3), g(4)))
            elif op == 168: v[x[2]] = int(not g(3))
            elif op == 169: v[x[2]] = g(4) if g(3) else g(5)
            elif op in (124, 83): v[x[2]] = g(3)
            elif op == 80: v[x[2]] = [g(i) for i in range(3, len(x))]
            elif op == 81: v[x[2]] = g(3)[x[4]]
            elif op in (12, 133, 129): v[x[2]] = 0   # float arithmetic: the GL depth's, not selected here
            else: raise NotImplementedError(f'opcode {op}')


@unittest.skipUnless(os.environ.get('DMSH_TEST_XLATE'), 'set DMSH_TEST_XLATE to the offline translator')
class MeshStage(unittest.TestCase):
    LAYOUT = [64, 40, 64, 0, 1, 2, 3, 4, 5]   # 64 vertices of 6 planes: vertex v at (v / 32) x 0x300 + plane x 0x80 + (v % 32) x 4; 0x600 bytes

    def build(self, code, mesh, rec, **facts):
        """→ (the module after the rewrites, the job, the program's bytes the translator got)"""
        d = tempfile.TemporaryDirectory(prefix='mesh_stage_'); self.addCleanup(d.cleanup); w = Path(d.name)
        (w / 'k.bin').write_bytes(code)
        j = dict(key='k', stage='ms', code=str(w / 'k.bin'), arch='sm86', tex={}, img={}, attr={}, fout={}, debug=True, subgroup_size=64, ssbo_align=64, gs_passthrough=False,
                 local=[32, 1, 1], shared=0, mesh=mesh, gl_depth_spec=0, **facts)
        mesh_code()(rec, j)
        (w / 'jobs.json').write_text(json.dumps([j]))
        r = subprocess.run([os.environ['DMSH_TEST_XLATE'], str(w / 'jobs.json'), str(w)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        m = spv.Module((w / 'k.spv').read_bytes()); mw = j.get('mesh_work') or {}
        if 'plane_loads' in mw: self.assertGreater(spv.mesh_plane_loads(m, *mw['plane_loads']), 0)
        if 'packed' in mw: spv.mesh_packed_indices(m, mw['packed'])
        if 'primitive_id' in mw: spv.mesh_primitive_id(m, *mw['primitive_id'])
        if VAL:
            (w / 'o.spv').write_bytes(m.data())
            v = subprocess.run([VAL, '--target-env', 'vulkan1.3', str(w / 'o.spv')], capture_output=True, text=True)
            self.assertEqual(v.returncode, 0, v.stdout + v.stderr)
        return m, j, (w / 'k.bin').read_bytes()

    def out(self, m, r, builtin):   # the words of an output by its builtin
        var = next(v for v, d in m.decos.items() if d.get(spv.DEC_BUILTIN) == [builtin])
        return {k[1:]: v for k, v in r.mem.items() if k[0] == var}

    def position(self, m, r):
        var = next(v for v, n in m.names.items() if n == 'mesh_position' and v in m.vars)
        return {(k[1], k[3]): v for k, v in r.mem.items() if k[0] == var and k[2] == 0}

    def test_a_program_without_the_forms_is_left_as_it_is(self):
        code = program(stage(STAGE_LOAD, HEADER, rd=1), stage(STAGE_STORE, PLANES, rb=1), stage(STAGE_STORE, INDICES, rb=1, imm=4), stage(STAGE_STORE, COUNTS, rb=1, imm=3))
        _, j, got = self.build(code, self.LAYOUT, record(code, 0x800))
        self.assertEqual(got, code); self.assertNotIn('mesh_work', j); self.assertEqual(j['shared'], 0)

    def test_reads_its_vertices_back(self):
        """Vertex 0's x = the group's index; read back into vertex 37's y (chunk 1), which is read back into vertex 5's w. An unwritten word reads the plane's default (w: 1.0)"""
        at = lambda v, p: v // 32 * 0x300 + p * 0x80 + v % 32 * 4
        code = program(stage(STAGE_LOAD, HEADER, rd=1), stage(STAGE_STORE, PLANES, rb=1, imm=at(0, 0)), stage(STAGE_LOAD, PLANES, rd=2, imm=at(0, 0)),
                       stage(STAGE_STORE, PLANES, rb=2, imm=at(37, 1)), stage(STAGE_LOAD, PLANES, rd=3, imm=at(37, 1)), stage(STAGE_STORE, PLANES, rb=3, imm=at(5, 3)),
                       stage(STAGE_LOAD, PLANES, rd=4, imm=at(63, 3)), stage(STAGE_STORE, PLANES, rb=4, imm=at(6, 0)), stage(STAGE_STORE, COUNTS, rb=1, imm=3))
        m, j, _ = self.build(code, self.LAYOUT, record(code))
        self.assertEqual(j['mesh_work'], {'plane_loads': [6, 64]})
        p = self.position(m, Run(m, 32, group=0x1234))
        self.assertEqual((p[0, 0], p[37, 1], p[5, 3], p[6, 0]), (0x1234, 0x1234, 0x1234, 0x3f800000))
        self.assertEqual((p[5, 1], p[7, 3]), (0, 0x3f800000))

    def test_scratch_nothing_reads_is_left_out(self):
        base = program(stage(STAGE_LOAD, HEADER, rd=1), stage(STAGE_STORE, PLANES, rb=1), stage(STAGE_STORE, COUNTS, rb=1, imm=3))
        code = program(stage(STAGE_LOAD, HEADER, rd=1), stage(STAGE_STORE, SCRATCH, rb=1, imm=0x600), stage(STAGE_STORE, PLANES, rb=1), stage(STAGE_STORE, COUNTS, rb=1, imm=3))
        m, j, _ = self.build(code, self.LAYOUT, record(code, 0x100)); b, _, _ = self.build(base, self.LAYOUT, record(base))
        self.assertEqual(j['shared'], 0); self.assertNotIn('mesh_work', j)
        self.assertEqual(self.position(m, Run(m, 32, 7)), self.position(b, Run(b, 32, 7)))

    def test_scratch_read_back(self):
        code = program(stage(STAGE_LOAD, HEADER, rd=1), stage(STAGE_STORE, SCRATCH, rb=1, imm=0x604), stage(STAGE_LOAD, SCRATCH, rd=2, imm=0x604),
                       stage(STAGE_STORE, PLANES, rb=2, imm=0x80), stage(STAGE_STORE, COUNTS, rb=1, imm=3))
        m, j, _ = self.build(code, self.LAYOUT, record(code, 0x100))
        self.assertEqual(j['shared'], 0x100)
        self.assertEqual(self.position(m, Run(m, 32, 9))[0, 1], 9)

    def test_packed_indices(self):
        """[4 + 3] = big-endian 00 01 02 .., primitive 0's three indices and primitive 1's first; the count byte's own store stays as it was"""
        code = program(stage(STAGE_LOAD, HEADER, rd=1), stage(STAGE_STORE, PLANES, rb=1), stage(STAGE_STORE, COUNTS, rb=1, imm=7), stage(STAGE_STORE, COUNTS, rb=1, imm=3))
        m, j, _ = self.build(code, self.LAYOUT, record(code))
        self.assertEqual(j['mesh_work'], {'packed': 128})
        r = Run(m, 32, group=0x05060702)   # the count is its low byte: 2
        i = self.out(m, r, 5296)
        self.assertEqual([i[0, c] for c in range(3)] + [i[1, 0]], [5, 6, 7, 2])
        self.assertEqual([i[2, c] for c in range(3)], [0, 0, 0])
        self.assertEqual(self.position(m, r)[0, 0], 0x05060702)   # and no plane is touched by it

    def test_primitive_id(self):
        """Per-primitive block: the id, then g1.xy. Primitive 39's id lies in the second block of 32"""
        base = 0x600; at = lambda t, n: base + t // 32 * 0x180 + n * 0x80 + t % 32 * 4
        code = program(stage(STAGE_LOAD, HEADER, rd=1), stage(STAGE_STORE, PLANES, rb=1), stage(STAGE_STORE, PLANES, rb=1, imm=at(3, 0)), stage(STAGE_STORE, PLANES, rb=1, imm=at(39, 0)),
                       stage(STAGE_STORE, PLANES, rb=1, imm=at(4, 1)), stage(STAGE_STORE, COUNTS, rb=1, imm=3))
        mesh = self.LAYOUT + [-1, -3, 8, 9]
        id_rec = record(code, primitive_id=True); m, j, _ = self.build(code, mesh, id_rec, pair=['p'])
        self.assertEqual(j['mesh_work'], {'primitive_id': [0, 3, 40, 32]})
        var = next(v for v, d in m.decos.items() if d.get(spv.DEC_LOCATION) == [spv.MESH_ID_LOC]); r = Run(m, 32, group=77)
        self.assertEqual({k[1:]: v for k, v in r.mem.items() if k[0] == var}, {(t, 0): 77 if t in (3, 39) else 0 for t in range(40)})
        # another system value (-3 without the id's bit), pixel shaders that are not known, and ones that do not read it
        for rec, facts in ((record(code), dict(pair=['p'])), (id_rec, {}), (id_rec, dict(pair=[])), (id_rec, dict(pair=['p'], prim_id=0))):
            _, j, _ = self.build(code, mesh, rec, **facts); self.assertNotIn('mesh_work', j)

    def test_resident_evil_requiem_shapes(self):
        """The layouts of Resident Evil Requiem's five programs that 1.7.4 refused (from the tables Swap2-Native published), in programs written here: there is no copy of the game"""
        # 8226b99f0a5c4a4d, 94691abe248e584d: position alone, its copy from byte 0x800 on, right after 128 vertices of 4 planes. bc0b46283eb5c84d: 6 planes and 4 values a primitive,
        # the copy from 0x1000 on. Nothing reads the copy: the planes and the indices are as without it
        for mesh, start, words in (([128, 128, 128, 0, 1, 2, 3], 0x800, 4), ([128, 64, 128, 0, 1, 2, 3, 4, 5, -1, 8, 9, 10, 11], 0x1000, 6)):
            head, tail = [stage(STAGE_LOAD, HEADER, rd=1)], [stage(STAGE_STORE, INDICES, rb=1, imm=4), stage(STAGE_STORE, COUNTS, rb=1, imm=3)]
            planes = [stage(STAGE_STORE, PLANES, rb=1, imm=p * 0x80 + 4 * v) for v in (0, 31) for p in range(words)]
            copy = [stage(STAGE_STORE, SCRATCH, rb=1, imm=start + v * 4 * words + 4 * p) for v in (0, 31, 127) for p in range(words)]
            base, code = program(*head, *planes, *tail), program(*head, *planes, *copy, *tail)
            m, j, _ = self.build(code, mesh, record(code, 128 * 4 * words)); b, _, _ = self.build(base, mesh, record(base))
            self.assertEqual(j['shared'], 0); self.assertNotIn('mesh_work', j)
            r, q = Run(m, 32, 7), Run(b, 32, 7)
            self.assertEqual(self.position(m, r), self.position(b, q)); self.assertEqual(self.position(m, r)[31, 3], 7)
            self.assertEqual(self.out(m, r, 5296), self.out(b, q, 5296))
        # a49d4efddc2ac108, b08c2a342afbf2ff: 126 triangles that read x, y and w of their vertices back to cull, and write the primitive id
        at = lambda v, p: v // 32 * 0x200 + p * 0x80 + v % 32 * 4
        code = program(stage(STAGE_LOAD, HEADER, rd=1), *[stage(STAGE_STORE, PLANES, rb=1, imm=at(v, p)) for v in (0, 33, 127) for p in (0, 1, 3)],
                       *[stage(STAGE_LOAD, PLANES, rd=2 + i, imm=at(v, p)) for i, (v, p) in enumerate(((0, 0), (33, 1), (127, 3)))],
                       *[stage(STAGE_STORE, PLANES, rb=2 + i, imm=at(5, i)) for i in range(3)], stage(STAGE_STORE, PLANES, rb=1, imm=0x800 + 125 // 32 * 0x80 + 125 % 32 * 4),
                       stage(STAGE_STORE, COUNTS, rb=1, imm=3))
        m, j, _ = self.build(code, [128, 126, 128, 0, 1, 2, 3, -1, -3], record(code, primitive_id=True), pair=['p'])
        self.assertEqual(j['mesh_work'], {'plane_loads': [4, 128], 'primitive_id': [0, 1, 126, 32]})
        r = Run(m, 32, group=9); p = self.position(m, r); self.assertEqual([p[5, i] for i in range(3)], [9, 9, 9])
        var = next(v for v, d in m.decos.items() if d.get(spv.DEC_LOCATION) == [spv.MESH_ID_LOC]); self.assertEqual({k[1]: v for k, v in r.mem.items() if k[0] == var and v}, {125: 9})


class SizeQuery(unittest.TestCase):
    """vk_android_spv.py separate_size_queries on a module written here: a pool of separate images (a descriptor array), a size query of one of them as the translator emits it"""
    def module(self, broken, more=False, count=20):
        ins = []
        def e(op, *w): ins.append([(len(w) + 1) << 16 | op, *w])
        e(17, 1); e(17, 50); e(17, 5302); e(10, *spv.lit_string('SPV_EXT_descriptor_indexing')); e(14, 0, 1)   # Shader, ImageQuery, RuntimeDescriptorArray; OpMemoryModel
        e(15, 5, 1, *spv.lit_string('main'), 2); e(16, 1, 17, count, 1, 1)   # the workgroup size's literal is an id of the body
        e(71, 2, 34, 1); e(71, 2, 33, 0)
        e(19, 3); e(33, 4, 3); e(22, 5, 32); e(21, 6, 32, 1); e(21, 7, 32, 0); e(25, 8, 5, 1, 0, 0, 0, 1, 0); e(27, 9, 8); e(23, 10, 6, 2)
        e(43, 6, 11, 0); e(43, 7, 12, 21)   # (a constant whose value is an id of the body)
        e(29, 13, 8); e(32, 14, 0, 13); e(32, 15, 0, 8); e(59, 14, 2, 0)
        e(54, 3, 1, 0, 4); e(248, 16); e(65, 15, 17, 2, 11)
        if broken:
            e(61, 9, 20, 17); e(100, 8, 21, 20)
            if more: e(83, 9, 24, 20)
            e(103, 10, 22, 21, 11); e(106, 6, 23, 21)   # a size and a level count
        else: e(61, 8, 20, 17); e(103, 10, 22, 20, 11); e(106, 6, 23, 20)
        e(253); e(56)
        return struct.pack('<5I', spv.MAGIC, 0x10500, 0, 30, 0) + b''.join(struct.pack(f'<{len(x)}I', *x) for x in ins)

    def test_the_image_itself_is_loaded(self):
        m = spv.Module(self.module(True))
        self.assertEqual(spv.separate_size_queries(m), 1)
        self.assertEqual(m.data(), self.module(False))
        if VAL:
            for data, ok in ((self.module(True), False), (m.data(), True)):
                r = subprocess.run([VAL, '--target-env', 'vulkan1.3'], input=data, capture_output=True)
                self.assertEqual(r.returncode == 0, ok, r.stderr)

    def test_a_module_without_it_is_left_as_it_is(self):
        d = self.module(False); m = spv.Module(d)
        self.assertEqual(spv.separate_size_queries(m), 0); self.assertEqual(m.data(), d)

    def test_another_use_is_refused(self):
        with self.assertRaises(ValueError): spv.separate_size_queries(spv.Module(self.module(True, more=True)))


class PrimitiveIdInput(unittest.TestCase):
    """vk_android_spv.py primitive_id_input: a pixel shader's PrimitiveId, written here, read from the mesh programs' per-primitive location"""
    def module(self, builtin=7):
        ins = []
        def e(op, *w): ins.append([(len(w) + 1) << 16 | op, *w])
        e(17, 1); e(17, 2); e(14, 0, 1); e(15, 4, 1, *spv.lit_string('main'), 2, 3); e(16, 1, 7); e(5, 2, *spv.lit_string('primitive_id'))
        e(71, 2, 11, builtin); e(71, 2, 14); e(71, 3, 30, 0)
        e(19, 4); e(33, 5, 4); e(21, 6, 32, 1); e(32, 7, 1, 6); e(32, 8, 3, 6); e(59, 7, 2, 1); e(59, 8, 3, 3)
        e(54, 4, 1, 0, 5); e(248, 9); e(61, 6, 10, 2); e(128, 6, 11, 10, 10); e(62, 3, 11); e(253); e(56)
        return spv.Module(struct.pack('<5I', spv.MAGIC, 0x10500, 0, 12, 0) + b''.join(struct.pack(f'<{len(x)}I', *x) for x in ins))

    def test_read_from_the_location(self):
        m = self.module(); self.assertTrue(spv.primitive_id_input(m)); self.assertEqual(spv.per_primitive_inputs(m, {spv.MESH_ID_LOC}), [spv.MESH_ID_LOC])
        spv.strip_unused_caps(m)
        var = m.io(spv.SC_INPUT)[spv.MESH_ID_LOC][0]; self.assertNotIn(2, m.vars)
        self.assertEqual({k: v for k, v in Run(m, 1, mem={(var, 0): 21}).mem.items() if k[0] == 3}, {(3,): 42})
        if VAL:
            r = subprocess.run([VAL, '--target-env', 'vulkan1.3'], input=m.data(), capture_output=True); self.assertEqual(r.returncode, 0, r.stderr)

    def test_a_shader_that_does_not_read_it(self):
        m = self.module(builtin=17); d = m.data(); self.assertFalse(spv.primitive_id_input(m)); self.assertEqual(m.data(), d)   # (SampleId is another built-in)


class ConstantBase(unittest.TestCase):
    """vk_android_spv.py constant_storage_bases: address = c24[0x110] + c1[0], the base taken from c1 as the translator emits it, on a module written here. s0's element =
    (address + 8 - (c1[0] & -64)) >> 2; s1 is the buffer of c24's entry `other`"""
    def module(self, entry=0x110, scaled=False):
        ins = []
        def e(op, *w): ins.append([(len(w) + 1) << 16 | op, *w])
        e(17, 1); e(14, 0, 1); e(15, 5, 1, *spv.lit_string('main'), 2, 3, 4, 5); e(16, 1, 17, 1, 1, 1)
        for v, n in ((2, 'cp_c1'), (3, 'cp_c24'), (4, 'cp_s0'), (5, 'cp_s1')): e(5, v, *spv.lit_string(n))
        e(71, 14, 6, 16); e(72, 15, 0, 35, 0); e(71, 15, 2); e(71, 16, 6, 4); e(72, 17, 0, 35, 0); e(71, 17, 2)
        for v, b in ((2, 0), (3, 1), (4, 0), (5, 1)): e(71, v, 34, int(v > 3)); e(71, v, 33, b)   # the sets' bindings have the same numbers
        e(19, 6); e(33, 7, 6); e(22, 8, 32); e(21, 9, 32, 1); e(21, 10, 32, 0); e(23, 11, 8, 4); e(43, 10, 12, 64)
        e(28, 14, 11, 12); e(30, 15, 14); e(29, 16, 10); e(30, 17, 16); e(32, 18, 2, 15); e(32, 19, 12, 17); e(32, 20, 2, 8); e(32, 21, 12, 10)
        for i, v in ((22, 0), (23, entry // 16), (24, 2), (25, 0xffffffc0), (26, 8)): e(43, 9, i, v)
        e(43, 9, 27, entry % 16 // 4)
        e(59, 18, 2, 2); e(59, 18, 3, 2); e(59, 19, 4, 12); e(59, 19, 5, 12)
        e(54, 6, 1, 0, 7); e(248, 30)
        e(65, 20, 45, 3, 22, 23, 22); e(61, 8, 46, 45)   # the row's first component, read before
        e(65, 20, 31, 3, 22, 23, 27); e(61, 8, 32, 31); e(124, 9, 33, 32)
        if scaled: e(132, 9, 44, 33, 24); hi = 44   # the word times two: no address
        else: hi = 33
        e(65, 20, 34, 2, 22, 22, 22); e(61, 8, 35, 34); e(124, 9, 36, 35); e(128, 9, 37, hi, 36); e(128, 9, 38, 37, 26); e(199, 9, 39, 36, 25)
        e(130, 9, 40, 38, 39); e(194, 9, 41, 40, 24); e(65, 21, 42, 4, 22, 41); e(124, 10, 43, 41); e(62, 42, 43); e(253); e(56)
        return spv.Module(struct.pack('<5I', spv.MAGIC, 0x10500, 0, 60, 0) + b''.join(struct.pack(f'<{len(x)}I', *x) for x in ins))

    def element(self, m, var):   # what the module writes, for an entry at 0x10000 + 16 (the host binds it at the address rounded down) and c1[0] = 0xc4
        r = Run(m, 1, mem={(3, 0, 17, 0): 0x10010, (2, 0, 0, 0): 0xc4})
        return [k[2] for k in r.mem if k[0] == var]

    def test_the_pushed_address_is_the_base(self):
        m = self.module(); sb = [dict(binding=0, cb_slot=1, cb_offset=0, flags=1), dict(binding=1, cb_slot=24, cb_offset=0x100 // 4, flags=0)]
        self.assertEqual(self.element(m, 4), [(0x10010 + 0xc4 + 8 - 0xc0) >> 2])   # as it was: the address itself for an element
        self.assertEqual(spv.constant_storage_bases(m, sb, 24), 1)
        self.assertEqual(self.element(m, 4), [(0x10 + 0xc4 + 8) >> 2])
        self.assertEqual(sb, [dict(binding=0, cb_slot=24, cb_offset=0x110 // 4, flags=1), dict(binding=1, cb_slot=24, cb_offset=0x100 // 4, flags=0)])
        if VAL:
            r = subprocess.run([VAL, '--target-env', 'vulkan1.3'], input=m.data(), capture_output=True); self.assertEqual(r.returncode, 0, r.stderr)

    def test_an_entry_eight_bytes_on(self):   # the push constants before the entries end at a multiple of 8, not of 16
        m = self.module(entry=0x118); sb = [dict(binding=0, cb_slot=1, cb_offset=0, flags=1)]
        self.assertEqual(spv.constant_storage_bases(m, sb, 24), 1); self.assertEqual((sb[0]['cb_slot'], sb[0]['cb_offset'] * 4), (24, 0x118))
        r = Run(m, 1, mem={(3, 0, 17, 2): 0x10010, (2, 0, 0, 0): 0xc4}); self.assertEqual([k[2] for k in r.mem if k[0] == 4], [(0x10 + 0xc4 + 8) >> 2])

    def test_an_entry_with_a_buffer_shares_it(self):
        m = self.module(); sb = [dict(binding=0, cb_slot=1, cb_offset=0, flags=1), dict(binding=1, cb_slot=24, cb_offset=0x110 // 4, flags=0)]
        self.assertEqual(spv.constant_storage_bases(m, sb, 24), 1)
        self.assertEqual((self.element(m, 4), self.element(m, 5)), ([], [(0x10 + 0xc4 + 8) >> 2])); self.assertEqual([b['flags'] for b in sb], [1, 1])

    def test_anything_else_is_left(self):
        for kw in (dict(entry=0x50), dict(scaled=True)):   # a pushed constant, not an entry; a product
            m = self.module(**kw); d, sb = m.data(), [dict(binding=0, cb_slot=1, cb_offset=0, flags=1)]
            self.assertEqual(spv.constant_storage_bases(m, sb, 24), 0); self.assertEqual((m.data(), sb[0]['cb_slot']), (d, 1))
        m = self.module(); d = m.data(); self.assertEqual(spv.constant_storage_bases(m, [dict(binding=0, cb_slot=24, cb_offset=0x44, flags=1)], 24), 0); self.assertEqual(m.data(), d)


if __name__ == '__main__': unittest.main()
