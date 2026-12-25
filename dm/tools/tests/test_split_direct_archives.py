"""3DECKER-NX (report #670): the split's range readers of large archives take slices of a file whose descriptor would be a copy of all of it (a direct NSP's or
XCI's file, nsp_romfs._NspFile; an LZ4 file of a .nup): RE Engine PAKs, Frostbite cas files and Trinity's data.trpfs. Each of a PAK's 57 jobs copied its 13 GB.
The same shaders as from the plain file, no descriptor asked for, and a PAK's entries looked at by their first bytes only. Synthetic files, no game data.
The archives that are read whole by one job (KTGL's RDB files, RPF6, DRPF) were still copied once each, four at a time (up to 3.8 GB in Age of Calamity, 6.2 GB in Red Dead
Redemption): WholeArchives."""
import contextlib
import io
import os
import random
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(REPO / 'dm/tools/fuzz'), str(REPO / 'dm/tools'), str(REPO / 'dm/gfx/tests'), str(REPO / 'peanuts/tests')]
import fuzz_shader_split as fz   # shader_split with a profile
import frostbite
import nup
import romfs
import test_damaged_game_files as trinity
import test_frostbite
import test_split_stream as ktgl

ss = fz.ss
FILL = random.Random(670)


class DirectRaw(io.FileIO):
    """A file as nsp_romfs._NspFile gives it, except that asking for its descriptor fails the test where the real one copies the whole file"""
    copies_on_fileno = True
    got = 0
    def __init__(self, path): super().__init__(path, 'rb')
    def fileno(self): raise AssertionError('the whole file would be copied')
    def readinto(self, b): n = super().readinto(b); DirectRaw.got += n; return n


def direct(path, mode='r', *a, **k): return io.BufferedReader(DirectRaw(path))


def sdf(n):
    """fuzz_shader_split's definition with n in the vertex code, so each n is another shader"""
    d = bytearray(fz.sdf()); at = struct.unpack_from('<Q', d, 0x20)[0]; nctl, ncode = struct.unpack_from('<II', d, at)
    struct.pack_into('<I', d, at + 8 + nctl + ncode - 4, n)
    return bytes(d)


def pak(entries, blocks=()):
    """A PAK of (path hash, data, compression 0 / 1 deflate / 2 zstd) entries, and of (path hash, data) entries kept in a block table's blocks"""
    n, bl = len(entries) + len(blocks), 0x80000
    cut = [(h, [d[i:i + bl].ljust(bl, b'\0') for i in range(0, len(d), bl)], len(d)) for h, d in blocks]
    at = 16 + 0x30 * n + (8 + 8 * sum(len(c) for _, c, _ in cut) if blocks else 0)
    rows, body, table = [], b'', []
    for h, d, comp in entries:
        s = d
        if comp == 1: z = zlib.compressobj(9, zlib.DEFLATED, -15); s = z.compress(d) + z.flush()
        if comp == 2: s = ss.zstd_mod().compress(d)
        rows.append((h, at + len(body), len(s), len(d), comp, 0)); body += s
    for h, c, size in cut:
        first = len(table)
        for b in c: s = ss.zstd_mod().compress(b); table.append(at + len(body) | len(s) << 42); body += s
        rows.append((h, first, sum(table[i] >> 42 for i in range(first, len(table))), size, ss.KPKA_IN_BLOCKS, 0))
    head = struct.pack('<4sBBHII', b'KPKA', 4, 0, 0x20 if blocks else 0, n, 0) + b''.join(struct.pack('<6Q', *r) for r in rows)
    return head + (struct.pack('<II', bl, len(table)) + b''.join(struct.pack('<Q', t) for t in table) if blocks else b'') + body


