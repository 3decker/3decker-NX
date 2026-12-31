"""TT Games' legacy DAT archives of index version -7 (ttv7.py, LEGO Jurassic World): the shader members found by the name tree, RFPK and stored chunks, damaged indexes and chunks refused,
and the .CC40TAD layouts still split exactly as before. Synthetic bytes only."""
# 3DECKER-NX
import contextlib
import hashlib
import io
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import test_split_ttcc4
import test_split_ttdat
from test_split_gzip import REPO, fz, ss

sys.path.insert(0, str(REPO / 'dm/gfx/tools'))
import ttv7  # noqa: E402


def archive(files, top_bit=True):
    """A v-7 DAT: [(path 'folder/name', stored bytes, length)] → the file, with its data, then the little-endian index"""
    body, records = bytearray(0x100), []
    for _, stored, size in files:
        body += b'x'   # members start at odd offsets too: the low byte of the offset is in the flags
        records.append(struct.pack('<IIII', len(body) >> 8, len(stored), size, (len(body) & 0xff) << 24))
        body += stored
    body += bytes(-len(body) % 0x100)
    names, table, folders = [[0, 0, 0]], bytearray(b'\0'), {}

    def name(s):
        at = len(table); table.extend(s.encode() + b'\0'); return at
    for fid, (path, *_) in enumerate(files):
        parent, parts = 0, path.split('/')
        for part in parts[:-1]:
            if (parent, part) not in folders:
                folders[parent, part] = len(names); names.append([1, name(part), parent])
            parent = folders[parent, part]
        names.append([-fid, name(parts[-1]), parent])
    idx = bytearray(struct.pack('<iI', -7, len(files))) + b''.join(records) + struct.pack('<I', len(names))
    for link, at, parent in names: idx += struct.pack('<hhII', link, 0, at, parent)
    idx += struct.pack('<I', len(table)) + table
    off = len(body)
    head = (((off >> 8) - 1) ^ 0xffffffff) if top_bit else off
    body[:8] = struct.pack('<II', head, len(idx))
    return bytes(body + idx)


def shader_member():
    return b'\0\0\0\x85.CC4HSER' + bytes(0x20) + b''.join(fz.VS) + bytes(0x40)


def sample(top_bit=True):
    sh = shader_member()
    return sh, archive([('stuff/loose.bin', b'stored bytes', 12), ('levels/a/a_nxg.nnx_shaders', test_split_ttdat.rfpk(sh, chunk=0x400), len(sh)),
                        ('b.NNX_SHADERS', sh, len(sh))], top_bit)


def split(files):
    """{name: bytes} → (jobs, taken names, scan results, log)"""
    with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()) as log:
        paths = []
        for name, data in files.items():
            p = Path(tmp) / name; p.write_bytes(data); paths.append((str(p), name))
        jobs, taken = ss.ttdat_jobs(paths)
        results = [ss.scan_file(j) for j in jobs]
        return jobs, {Path(p).name for p in taken}, results, log.getvalue()


