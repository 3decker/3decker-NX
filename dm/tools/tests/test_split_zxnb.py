"""3DECKER-NX: .zxnb files, a MonoGame XNB in one raw DEFLATE stream (TMNT: Shredder's Revenge), after nxnative's MgfxV10Readers tests (MIT). Synthetic bytes only."""
import contextlib
import io
import os
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_split_gzip import fz, ss
from test_split_mgfx import effect
import ssr_zxnb

EFFECT, SOUND, TEXTURE = ('Microsoft.Xna.Framework.Content.' + n for n in ('EffectReader, MonoGame.Framework', 'SoundEffectReader', 'Texture2DReader'))


def deflate(d): z = zlib.compressobj(wbits=-15); return z.compress(d) + z.flush()


def xnb(readers, body, flags=1):
    d = bytes([len(readers)]) + b''.join((bytes([len(r)]) if len(r) < 128 else bytes([len(r) & 0x7f | 0x80, len(r) >> 7])) + r.encode() + bytes(4) for r in readers) + b'\0\1' + body
    if flags & 0x40: import lz4.block; d = struct.pack('<I', len(d)) + lz4.block.compress(d, store_size=False)
    return b'XNBS\x05' + bytes([flags]) + struct.pack('<I', 10 + len(d)) + d


FX = struct.pack('<I', len(effect(10))) + effect(10)
WANT = {ss.skey(*fz.VS), ss.skey(*fz.PS)}


class Zxnb(unittest.TestCase):
    def scan(self, d, rel='Content/Shaders/Effect.zxnb'):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()) as log:
            p = Path(tmp) / Path(rel).name; p.write_bytes(d)
            return ss.scan_file((str(p), rel)), log.getvalue()

    def test_an_effect_gives_the_shaders_of_its_xnb(self):
        filler = [f'Example.Game.Content.CustomReader{i}, Example.Game.Content, Version=1.0.0.0, Culture=neutral, PublicKeyToken=null{"x" * 40}' for i in range(8)]
        for readers in ([EFFECT], filler + [EFFECT]):
            d = xnb(readers, FX); (rel, keys, pairs, extra), log = self.scan(deflate(d))
            self.assertEqual((set(keys), pairs, extra, log), (WANT, set(), {}, ''))
            self.assertRegex(keys[ss.skey(*fz.VS)][0], r'^/Content/Shaders/Effect\.zxnb#MGFX@0x[0-9a-f]+#0$')
            plain = self.scan(d, 'Effect.xnb')[0]
            self.assertEqual({k: v[1:] for k, v in plain[1].items()}, {k: v[1:] for k, v in keys.items()})

    def test_a_compressed_xnb_inside(self):
        (_, keys, _, extra), log = self.scan(deflate(xnb([EFFECT], FX, flags=0x41)))
        self.assertEqual((set(keys), extra, log), (WANT, {}, ''))

    def test_other_assets_are_not_decoded_whole(self):
        for reader in (SOUND, TEXTURE):
            with self.subTest(reader), mock.patch.object(ssr_zxnb.Inflate, 'upto', autospec=True, side_effect=ssr_zxnb.Inflate.upto) as up:
                self.assertEqual(self.scan(deflate(xnb([reader], bytes(1 << 20) + b'MGFX')), 'Content/a.zxnb'), (('Content/a.zxnb', {}, set(), {}), ''))
                self.assertLess(max(c.args[1] for c in up.call_args_list), 1000)

    def test_files_that_are_no_deflated_xnb_are_read_as_before(self):
        self.assertEqual(self.scan(b'NOT_DEFLATE_DATA' * 16)[0], ('Content/Shaders/Effect.zxnb', {}, set(), {}))
        self.assertEqual(self.scan(deflate(b'text' * 40))[0][1:], ({}, set(), {}))
        self.assertEqual(self.scan(b'')[0][1:], ({}, set(), {}))
        self.assertEqual(set(self.scan(b'\xff' * 8 + fz.glslc([fz.VS]))[0][1]), {ss.skey(*fz.VS)})   # another container under the name

    def test_an_effect_of_another_graphics_api_gives_nothing(self):
        body = b'MGFX\x0a\x28' + bytes(4) + struct.pack('<II', 0, 1) + b'\1' + struct.pack('<I', 64) + b'\x03\x02\x23\x07' * 16   # SPIR-V
        self.assertEqual(self.scan(deflate(xnb([EFFECT], body))), (('Content/Shaders/Effect.zxnb', {}, set(), {}), ''))

    def test_damaged_effects_are_said(self):
        z = deflate(xnb([EFFECT], FX))
        self.assertIn('truncated raw DEFLATE', self.scan(z[:-12])[0][3][1])
        with mock.patch.object(ssr_zxnb, 'MAX_EFFECT', 0x400): self.assertIn('more than 0x400 bytes', self.scan(z)[0][3][1])

    def test_a_reader_table_cannot_grow_past_its_bound(self):
        d = b'XNBS\x05\x01' + bytes(4) + b'\xff\xff\x03' + (b'\xff\x7f' + bytes(0x3fff + 4)) * 200
        with mock.patch.object(ssr_zxnb.Inflate, 'upto', autospec=True, side_effect=ssr_zxnb.Inflate.upto) as up:
            self.assertEqual(self.scan(deflate(d))[0][1:], ({}, set(), {}))
            self.assertLess(max(c.args[1] for c in up.call_args_list), ssr_zxnb.MAX_NAMES + 1)


if __name__ == '__main__': unittest.main()
