"""Unreal Engine 3 shader caches (Batman: Arkham Knight, BioShock Infinite), without game data: package chunks (Oodle, zlib, LZ4, a whole-file chunk), shader records,
DNBC blocks and the key mask (shader_key_skip)."""
import os
from pathlib import Path
import struct
import sys
import tempfile
import unittest
import zlib

import lz4.block

os.environ.setdefault('DM_GAME', '010015100B514000')
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import shader_split


def shader(seed, code_len=0x100):
    """A pixel shader: a code area (graphics header, SPH stage 5) and its 0x880-byte control section"""
    code = bytearray(code_len); code[:4] = shader_split.GFX_MAGIC; struct.pack_into('<I', code, 0x30, 5 << 10); code[0x80:0x84] = struct.pack('<I', seed)
    ctl = bytearray(0x880); ctl[:4] = shader_split.CTL_MAGIC; struct.pack_into('<I', ctl, 0x704, code_len); ctl[0x7d0:0x7e8] = bytes([seed & 0xff]) * 0x18
    return bytes(code), bytes(ctl)


def record(code, ctl, extra=False):
    """A cache record: u32 length, u32 code area length, u32 control length (one more u32 in the global cache), the code area, then the control section"""
    head = struct.pack('<III', len(code) + len(ctl) + 0x10, len(code), len(ctl)) + (b'\0\0\0\0' if extra else b'')
    return head + code + ctl


def dnbc(code, ctl, extra=bytes(16)):
    """BioShock Infinite's DNBC block: 'DNBC', u32 version 1, then (size, offset) of the code area, the control section and an extra area, offsets from +0x20"""
    return struct.pack('<4s7I', b'DNBC', 1, len(code), 0, len(ctl), len(code), len(extra), len(code) + len(ctl)) + code + ctl + extra


def lz4_chunk(body, block=0x20000):
    """One compressed chunk of LZ4 blocks (a block LZ4 cannot shrink is stored whole)"""
    import lz4.block
    blocks = [body[i:i + block] for i in range(0, len(body), block)]
    stored = [c if len(c := lz4.block.compress(b, store_size=False)) < len(b) else b for b in blocks]
    return shader_split.UE3_TAG + struct.pack('<III', block, sum(map(len, stored)), len(body)) + b''.join(struct.pack('<II', len(s), len(b)) for s, b in zip(stored, blocks)) + b''.join(stored)


def deflate(b):
    """zlib.compress, never of exactly the block's own size: two equal sizes mean a block stored whole (zlib and zlib-ng give different sizes)"""
    c = zlib.compress(b); return c if len(c) != len(b) else zlib.compress(b, 0)


def package(body, block=0x40, compress=None):
    """An Unreal Engine 3 package of file version 864: a summary, then one compressed chunk of the body in blocks of `block` bytes"""
    blocks = [body[i:i + block] for i in range(0, len(body), block)]
    stored = [compress(b) if compress else b for b in blocks]
    chunk = shader_split.UE3_TAG + struct.pack('<III', block, sum(map(len, stored)), len(body)) + b''.join(struct.pack('<II', len(s), len(b)) for s, b in zip(stored, blocks))
    summary = shader_split.UE3_TAG + struct.pack('<HH', 864, 0x80e3) + b'summary.'
    return summary + chunk + b''.join(stored), summary


def wide_package(regions, block=0x40, compress=None):
    """A package with 64-bit chunk tables (Mortal Kombat 11): the summary, flags 0x10 and the region count at 0x64, the region directory, then each region's one chunk"""
    summary = bytearray(0x64); summary[:4] = shader_split.UE3_TAG; struct.pack_into('<HH', summary, 4, 769, 0)
    dirsize = sum(4 + 6 + 36 + 32 for _ in regions); at = 0x6c + dirsize; raw = at; table = data = b''
    for i, body in enumerate(regions):
        blocks = [body[k:k + block] for k in range(0, len(body), block)]; stored = [compress(b) if compress else b for b in blocks]
        chunk = struct.pack('<4Q', 0x9e2a83c1, block, sum(map(len, stored)), len(body)) + b''.join(struct.pack('<2Q', len(c), len(b)) for c, b in zip(stored, blocks)) + b''.join(stored)
        table += struct.pack('<I', 6) + f'reg{i}_'.encode() + b'\0' + struct.pack('<4QI', raw, len(body), at, len(chunk), 1) + struct.pack('<4Q', raw, len(body), at, len(chunk))
        data += chunk; raw += len(body); at += len(chunk)
    head = bytes(summary) + struct.pack('<II', 0x10, len(regions)) + table
    return head + data, head


