"""The shader split's reader of Ubisoft's Scimitar .forge archives (forge.py, ssr_forge.py, lzo1x.py), on synthetic archives: the four versions, both block versions, LZO1X in Python and
in C, and damaged or hostile files, which must end in a line about the entry and never in a hang, a large allocation or a crash. No game files. The archive builder follows
nxnative's dm/gfx/tests/test_forge.py (seedds/nxnative, MIT, NOTICE)."""
import contextlib
import ctypes
import io
import os
import random
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from test_unity_text_glslc import ss
import forge
import hvp
import lzo1x
import ssr_forge
import ssr_gpucode

SRC = Path(forge.__file__).with_name('lzo1x_decode.c')


def num(k, field):   # a length past its field: k - field as 0 bytes of 255 each and a last byte that is not 0
    k -= field; out = b''
    while k > 255: out += b'\0'; k -= 255
    return out + bytes([k])


def lzo_pack(d):
    """A small LZO1X encoder for these tests: literal runs, and matches of 3 bytes or more up to 0xbfff back"""
    out, i, lit, seen = bytearray(), 0, 0, {}

    def literals(end):
        nonlocal out
        run = d[lit:end]
        if not run: return
        if not out and len(run) <= 238: out += bytes([17 + len(run)]) + run; return
        if len(run) < 4:   # after a match: in the low bits of its last or its second-last byte
            out[state] |= len(run); out += run; return
        out += (bytes([len(run) - 3]) if len(run) <= 18 else b'\0' + num(len(run) - 3, 15)) + run

    state = 0
    while i < len(d):
        j = seen.get(d[i:i + 4], -1); seen[d[i:i + 4]] = i
        if j < 0 or i - j > 0xbfff or i + 4 > len(d) or (not out and i - lit == 0) or (not out and 0 < i - lit < 4): i += 1; continue
        k = 4
        while i + k < len(d) and d[j + k] == d[i + k] and k < 3000: k += 1
        literals(i); dist = i - j
        if k <= 8 and dist <= 0x800:
            out += bytes([(k - 1) << 5 | ((dist - 1) & 7) << 2, (dist - 1) >> 3]); state = len(out) - 2
        elif dist <= 0x4000:
            out += bytes([32 | k - 2]) if k <= 33 else b'\x20' + num(k - 2, 31)
            out += struct.pack('<H', (dist - 1) << 2); state = len(out) - 2
        else:
            v = dist - 0x4000; hi = v >> 14 << 3
            out += bytes([16 | hi | k - 2]) if k <= 9 else bytes([16 | hi]) + num(k - 2, 7)
            out += struct.pack('<H', (v & 0x3fff) << 2); state = len(out) - 2
        i += k; lit = i
    literals(len(d))
    return bytes(out) + b'\x11\0\0'


def block(chunks, typ=0, ver=1, size=0x80008000):   # chunks [(raw size, stored bytes)], each after its u32 checksum
    f = '<HH' if ver == 1 else '<II'
    return forge.BLOCK + struct.pack('<HBIH', ver, typ, size, len(chunks)) + b''.join(struct.pack(f, raw, len(s)) for raw, s in chunks) + b''.join(b'\xcc' * 4 + s for _, s in chunks)


def packed(d, n=0x8000, **k):   # d in chunks of n bytes, compressed where that is shorter
    return block([(len(c), z if len(z := lzo_pack(c)) < len(c) else c) for c in (d[i:i + n] for i in range(0, len(d), n))], **k)


