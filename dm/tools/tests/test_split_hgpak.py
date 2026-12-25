"""Hello Games' HGPAK archives and .nvb shader files (ssr_hgpak.py: No Man's Sky). After Polar's test of its reader (MIT); synthetic data only, no game files."""
import contextlib
import io
import struct
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from test_split_gzip import fz, ss
import ssr_hgpak as hg

CHUNK = hg.CHUNK


def nvb(shader):
    """One .nvb file: the control section (+0x20 its length, +0x704 the code area's), then the code area"""
    ctl, code = shader
    return bytes(ctl) + bytes(code)


def pak(members, compressed=False, stored=lambda i, c: c):
    """A version-2 HGPAK: the manifest, then the members; compressed: 0x20000-byte chunks, each as stored(i, chunk) gives it"""
    files = [b''.join(n.encode() + b'\r\n' for n, _ in members), *(b for _, b in members)]
    data, spans = b''.join(files), []
    for f in files: spans.append((sum(n for _, n in spans), len(f)))
    chunks = [stored(i // CHUNK, data[i:i + CHUNK].ljust(CHUNK, b'\0')) for i in range(0, len(data), CHUNK)] if compressed else []
    off = 0x30 + 0x20 * len(files) + 8 * len(chunks)
    head = hg.HGPAK + struct.pack('<QQQ?7xQ', 2, len(files), len(chunks), compressed, off)
    rows = b''.join(struct.pack('<16xQQ', off + a, n) for a, n in spans) + b''.join(struct.pack('<Q', len(c)) for c in chunks)
    return head + rows + (b''.join(c + bytes(-len(c) % 16) for c in chunks) if compressed else data)


class Hgpak(unittest.TestCase):
    def scan(self, data, rel='NMSARC.Shaders.pak'):
        with tempfile.TemporaryDirectory() as t, contextlib.redirect_stdout(io.StringIO()) as log:
            p = Path(t, 'x.pak'); p.write_bytes(data)
            return ss.scan_file((str(p), rel)), log.getvalue()

    def test_files_are_read_in_place(self):
        (rel, keys, pairs, extra), log = self.scan(pak([('shaders/a_vert.nvb', nvb(fz.VS)), ('notes.bin', b'x' * 99), ('shaders/b_frag.nvb', nvb(fz.PS))]))
        self.assertEqual((pairs, extra, log), (set(), {}, ''))
        self.assertEqual({k: v[:2] for k, v in keys.items()}, {ss.skey(*fz.VS): ('/NMSARC.Shaders.pak/shaders/a_vert.nvb#NVB@0x0', 'vs'), ss.skey(*fz.PS): ('/NMSARC.Shaders.pak/shaders/b_frag.nvb#NVB@0x0', 'ps')})

    def test_chunks_are_decoded_and_one_stored_whole_is_not(self):
        members = [('a.nvb', nvb(fz.VS)), ('pad.bin', bytes(CHUNK - 0x200)), ('b.nvb', nvb(fz.PS)), ('pad2.bin', bytes(CHUNK)), ('c.nvb', nvb(fz.VS))]
        plain, asked = {}, []

        def stored(i, c):
            if i == 1: return c
            plain[b'oodle%d' % i] = c; return b'oodle%d' % i

        def oodle(comp, n): asked.append(bytes(comp)); self.assertEqual(n, CHUNK); return plain[bytes(comp)]
        data = pak(members, True, stored)
        for keep, want in ((256, [b'oodle0', b'oodle2']), (1, [b'oodle0', b'oodle2'])):
            asked.clear()
            with self.subTest(keep=keep), mock.patch.object(ss, 'oodle', oodle), mock.patch.object(hg, 'KEEP', keep):
                (_, keys, _, extra), log = self.scan(data)
                self.assertEqual((extra, log, set(keys)), ({}, '', {ss.skey(*fz.VS), ss.skey(*fz.PS)}))
                self.assertEqual(asked, want)

    def test_a_pak_without_nvb_is_not_decoded_past_its_manifest(self):
        asked = []
        with mock.patch.object(ss, 'oodle', lambda comp, n: (asked.append(comp), b'a.wem\r\nb.wem\r\n'.ljust(n, b'\0'))[1]):
            (_, keys, _, extra), log = self.scan(pak([('a.wem', bytes(CHUNK)), ('b.wem', bytes(CHUNK))], True, lambda i, c: b'%d' % i))
        self.assertEqual((keys, extra, log, asked), ({}, {}, '', [b'0']))

    def test_damaged_paks_are_named(self):
        good = pak([('a.nvb', nvb(fz.VS))])
        for at, fmt, value, why in ((8, '<Q', 3, 'version 3'), (0x10, '<Q', 0xffffff, 'index'), (0x30 + 0x20 + 0x18, '<Q', 1 << 40, 'outside the pak'), (0x28, '<Q', 1 << 40, 'index')):
            d = bytearray(good); struct.pack_into(fmt, d, at, value)
            with self.subTest(why=why):
                (_, keys, _, extra), log = self.scan(bytes(d))
                self.assertEqual((keys, extra[0]), ({}, 'unreadable')); self.assertIn(why, log)


if __name__ == '__main__': unittest.main()
