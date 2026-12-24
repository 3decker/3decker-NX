"""RGG Studio's PARC archives (ssr_parc.py) and the SLLZ streams linked into main (ssr_parc_main.py): Yakuza Kiwami. Synthetic data only, no game files."""
import io
import struct
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from test_split_gzip import fz, ss
import shader_readers
import ssr_parc
import ssr_parc_main


def sllz(raw, endian='<'):
    """raw as an SLLZ version 1 stream of literals; the next flag byte comes right after a flag byte's last bit is taken, before that bit's literal"""
    body, bits = bytearray(b'\0'), 8
    for i, b in enumerate(raw):
        bits -= 1
        if not bits: body.append(0); bits = 8
        body.append(b)
    return b'SLLZ' + bytes((endian == '>', 1)) + struct.pack(endian + 'HII', 16, len(raw), 16 + len(body)) + bytes(body)


def parc(files, endian='<'):
    """A PARC archive of one root folder: files = [(name, stored bytes, decoded length, compressed)]"""
    nf = len(files); dt = 0x20 + 64 * (1 + nf); ft = dt + 32; at = ft + 32 * nf
    out = b'PARC' + bytes((2, endian == '>', 0, 0)) + struct.pack(endian + '6I', 0x20001, 0, 1, dt, nf, ft)
    for n in ['.'] + [f[0] for f in files]: out += n.encode().ljust(64, b'\0')
    out += struct.pack(endian + '8I', 0, 0, nf, 0, 0, 0, 0, 0)
    data = b''
    for _, stored, n, comp in files:
        out += struct.pack(endian + '8I', comp << 31, n, len(stored), at + len(data), 0, 0, 0, 0); data += stored
    return out + data


def scan(name, data):
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp, name); p.write_bytes(data)
        found, log = [], io.StringIO()
        with redirect_stdout(log): res = shader_readers.scan(ss, str(p), name, data[:16], (str(p), name), found, [])
        return res, found, log.getvalue()


class Parc(unittest.TestCase):
    def setUp(self): self.shader = fz.glslc([fz.VS]); self.want = [r[1:] for r in ss.glslc_shaders(self.shader, 'x')]

    def test_shader_entries_and_only_those(self):
        self.assertTrue(self.want)
        for e in '<>':
            with self.subTest(endian=e):
                z = sllz(self.shader, e)
                d = parc([('a.fxo', z, len(self.shader), True), ('b.dds', b'not read', 99, True), ('c.VSO', self.shader, len(self.shader), False)], e)
                res, found, log = scan('x.par', d)
                self.assertIsNotNone(res, log)
                self.assertEqual([r[1:] for r in found], self.want * 2)
                self.assertTrue(found[0][0].startswith('/x.par/a.fxo#GLSLC@'), found[0][0])

    def test_another_file_of_that_magic_is_not_taken(self):
        self.assertFalse(ssr_parc.takes(ss, '/x/assets.cat', 'assets.cat', b'PARC' + bytes(12), ()))   # a PDAT archive's catalog

    def test_a_damaged_archive_is_named_and_left(self):
        z = sllz(self.shader); good = parc([('a.fxo', z, len(self.shader), True)])
        for what, d in (('cut', good[:-9]), ('no root', good[:0x10] + bytes(4) + good[0x14:]), ('length', parc([('a.fxo', z, 7, True)])), ('header', good[:0x18])):
            with self.subTest(what=what):
                res, found, log = scan('x.par', d)
                self.assertIsNone(res); self.assertEqual(found, []); self.assertIn('[RED]', log)

    def test_copies(self):   # seven literals, the next flag byte before the copy: 2 back, 5 long
        body = b'\x01GSVS4AB\x00\x12\x00!'
        self.assertEqual(ssr_parc.sllz(ss, b'SLLZ\0\x01' + struct.pack('<HII', 16, 13, 16 + len(body)) + body, 't'), b'GSVS4ABABABA!')
        body = b'\x01GSVS4AB\x00\xf2\x0f!'
        with self.assertRaisesRegex(SystemExit, 'reaches'): ssr_parc.sllz(ss, b'SLLZ\0\x01' + struct.pack('<HII', 16, 26, 16 + len(body)) + body, 't')

    def test_streams_in_main(self):
        z = sllz(self.shader); img = bytes(0x40) + z + bytes(0x40) + b'SLLZ' + bytes(20)
        self.assertEqual([r[1:] for r in ssr_parc_main.scan_main(ss, img, 'main')], self.want)
        self.assertEqual(shader_readers.main_spans(ss, img), [(0x40, 0x40 + len(z))])

    def test_a_main_without_them_is_as_before(self):
        img = bytes(0x40) + self.shader
        self.assertEqual((ssr_parc_main.scan_main(ss, img, 'main'), shader_readers.main_spans(ss, img)), ([], []))


if __name__ == '__main__': unittest.main()