def archive(ents, version=27, tables=1):   # ents [(name, entry bytes)]
    v27 = version == 27
    row, stride, extra = struct.Struct('<QQI' if v27 else '<qII'), 0xc0 if v27 else 0xbc, 0 if v27 else forge.ENTRY_HEAD
    out = bytearray(forge.MAGIC + struct.pack('<Iq', version, 0x20)); out += bytes(0x20 - len(out))
    out += struct.pack('<IIqqII', len(ents), 1, 0, -1, 5000, 1) + bytes(4 if v27 else 0) + struct.pack('<q', len(out) + (0x2c if v27 else 0x28))
    step = -(-len(ents) // tables) or 1; groups = [ents[i:i + step] for i in range(0, len(ents), step)]
    at = len(out); data = at + sum(0x30 + (row.size + stride) * len(g) for g in groups)
    body = b''
    for g in groups:
        n = len(g); idx = at + 0x30; names = idx + row.size * n; end = names + stride * n
        out += struct.pack('<IIqqIIqq', n, 1, idx, -1 if g is groups[-1] else end, 0, n, names, data)
        for nm, e in g: out += row.pack(data + len(body), 0x1234, len(e) - extra); body += e
        for nm, e in g: out += (bytes(forge.NAME_AT) + nm.encode()).ljust(stride, b'\0')
        at = end
    return bytes(out + body)


def entry(blocks): return b'FILEDATA' + bytes(forge.ENTRY_HEAD - 8) + b''.join(blocks)


def shader(stage, seed, n=0x100):
    sph = bytearray(0x50); struct.pack_into('<I', sph, 0, {'vs': 1, 'ps': 5}[stage] << 10)
    if stage == 'ps': struct.pack_into('<I', sph, 24, 0xff00)   # reads generic input 1
    code = forge.GFX_MAGIC + bytes(0x2c) + bytes(sph) + bytes([seed]) * (n - 0x80)
    ctl = bytearray(0x880); ctl[:4] = forge.CTL_MAGIC; struct.pack_into('<I', ctl, 0x20, 0x880); struct.pack_into('<I', ctl, 0x704, len(code))
    return bytes(ctl), code


def bnsh(stages):   # one variation; stages [(slot, (control section, code area))]: slot 0 vertex, 4 pixel
    d = bytearray(0x260); d[:8] = b'BNSH\0\0\0\0'; d[0x60:0x64] = b'grsc'
    struct.pack_into('<IQ', d, 0x7c, 1, 0x100); struct.pack_into('<Q', d, 0x110, 0x140)
    for i, (slot, (ctl, code)) in enumerate(stages):
        at = 0x200 + 0x20 * i; struct.pack_into('<Q', d, 0x148 + 8 * slot, at)
        struct.pack_into('<QQII', d, at + 8, len(d), len(d) + len(ctl), len(code), len(ctl)); d += ctl + code
    struct.pack_into('<I', d, 0x1c, len(d))
    return bytes(d)


VS, PS, VS2, PS2 = shader('vs', 1), shader('ps', 2), shader('vs', 3), shader('ps', 4)


def scan(d, name='DataNX.forge', **k):
    """The archive through scan_jobs and scan_file: ({key: entry}, pairs, extras, what was printed)"""
    with tempfile.TemporaryDirectory() as t, contextlib.redirect_stdout(io.StringIO()) as said:
        p = os.path.join(t, name); Path(p).write_bytes(d)
        big, files = ss.scan_jobs([(p, name)], **k)
        keys, pairs, extras = {}, set(), []
        for j in big + files:
            _, uniq, pr, x = ss.scan_file(j); keys.update(uniq); pairs |= pr; extras.append(x)
    return keys, pairs, extras, said.getvalue(), len(big), len(files)


class Lzo(unittest.TestCase):
    def samples(self):
        r = random.Random(7)
        yield from (b'', b'a', b'abcd' * 5000, bytes(100000), bnsh([(0, VS)]), r.randbytes(700))
        for _ in range(150):
            words = [r.randbytes(r.randrange(1, 40)) for _ in range(r.randrange(1, 30))]
            yield b''.join(r.choice(words) for _ in range(r.randrange(1, 400)))
        far = r.randbytes(0x9000); yield far + far + far[:77]   # matches past 0x4000

    def test_python_round_trip(self):
        for d in self.samples(): self.assertEqual(lzo1x.decode(lzo_pack(d), len(d)), d)

    def test_wrong_size_and_cut(self):
        z = lzo_pack(b'abcd' * 100)
        for s, n in ((z, 399), (z, 401), (z[:-1], 400), (z + b'x', 400), (b'', 0), (b'\x40\0\x11\0\0', 3)):
            with self.assertRaises(ValueError): lzo1x.decode(s, n)

    def test_library_that_does_not_load(self):
        with mock.patch.dict(os.environ, {lzo1x.LZO_LIB_ENV: os.path.join(tempfile.gettempdir(), 'no-such-lzo.so')}):
            with self.assertRaises(ValueError): lzo1x.decode(lzo_pack(b'abc'), 3)


class Native(unittest.TestCase):
    """lzo1x_decode.c (liblzo1x.so in the APK) gives the Python decoder's bytes, refuses what it refuses, and never writes outside its output"""
    @classmethod
    def setUpClass(cls):
        cc = os.environ.get('CC') or shutil.which('cc') or shutil.which('clang') or shutil.which('gcc')
        if not cc: raise unittest.SkipTest('no C compiler')
        cls.dir = tempfile.mkdtemp(prefix='lzo1x-')
        cls.lib = os.path.join(cls.dir, 'lzo1x_test.dll' if sys.platform == 'win32' else 'liblzo1x.so')
        r = subprocess.run([cc, '-shared', '-O2', '-Wall', '-Wextra', '-Werror', *([] if sys.platform == 'win32' else ['-fPIC']), '-o', cls.lib, str(SRC)], capture_output=True, text=True)
        if r.returncode: raise AssertionError(r.stderr)

    @classmethod
    def tearDownClass(cls):
        lzo1x._libs.pop(cls.lib, None); shutil.rmtree(cls.dir, ignore_errors=True)   # (a loaded DLL stays on Windows)

    def test_same_as_python(self):
        with mock.patch.dict(os.environ, {lzo1x.LZO_LIB_ENV: self.lib}):
            self.assertIsNotNone(lzo1x.native())
            for d in Lzo.samples(self): self.assertEqual(lzo1x.decode(lzo_pack(d), len(d)), d)

    def test_hostile_streams(self):
        f = ctypes.CDLL(self.lib).lzo1x_unpack; f.argtypes = [ctypes.c_char_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t]; f.restype = ctypes.c_long
        r = random.Random(11); base = [lzo_pack(d) for d in list(Lzo.samples(self))[2:40] if len(d) < 5000]
        for i in range(6000):
            s = bytearray(r.choice(base) if i % 3 else r.randbytes(r.randrange(0, 60)))
            for _ in range(r.randrange(0, 4)):
                if s: s[r.randrange(len(s))] = r.randrange(256)
            s = bytes(s[:r.randrange(len(s) + 1)] if i % 5 == 0 else s); cap = r.choice((0, 1, 50, 400, 6000))
            out = ctypes.create_string_buffer(b'\xa5' * (cap + 64), cap + 64)
            n = f(s, len(s), ctypes.addressof(out) + 32, cap)
            self.assertEqual((out.raw[:32], out.raw[32 + cap:]), (b'\xa5' * 32, b'\xa5' * 32)); self.assertTrue(-4 <= n <= cap)
            try: py = hvp.lzo1x(s, n if n >= 0 else cap)
            except (ValueError, IndexError): py = None
            self.assertEqual(py, out.raw[32:32 + n] if n >= 0 else None, s.hex())


def anvil(ents):   # a version 28 archive; ents [(file data id, stored bytes)]. After Polar's test_split_forge.py (hidayat077/Polar, MIT, NOTICE)
    out = bytearray(0x120 + 20 * len(ents)); out[:9] = forge.MAGIC; struct.pack_into('<Iq', out, 9, 28, 0x40)
    struct.pack_into('<I', out, 0x40, len(ents)); struct.pack_into('<q', out, 0x74, 0x120); body = b''
    for i, (fid, e) in enumerate(ents): struct.pack_into('<qQI', out, 0x120 + 20 * i, len(out) + len(body), fid, len(e)); body += e
    return bytes(out + body)


def anvil_block(chunks, typ=10, ver=3):   # chunks [(raw size, stored bytes)]
    return (forge.BLOCK + struct.pack('<HBII', ver, typ, 0x80040000, len(chunks)) + b''.join(struct.pack('<II', raw, len(s)) for raw, s in chunks)
            + b''.join(b'\xcc' * 4 + s for _, s in chunks))


def compute(seed, n=0x200):   # a headerless compute program: its thread group is in the control section
    ctl = bytearray(0x880); ctl[:4] = forge.CTL_MAGIC; struct.pack_into('<I', ctl, 0x20, 0x880); struct.pack_into('<I', ctl, 0x704, n); struct.pack_into('<3I', ctl, 0x748, 8, 8, 1)
    return bytes(ctl), bytes(n - 8) + bytes([seed]) * 8


def gpucode(*shaders):   # one GPUCODEONLY blob: each code area, a u32, its control section
    return ssr_gpucode.MAGIC + struct.pack('<I', 0x300) + b''.join(code + b'\xef\xbe\xad\xde' + ctl for ctl, code in shaders)


class Anvil(unittest.TestCase):
    """Version 28 and GPUCODEONLY files (Immortals Fenyx Rising)"""
    CS = compute(5)

    def test_shader_file(self):
        first = gpucode(VS, PS)
        keys, pairs, extras, said, big, files = scan(first + gpucode(self.CS), 'ShaderDataNVN.bin')
        self.assertEqual({v[1] for v in keys.values()}, {'vs', 'ps', 'cs'}); self.assertEqual((pairs, big, files), (set(), 0, 1))
        self.assertEqual(set(keys), {ss.skey(*x) for x in (VS, PS, self.CS)}); self.assertNotIn('RED', said)
        self.assertIn(f'/ShaderDataNVN.bin#GPU@{0x10 + len(VS[1]) + 4:#x}', {v[0] for v in keys.values()})   # the label form of the profile's shader_map.tsv

    def test_a_control_section_without_its_code_is_counted(self):
        d = bytearray(gpucode(VS, PS)); struct.pack_into('<I', d, 0x10 + len(VS[1]) + 4 + 0x704, 0x2000)
        keys, *_, said, _, _ = scan(bytes(d), 'ShaderDataNVN.bin')
        self.assertEqual(list(keys), [ss.skey(*PS)]); self.assertIn('/ShaderDataNVN.bin: 1 GPUCODEONLY control sections', said)

    def test_archive(self):
        blob, other = gpucode(VS, PS), gpucode(self.CS)
        d = anvil([(0x18d3d355980, anvil_block([(4, b'meta')]) + bytes(3) + anvil_block([(len(blob), b'oodle')])), (0x99, other), (0x10, b'tiny'), (0x20, b'no shader in this one')])
        with mock.patch.object(ss, 'oodle', side_effect=lambda c, n: blob if (c, n) == (b'oodle', len(blob)) else b''): keys, pairs, extras, said, big, files = scan(d)
        self.assertEqual(set(keys), {ss.skey(*x) for x in (VS, PS, self.CS)}); self.assertEqual(files, 0); self.assertNotIn('RED', said)
        where = {v[1]: v[0] for v in keys.values()}
        self.assertTrue(where['vs'].startswith('/DataNX.forge#18d3d355980#GPU@0x') and where['cs'].startswith('/DataNX.forge#99#GPU@0x'), where)
        self.assertEqual(ss.source_file(where['vs'].lstrip('/'), {'DataNX.forge'}), 'DataNX.forge')

    def test_a_damaged_entry_is_reported_and_costs_that_entry(self):
        blob = gpucode(PS)
        def dead(c, n): raise SystemExit('[RED] the decoder ended')
        for what, bad in {'type': anvil_block([(99, b'x')], typ=6), 'version': anvil_block([(1, b'x')], ver=1), 'cut': anvil_block([(4, b'meta')])[:-1], 'decoder': anvil_block([(99, b'x')]),
                          'total': anvil_block([(0xffffffff, b'x')] * 2), 'chunk count': forge.BLOCK + struct.pack('<HBII', 3, 10, 0, 0xffffffff)}.items():
            with self.subTest(what), mock.patch.object(ss, 'oodle', side_effect=dead):
                keys, _, extras, said, *_ = scan(anvil([(1, bad), (2, blob)]))
                self.assertEqual(list(keys), [ss.skey(*PS)]); self.assertIn('[RED] /DataNX.forge#1: ', said); self.assertIn('unreadable', [x[0] for x in extras if isinstance(x, tuple)])

    def test_tables_outside_the_file(self):
        d = anvil([(1, gpucode(PS))])
        def with_(fmt, at, v): b = bytearray(d); struct.pack_into(fmt, b, at, v); return bytes(b)
        for what, x in {'cut': d[:-1], 'count': with_('<I', 0x40, 0xffffffff), 'rows': with_('<I', 0x40, 1 << 19), 'header': with_('<q', 13, -8), 'table': with_('<q', 0x74, 1 << 62), 'offset': with_('<q', 0x120, -5)}.items():
            with self.subTest(what):
                with self.assertRaises(ValueError): forge.anvil_entries(x)
                keys, _, extras, said, *_ = scan(x); self.assertIn('RED', said); self.assertEqual(keys, {})


class Forge(unittest.TestCase):
    def test_v27(self):
        for ver, size, n in ((1, 0x80008000, 0x8000), (2, 0x80040000, 0x40000)):
            with self.subTest(block=ver):
                a = packed(b'head' + bnsh([(0, VS)]) + bytes(3) + bnsh([(4, PS)]), ver=ver, size=size, n=n)
                b = packed(b'names only' * 9, ver=ver, size=size, n=n) + packed(bnsh([(0, VS2), (4, PS2)]), ver=ver, size=size, n=500)
                keys, pairs, extras, said, big, files = scan(archive([('Solid Color#1', b'FILEDATA' + a), ('mat_b', b), ('sound', b'no block')], tables=2))
                self.assertEqual((len(keys), files), (4, 0)); self.assertNotIn('RED', said)
                k = {v[0]: key for key, v in keys.items()}
                self.assertEqual(sum('#SCIMITAR:' in w and 'Solid_Color_1/block0#BNSH@' in w and w.endswith('#stage0') for w in k), 2)   # one stage each
                self.assertEqual(sum('mat_b/block1#BNSH@0x0#var0' in w for w in k), 1)   # (both stages have one label)
                vs2, ps2 = ss.skey(*VS2), ss.skey(*PS2)
                self.assertEqual(pairs, {(vs2, ps2)})
                sp, cover = ss.separable_pairs(keys)
                self.assertEqual({v for v, _ in sp}, {ss.skey(*VS)}); self.assertTrue(cover)
                self.assertEqual(ss.source_file(next(iter(k)).lstrip('/'), {'DataNX.forge'}), 'DataNX.forge')

    def test_v25_and_v31(self):
        raw = b'mat' + b''.join(VS + PS)
        for ver, typ in ((25, 4), (31, 6)):
            d = archive([('mat', entry([block([(len(raw), b'oodle'), (3, b'end')], typ)]))], ver)
            with mock.patch.object(ss, 'oodle', side_effect=lambda c, n: raw if (c, n) == (b'oodle', len(raw)) else b''): keys, *_ = scan(d)
            self.assertEqual(sorted(keys), sorted((ss.skey(*VS), ss.skey(*PS))))

    def test_other_versions_and_files_go_on(self):
        for d in (archive([('a', b'x')], 27).replace(b'\x1b\0\0\0', b'\x1d\0\0\0', 1), b'scimitar\0', b'not a forge' * 9):
            keys, _, extras, _, big, files = scan(d); self.assertEqual((keys, big, files), ({}, 0, 1))

    def test_a_damaged_entry_costs_that_entry(self):
        good, bad = packed(bnsh([(0, VS)])), bytearray(packed(bnsh([(4, PS)])))
        bad[-1] ^= 0xff   # the end marker
        keys, _, extras, said, *_ = scan(archive([('bad', bytes(bad)), ('good', good)]))
        self.assertEqual(list(keys), [ss.skey(*VS)]); self.assertIn('unreadable', [x[0] for x in extras if isinstance(x, tuple)]); self.assertIn('bad', said)

    def test_tables(self):
        d = archive([('a', b'12345678'), ('b', b'x')])
        self.assertEqual([(s, n) for _, s, n in forge.entries(d)], [(8, 'a'), (1, 'b')])
        tab = 0x20 + 0x2c
        def with_(fmt, at, v): b = bytearray(d); struct.pack_into(fmt, b, at, v); return bytes(b)
        for what, x in {'cut': d[:-1], 'count': with_('<I', 0x20, 3), 'few': with_('<I', 0x20, 1), 'many': with_('<I', 0x20, 0xffffffff), 'rows': with_('<I', tab, 0xffffffff),
                        'loop': with_('<q', tab + 16, tab), 'negative header': with_('<q', 13, -8), 'table': with_('<q', 0x20 + 0x24, 1 << 62), 'next': with_('<q', tab + 16, -2),
                        'names': with_('<q', tab + 32, -1), 'offset': with_('<q', tab + 0x30, -5), 'size': with_('<I', tab + 0x30 + 16, 0xffffffff), 'short': d[:14]}.items():
            with self.subTest(what), self.assertRaises(ValueError): forge.entries(x)

    def test_blocks_that_claim_too_much(self):
        z = lzo_pack(bytes(1000))
        for what, b in {'raw past the chunk size': block([(0x7fffffff, z)], ver=2, size=0x80040000), 'raw past what LZO1X gives': block([(0xffff, b'\x11\0\0')]),
                        'stored past the entry': block([(1000, z)])[:-1], 'type': block([(1000, z)], typ=4), 'block version': block([], ver=3),
                        'chunk table': forge.BLOCK + struct.pack('<HBIH', 1, 0, 0, 0xffff), 'header': forge.BLOCK, 'total': block([(0x7fffffff, z)] * 3, ver=2, size=0xffffffff)}.items():
            t = time.monotonic()
            with self.subTest(what), self.assertRaises(ValueError): list(forge.read(b, 0, len(b), 27, None))
            self.assertLess(time.monotonic() - t, 1)

    def test_random_damage(self):
        d = archive([(f'm{i}', packed(bnsh([(0, shader('vs', i))]), n=700)) for i in range(4)], tables=2)
        r = random.Random(3); head = len(d) - sum(s for _, s, _ in forge.entries(d))
        for i in range(400):
            b = bytearray(d)
            for _ in range(r.randrange(1, 6)): b[r.randrange(head if i % 2 else len(b))] = r.choice((0, 1, 0x7f, 0x80, 0xff, r.randrange(256)))
            if i % 7 == 0: del b[r.randrange(len(b)):]
            t = time.monotonic(); keys, _, extras, said, *_ = scan(bytes(b))
            self.assertLess(time.monotonic() - t, 5); self.assertNotIn('Traceback', said)
            self.assertFalse([x for x in extras if isinstance(x, tuple) and any(e in x[1] for e in ('IndexError', 'struct.error', 'MemoryError', 'TypeError'))], extras)


if __name__ == '__main__':
    unittest.main()