def wide_record(code, ctl, pad=0x20):
    """Its shader record: u32 control length (padding included), code length, 0, control length again, then the control section and the code area"""
    ctl = bytearray(ctl) + bytes(pad); struct.pack_into('<I', ctl, 0x20, len(ctl) - pad)
    return struct.pack('<4I', len(ctl), len(code), 0, len(ctl)) + bytes(ctl) + code


class Ue3CacheTests(unittest.TestCase):
    def setUp(self):
        self.real_oodle, self.real_skip = shader_split.oodle, shader_split.KEY_SKIP
        self.calls = []
        def fake_oodle(comp, n):   # stands in for the game's decoder in the Mac host (DM_OODLE_SERVE): the "compressed" block is the raw one behind a two-byte header
            self.calls.append(len(comp)); self.assertEqual(comp[:2], b'\x8c\x0a'); return comp[2:2 + n]
        shader_split.oodle = fake_oodle

    def tearDown(self):
        shader_split.oodle, shader_split.KEY_SKIP = self.real_oodle, self.real_skip

    def test_package_tag_tells_ue3_from_ue4(self):
        self.assertTrue(shader_split.ue3_package(shader_split.UE3_TAG + struct.pack('<HH', 864, 0x80e3)))
        self.assertFalse(shader_split.ue3_package(shader_split.UE3_TAG + struct.pack('<i', -7)))   # Unreal Engine 4's legacy file version
        for bs in (0x10000, 0x20000, 0x40000):   # BioShock Infinite: a package compressed whole, its first chunk at 0 (the block size after the tag)
            self.assertTrue(shader_split.ue3_package(shader_split.UE3_TAG + struct.pack('<I', bs)))

    def test_chunks_zlib_stored_and_oodle(self):
        body = b''.join(record(*shader(i)) for i in range(3))
        for compress, oodle_calls in ((zlib.compress, 0), (None, 0), (lambda b: b'\x8c\x0a' + b + b'pad', None)):
            self.calls.clear()
            d, summary = package(body, compress=compress)
            self.assertEqual(shader_split.ue3_body(d, 'p.xxx'), summary + body)
            if oodle_calls is not None: self.assertEqual(len(self.calls), oodle_calls)
            else: self.assertTrue(self.calls)

    def test_wide_package(self):   # 3DECKER-NX: Mortal Kombat 11
        import ssr_ue3
        bodies = [b'names', b''.join(wide_record(*shader(i)) for i in range(3)) + b'tail']
        for compress in (None, lambda b: b'\x8c\x0a' + b):
            d, head = wide_package(bodies, compress=compress)
            whole = ssr_ue3.wide_body(shader_split, d, 'p.xxx'); self.assertEqual(whole, head + b''.join(bodies))
            got = ssr_ue3.wide_shaders(shader_split, whole, 'p.xxx')
            self.assertEqual([(st, code) for _, st, _, code in got], [('ps', shader(i)[0]) for i in range(3)])
            self.assertTrue(all(w.startswith('p.xxx#UE3@') for w, *_ in got))
        with self.assertRaisesRegex(SystemExit, 'after the last region'): ssr_ue3.wide_body(shader_split, d + b'x', 'p.xxx')
        self.assertIsNone(ssr_ue3.wide_body(shader_split, package(bodies[1])[0], 'p.xxx'))   # the narrow framing goes on to ue3_body
        chance = bytearray(d); struct.pack_into('<I', chance, 0x6c, 0); self.assertIsNone(ssr_ue3.wide_body(shader_split, bytes(chance), 'p.xxx'))

    def test_chunks_must_run_to_the_end(self):
        d, _ = package(record(*shader(1)))
        with self.assertRaisesRegex(SystemExit, 'no compressed chunk'):
            shader_split.ue3_body(d + b'trailing', 'p.xxx')

    def test_lz4_chunks_and_zero_padding(self):
        summary = shader_split.UE3_TAG + struct.pack('<HH', 0x2dc, 0) + b'summary.' * 8
        body = b'BIOSHOCK_UE3_BODY_' * 100
        self.assertEqual(shader_split.ue3_body(summary + lz4_chunk(body) + bytes(0x8000), 'p.xxx'), summary + body)
        self.assertEqual(self.calls, [], 'LZ4 blocks are not sent to the Oodle decoder')

    def test_whole_file_package(self):
        body = shader_split.UE3_TAG + struct.pack('<HH', 0x2dc, 0) + b'STARTUP_PKG_' * 200
        self.assertEqual(shader_split.ue3_body(lz4_chunk(body) + bytes(0x4000), 'Startup.xxx'), body)

    def test_dnbc_blocks_lz4_raw_and_direct(self):
        import lz4.block
        (vc, vk), (pc, pk) = shader(1), shader(2)
        vc = vc[:0x30] + struct.pack('<I', 1 << 10) + vc[0x34:]   # a vertex shader (SPH stage 1)
        b1, b2 = dnbc(vc, vk), dnbc(pc, pk)
        z1 = lz4.block.compress(b1, store_size=False)
        d = b'BMSG' + bytes(12) + struct.pack('<II', len(b1), len(z1)) + z1 + bytes(16) + b2   # an LZ4 block with its sizes before it, then a stored block
        got = shader_split.ue3_shaders(d, '/GlobalShaderCache-NX.bin')
        self.assertEqual([(st, ctl, code) for _, st, ctl, code in got], [('vs', vk, vc), ('ps', pk, pc)])
        offs = [int(shader_split.DIRECT_FORMS.search(w).group(5), 16) for w, *_ in got]
        self.assertEqual(offs, [24, 24 + len(z1) + 16])
        self.assertEqual(shader_split.ue3_dnbc_direct(d, '/GlobalShaderCache-NX.bin', offs), got)

    def test_records_of_both_caches(self):
        shaders = [shader(i, 0x100 + 0x80 * (i % 2)) for i in range(4)]
        d = b'BMSG' + b'\0' * 12 + b''.join(record(c, k, extra=i % 2 == 0) for i, (c, k) in enumerate(shaders))
        got = shader_split.ue3_shaders(d, 'g.bin')
        self.assertEqual([(st, ctl, code) for _, st, ctl, code in got], [('ps', k, c) for c, k in shaders])
        self.assertTrue(all('#UE3@' in w for w, *_ in got))   # single-stage programs (separable_pairs)

    def test_key_skip_masks_the_compile_information(self):
        (c1, k1), (_, k2) = shader(1), shader(2)
        k2 = k1[:0x7d0] + k2[0x7d0:0x7e8] + k1[0x7e8:]   # the same section but its compile information
        shader_split.KEY_SKIP = (0, 0)
        self.assertNotEqual(shader_split.skey(k1, c1), shader_split.skey(k2, c1))
        self.assertFalse(shader_split.same_shader((k1, c1), (k2, c1)))
        shader_split.KEY_SKIP = (0x7d0, 0x18)
        self.assertEqual(shader_split.skey(k1, c1), shader_split.skey(k2, c1))
        self.assertTrue(shader_split.same_shader((k1, c1), (k2, c1)))
        self.assertEqual(shader_split.skey(k1, c1), shader_split.hashlib.sha256(k1[:0x7d0] + bytes(0x18) + k1[0x7e8:] + c1).hexdigest()[:16])


