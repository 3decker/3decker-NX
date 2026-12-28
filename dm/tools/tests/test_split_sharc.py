"""3DECKER-NX: GIANTS Engine's SHARC v11 archives (Farming Simulator 26), after nxnative's test_split_sharc.py (MIT): one GLSLC output per raw LZMA member, without an end marker.
Synthetic bytes only."""
import io
import lzma
import struct
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from test_split_gzip import REPO, fz, ss
import ssr_sharc

FILTERS = [{'id': lzma.FILTER_LZMA1, 'dict_size': 1 << 20, 'lc': 3, 'lp': 0, 'pb': 2}]
HEAD, META, SIDE, NAME = 0x2c, b'meta' + bytes(5), bytes(5 + 16), b'\x00\x04test'


def pack(d, cut=1): return (b'\x5d' + struct.pack('<I', 1 << 20) + lzma.compress(d, format=lzma.FORMAT_RAW, filters=FILTERS))[:-cut or None]


def archive(members, version=11):
    head = struct.pack('<4s10I', b'RAHS', version, 0, 0, HEAD, 1, len(members), 1, 0, 0, 0)
    table = struct.pack('<IH18x', 4, 1) + b''.join(struct.pack('<8I', len(m), 1, 1, 0, 0, 0, 0, 1) for m in members) + bytes(20)
    return head + table + META + b''.join(m + SIDE + NAME for m in members)


CS = fz.stage(0)[0], ss.CS_MAGIC + bytes(0xfc)
CS = CS[0][:0x704] + struct.pack('<I', len(CS[1])) + CS[0][0x708:], CS[1]
STAGES = (fz.VS, fz.PS, CS)
FILE = archive([pack(fz.glslc([s]) + bytes(2)) for s in STAGES])


class Sharc(unittest.TestCase):
    def scan(self, d, rel='shared/shader_switch.sharc'):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'a.sharc'; p.write_bytes(d)
            return ss.scan_file((str(p), rel))

    def test_members_and_labels(self):
        _, keys, pairs, extra = self.scan(FILE)
        self.assertEqual({k: v[:2] for k, v in keys.items()}, {ss.skey(*s): (f'/shared/shader_switch.sharc#{i}#GLSLC@0x0', st) for i, (s, st) in enumerate(zip(STAGES, ('vs', 'ps', 'cs')))})
        self.assertEqual((pairs, extra), (set(), {}))

    def test_the_labels_have_the_form_of_the_profile(self):
        with open(REPO / 'dm/games/0100D440269E8000/shader_map.tsv', encoding='utf-8') as f: got = [c[4] for c in (ln.rstrip('\n').split('\t') for ln in f) if len(c) > 4 and c[0].endswith('.bin')]
        self.assertEqual(len(got), 2209)
        for s in got: self.assertRegex(s, r'^/shared/shader_switch\.sharc#\d+#GLSLC@0x0$')

    def test_truncated_files(self):
        first = HEAD + 24 + 32 * 3 + 20; n = struct.unpack_from('<I', FILE, HEAD + 24)[0]; end = first + len(META) + n
        for at, why in ((0x2b, 'truncated SHARC header'), (first - 1, 'SHARC entry tables'), (first + len(META) - 1, 'SHARC metadata 0'), (end - 1, 'SHARC compressed member'),
                        (end + len(SIDE) - 1, 'SHARC property or side records'), (end + len(SIDE) + 1, 'SHARC name header'), (end + len(SIDE) + len(NAME) - 1, 'SHARC name runs past')):
            with self.subTest(why), self.assertRaisesRegex(SystemExit, why): list(ssr_sharc.sharc(ss, io.BytesIO(FILE[:at]), at, '/a'))

    def test_counts_out_of_range(self):
        for at, why in ((0x14, 'entry tables'), (0x18, 'entry tables'), (0x1c, 'entry tables'), (0x10, 'entry tables'), (HEAD + 24, 'stored bytes'), (HEAD + 24 + 28, 'SHARC name')):
            d = bytearray(FILE); struct.pack_into('<I', d, at, 0xffffffff)
            with self.subTest(at=at): self.assertRegex(self.scan(bytes(d))[3][1], why)

    def test_damaged_members(self):
        glslc = fz.glslc([fz.VS])
        for what, m, why in (('short', bytes(4), 'short SHARC LZMA'), ('cut', pack(glslc)[:-8], 'incomplete SHARC GLSLC'), ('no output', pack(b'text' * 90), 'incomplete SHARC GLSLC'),
                             ('properties', b'\xff' + pack(glslc)[1:], 'properties'), ('no shader', pack(glslc[:0x4c] + bytes(len(glslc) - 0x4c)), 'no GLSLC output')):
            with self.subTest(what): self.assertRegex(self.scan(archive([m]))[3][1], why)
        with mock.patch.object(ssr_sharc, 'MAX_MEMBER', 0x700): self.assertIn('more than 1,792 bytes', self.scan(archive([pack(glslc)]))[3][1])

    def test_another_version_is_read_as_before(self):
        self.assertEqual(self.scan(archive([], version=9)), ('shared/shader_switch.sharc', {}, set(), {}))


if __name__ == '__main__': unittest.main()
