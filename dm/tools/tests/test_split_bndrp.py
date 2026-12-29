"""3DECKER-NX: Bandai Namco Studios' version 4 .drp archives (Pokkén Tournament DX; ssr_bndrp.py). Made-up shaders, no game files. After seedds/nxnative's test_split_drp.py (MIT)"""
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'fuzz'))
import fuzz_shader_split as fz
import ssr_bndrp as bndrp   # beside shader_split.py, on the path since fuzz_shader_split's import

ss = fz.ss


def output(ctl, code):
    """A GLSLC output of one stage"""
    b = bytearray(0x90 + len(ctl)); b[:4] = b'\x91\x68\x86\x19'; b[0x90:] = ctl
    struct.pack_into('<I', b, 0x44, len(b) + len(code)); struct.pack_into('<I', b, 0x90 + 0x704, len(code))
    return bytes(b) + code


NSNX = b'NSNX' + bytes(12)
FONT, EFFECT = NSNX + output(*fz.VS) + bytes(8) + output(*fz.PS), NSNX + output(*fz.PS)


def entry(name, kind, body, flags=1, parts=1, says=None):
    part = struct.pack('>I', len(body) if says is None else says) + (zlib.compress(body) if flags else body)
    pad = -len(part) % 4
    return struct.pack('>64sHHIHHI', name, 0x1000, kind, 0x60 + len(part) + pad, flags, parts, len(part)).ljust(0x60, b'\0') + part + bytes(pad)


def archive(*entries, version=4, count=None):   # the stream only XORs, so decoding the clear text encodes it
    head = bytearray(0x60); struct.pack_into('>H', head, 0x16, len(entries) if count is None else count); struct.pack_into('>I', head, 0x1c, 0x5a000033 | version << 14)
    return bndrp.decode(bytes(head) + b''.join(entries))


def scan(data, name='NX/font/font.drp'):
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / Path(name).name; p.write_bytes(data)
        return ss.scan_file((str(p), name))


class Drp(unittest.TestCase):
    def test_word_stream(self):   # nxnative's vector, made with the reference reader
        got = bndrp.decode(bytes.fromhex('0b048b35c3897b709fb78c75a8ee5439139939b633de9f7123bc6c8c5a010033671f5d0f98e0683384edbcfec8410c0c'))
        want = bytearray(range(48)); want[28:32] = bytes.fromhex('5a010033')
        self.assertEqual(got, want)

    def test_shader_entries(self):
        d = archive(entry(b'font', 2, FONT), entry(b'tex', 1, b'NTWD' * 9), entry(b'plain', 0x18, EFFECT, flags=0))
        self.assertNotIn(b'NSNX', d)
        rel, keys, pairs, _ = scan(d)
        self.assertEqual({k: v[1:4] for k, v in keys.items()}, {ss.skey(*fz.VS): ('vs', *fz.VS), ss.skey(*fz.PS): ('ps', *fz.PS)})
        self.assertTrue(all(v[0].startswith('/NX/font/font.drp#font#GLSLC@') for v in keys.values()), keys)
        self.assertEqual([w for w, _ in bndrp.members(ss, bndrp.decode(d), 'a')], ['a#font', 'a#plain'])

    def test_other_files_go_on(self):
        for name, d in (('no shaders', archive(entry(b'tex', 1, b'NTWD' * 9))), ('another version', archive(entry(b'font', 2, FONT), version=3)), ('no entry', archive(entry(b'font', 2, FONT), count=0)),
                        ('short', b'\x01' * 0x60)):
            with self.subTest(name):
                p = Path(self.enterContext(tempfile.TemporaryDirectory())) / 'a.drp'; p.write_bytes(d)
                self.assertIsNone(bndrp.scan(ss, str(p), 'a.drp', d[:16], (str(p), 'a.drp'), [], {}))
        self.assertFalse(bndrp.takes(ss, 'a.drp', 'a.drp', ss.DRP + bytes(12), ('a.drp', 'a.drp')), 'New Pokémon Snap\'s')
        self.assertFalse(bndrp.takes(ss, 'a.bin', 'a.bin', bytes(16), ('a.bin', 'a.bin')))

    def test_a_shader_scanned_raw_is_still_found(self):   # a .drp that is none of ours keeps the whole-file scan
        self.assertEqual({v[1] for v in scan(bytes(16) + output(*fz.VS), 'x.drp')[1].values()}, {'vs'})

    def test_damaged(self):
        good = entry(b'font', 2, FONT)
        for why, d in (('entry 1', archive(good, count=2)), ('lie outside', archive(good[:-8])), ('zlib stream', archive(entry(b'font', 2, FONT, says=8))), ('2 parts', archive(entry(b'font', 2, FONT, parts=2))),
                       ('no NSNX', archive(entry(b'font', 2, FONT[4:]))), ('flags 0x2', archive(entry(b'font', 2, FONT, flags=2))), ('a#font: Error', archive(good[:0x70] + bytes(8) + good[0x78:]))):
            with self.subTest(why), self.assertRaises(SystemExit) as e: bndrp.members(ss, bndrp.decode(d), 'a')
            self.assertIn(why, str(e.exception))


if __name__ == '__main__':
    unittest.main()
