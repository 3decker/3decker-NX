"""The movie library's NDVE shader pack (ndve_shaders), without game data: programs laid out raw (control section, code area at +0x30 from it),
programs named only by the NDSR record table in the header, the pack let through the split's prefilter, and sections that are not programs left out."""
from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import shader_split as split


def ctl(version, rel, n, group=(16, 2, 1), length=0xe0):
    c = bytearray(length)
    c[:4] = split.CTL_MAGIC; c[4:8] = b'\xc9\0\0\0'
    struct.pack_into('<I', c, 8, version)
    struct.pack_into('<Q', c, 0x30, rel)
    struct.pack_into('<II', c, 0x40, n, n)
    c[0x56] = 5   # compute
    struct.pack_into('<3I', c, 0x58, *group)
    return c


def pack():
    """NDVE header with an NDSR table at +0x28 (one record among records of other sizes), a table-named program, two raw programs and a section without code"""
    d = bytearray(0x400)
    d[:4] = b'NDVE'; d[0x28:0x2c] = b'NDSR'
    t = 0x28
    code_t = bytes([0x19, 0x79]) + bytes(0x17e)   # 0x180 bytes, the table-named program's code area
    d[0x100:0x100 + len(code_t)] = code_t
    c_t = 0x300
    d[c_t:c_t + 0xe0] = ctl(0x11, 0, len(code_t))
    words = [0x0c000001, 0x104f00, c_t - t, 0xe0 << 4 | 6, 0x100 - t, len(code_t) // 16 << 8 | 7, 0x49]
    struct.pack_into(f'<{len(words)}I', d, 0x30, *words)
    for i in range(2):   # raw programs: section, then its code area 0x100 further on
        c = len(d); code = bytes([0x19, 0x79, i]) + bytes(0xfd)
        d += ctl(0x14, 0x100, len(code), group=(32, 1, 1)) + bytes(0x100 - 0xe0) + code
    d += ctl(0x11, 0, 0x40)   # no code area of its own
    return bytes(d)


class NdveTests(unittest.TestCase):
    def test_raw_and_table_programs(self):
        found = split.ndve_shaders(pack(), 'Movie/Ndve/x.dat')
        self.assertEqual(len(found), 3)
        self.assertEqual({st for _, st, _, _ in found}, {'cs'})
        self.assertEqual(sum('#NDVE#NDSR@' in w for w, _, _, _ in found), 1)
        for _, st, c, code in found:
            self.assertEqual(struct.unpack_from('<I', c, 0x44)[0], len(code))
            self.assertIsNone(split.check('x', st, c, code))
        self.assertEqual(len({split.skey(c, code) for _, _, c, code in found}), 3)

    def test_rouleau_table_and_raw_programs(self):
        table = bytearray(0x40)
        table[:4] = b'NDSR'
        struct.pack_into('<4I', table, 0x10, 0x40, 0xe06, 0x120, 0x1007)
        table += ctl(0x11, 0, 0x100) + bytes([0x19, 0x79, 3]) + bytes(0xfd)
        def movie(length):
            return struct.pack('<4sHHI', b'ROUL', 1, 0, length) + table + pack()[0x400:]
        d = movie(len(table))
        self.assertTrue(split.may_hold_shaders(d))
        found = []
        split.scan_blob(d, 'Movie/x.dat', found)
        self.assertEqual(len({split.skey(c, code) for _, _, c, code in found}), 3)
        self.assertTrue(all(st == 'cs' and not split.check('x', st, c, code) for _, st, c, code in found))
        self.assertEqual(sum('#NDSR@' in w for w, _, _, _ in found), 1)
        for invalid in (d[:8], movie(0), movie(len(d)), d[:12] + b'xxxx' + d[16:]):
            found = []
            split.scan_blob(invalid, 'Movie/x.dat', found)
            self.assertEqual(found, [])

    def test_bare_network_file(self):
        """3DECKER-NX: Tears of the Kingdom Switch 2 Edition's roulibr_nvn.dat, the networks without a wrapper (after nxnative's test, MIT)"""
        a, b = ctl(0xd8, 0xe0, 0x100), ctl(0x14, 0xe0, 0x80)
        one, two = 0x30, 0x30 + len(a) + 0x100
        net = struct.pack('<12I', 2, 1, 0x30, 0, one, len(a), 0x100, 0, two, len(b), 0x80, 0) + a + b'net1'.ljust(0x100, b'\0') + b + b'net2'.ljust(0x80, b'\0')
        found = []
        split.scan_blob(net, '/a.sarc.zs/roulibr_nvn.dat', found)
        self.assertEqual([(w, st, code[:4]) for w, st, _, code in found], [(f'/a.sarc.zs/roulibr_nvn.dat#ROULIBR@{one:#x}', 'cs', b'net1'), (f'/a.sarc.zs/roulibr_nvn.dat#ROULIBR@{two:#x}', 'cs', b'net2')])
        for at, value in ((0, 65), (4, 2), (8, 0x40), (0x14, 0xe4), (0x18, 0x101), (0x1c, 1)):   # a table that disagrees with a control section it names, or is none
            bad = bytearray(net); struct.pack_into('<I', bad, at, value)
            with self.subTest(at=at): self.assertFalse(split.roulibr_table(bytes(bad)))

    def test_key_ignores_the_offset_word(self):
        """the host's key takes the first 0x48 bytes with +0x30 zeroed: a section's code offset does not change its key"""
        found = split.ndve_shaders(pack(), 'x')
        _, _, c, code = next(f for f in found if '#NDVE@' in f[0])
        moved = bytearray(c); struct.pack_into('<Q', moved, 0x30, 0x9999)
        self.assertEqual(split.skey(c, code), split.skey(bytes(moved), code))

    def test_not_a_pack(self):
        self.assertEqual(split.ndve_shaders(b'NDSR' + bytes(0x100), 'x'), [])

    def test_scan_blob_reads_it(self):
        found = []
        split.scan_blob(pack(), 'Movie/Ndve/x.dat', found)
        self.assertEqual(len(found), 3)


def ndsr_pack(codes=(b'code', b'cod2')):
    """An NDSR pack of two compute shaders with data entries between them (the second's control entry 8 bytes off), offsets from the pack's start"""
    c1, k1, c2, k2 = 0x200, 0x300, 0x400, 0x500
    d = bytearray(0x600)
    d[:4] = b'NDSR'
    entries = [(0x600, 0xcb), (0x100, 0x100000c), (c1, 0xe06), (k1, 0x1007), (0x60c, 0x49), (c2, 0xe06), (k2, 0x1007)]
    for i, (a, b) in enumerate(entries): struct.pack_into('<II', d, 0x14 + 8 * i, a, b)
    d[c1:c1 + 0xe0] = ctl(0, 0xe0, 0x100); d[k1:k1 + 4] = codes[0]
    d[c2:c2 + 0xe0] = ctl(0, 0xe0, 0x100); d[k2:k2 + 4] = codes[1]
    return bytes(d)


class NdveTwoPacks(unittest.TestCase):   # from BananaNative dff7c0c5af22 (MIT), dm/tools/tests/test_split_ndve.py
    def test_two_ndsr_packs_and_networks(self):
        # Mario Kart 8 Deluxe Switch 2 (UI/cmn/rouleau/Ndve-Nvn2-Legacy-vid_seq4.dat): version 0x0ff00005, the two packs' lengths and the networks', then 8-byte entries
        pack0, pack1 = ndsr_pack(), ndsr_pack((b'cod3', b'cod4'))
        net = bytes(ctl(0, 0x770, 0x100, length=0x770)) + b'net1'.ljust(0x100, b'\0') + bytes(0x10) + bytes(ctl(0, 0xf18, 0x80, length=0xf18)) + b'net2'.ljust(0x80, b'\0')
        d = b'NDVE' + struct.pack('<IIIII', 0x0ff00005, len(pack0), len(pack1), len(net), 2) + struct.pack('<IfIf', 0x1010003, 2.0, 0x10002, 2.0) + pack0 + pack1 + net
        out = split.ndve_shaders(d, '/x')
        self.assertEqual([st for _, st, _, _ in out], ['cs'] * 6)
        self.assertEqual([code[:4] for _, _, _, code in out], [b'code', b'cod2', b'cod3', b'cod4', b'net1', b'net2'])
        self.assertEqual([len(c) for _, _, c, _ in out], [0xe0, 0xe0, 0xe0, 0xe0, 0x770, 0xf18])

    def test_single_pack_keeps_the_old_layout(self):
        pack = ndsr_pack()
        net = bytes(ctl(0x14, 0xe0, 0x100)) + b'net1'.ljust(0x100, b'\0')
        d = b'NDVE' + struct.pack('<IIIII', 0x0ff00005, 0, len(pack), len(net), 1) + bytes(8) + pack + net
        self.assertEqual([code[:4] for _, _, _, code in split.ndve_shaders(d, '/movie')], [b'code', b'cod2', b'net1'])


if __name__ == '__main__':
    unittest.main()
