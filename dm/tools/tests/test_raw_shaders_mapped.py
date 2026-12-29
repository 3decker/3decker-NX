"""3DECKER-NX: shader_split.raw_shaders and the compute programs of LEGO Star Wars: The Skywalker Saga's main: {control section, code area} records back to back, the code areas
without a header, nothing pointing at them. The end of the record before passes the length check as well as the real code area, so the control section was left out, or taken with
the wrong code; the key the profile's shader_map.tsv has says which it is (raw_mapped). Synthetic bytes only."""
import contextlib
import io
import struct
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from test_split_gzip import ss

NCTL = 0x850


def control(n, tag, nctl=NCTL):
    c = bytearray(nctl)
    c[:4] = ss.CTL_MAGIC
    struct.pack_into('<I', c, 0x20, nctl)
    struct.pack_into('<I', c, 0x704, n)
    struct.pack_into('<3I', c, 0x748, 8, 8, 1)   # the thread group: a compute program
    c[0x730] = tag
    return bytes(c)


def records(sizes, nctl=NCTL):
    """→ (module image, [(offset, control section, code area)]): back to back from 0x1000 on"""
    d, out = bytearray(0x1000), []
    for i, n in enumerate(sizes):
        ctl, code = control(n, i + 1, nctl), bytes([0x10 + i]) * n
        out.append((len(d), ctl, code)); d += ctl + code
    return bytes(d) + bytes(0x1000), out


class Mapped(unittest.TestCase):
    def shaders(self, d, keys=None, source='main#RAW@0x1000'):
        """raw_shaders with a profile whose map has these keys (None: a profile without a map)"""
        log = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(log):
            p = Path(tmp) / 'shader_map.tsv'
            if keys is not None:
                p.write_text('# kind: test\npackage\tindex\tstage\tdm_ctl_sha16\tsource\n' + ''.join(f'cs_main.bin\t{i}\tcompute\t{k}\t{source}\n' for i, k in enumerate(keys)), encoding='utf-8')
            with mock.patch.object(ss.GAME, 'table', return_value=str(p)): out = ss.raw_shaders(d, 'main')
        return out, log.getvalue()

    def test_both_neighbours_pass_and_the_map_decides(self):
        d, recs = records([0x400, 0x400, 0x300])   # each code area no longer than the one before it
        keys = [ss.skey(ctl, code) for _, ctl, code in recs]
        out, log = self.shaders(d, keys)
        self.assertEqual(out, [(f'main#RAW@{c:#x}', 'cs', ctl, code) for c, ctl, code in recs])
        self.assertNotIn('[RED]', log)

    def test_before_the_map_was_asked_they_were_left_out(self):
        d, recs = records([0x400, 0x400, 0x300])
        out, log = self.shaders(d, ['0' * 16])   # the map does not know them: as before, nothing is guessed
        for c, ctl, code in recs[1:]:
            self.assertNotIn(f'main#RAW@{c:#x}', [o[0] for o in out])
            self.assertIn(f'control section @{c:#x}: no code area', log)

    def test_a_wrong_neighbour_that_passes_alone_is_replaced(self):
        d, recs = records([0x404, 0x400, 0x400], nctl=0x854)   # the code areas start off a 16-byte boundary: the aligned place runs into the next control section
        c, ctl, code = recs[1]
        self.assertTrue(c + len(ctl) & 15)
        wrong = {o[0]: o[3] for o in self.shaders(d, ['0' * 16])[0]}
        self.assertNotEqual(wrong[f'main#RAW@{c:#x}'], code)
        right = {o[0]: o[3] for o in self.shaders(d, [ss.skey(ctl, code)])[0]}
        self.assertEqual(right[f'main#RAW@{c:#x}'], code)

    def test_only_keys_of_the_games_code_or_a_capture_count(self):
        d, recs = records([0x400, 0x400])
        c, ctl, code = recs[1]
        for source, taken in (('/GAME.DAT/a.nnx_shaders#RAW@0x10', False), ('/nvn_shdump/x', True), ('main#RAW@0x9', True)):
            with self.subTest(source=source):
                out, _ = self.shaders(d, [ss.skey(ctl, code)], source)
                self.assertEqual(f'main#RAW@{c:#x}' in [o[0] for o in out], taken)

    def test_a_profile_without_a_map_is_as_before(self):
        d, recs = records([0x400, 0x400])
        self.assertEqual(self.shaders(d)[0], self.shaders(d, ['0' * 16])[0])


if __name__ == '__main__':
    unittest.main()