class Direct(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory(); self.root = Path(self.td.name); DirectRaw.got = 0
    def tearDown(self): self.td.cleanup()

    def scan(self, files, opened=None):
        """Every job of the PAKs as the split runs them → the shaders found"""
        with mock.patch.object(ss, 'open', opened or ss.open):
            jobs, taken = ss.kpka_jobs(files); out = []
            self.assertEqual(taken, {p for p, _ in files})
            for p, r, ents in jobs: ss.kpka_shaders(p, r, ents, out)
        return out

    def paks(self):
        noise = FILL.randbytes(300_000)   # compresses to blocks as large as they come: the first bytes need the first whole block
        base = [(i, sdf(i), i % 3) for i in range(1, 10)] + [(20 + i, noise * 4, i) for i in range(3)] + [(30, b'tiny', 0), (31, b'', 0), (32, b'\0' * 64, 2)]
        base.append((33, sdf(33) + noise, 2)); base.append((34, sdf(34) + noise, 1))
        a, b = self.root / 're_chunk_000.pak', self.root / 're_chunk_000.pak.patch_001.pak'
        a.write_bytes(pak(base, [(40, noise * 3), (41, sdf(41) + noise * 2)])); b.write_bytes(pak([(1, sdf(101), 2), (2, noise, 2)]))   # the patch replaces two paths
        return [(str(a), a.name), (str(b), b.name)]

    def test_a_pak_gives_the_same_shaders_without_a_copy(self):
        files = self.paks(); want = self.scan(files)
        self.assertEqual(len(want), 2 * 11)   # 1 (the patch's), 3 to 9, 33, 34 and 41: vertex and pixel of each
        self.assertTrue(any(code[-4:] == struct.pack('<I', 101) for _, _, _, code in want), 'the patch\'s copy')
        self.assertFalse(any(code[-4:] == struct.pack('<I', 2) for _, _, _, code in want), 'a replaced copy')
        self.assertEqual(self.scan(files, direct), want)

    def test_entries_without_shaders_are_read_by_their_first_bytes(self):
        big = FILL.randbytes(4 << 20); p = self.root / 'a.pak'
        p.write_bytes(pak([(i, big, i % 3) for i in range(6)] + [(9, sdf(9), 2)]))
        self.assertEqual(len(self.scan([(str(p), 'a.pak')], direct)), 2)
        self.assertLess(DirectRaw.got, p.stat().st_size // 8, 'a buffer\'s worth of each entry (128 KB in Python 3.14), not the 4 MB')

    def test_first_bytes_are_the_whole_entry_s(self):
        noise = FILL.randbytes(200_000)
        for data in (b'SDF\0' + noise, noise, b'\0' * 300_000, b'ab', b''):
            d = pak([(c, data, c) for c in range(3)]); p = self.root / 'h.pak'; p.write_bytes(d)
            for e in ss.kpka_entries(str(p)):
                self.assertEqual(ss.kpka_data(d, e), data)
                for head in (1, 4, 100_000): self.assertEqual(ss.kpka_data(d, e, head), data[:head], (len(data), e[4], head))

    def test_a_damaged_entry_still_stops(self):
        d = pak([(1, FILL.randbytes(1000), 2)]); p = self.root / 'd.pak'; p.write_bytes(d); e, = ss.kpka_entries(str(p))
        b = bytearray(d); b[e[1]:e[1] + 4] = b'nope'
        with self.assertRaises(ss.zstd_mod().ZstdError): ss.kpka_data(bytes(b), e, 4)

    def test_lz4_files_of_a_nup_are_read_by_slices(self):
        import test_nup_lz4b as lz
        ext = self.root / 'ext'; data = FILL.randbytes(100_000) + b'x' * 200_000; ext.write_bytes(b'pad' + lz.lz4b(data))
        with io.BufferedReader(nup._Lz4b(str(ext), 3, ext.stat().st_size - 3, len(data))) as f, romfs.mmap.whole(f) as d:
            self.assertEqual(d[99_990:170_000], data[99_990:170_000]); self.assertEqual(len(d), len(data))
            self.assertIsNone(f.raw.tmp, 'decoded into a file')

    def test_trinity(self):
        b, offs, _ = trinity.filesystem(trinity.PACKS, data=(16, b'x' * 16)); fs = self.root / 'data.trpfs'; fs.write_bytes(b)
        (self.root / 'data.trpfd').write_bytes(trinity.descriptor(trinity.PACKS))
        def run():
            seen = []
            with mock.patch.object(ss, 'scan_blob', lambda data, label, out: seen.append((bytes(data), label))):
                jobs, _ = ss.trpfs_jobs([(str(fs), 'arc/data.trpfs')])
                for p, r, packs in jobs: ss.trinity_shaders(p, r, packs, [])
            return jobs, seen
        want = run(); self.assertEqual([d for d, _ in want[1]], [b'x' * 16])
        with mock.patch.object(ss, 'open', direct): self.assertEqual(run(), want)

    def test_frostbite(self):
        t = test_frostbite.FrostbiteTests(); t.setUp(); self.addCleanup(t.tearDown)
        def run():
            res = frostbite.resources(t.root, frostbite.COMPILED_BYTECODE); out = []
            for (cas, off, stored), (size, name) in res.items(): ss.frostbite_shaders(cas, 'cas', [(off, stored, size, name)], out)
            return res, out
        want = run(); self.assertEqual(len(want[0]), 1)
        with mock.patch.object(ss, 'open', direct), mock.patch.object(frostbite, 'open', direct): self.assertEqual(run(), want)


def drpf(files, clear=False):
    """A DRPF archive of (name, data), stored: encrypted as the game's are, or in the clear"""
    import drp
    table = bytes(FILL.randbytes(0x80)); tail = struct.pack('<I', len(files)) + table; seed = zlib.crc32(tail)
    def hide(b, a, st):
        if not clear: drp.crypt(memoryview(b).cast('I'), a, len(b) // 4, st)
        return bytes(b)
    head = struct.pack('<2I', drp.MAGIC, seed) + hide(bytearray(struct.pack('<2I', 0, 0) + struct.pack('<3I', drp.CHECK_MAGIC, drp.CRYPTO_BLOCK, len(files))), 2, drp.rng_state(seed, table))[8:] + table
    out = [head]
    for name, data in files:
        n = name.encode() + b'\0'; n += bytes(-len(n) % 4); at = 0x18 + len(n); total = at + len(data) + (-len(data) % 4); own = zlib.crc32(data)
        c = bytearray(struct.pack('<6I', own, drp.CHUNK_MAGIC, total, 0x2F6D9B0B, len(data), len(data)) + n + data + bytes(-len(data) % 4))
        out.append(hide(c, 1, drp.rng_state(own, table)))
    return b''.join(out)


class WholeArchives(unittest.TestCase):
    """RDB, RPF6 and DRPF files from a direct NSP: the split writes the same package and tables, byte for byte, without a copy of any of them"""
    def setUp(self):
        td = tempfile.TemporaryDirectory(); self.addCleanup(td.cleanup); self.root = Path(td.name); self.rom = self.root / 'romfs'; self.rom.mkdir()
        self.addCleanup(setattr, DirectRaw, 'got', 0)

    def split(self, name, direct=False):
        """The split of the files in rom → every file it writes"""
        out = self.root / name; said = io.StringIO(); plain = ss.open
        def opened(p, *a, **k): return io.BufferedReader(DirectRaw(p)) if direct and Path(p).parent == self.rom else plain(p, *a, **k)
        with mock.patch.dict(os.environ, {'PN_REUSE': '0'}), contextlib.redirect_stdout(said), mock.patch.object(ss, 'open', opened):
            big, todo = ss.scan_jobs([(str(p), p.name) for p in sorted(self.rom.iterdir())])
            ss.write_outputs(ss.split_tables([], big, todo, [], 1, None, {}, None), str(out / 'pkg'), *(str(out / n) for n in ('map.tsv', 'facts.tsv', 'pairs.tsv', 'pso.tsv')))
        self.assertNotIn('[RED]', said.getvalue())
        return {p.relative_to(out).as_posix(): p.read_bytes() for p in sorted(out.rglob('*')) if p.is_file()}

    def test_the_same_package_without_a_copy(self):
        import test_rpf6
        g = lambda *n: b'_S2G3000' + bytes(8) + b''.join(ktgl.nvn2_output(s, i) for i in n for s in (ktgl.PS, ktgl.VS))
        noise = FILL.randbytes(40_000)
        rdb = b''.join(ktgl.entry(d, f) + pad for d, f, pad in ((g(1, 2), 0x400000, b''), (noise, 0x400000, bytes(16)), (g(3), 0, bytes(60_000)), (b'other' * 9, 0, bytes((8 << 10) - 4)),
            (g(4, 5) + noise, 0x400000, bytes(3 << 20)), (g(6), 0x400000, b'')))
        (self.rom / 'a.rdb.bin').write_bytes(rdb)
        (self.rom / 'b.fdata').write_bytes(ktgl.fdata([g(7), g(8) + noise]))
        z = ss.zstd_mod(); effect = b'rgxd' + bytes(64) + test_rpf6.record('vs') + b'gWorld\0' + test_rpf6.record('ps')
        frames = [z.compress(noise + bytes(2 << 20)), ss.ZSTD_MAGIC + b' broken', noise * 30 + b'\x28\xb5\x2f', z.compress(effect), z.compress(b'no effect' + effect)]
        (self.rom / 'c.rpf').write_bytes(b'RPF6' + bytes(60) + b''.join(frames))
        for n, clear, i in (('d.drp', False, 9), ('e.drp', True, 10)):
            (self.rom / n).write_bytes(drpf([('x.txt', b'text'), ('shader.nushdb', ktgl.nvn2_output(ktgl.PS, i)), ('big.bin', noise[:3000 + i]), ('y', ktgl.nvn2_output(ktgl.VS, i))], clear))
        want = self.split('plain'); src = want['map.tsv'].decode()
        for w, n in (('a.rdb.bin#IDRK@', 12), ('b.fdata#IDRK@', 4), ('c.rpf#ZSTD@', 2), ('d.drp#', 2), ('e.drp#', 2)): self.assertEqual(sum(w in l for l in src.splitlines()), n, w)
        self.assertTrue(any(n.startswith('pkg/') and want[n] for n in want))
        self.assertEqual(self.split('direct', True), want)
        with mock.patch.object(ss, 'SPOOL', 16): self.assertEqual(self.split('spooled', True), want)

    def test_find_by_pieces(self):
        """As bytes.find for a match on either side of a piece's end, and never a read behind what was read (a compressed .nup's file starts over there)"""
        class Forward(io.BytesIO):
            def seek(self, at, how=0):
                if how == 0: FORWARD.append(at)
                return super().seek(at, how)
        k = 1 << 13
        for at in (0, 1, k - 5, k - 4, k - 3, k - 1, k, k + 1, 3 * k - 2, 3 * k, (4 << 20) + 7):
            for start in (0, 1, max(at - 1, 0), at, at + 1):
                d = bytes(at) + b'IDRK' + bytes(9); FORWARD = []
                self.assertEqual(ss.shader_readers.ssr_rfrm.Slices(Forward(d)).find(b'IDRK', start), d.find(b'IDRK', start), (at, start))
                self.assertEqual(FORWARD, sorted(FORWARD))


if __name__ == '__main__': unittest.main()
