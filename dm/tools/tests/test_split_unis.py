"""shader_split: XCOM 2 Collection's shared shader buffers (ssr_ue3.ue3_shared_cache): the UNIS records of the two caches beside UniShaderBuffer-<platform>.upk are read out of its arrays,
each pair once; a buffer whose caches name nothing is said. And the control section whose code area the code copies (shader_split.referenced_shader_copy, Chrono Cross). Synthetic bytes only."""
import contextlib
import io
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'dm/tools/fuzz'))
import fuzz_shader_split as fz
ss = fz.ss
CODE_AT = 0x100   # the code's offset in the shared array: its low byte is 0


def parts(shader):   # (control section, code area) of one of the fuzzer's programs
    (_, _, ctl, code), = ss.glslc_shaders(fz.glslc([shader]), 'x', need=False)
    return bytes(ctl), bytes(code)


def unis(k, nk, c, nc, refl=b'refl'):
    return struct.pack('<I4sIIIIIII', 0x20 + 4 + len(refl), b'UNIS', 1, nk, k, nc, c, len(refl), 4) + bytes(4) + refl


def buffer(ctl, code):
    export = 0x40
    d = bytearray(export + 0x30)
    d[:4] = ss.UE3_TAG; struct.pack_into('<H', d, 4, 845); struct.pack_into('<I', d, 8, export)
    name = b'\x10\0\0\0UniShaderBuffer\0'; d[0x10:0x10 + len(name)] = name
    for a in (ctl, bytes(CODE_AT) + code, b''): d += struct.pack('<I', len(a)) + a
    return bytes(d)


class Unis(unittest.TestCase):
    def scan(self, files, name='UniShaderBuffer-NX.upk'):
        with tempfile.TemporaryDirectory() as t, contextlib.redirect_stdout(io.StringIO()) as log:
            for n, b in files.items(): (Path(t) / n).write_bytes(b)
            return ss.scan_file((str(Path(t) / name), 'CookedNX/' + name)), log.getvalue()

    def test_records_point_into_the_shared_arrays(self):
        ctl, code = parts(fz.VS)
        r = unis(CODE_AT, len(code), 0, len(ctl))
        (rel, keys, _, _), log = self.scan({'UniShaderBuffer-NX.upk': buffer(ctl, code), 'GlobalShaderCache-NX.bin': b'BMSG' + r + r, 'RefShaderCache-NX.upk': b'BMSG'})
        self.assertEqual(log, ''); self.assertEqual([v[1] for v in keys.values()], ['vs'])
        self.assertEqual(list(keys), [ss.skey(ctl, code)])
        self.assertTrue(next(iter(keys.values()))[0].startswith('/CookedNX/GlobalShaderCache-NX.bin#UE3@'))

    def test_a_buffer_nothing_points_into_is_said(self):
        (_, keys, _, extra), log = self.scan({'UniShaderBuffer-NX.upk': buffer(*parts(fz.VS))})
        self.assertEqual(keys, {}); self.assertEqual(extra[0], 'unreadable'); self.assertIn('no UNIS references', extra[1])


def adrp_add(rd, pc, to): return struct.pack('<II', 0x90000000 | (((to >> 12) - (pc >> 12)) >> 2) << 5 | (((to >> 12) - (pc >> 12)) & 3) << 29 | rd, 0x91000000 | (to & 0xfff) << 10 | rd << 5 | rd)


class Copied(unittest.TestCase):   # adrp/add x9 = the control section, adrp/add x1 = the code area, mov w2 = its length, bl
    CTL, CODE = 0x4000, 0x8000

    def image(self, size=None):
        ctl, code = parts(fz.VS)
        ctl = bytearray(ctl); at = len(ctl); ctl += b'!!NVvp5.0\0'.ljust(16, b'\0')
        struct.pack_into('<I', ctl, 0x14, at); struct.pack_into('<I', ctl, 0x20, len(ctl))
        d = bytearray(0xa000)
        d[self.CTL:self.CTL + len(ctl)] = ctl; d[self.CODE:self.CODE + len(code)] = code
        run = adrp_add(9, 0x1000, self.CTL) + adrp_add(1, 0x1008, self.CODE) + struct.pack('<I', 0x52800002 | (size or len(code)) << 5) + struct.pack('<I', 0x94000010)
        d[0x1000:0x1000 + len(run)] = run
        return bytes(d), bytes(ctl), code

    def raw(self, d, shipped):
        with contextlib.redirect_stdout(io.StringIO()) as log, mock.patch.object(ss, 'rel_targets', lambda d: {}), mock.patch.object(ss.os.path, 'isfile', lambda p: shipped):
            return ss.raw_shaders(d, 'main'), log.getvalue()

    def test_taken_only_without_a_shipped_map(self):
        d, ctl, code = self.image()
        out, log = self.raw(d, False)
        self.assertEqual(out, [(f'main#RAW@{self.CTL:#x}', 'vs', ctl, code)]); self.assertEqual(log, '')
        out, log = self.raw(d, True)
        self.assertEqual(out, []); self.assertIn('left out', log)

    def test_another_length_is_not_the_copy(self):
        out, log = self.raw(self.image(size=0x80)[0], False)
        self.assertEqual(out, []); self.assertIn('left out', log)


if __name__ == '__main__': unittest.main()
