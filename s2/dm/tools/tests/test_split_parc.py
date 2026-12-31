"""RGG Studio's PARC archives and SLLZ shader files on the Switch 2 split (parc.py: Yakuza Kiwami 2, Virtua Fighter 5 R.E.V.O.). Synthetic data only, no game files.
# 3DECKER-NX: after nxnative (https://github.com/seedds/nxnative, commit 2b815c3, dm/tools/tests/test_split_parc.py) by seedds, MIT (NOTICE); the hostile-size,
# whole-file and untouched-path cases are added here."""
import contextlib
import io
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from test_split_gzip import archive as u8_archive, fz, ss

import parc   # dm/gfx/tools, on the path once shader_split is imported

DECODED = b'GSVS4ABABABA!'


def compressed_shader():
    # Seven literals, then a distance-2 copy of five bytes, then another literal. The next flag byte lies between the seventh literal and the copy token.
    payload = b'\x01GSVS4AB\x00\x12\x00!'
    return b'SLLZ\0\x01' + struct.pack('<HII', 16, len(DECODED), 16 + len(payload)) + payload


def sllz(raw):
    """raw as an SLLZ stream of literals only"""
    body, flags = bytearray(b'\0'), 8
    for byte in raw:
        flags -= 1
        if not flags:
            body.append(0); flags = 8
        body.append(byte)
    return b'SLLZ\0\x01' + struct.pack('<HII', 16, len(raw), 16 + len(body)) + body


def archive(packed=None, raw=len(DECODED), name=b'shader.vso', endian='<', files=1):
    packed = compressed_shader() if packed is None else packed
    file_table, data_start = 0xc0, 0x100
    header = b'PARC' + bytes((2, endian == '>', 0, 0)) + struct.pack(endian + '6I', 0x20001, 0, 1, 0xa0, files, file_table)
    names = b'.'.ljust(64, b'\0') + name.ljust(64, b'\0')
    entry = struct.pack(endian + '8I', 0x80000000, raw, len(packed), data_start, 0, 0, 0, 0)
    return (header + names).ljust(file_table, b'\0') + entry.ljust(64, b'\0') + packed


def members(data):
    return list(parc.shader_members(io.BytesIO(data), data[:32]))


def scan(data, name):
    with tempfile.TemporaryDirectory() as t, contextlib.redirect_stdout(io.StringIO()) as log:
        path = Path(t) / 'source'; path.write_bytes(data)
        result = ss.scan_file((str(path), name))
    return result, log.getvalue()


def effect():
    outputs = [fz.glslc([fz.VS]), fz.glslc([fz.PS])]
    out = bytearray(0x50); out[:5] = b'GSFX5'
    for i, one in enumerate(outputs):
        struct.pack_into('<II', out, 0x30 + 8 * i, len(out), len(one))
        out += one
    struct.pack_into('<I', out, 0x0c, len(out))
    return bytes(out)


class Parc(unittest.TestCase):
    def test_archive_and_embedded_members(self):
        for endian in ('<', '>'):
            with self.subTest(endian=endian):
                self.assertEqual(members(archive(endian=endian)), [('shader.vso', 0x100, DECODED)])
        image = b'prefix' + compressed_shader() + b'suffix'
        self.assertEqual(dict(parc.embedded_shaders(image)), {6: DECODED})
        for magic in (b'GSVS5', b'GSPS5', b'GSCS5', b'GSFX5'):
            self.assertEqual(dict(parc.embedded_shaders(image.replace(b'GSVS4', magic))), {6: magic + DECODED[5:]})
        self.assertEqual(list(parc.embedded_shaders(image.replace(b'GSVS4', b'GSVS6'))), [])

    def test_names_cannot_break_a_table_row(self):
        self.assertEqual(members(archive(name=b'a\tb\n#c\xff.vso'))[0][0], 'a?b??c\ufffd.vso')

    def test_rejects_hostile_sizes_and_distance(self):
        data = archive()
        with self.assertRaisesRegex(ValueError, 'member bounds'):
            members(data[:-1])
        with self.assertRaisesRegex(ValueError, 'member bounds'):   # an entry that says it decodes to 4 GiB
            members(archive(raw=0xffffffff))
        with self.assertRaisesRegex(ValueError, 'too many'):
            members(archive(files=0xffffffff))
        with self.assertRaisesRegex(ValueError, 'table bounds'):
            members(archive(files=1000))
        with self.assertRaisesRegex(ValueError, 'member sizes'):
            parc.sllz_v1(compressed_shader(), len(DECODED) + 1)
        with mock.patch.object(parc, 'MAX_MEMBER', len(DECODED) - 1):
            with self.assertRaisesRegex(ValueError, 'member sizes'):
                parc.sllz_v1(compressed_shader(), len(DECODED))
            self.assertEqual(list(parc.embedded_shaders(compressed_shader())), [])
        bad = bytearray(compressed_shader()); bad[-2] = 255
        with self.assertRaisesRegex(ValueError, 'back-reference'):
            parc.sllz_v1(bad, len(DECODED))

    def test_a_par_file_is_read_and_its_effect_pairs_its_stages(self):
        shader = effect()
        (rel, keys, pairs, extra), log = scan(archive(sllz(shader), len(shader), b'a.fxo'), 'data/shader.par')
        self.assertEqual(log, '')
        self.assertEqual(sorted(v[1] for v in keys.values()), ['ps', 'vs'])
        self.assertEqual(len(pairs), 1)
        self.assertTrue(all(v[0].startswith('/data/shader.par/a.fxo@0x100#GLSLC@0x0') for v in keys.values()))

    def test_a_damaged_archive_is_left_out(self):
        shader = effect()
        (rel, keys, pairs, extra), log = scan(archive(sllz(shader), len(shader), b'a.fxo')[:-9], 'data/shader.par')
        self.assertEqual((keys, extra[0]), ({}, 'unreadable'))
        self.assertIn('invalid PARC member bounds', log)

    def test_the_programs_shader_files(self):
        with contextlib.redirect_stdout(io.StringIO()) as log:
            found = ss.parc_main_shaders(bytes(64) + sllz(effect()) + sllz(b'GSFX5 short') + bytes(64), 'main')
        self.assertEqual(sorted(f[1] for f in found), ['ps', 'vs'])
        self.assertIn('main#SLLZ@', found[0][0])
        self.assertIn('invalid GSFX5 size', log.getvalue())


class OtherGamesAsBefore(unittest.TestCase):
    """A game without these files does not load parc.py (its import is made to fail) and is read as before"""
    def test_other_files(self):
        with mock.patch.dict(sys.modules, {'parc': None}):
            self.assertEqual(ss.parc_main_shaders(bytes(64) + fz.glslc([fz.VS]), 'main'), [])
            (rel, keys, pairs, extra), log = scan(u8_archive(), 'Shaders/Shaders.arc')
            self.assertEqual((len(keys), len(pairs), log), (2, 1, ''))
            for name, data in (('data/assets.cat', archive()), ('data/other.par', b'MGFX' + bytes(64)), ('data/shader.bin', b'PARC' + bytes(60))):
                with self.subTest(name=name):
                    (rel, keys, pairs, extra), log = scan(data, name)
                    self.assertEqual((keys, extra, log), ({}, {}, ''))

    def test_a_par_of_another_kind_is_scanned_as_before(self):
        data = b'PARC' + bytes(60) + fz.glslc([fz.VS, fz.PS])   # not version 2: the whole file, as any other
        (rel, keys, pairs, extra), log = scan(data, 'data/other.par')
        self.assertEqual((len(keys), len(pairs), log), (2, 1, ''))


if __name__ == '__main__':
    unittest.main()