class V7(unittest.TestCase):
    def test_members(self):
        for top_bit in (True, False):
            with self.subTest(top_bit=top_bit), tempfile.TemporaryDirectory() as tmp:
                sh, data = sample(top_bit)
                p = Path(tmp) / 'GAME.DAT'; p.write_bytes(data)
                es = ttv7.entries(str(p))
                self.assertEqual([e[0] for e in es], ['levels/a/a_nxg.nnx_shaders', 'b.NNX_SHADERS'])
                with open(p, 'rb') as f: self.assertEqual([ttv7.read(f, e) for e in es], [sh, sh])

    def test_split(self):
        _, data = sample()
        _, taken, results, log = split({'GAME.DAT': data})
        self.assertEqual(taken, {'GAME.DAT'})
        labels = sorted(v[0] for _, keys, _, _ in results for v in keys.values())
        self.assertEqual([l.split('#')[0] for l in labels], ['/GAME.DAT/b.NNX_SHADERS', '/GAME.DAT/levels/a/a_nxg.nnx_shaders'])
        self.assertEqual({k for _, keys, _, _ in results for k in keys}, {ss.skey(*fz.VS)})
        self.assertNotIn('[RED]', log)

    def test_archives_without_shaders(self):   # a DLC's archive is taken with the game's; alone, it is left to the plain file scan as before
        dlc = archive([('x.bin', b'1234', 4)])
        self.assertEqual(split({'DLC1.DAT': dlc})[1], set())
        self.assertEqual(split({'GAME.DAT': sample()[1], 'DLC1.DAT': dlc})[1], {'GAME.DAT', 'DLC1.DAT'})

    def test_long_copy(self):   # the low bit of a long copy's op is part of its length, not of its distance (ttdat.unref differs here)
        z = bytes([0xe0]) + b'abcd' + bytes([0xc1, 0, 3, 0]) + bytes([0xfc])
        self.assertEqual(ttv7.unrfpk(z, 4 + 133, 't'), (b'abcd' * 35)[:137])

    def test_damaged_chunks(self):
        for z, size in ((b'\x80\0', 4), (b'\x00\x05', 3), (b'\xe0ab', 4), (b'\xe0abcd', 3), (test_split_ttdat.ref(b'hello hello'), 99), (b'\xe0abcd\x00\x00', 6)):
            with self.subTest(z=z), self.assertRaises(ValueError): ttv7.unrfpk(z, size, 't')
        chunk = b'RFPK' + struct.pack('<II', 0x7fffffff, 8)   # a chunk longer than its member is refused before it is read
        with self.assertRaises(ValueError): ttv7.read(io.BytesIO(chunk), ('t', 0, len(chunk), 8))
        big = b'RFPK' + struct.pack('<II', 4, 0x7fffffff) + b'abcd'   # as one that says it decodes to more than the member
        with self.assertRaises(ValueError): ttv7.read(io.BytesIO(big), ('t', 0, len(big), 8))

    def test_damaged_index(self):
        _, good = sample()
        head = struct.unpack_from('<I', good)[0]
        off = ((head ^ 0xffffffff) + 1) << 8
        nfiles = 3
        rows = off + 8 + 16 * nfiles + 4
        record = off + 8 + 16   # the first shader member's
        cases = {'file count': (off + 4, '<I', 0x10000000), 'name count': (rows - 4, '<I', 0x10000000), 'parent': (rows + 12 * 4 + 8, '<I', 999),
                 'parent loop': (rows + 12 * 3 + 8, '<I', 4), 'name offset': (rows + 12 * 1 + 4, '<I', 0x10000000), 'file link': (rows + 12 * 6, '<h', -77),
                 'member offset': (record, '<I', 0x10000000), 'member length': (record + 8, '<I', 0x7fffffff), 'index length': (4, '<I', 0x7fffffff)}
        for what, (at, fmt, value) in cases.items():
            with self.subTest(what), tempfile.TemporaryDirectory() as tmp:
                d = bytearray(good); struct.pack_into(fmt, d, at, value)
                p = Path(tmp) / 'GAME.DAT'; p.write_bytes(d)
                with self.assertRaises(ValueError): ttv7.entries(str(p))
                _, taken, _, log = split({'GAME.DAT': bytes(d)})
                self.assertEqual(taken, set())
                self.assertIn('[RED] /GAME.DAT: the DAT index cannot be read', log)

    def test_not_v7(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'a.dat'
            for data in (b'', bytes(64), b'\xff' * 64, test_split_ttdat.Archive().files()):
                p.write_bytes(data)
                self.assertIsNone(ttv7.entries(str(p)))


class CC4Unchanged(unittest.TestCase):
    """The .CC40TAD layouts (-11, -12: ttdat.py; -13, LEGO Star Wars: The Skywalker Saga: ttcc4.py): the jobs and what each scan finds, as the split gave them before the v-7 reader"""
    def digest(self, data):
        jobs, taken, results, log = split({'GAME.DAT': data})
        shape = repr([(rel, job[0], job[1]) for _, rel, job in jobs])
        found = repr([(rel, sorted((k, v[0], v[1]) for k, v in keys.items()), sorted(map(repr, pairs))) for rel, keys, pairs, _ in results])
        self.assertEqual(taken, {'GAME.DAT'})
        self.assertNotIn('[RED]', log)
        return hashlib.sha256((shape + found).encode()).hexdigest()

    def test_same_output(self):
        with mock.patch.object(ttv7, 'entries', side_effect=AssertionError('a CC4 archive read as v-7')):
            for version in (-11, -12):
                with self.subTest(version):
                    self.assertEqual(self.digest(test_split_ttdat.Archive().files(version=version)), '30474a6cbc292e74065abef3d2ec6ee4195ffe26248f529ed85d55036721e6ca')
            with self.subTest(-13):
                self.assertEqual(self.digest(test_split_ttcc4.archive(b''.join(fz.VS))), 'c2e831f2d9033d173569e0637abd83e38c1155e45236b32900f36f9b7fa21ff8')


if __name__ == '__main__':
    unittest.main()
