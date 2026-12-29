"""3DECKER-NX: the shaders of a Kha / Kinc game (CrossCode), text in main's data (ssr_kha_main.py). Made-up shaders, no game files. After seedds/nxnative's test of the same name (MIT)"""
import base64
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'fuzz'))
import fuzz_shader_split as fz
import shader_readers, ssr_kha_main as kha   # beside shader_split.py, on the path since fuzz_shader_split's import

ss = fz.ss


def text(b): return base64.b64encode(b).rstrip(b'=').replace(b'+', b'%').replace(b'/', b':')
def string(b): return b's%d:' % len(text(b)) + text(b)
def blob(ctl, code, tail=b'\x01\0tex\0\0', short=0): return struct.pack('<I', len(ctl)) + ctl + struct.pack('<I', len(code) + short) + code + tail


class Kha(unittest.TestCase):
    def test_text_of_every_remainder(self):
        for b in (b'', b'a', b'ab', b'abc', bytes(range(256)), b'\xff\xef\xbe' * 5): self.assertEqual(kha.haxe_bytes(text(b)), b)
        self.assertEqual(kha.haxe_bytes(b'%:%:'), b'\xfb\xff\xbf')
        for bad in (b'A', b'AAAAA', b'AA+A', b'AA=='):
            with self.subTest(bad), self.assertRaises(ValueError): kha.haxe_bytes(bad)

    def test_shaders_in_main(self):
        for pad in range(3):   # the names after the code move the text's end through every remainder
            a, b = string(blob(*fz.VS, tail=bytes(pad))), string(blob(*fz.PS, tail=bytes(pad)))
            img = b'\0head\0' + a + b'\0' + b + b'y5:Hello\0'   # the second string ends against other text of the same alphabet
            self.assertNotIn(ss.CTL_MAGIC, img)
            self.assertEqual(kha.scan_main(ss, img, 'main@v1'), [('main@v1#KHA@0x6', 'vs', *fz.VS), (f'main@v1#KHA@{7 + len(a):#x}', 'ps', *fz.PS)])
            self.assertEqual(shader_readers.scan_main(ss, img, 'main'), kha.scan_main(ss, img, 'main'))

    def test_a_vertex_shader_links_with_the_pixel_ones(self):
        code = bytearray(fz.PS[1]); code[0x48] = 1   # this one reads an input (ps_inputs)
        ps = fz.PS[0], bytes(code)
        keys = ss.uniq_keys(kha.scan_main(ss, string(blob(*fz.VS)) + b'\0' + string(blob(*ps)), 'main'))
        self.assertEqual(ss.separable_pairs(keys)[0], {(ss.skey(*fz.VS), ss.skey(*ps))})

    def test_control_section_with_room_after_it(self):
        ctl, code = fz.VS
        self.assertEqual(kha.scan_main(ss, string(blob(ctl + bytes(64), code)), 'main'), [('main#KHA@0x0', 'vs', ctl, code)])

    def test_other_strings_are_left(self):
        self.assertEqual(kha.scan_main(ss, string(b'no shader at all' * 40) + b'\0' + kha.MARK, 'main'), [])

    def test_damaged(self):
        ctl, code = fz.VS
        whole = string(blob(ctl, code))
        for name, img in (('code past the end', string(blob(ctl, code, b'', short=0x100))), ('text cut', whole[:-40]), ('another character inside', whole[:200] + b'\0' + whole[201:]),
                          ('no shader code', string(blob(ctl, bytes(len(code)))))):
            with self.subTest(name), self.assertRaises(SystemExit) as e: kha.scan_main(ss, img, 'main')
            self.assertIn('[RED] main#KHA@0x0', str(e.exception))


if __name__ == '__main__':
    unittest.main()
