"""The Nmpl engine's NMPL_NVN shader records (Village in the Shade) and the .nvn members of Falcom's FAFULLFS archives (Ys VIII): the split's reader ssr_nmpl.py."""
import struct
import tempfile
import unittest
from pathlib import Path

from test_unity_text_glslc import ss, glslc_output


def record(sph):
    """One NMPL_NVN record: the header's offsets and lengths at +0x14 .. +0x24, a 0x880-byte control section, then the code area (header + SPH word 0)."""
    oc, nctl, ncode = 0x40, 0x880, 0x40
    d = bytearray(oc + nctl + ncode)
    d[:16] = b'NMPL_NVN\xc1\x1cSHADER'
    struct.pack_into('<5I', d, 0x14, oc, oc + nctl, 0, nctl, ncode)
    d[oc:oc + 4] = ss.CTL_MAGIC
    struct.pack_into('<I', d, oc + 0x20, nctl)
    struct.pack_into('<I', d, oc + 0x704, ncode)
    d[oc + nctl:oc + nctl + 4] = ss.GFX_MAGIC
    struct.pack_into('<I', d, oc + nctl + 0x30, sph)
    return bytes(d)


class Nmpl(unittest.TestCase):
    def test_records_in_an_archive(self):
        blob = b'FAFULLFS' + bytes(0x18) + record(0x400) + record(0x1400) + b'NMPL_NVN not a shader'
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / 'shader_1_00.dat'
            p.write_bytes(blob)
            _, keys, _, extra = ss.scan_file((str(p), p.name))
            self.assertEqual(extra, {})
            self.assertEqual(sorted((v[0], v[1]) for v in keys.values()),
                             [('/shader_1_00.dat#NMPL@0x20', 'vs'), ('/shader_1_00.dat#NMPL@0x920', 'ps')])
            p.write_bytes(blob[:0x920 + 0x500])   # the second record cut short
            self.assertEqual(ss.scan_file((str(p), p.name))[3][0], 'unreadable')

    def test_records_in_the_engine_nro(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / 'NmplDLL.nro'
            p.write_bytes(bytes(0x10) + b'NRO0' + bytes(0xc) + record(0x400))   # the NRO's magic past the 16 bytes the readers see: taken by name
            _, keys, _, extra = ss.scan_file((str(p), p.name))
            self.assertEqual(extra, {})
            self.assertEqual([(v[0], v[1]) for v in keys.values()], [('/NmplDLL.nro#NMPL@0x20', 'vs')])
            p.write_bytes(bytes(0x10) + b'NRO0' + bytes(0x100))   # another game's NRO: given back to the whole-file scan, which finds nothing
            self.assertEqual(ss.scan_file((str(p), p.name))[1], {})

def fafullfs(members):
    """A FAFULLFS archive: the 32-byte head (magic, member count, the name table's offset and length), the members' data, the 48-byte member entries
    right before the name table ((?, name offset, packed size 0, size, data offset, ?) each), then the names"""
    data, names, entries, at = b'', b'', [], 0x20
    for name, blob in members:
        entries.append((0, len(names), 0, len(blob), at + len(data), 0))
        names += name.encode() + b'\0'; data += blob
    table = b''.join(struct.pack('<6Q', *e) for e in entries)
    toc_off = 0x20 + len(data) + len(table)
    return struct.pack('<8s3Q', b'FAFULLFS', len(members), toc_off, len(names)) + data + table + names


class Fafullfs(unittest.TestCase):
    def test_nvn_members(self):
        blob = fafullfs([('nxshader/basic.nvn', glslc_output()), ('text/readme.txt', b'not a shader')])
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / 'data.dat'
            p.write_bytes(blob)
            _, keys, _, extra = ss.scan_file((str(p), p.name))
            self.assertEqual(extra, {})
            self.assertEqual([(v[0], v[1]) for v in keys.values()], [('/data.dat/nxshader/basic.nvn#GLSLC@0x0', 'vs')])

    def test_archive_without_nvn_members_keeps_the_record_scan(self):
        # PEANUTS: Village in the Shade's archives hold .fxdat members with NMPL records and no .nvn: they are read as before
        blob = fafullfs([('effect/a.fxdat', bytes(0x10) + record(0x400))])
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / 'shader_1_00.dat'
            p.write_bytes(blob)
            _, keys, _, extra = ss.scan_file((str(p), p.name))
            self.assertEqual(extra, {})
            self.assertEqual([(v[1]) for v in keys.values()], ['vs'])
            self.assertIn('#NMPL@', next(iter(keys.values()))[0])


if __name__ == '__main__':
    unittest.main()
