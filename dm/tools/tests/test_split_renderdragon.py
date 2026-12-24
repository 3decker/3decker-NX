"""The shader split's reader ssr_renderdragon.py (RenderDragon's NVN materials, Minecraft Legends), on synthetic files.
3DECKER-NX: the cases of seedds/nxnative's test_shader_readers.py RenderDragonNVNReaders (MIT, see NOTICE), and the pairing's own"""
import contextlib
import io
import struct
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'dm/tools/fuzz'))
import fuzz_shader_split as fz   # noqa: E402

ss = fz.ss
MAGIC = struct.pack('<Q', 0x0A11DA1A)


def record(tag, shader, padding=0, io_hash=b'hash'):
    ctl, code = shader
    return tag + io_hash + bytes(2) + b'reflection' + struct.pack('<II', len(ctl) + padding, len(code)) + ctl + bytes(padding) + code


def material(*records): return MAGIC + b''.join(struct.pack('<I', len(r)) + r for r in records)


def scan(blob, name='Effect.material.bin'):
    with tempfile.TemporaryDirectory() as directory, contextlib.redirect_stdout(io.StringIO()):
        p = Path(directory) / name
        p.write_bytes(blob)
        return ss.scan_file((str(p), name))


class RenderDragon(unittest.TestCase):
    def test_a_padded_control_section_is_kept_and_the_stages_are_a_pair(self):
        _, shaders, pairs, extra = scan(material(record(b'VSH\x05', fz.VS, 0x80), record(b'FSH\x05', fz.PS)))
        vs, ps = ss.skey(*fz.VS), ss.skey(*fz.PS)
        self.assertEqual(extra, {})
        self.assertEqual(shaders[vs][:2], ('/Effect.material.bin#var0', 'vs'))
        self.assertEqual(shaders[vs][2:4], (fz.VS[0] + bytes(0x80), fz.VS[1]))
        self.assertEqual(shaders[ps][2:4], fz.PS)
        self.assertEqual(pairs, {(vs, ps)})

    def test_a_tag_inside_the_code_is_not_an_entry(self):
        vs = (fz.VS[0], fz.VS[1][:-4] + b'FSH\x05')
        _, shaders, _, extra = scan(material(record(b'VSH\x05', vs), record(b'FSH\x05', fz.PS)))
        self.assertEqual(extra, {})
        self.assertEqual(set(shaders), {ss.skey(*vs), ss.skey(*fz.PS)})

    def test_bad_files_are_named_and_left_out(self):
        vs, ps = record(b'VSH\x05', fz.VS), record(b'FSH\x05', fz.PS)
        for blob, why in ((material(vs)[:-4], 'NVN sections exceed the bgfx entry'), (material(vs), 'incomplete RenderDragon shader pair'),
                          (material(ps, vs), 'inconsistent RenderDragon shader pair'),
                          (material(vs, record(b'FSH\x05', fz.PS, io_hash=b'othr')), 'inconsistent RenderDragon shader pair'),
                          (material(record(b'FSH\x05', fz.VS), ps), 'SPH stage does not match the bgfx tag')):
            with self.subTest(why):
                _, shaders, _, extra = scan(blob)
                self.assertEqual((shaders, extra[0]), ({}, 'unreadable'))
                self.assertIn(why, extra[1])

    def test_a_vulkan_material_gives_nothing(self):
        spirv = b'VSH\x05' + b'hash' + bytes(2) + struct.pack('<I', 4) + b'\x03\x02\x23\x07'
        self.assertEqual(scan(material(spirv)), ('Effect.material.bin', {}, set(), {}))


if __name__ == '__main__':
    unittest.main()
