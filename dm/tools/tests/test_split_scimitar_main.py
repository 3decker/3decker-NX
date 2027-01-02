"""3DECKER-NX: the shaders Ubisoft's Scimitar engine keeps in main's data (ssr_scimitar_main.py; Assassin's Creed: The Ezio Collection). Made-up shaders, no game files. Report #8316: the
compute ones, whose code area has no header, were in no library"""
import contextlib
import io
import struct
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'fuzz'))
import fuzz_shader_split as fz
import shader_readers, ssr_scimitar_main as sm   # beside shader_split.py, on the path since fuzz_shader_split's import

ss = fz.ss


def sized(ctl, n, groups=(0, 0, 0)):
    c = bytearray(ctl[:0x880].ljust(0x880, b'\0')); struct.pack_into('<I', c, 0x20, len(c)); struct.pack_into('<I', c, 0x704, n); struct.pack_into('<3I', c, 0x748, *groups)
    return bytes(c)


VS, PS = ((sized(c, len(k)), k) for c, k in (fz.VS, fz.PS))
CODE = bytes(range(1, 241)) * 7   # instructions from the first byte on: no header
CS = sized(fz.VS[0], len(CODE), (8, 8, 1)), CODE


def record(ctl, code, head=0x34, whole=None):
    h = bytearray(head)
    struct.pack_into('<3I', h, 4, len(ctl), len(ctl), len(code)); struct.pack_into('<I', h, head - 0x10, head + len(ctl) + len(code) if whole is None else whole)
    return bytes(h) + ctl + code


def read(img, label='main', listed=False):
    """What the split takes from main: its readers of main, then raw_shaders"""
    with mock.patch.object(sm.os.path, 'isfile', lambda p: listed), contextlib.redirect_stdout(io.StringIO()):
        a = shader_readers.scan_main(ss, img, label)
        return a, ss.raw_shaders(img, label, {c[:struct.unpack_from('<I', c, 0x20)[0]] for _, _, c, _ in a})


class ScimitarMain(unittest.TestCase):
    def test_every_stage_at_any_offset(self):
        for head in (0x34, 0x30):
            for pad in range(4):
                with self.subTest(head=head, pad=pad):
                    img, want = bytes(0x2000 + pad), []
                    for st, s in (('cs', CS), ('vs', VS), ('cs', (CS[0], CODE[::-1])), ('ps', PS)):
                        want.append((f'main@v1#SCIMITAR@{len(img) + head:#x}', st, *s)); img += record(*s, head)
                    got, raw = read(img + bytes(0x2000), 'main@v1')
                    self.assertEqual(got, want)
                    self.assertEqual(raw, [], 'none is taken twice')

    def test_raw_shaders_cannot_tell_where_compute_code_is(self):
        """Why the reader is needed: without the record's header both neighbours of a compute control section pass, and it is left out"""
        img = bytes(0x2000 - 0x34) + record(*CS) + bytes(0x2000)
        with contextlib.redirect_stdout(io.StringIO()) as said: self.assertEqual(ss.raw_shaders(img, 'main'), [])
        self.assertIn('left out', said.getvalue())

    def test_a_profile_with_a_list_is_left_as_it_was(self):
        self.assertEqual(read(bytes(0x2000) + record(*CS) + bytes(0x2000), listed=True)[0], [])

    def test_other_bytes_are_left(self):
        for what, r in {'whole length': record(*CS, whole=0x1234), 'another code length': record(CS[0], CODE + b'\0'), 'cut': record(*CS)[:-1], 'no stage': record(VS[0], bytes(len(VS[1])))}.items():
            with self.subTest(what): self.assertEqual(sm.scan_main(ss, bytes(0x2000) + r, 'main'), [])
        self.assertEqual(sm.scan_main(ss, bytes(0x4000), 'main'), [])

    def test_one_stage_each(self): self.assertIn(sm.TAG, ss.SINGLE_STAGE)


if __name__ == '__main__':
    unittest.main()