def compact_record(ins0, data=b'', ins1=b'', *, x0=0x11, f710=0, b14=0, b15=0, b16=1, f724=0, x1=0x22, f794=0x40, compile_info=b'', meta_len=None):
    """A compact UE3 shader record: {u32 region_len, u32 meta_len (< 0x880), u32 0, region (ins0 || data || ins1), meta}."""
    region = ins0 + data + ins1
    meta = bytearray(max(0x28, 0x28 + len(compile_info), meta_len or 0))
    struct.pack_into('<5I', meta, 0x00, 1, len(ins0), len(data), x0, f710)
    meta[0x14], meta[0x15], meta[0x16] = b14, b15, b16
    struct.pack_into('<4I', meta, 0x18, f724, len(ins1), x1, f794)
    if compile_info:
        meta[0x28:0x28 + len(compile_info)] = compile_info
    if meta_len is not None:
        meta = meta[:meta_len]
    return struct.pack('<III', len(region), len(meta), 0) + region + bytes(meta)


def read(d, label):
    """The records of a decoded body, as ssr_ue3.scan reads it"""
    import ssr_ue3
    return shader_split.ue3_shaders(d, label) or ssr_ue3.compact_shaders(shader_split, d, label)


class ScanTests(unittest.TestCase):
    """Files on disk, as the split's workers read them"""
    def scan(self, name, data):
        with tempfile.TemporaryDirectory() as t:
            p = os.path.join(t, name); Path(p).write_bytes(data)
            return shader_split.scan_file((p, 'Game/Cooked/' + name))

    def test_texture_cache_is_no_package(self):
        """Batman: Arkham Asylum's Textures.tfc: chunks of texture mips with padding between them. It holds no shader, and reading it as a package said that the file was damaged"""
        mips = lz4_chunk(b'texture mip' * 50, 0x20000) + b'\x07' * 0x33 + lz4_chunk(b'another mip' * 50, 0x20000)
        for name in ('Textures.tfc', 'CHARTEXTURES.TFC'):
            self.assertEqual(self.scan(name, mips), ('Game/Cooked/' + name, {}, set(), {}))
        self.assertEqual(self.scan('Startup.xxx', mips)[3][0], 'unreadable')   # a package like that still is one

    def test_lz4_records_in_a_package_compressed_whole(self):
        """Outlast: each record is an LZ4 block of its own, and Engine.xxx, OLGame.xxx and Startup.xxx are one chunk of 0x80000-byte blocks from their first byte; the split found no shader"""
        def rec(seed, extra=3):
            code, ctl = shader(seed); ctl = bytearray(ctl[:0x848]); struct.pack_into('<I', ctl, 0x20, 0x848)
            return bytes(ctl), code, struct.pack('<4H', len(code), len(ctl), 1, extra) + bytes(2 * extra) + lz4.block.compress(code + bytes(ctl), store_size=False)
        recs = [rec(i, i) for i in range(3)]
        body = shader_split.UE3_TAG + struct.pack('<HH', 864, 0) + b'names' + b''.join(struct.pack('<I', len(r)) + r for _, _, r in recs) + b'\x48\x08' * 20
        want = {shader_split.skey(ctl, code) for ctl, code, _ in recs}
        for data in (lz4_chunk(body, 0x80000) + bytes(0x4000), package(body, compress=deflate)[0]):
            _, keys, _, extra = self.scan('Startup.xxx', data)
            self.assertEqual((set(keys), extra), (want, {}))
        broken = bytearray(body); broken[body.index(recs[1][2]) + 2 * 1 + 8] ^= 0xff   # a record that does not decode is left out, the others stay
        self.assertEqual(set(self.scan('Startup.xxx', lz4_chunk(bytes(broken), 0x80000))[1]), want - {shader_split.skey(*recs[1][:2])})

    def test_package_of_compact_records(self):
        """Batman: Arkham City 1.0.2: packages whose records store no control section; the split found no shader in the whole game"""
        body = b'names...' + compact_record(Ue3CompactRecordTests.vs_a, b'\x5a' * 0x40, Ue3CompactRecordTests.vs_b) + compact_record(Ue3CompactRecordTests.ps, b'\x5a' * 0x40)
        rel, keys, _, extra = self.scan('Startup.xxx', package(body, compress=deflate)[0])
        self.assertEqual((sorted(v[1] for v in keys.values()), extra), (['ps', 'vs'], {}))


