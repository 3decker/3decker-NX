"""IDCL version 13 archives (Wolfenstein: Youngblood, the 0x78-byte header) in ssr_idcl.py, their bounds checks, and version 12 read as before. Synthetic bytes only."""
import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import shader_split as split
import ssr_idcl as idcl

ss = split._SS
RAW, COMP = b'VS' * 40, b'\x8c\x06compressed'
# the header's u64 fields, and the second (compressed shader) entry's payload fields
A_STR, STR_END, A_FILES, A_DEPIDX, A_DATA = 0x48, 0x50, 0x58, 0x68, 0x70
ENT = 0x78 + 0x90
DOFF, CSZ, USZ = ENT + 0x38, ENT + 0x40, ENT + 0x48


def archive(version=13):
    """Two entries, an image and a compressed renderProgResource whose type and name pair starts at an odd index"""
    names = [b'image', b'texture', b'renderProgResource', b'applymorphs']
    offs, blob = [], b''
    for x in names: offs.append(len(blob)); blob += x + b'\0'
    strs = struct.pack('<5Q', 4, *offs) + blob
    a_str = 0x78 + 2 * 0x90; str_end = a_str + len(strs); refs = struct.pack('<5Q', 0, 1, 0, 2, 3); data = str_end + 4 + len(refs)
    hdr = bytearray(0x78); hdr[:4] = b'IDCL'; struct.pack_into('<I', hdr, 4, version)
    struct.pack_into('<4I', hdr, 0x28, 2, 0, 1, 5); struct.pack_into('<6Q', hdr, 0x48, a_str, str_end, 0x78, str_end, str_end, data)
    tbl = bytearray(2 * 0x90)
    struct.pack_into('<3Q', tbl, 0x38, data, 1, 1)
    struct.pack_into('<Q', tbl, 0x90 + 0x20, 3); struct.pack_into('<3Q', tbl, 0x90 + 0x38, data + 1, len(COMP), len(RAW))
    return bytearray(bytes(hdr) + bytes(tbl) + strs + bytes(4) + refs + b'T' + COMP), data


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = str(Path(tmp.name) / 'gameresources.resources')

    def write(self, data):
        Path(self.path).write_bytes(data)
        return self.path


class TestV13(Base):
    def test_shader_entries_reach_the_scanner_decoded(self):
        blob, data = archive()
        p = self.write(blob)
        entry = ('applymorphs', data + 1, len(COMP), len(RAW))
        self.assertEqual(idcl.render_progs(ss, p), [entry])
        split.HEADS[p] = bytes(blob[:split.HEAD_N])   # the head read_heads gives jobs
        self.addCleanup(split.HEADS.pop, p)
        jobs, claimed = idcl.jobs(ss, [(p, 'base/gameresources.resources')])
        self.assertEqual((jobs, claimed), ([(p, 'base/gameresources.resources', (idcl.JOB, (entry,)))], {p}))
        seen = []
        saved = ss.oodle, ss.glslc_shaders
        self.addCleanup(lambda: (setattr(ss, 'oodle', saved[0]), setattr(ss, 'glslc_shaders', saved[1])))
        ss.oodle = lambda c, n: RAW if (c, n) == (COMP, len(RAW)) else b''
        ss.glslc_shaders = lambda d, rel, **kw: seen.append((d, rel))
        idcl.idcl_shaders(ss, p, 'base/gameresources.resources', jobs[0][2][1], [])
        self.assertEqual(seen, [(RAW, '/base/gameresources.resources/applymorphs')])

    def test_another_layout_is_left_alone(self):
        blob, _ = archive()
        struct.pack_into('<Q', blob, A_FILES, 0x88)
        p = self.write(blob)
        self.assertIsNone(idcl.render_progs(ss, p))
        self.assertEqual(idcl.jobs(ss, [(p, 'x.resources')]), ([], set()))

    def test_bad_sizes_and_offsets_are_refused(self):
        good, data = archive()
        a_str = 0x78 + 2 * 0x90
        cases = [('<I', 0x28, 0xffffffff), ('<I', 0x30, 0xffffffff), ('<I', 0x34, 0xffffffff),   # entry, dependency and reference counts
                 ('<Q', A_STR, 1 << 60), ('<Q', STR_END, 1 << 60), ('<Q', STR_END, 0), ('<Q', A_DEPIDX, 1 << 60), ('<Q', A_DATA, 0),
                 ('<Q', a_str, 1 << 60),   # string count
                 ('<Q', a_str + 8 * 3, 1 << 60),   # the type's string offset
                 ('<Q', DOFF, 0), ('<Q', DOFF, len(good) + 1), ('<Q', CSZ, 0), ('<Q', CSZ, 1 << 60),
                 ('<Q', USZ, 0), ('<Q', USZ, idcl.IDCL13_MEMBER_MAX + 1)]
        for fmt, at, value in cases:
            with self.subTest(at=hex(at), value=value):
                blob = bytearray(good)
                struct.pack_into(fmt, blob, at, value)
                p = self.write(blob)
                with self.assertRaises(ValueError): idcl.render_progs(ss, p)
                self.assertEqual(idcl.jobs(ss, [(p, 'x.resources')]), ([], {p}))

    def test_every_truncation_is_refused(self):
        good, _ = archive()
        for n in range(len(good)):
            p = self.write(good[:n])
            if n < idcl.IDCL_HDR_LEN: self.assertIsNone(idcl.render_progs(ss, p))
            else:
                with self.assertRaises(ValueError, msg=n): idcl.render_progs(ss, p)


class TestV12Unchanged(Base):
    def test_same_entries_and_jobs(self):
        blob, data = archive(version=12)
        p = self.write(blob)
        entry = ('applymorphs', data + 1, len(COMP), len(RAW))
        self.assertEqual(idcl.render_progs(ss, p), [entry])
        self.assertEqual(idcl.jobs(ss, [(p, 'x.resources')]), ([(p, 'x.resources', (idcl.JOB, (entry,)))], {p}))

    def test_version_13_limits_do_not_apply(self):
        blob, data = archive(version=12)
        struct.pack_into('<Q', blob, USZ, idcl.IDCL13_MEMBER_MAX + 1)
        struct.pack_into('<Q', blob, A_DATA, 0)
        self.assertEqual(idcl.render_progs(ss, self.write(blob)), [('applymorphs', data + 1, len(COMP), idcl.IDCL13_MEMBER_MAX + 1)])


if __name__ == '__main__':
    unittest.main()
