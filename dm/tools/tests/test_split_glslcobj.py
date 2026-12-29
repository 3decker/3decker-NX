"""3DECKER-NX: .glslcobj files (Monster Boy and the Cursed Kingdom; ssr_glslcobj.py). Made-up shaders, no game files. After seedds/nxnative's test of the same name (MIT)"""
import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'fuzz'))
import fuzz_shader_split as fz
import ssr_glslcobj as go   # beside shader_split.py, on the path since fuzz_shader_split's import

ss = fz.ss


def program(stages=((0, fz.VS), (1, fz.PS)), gap=0):
    d = bytearray(struct.pack('<IIQQ', len(stages), 8, 0, 0) + b'Example\0')
    for i, (n, (ctl, code)) in enumerate(stages):
        struct.pack_into('<Q', d, 8 + 8 * i, len(d))
        d += struct.pack('<4I', n, len(code), len(ctl), len(d) + 16 + len(code) + gap) + code + bytes(gap) + ctl
    return bytes(d)


class Glslcobj(unittest.TestCase):
    def test_file_keeps_its_pair(self):
        want = {ss.skey(*fz.VS): ('/glsl/compiled/Example.glslcobj#var', 'vs', *fz.VS), ss.skey(*fz.PS): ('/glsl/compiled/Example.glslcobj#var', 'ps', *fz.PS)}
        for name, d in (('as they are', program()), ('room before the control section', program(gap=48)), ('the pixel shader first', program(((1, fz.PS), (0, fz.VS))))):
            with self.subTest(name), tempfile.TemporaryDirectory() as tmp:
                p = Path(tmp) / 'Example.glslcobj'; p.write_bytes(d)
                rel, keys, pairs, _ = ss.scan_file((str(p), 'glsl/compiled/Example.glslcobj'))
                self.assertEqual({k: v[:4] for k, v in keys.items()}, want)
                self.assertEqual(pairs, {(ss.skey(*fz.VS), ss.skey(*fz.PS))})

    def test_damaged(self):
        d = program(); first, second = struct.unpack_from('<QQ', d, 8)
        def put(at, v): b = bytearray(d); struct.pack_into('<I', b, at, v); return bytes(b)
        for why, b in (('lie outside', d[:20]), ('not a layout', put(0, 3)), ('not a layout', put(4, 0)), ('not a layout', put(4, 4)), ('not a layout', d[:second]), ('does not end', put(first + 12, second)),
                       ('does not end', d[:-1]), ('numbered 1', put(first, 1)), ('numbered 5', put(second, 5)), ('numbered 0', program(((0, fz.VS), (0, fz.VS))))):
            with self.subTest(why), self.assertRaises(SystemExit) as e: go.shaders(ss, b, '/a.glslcobj')
            self.assertIn(why, str(e.exception)); self.assertIn('[RED] /a.glslcobj', str(e.exception))


if __name__ == '__main__':
    unittest.main()