class Ue3CompactRecordTests(unittest.TestCase):
    """From seedds/nxnative (MIT, see NOTICE). UE3 compact records without stored NVN control sections (single-module, inline two-module VertexA+VertexB, multi-block c1 constants, metadata fields, lookalikes, and the CTL_MAGIC gate)."""
    # Maxwell SPH word 0: version 3 (0x60) | VTG (1) | stage 0 (VertexA) or stage 1 (VertexB), or PS (2) | stage 5.
    vs_a = struct.pack('<I', 0x0061) + bytes(0x6c)   # 0x70 bytes (0x30 + 0x70 = 0xa0 <= 0x100)
    vs_b = struct.pack('<I', 0x0461) + bytes(0x6c)   # 0x70 bytes
    ps = struct.pack('<I', 0x1462) + bytes(0x6c)     # 0x70 bytes
    c1_small = b'\x5a' * 0x40
    c1_large = b'\x3c' * 0x140   # > 0x100 bytes: requires 256-byte rounding (0x200), not a fixed 0x100 block

    def test_two_module_vertex_record(self):
        rec = compact_record(self.vs_a, self.c1_small, self.vs_b, x0=0x11, f710=0x33, b14=1, b15=0, b16=1, f724=0x44, x1=0x22, f794=0x40)
        got = read(rec, 'gs.bin')
        self.assertEqual([(w, st) for w, st, _, _ in got], [('gs.bin#UE3@0', 'vs')])
        ctl, code = got[0][2], got[0][3]
        self.assertEqual(list(struct.unpack_from('<5I', ctl, 0x6f8)), [len(self.vs_a), len(self.c1_small), 0x100, 0x300, 0x30])
        self.assertEqual(list(struct.unpack_from('<6I', ctl, 0x748)), [0x30, len(self.vs_a), 0x11, 0x230, len(self.vs_b), 0x22])
        self.assertEqual([struct.unpack_from('<I', ctl, o)[0] for o in (0x70c, 0x710, 0x714, 0x718, 0x724, 0x734, 0x794)], [0x11, 0x33, 1, 0, 0x44, 1, 0x40])
        self.assertEqual(len(code), 0x300)
        self.assertEqual(code[:4], shader_split.GFX_MAGIC)
        self.assertEqual(code[0x30:0x30 + len(self.vs_a)], self.vs_a)
        self.assertEqual(code[0x100:0x100 + len(self.c1_small)], self.c1_small)
        self.assertEqual(code[0x200:0x230], bytes(0x30))
        self.assertEqual(code[0x230:0x230 + len(self.vs_b)], self.vs_b)
        self.assertEqual(code[0x230 + len(self.vs_b):], bytes(0x300 - 0x230 - len(self.vs_b)))

    def test_single_module_large_constants_and_full_metadata(self):
        info = bytes(range(0x18))
        rec = compact_record(self.ps, self.c1_large, x0=0x18, f710=0x04, b14=2, b15=1, b16=3, f724=0x55, f794=0x180, compile_info=info, meta_len=0x40)
        got = read(rec, 'plants.xxx')
        self.assertEqual([(w, st) for w, st, _, _ in got], [('plants.xxx#UE3@0', 'ps')])
        ctl, code = got[0][2], got[0][3]
        self.assertEqual(list(struct.unpack_from('<4I', ctl, 0x6f8)), [len(self.ps), len(self.c1_large), 0x100, 0x300])
        self.assertEqual(ctl[0x748:0x760], bytes(0x18))
        self.assertEqual([struct.unpack_from('<I', ctl, o)[0] for o in (0x70c, 0x710, 0x714, 0x718, 0x724, 0x734, 0x794)], [0x18, 0x04, 2, 0x10000, 0x55, 3, 0x180])
        self.assertEqual(ctl[0x7d0:0x7e8], info)
        self.assertEqual(len(code), 0x300)
        self.assertEqual(code[0x100:0x100 + len(self.c1_large)], self.c1_large)
        self.assertEqual(code[0x100 + len(self.c1_large):], bytes(0x300 - 0x100 - len(self.c1_large)))

    def test_two_module_with_large_constants(self):
        rec = compact_record(self.vs_a, self.c1_large, self.vs_b, x0=0x10, x1=0x20)
        got = read(rec, 'bigc1.xxx')
        self.assertEqual(len(got), 1)
        ctl, code = got[0][2], got[0][3]
        self.assertEqual(list(struct.unpack_from('<4I', ctl, 0x6f8)), [len(self.vs_a), len(self.c1_large), 0x100, 0x400])
        self.assertEqual(list(struct.unpack_from('<6I', ctl, 0x748)), [0x30, len(self.vs_a), 0x10, 0x330, len(self.vs_b), 0x20])
        self.assertEqual(code[0x330:0x330 + len(self.vs_b)], self.vs_b)

    def test_short_metadata_zero_pads_tail_fields(self):
        rec = compact_record(self.ps, self.c1_small, meta_len=0x20)
        got = read(rec, 'short.bin')
        self.assertEqual(len(got), 1)
        ctl = got[0][2]
        self.assertEqual(struct.unpack_from('<I', ctl, 0x794)[0], 0)
        self.assertEqual(ctl[0x7d0:0x7e8], bytes(0x18))

    def test_v2_metadata_fields_and_second_module(self):
        region = self.vs_a + self.c1_large + self.vs_b
        meta = bytearray(0x50)
        struct.pack_into('<6I', meta, 0, 2, len(self.vs_a), len(self.c1_large), 0x11, 0x33, 0x54)
        meta[0x18:0x1c] = bytes((2, 1, 3, 4))
        struct.pack_into('<7I', meta, 0x1c, 0x44, 0x1234, 0x5678, 0x40, len(self.vs_b), 0x22, 8)
        info = bytes(range(0x18))
        meta[0x38:] = info
        rec = struct.pack('<III', len(region), len(meta), 0) + region + meta
        got = read(bytes(rec), 'v2.xxx')
        self.assertEqual([(w, st) for w, st, _, _ in got], [('v2.xxx#UE3@0', 'vs')])
        _, _, ctl, code = got[0]
        self.assertEqual(struct.unpack_from('<11I', ctl, 0x70c),
                         (0x11, 0x33, 2, 0x10000, 0x54, 0, 0x44, 0, 0x1234, 0x5678, 3))
        self.assertEqual(struct.unpack_from('<6I', ctl, 0x748), (0x40, len(self.vs_a), 0x11, 0x340, len(self.vs_b), 0x22))
        self.assertEqual(struct.unpack_from('<I', ctl, 0x794)[0], 8)
        self.assertEqual(ctl[0x7d0:0x7e8], info)
        self.assertEqual(ctl[0x828], 4)
        self.assertEqual(len(code), 0x400)
        self.assertEqual(code[0x100:0x240], self.c1_large)
        self.assertEqual(code[0x340:0x3b0], self.vs_b)

    def test_short_v2_metadata_and_unknown_version(self):
        meta = bytearray(0x38)
        struct.pack_into('<4I', meta, 0, 2, len(self.ps), 0, 8)
        struct.pack_into('<I', meta, 0x34, 12)
        prefix = struct.pack('<III', len(self.ps), len(meta), 0) + self.ps
        got = read(prefix + meta, 'v2.bin')
        self.assertEqual(len(got), 1)
        ctl = got[0][2]
        self.assertEqual(struct.unpack_from('<I', ctl, 0x794)[0], 12)
        self.assertEqual(ctl[0x7d0:0x7e8], bytes(0x18))
        struct.pack_into('<I', meta, 0, 3)
        self.assertEqual(read(prefix + meta, 'unknown.bin'), [])

    def test_rejects_lookalikes_and_misaligned_code_lengths(self):
        # Bad SPH stage (stage nibble 7 is not a Maxwell graphics stage)
        bad_sph = compact_record(struct.pack('<I', (7 << 10) | 0x61) + bytes(0x6c), self.c1_small)
        self.assertEqual(read(bad_sph, 'bad_sph.xxx'), [])
        # Misaligned csz (0xe0: a256(0xe0) = 0x100 != a256(0x30 + 0xe0) = 0x200)
        misaligned = compact_record(struct.pack('<I', 0x1462) + bytes(0xdc), self.c1_small)
        self.assertEqual(read(misaligned, 'misaligned.xxx'), [])
        # Bad second-module SPH (pixel shader in VertexB slot)
        bad_second = compact_record(self.vs_a, self.c1_small, self.ps)
        self.assertEqual(read(bad_second, 'bad_second.xxx'), [])
        # Tail lengths do not sum to region length
        bad_len = bytearray(compact_record(self.vs_a, self.c1_small, self.vs_b))
        struct.pack_into('<I', bad_len, 12 + len(self.vs_a) + len(self.c1_small) + len(self.vs_b) + 0x1c, len(self.vs_b) + 4)
        self.assertEqual(read(bytes(bad_len), 'bad_len.xxx'), [])

    def test_stored_control_section_gates_compact_scan(self):
        code, ctl = shader(1)
        mixed = record(code, ctl) + compact_record(self.vs_a, self.c1_small, self.vs_b)
        got = read(mixed, 'mixed.bin')
        self.assertEqual([(st, c, k) for _, st, c, k in got], [('ps', ctl, code)])


if __name__ == '__main__':
    unittest.main()
