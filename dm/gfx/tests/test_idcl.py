"""id Tech 7 IDCL v12 .resources archives (ssr_idcl.py) give the split the NVN GLSLC outputs of their renderProgResource entries (stored or Oodle-compressed) while skipping all other resource types and non-shader level archives. Synthetic bytes only."""
import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import shader_split as split
import ssr_idcl as idcl

ss = split._SS


def make_idcl(entries, version=12):
    """Build a minimal IDCL archive: entries = [(type_str, name_str, raw_bytes, stored_bytes)]."""
    strs = []
    str_idx = {}

    def intern(s):
        if s not in str_idx:
            str_idx[s] = len(strs)
            strs.append(s)
        return str_idx[s]

    idx_arr = []
    for typ, name, _, _ in entries:
        idx_arr.append(intern(typ))
        idx_arr.append(intern(name))

    blob = bytearray()
    offs = []
    for s in strs:
        offs.append(len(blob))
        blob.extend(s.encode('utf-8') + b'\x00')

    a_files = idcl.IDCL_HDR_LEN
    a_str = a_files + len(entries) * idcl.IDCL_ENT_LEN
    str_sec = struct.pack('<Q', len(strs)) + struct.pack(f'<{len(strs)}Q', *offs) + bytes(blob)
    a_deps = a_str + len(str_sec)
    a_depidx = a_deps
    sidx_sec = struct.pack(f'<{len(idx_arr)}Q', *idx_arr)
    a_data = a_depidx + len(sidx_sec)

    data_buf = bytearray()
    ftbl = bytearray()
    for i, (_, _, raw, stored) in enumerate(entries):
        doff = a_data + len(data_buf)
        data_buf.extend(stored)
        ent = bytearray(idcl.IDCL_ENT_LEN)
        struct.pack_into('<Q', ent, 0x20, i * 2)
        struct.pack_into('<3Q', ent, 0x38, doff, len(stored), len(raw))
        ftbl.extend(ent)

    hdr = bytearray(idcl.IDCL_HDR_LEN)
    hdr[0:4] = b'IDCL'
    struct.pack_into('<I', hdr, 4, version)
    struct.pack_into('<4I', hdr, 0x20, len(entries), 0, 0, len(idx_arr))
    struct.pack_into('<Q', hdr, 0x40, a_str)
    struct.pack_into('<Q', hdr, 0x50, a_files)
    struct.pack_into('<Q', hdr, 0x58, a_deps)
    struct.pack_into('<Q', hdr, 0x60, a_depidx)
    struct.pack_into('<Q', hdr, 0x68, a_data)
    return bytes(hdr) + bytes(ftbl) + str_sec + sidx_sec + bytes(data_buf)


class TestIdcl(unittest.TestCase):
    def test_is_idcl_and_render_progs(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / 'gameresources.resources'
            raw1 = b'HDR' + b'\x91\x68\x86\x19' + b'A' * 32
            raw2 = b'COMP_RAW' * 8
            comp2 = b'KRAKEN_FAKE'
            p.write_bytes(make_idcl([
                ('image', 'tex/foo', b'IMG', b'IMG'),
                ('renderProgResource', 'guiblend', raw1, raw1),
                ('renderProgDatabase', 'db', b'DB', b'DB'),
                ('renderProgResource', 'skybox', raw2, comp2),
            ]))
            ents = idcl.render_progs(ss, str(p))
            self.assertEqual([e[0] for e in ents], ['guiblend', 'skybox'])
            with open(p, 'rb') as f:
                self.assertEqual(idcl.read(f, *ents[0][1:], lambda c, n: (_ for _ in ()).throw(AssertionError('stored'))), raw1)
                self.assertEqual(idcl.read(f, *ents[1][1:], lambda c, n: raw2 if c == comp2 and n == len(raw2) else b''), raw2)

    def test_level_archive_claimed_without_jobs(self):
        with tempfile.TemporaryDirectory() as td:
            lvl = Path(td) / 'e1m1_intro.resources'
            lvl.write_bytes(make_idcl([('model', 'imp', b'MOD', b'MOD')]))
            jobs, claimed = idcl.jobs(ss, [(str(lvl), 'base/game/e1m1_intro.resources')])
            self.assertEqual(jobs, [])
            self.assertEqual(claimed, {str(lvl)})

    def test_id_tech_6_header(self):
        """Wolfenstein II's archives: the counts at 0x28, the tables at 0x48, the directory at 0x78, dependency ids before the type and name pairs, which may start at an odd index"""
        raw, comp = b'VS' * 40, b'\x8c\x06compressed'
        names = [b'image', b'texture', b'renderProgResource', b'applymorphs']
        offs, blob = [], b''
        for x in names: offs.append(len(blob)); blob += x + b'\0'
        strs = struct.pack('<5Q', 4, *offs) + blob
        a_str = 0x78 + 2 * idcl.IDCL_ENT_LEN; a_deps = a_str + len(strs); refs = struct.pack('<5Q', 0, 1, 0, 2, 3); data = a_deps + 4 + len(refs)
        hdr = bytearray(0x78); hdr[:4] = b'IDCL'; struct.pack_into('<I', hdr, 4, 12)
        struct.pack_into('<4I', hdr, 0x28, 2, 0, 1, 5); struct.pack_into('<6Q', hdr, 0x48, a_str, a_deps, 0x78, a_deps, a_deps, data)
        tbl = bytearray(2 * idcl.IDCL_ENT_LEN)
        struct.pack_into('<Q', tbl, 0x20, 0); struct.pack_into('<3Q', tbl, 0x38, data, 1, 1)
        struct.pack_into('<Q', tbl, 0x90 + 0x20, 3); struct.pack_into('<3Q', tbl, 0x90 + 0x38, data + 1, len(comp), len(raw))
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / 'gameresources.resources'
            p.write_bytes(bytes(hdr) + bytes(tbl) + strs + bytes(4) + refs + b'T' + comp)
            self.assertEqual(idcl.render_progs(ss, str(p)), [('applymorphs', data + 1, len(comp), len(raw))])
            with open(p, 'rb') as f: self.assertEqual(idcl.read(f, data + 1, len(comp), len(raw), lambda c, n: raw if c == comp else b''), raw)

    def test_wrong_version_ignored(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / 'old.resources'
            p.write_bytes(make_idcl([], version=11))
            self.assertIsNone(idcl.render_progs(ss, str(p)))


if __name__ == '__main__':
    unittest.main()
