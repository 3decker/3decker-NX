"""shader_split: METAL GEAR SOLID 4's VPAK archives (ssr_vpak): code areas directly followed by their control sections at any offset, looked through in pieces; and the split that stopped
because Big Ant's reader took the archive (report #3940). Synthetic bytes only. The layout's cases after nxnative's test_split_vpak.py (MIT)."""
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
import ssr_vpak

HEAD = b'VPAK\x03\x00\x01\x00'
REL = 'common/shaders/vfp_Switch.1.pak'


def record(stage, size=0x100, fill=0):
    """(control section, code area) of a graphics program; stage: the SPH's (1 vertex, 5 pixel)"""
    code, ctl = bytearray([fill]) * size, bytearray(0x880)
    code[:4], ctl[:4] = ss.GFX_MAGIC, ss.CTL_MAGIC
    struct.pack_into('<I', code, 0x30, stage << 10 | 0x61)
    struct.pack_into('<I', ctl, 0x20, len(ctl)); struct.pack_into('<I', ctl, 0x704, size)
    return bytes(ctl), bytes(code)


VS, PS = record(1, 0x180, 1), record(5, 0x200, 2)


def old_failure():
    """An archive where Big Ant's reader finds, by value, a record of its own ({a code area's offset from the first one, a control section's}) that names a code area shorter than it says"""
    d = bytearray(HEAD + bytes(8))
    d += VS[1] + VS[0]   # aligned by chance: Big Ant's first code area
    d += b'x' + PS[1] + PS[0]   # not aligned: its code header is not one that reader sees
    ctl, code = record(1, 0x1000, 3)
    d += code; d += bytes(-len(d) % 4)   # a control section whose own code area is not right before it
    struct.pack_into('<II', d, 8, 0, len(d) - 12); d += ctl
    return bytes(d)


class Vpak(unittest.TestCase):
    def scan(self, d, rel=REL, **patch):
        with tempfile.TemporaryDirectory() as t, contextlib.redirect_stdout(io.StringIO()) as log, mock.patch.multiple(ssr_vpak, **patch) if patch else contextlib.nullcontext():
            p = Path(t) / 'a.pak'; p.write_bytes(d)
            return ss.scan_file((str(p), rel)), log.getvalue()

    def found(self, d, **patch):
        (rel, keys, pairs, extra), log = self.scan(d, **patch)
        self.assertEqual((rel, pairs, extra), (REL, set(), {}))
        return {v[0]: (v[1], bytes(v[2]), bytes(v[3])) for v in keys.values()}, log

    def test_unaligned_records_each_key_once(self):
        d = HEAD + b'shaders/nx/ab.vfp\0'
        a = len(d); d += VS[1] + VS[0] + b'xyz'
        b = len(d); d += PS[1] + PS[0] + b'!' + VS[1] + VS[0]
        self.assertTrue(a % 4 and b % 4)
        got, log = self.found(d)
        self.assertEqual(got, {f'/{REL}#VPAK@{a:#x}': ('vs', *VS), f'/{REL}#VPAK@{b:#x}': ('ps', *PS)}); self.assertEqual(log, '')

    def test_any_piece_length_finds_the_same(self):
        d = HEAD + b'pad' + VS[1] + VS[0] + b'xyz' + PS[1] + PS[0] + bytes(5)
        want, _ = self.found(d); self.assertEqual(len(want), 2)
        for n in (1, 3, 4, 5, 7, 64, 0x17f, 0x880, 0x1001):
            with self.subTest(n): self.assertEqual(self.found(d, PIECE=n)[0], want)

    def test_compute_code_with_its_header(self):
        ctl, code = record(1); code = ss.CS_MAGIC + code[4:]
        self.assertEqual([v[0] for v in self.found(HEAD + b'x' + code + ctl)[0].values()], ['cs'])

    def test_damaged_records_are_not_taken(self):
        ctl, code = VS
        wrong = bytearray(ctl); struct.pack_into('<I', wrong, 0x704, len(code) - 4)
        huge = bytearray(ctl); struct.pack_into('<I', huge, 0x704, 0xffffffff)
        for name, d in {'cut': code + ctl[:-1], 'cut early': code + ctl[:0x100], 'another length': code + bytes(wrong), 'past the start': code + bytes(huge), 'magics alone': ss.CTL_MAGIC * 9}.items():
            with self.subTest(name): self.assertEqual(self.found(HEAD + d), ({}, ''))

    def test_a_stray_control_magic_does_not_hide_the_next_record(self):
        self.assertEqual(len(self.found(HEAD + ss.CTL_MAGIC + bytes(0x900) + VS[1] + VS[0])[0]), 1)

    def test_a_record_that_cannot_be_packed_is_left_out_and_said(self):
        ctl, code = record(1, 0x200); code = code[:0x100] + ss.CTL_MAGIC + code[0x104:]
        got, log = self.found(HEAD + code + ctl + PS[1] + PS[0])
        self.assertEqual([v[0] for v in got.values()], ['ps']); self.assertIn('1 VPAK record(s), the first at 0x8: the control magic appears in the code area', log)

    def test_big_ants_reader_took_the_archive_and_the_split_stopped(self):
        d = old_failure()
        with contextlib.redirect_stdout(io.StringIO()): wrong = ss.bigant_shaders(d, 'x')
        self.assertTrue(any('control magic appears in the code area' in (ss.record_problem(c, k) or '') for _, _, c, k in wrong))
        with mock.patch.object(ss, 'bigant_shaders', side_effect=AssertionError('a VPAK archive went to it')):
            got, _ = self.found(d)
            self.found(HEAD + bytes(64))   # without a shader neither
        self.assertEqual(sorted(v[0] for v in got.values()), ['ps', 'vs'])
        self.assertTrue(all(ss.record_problem(c, k) is None for _, c, k in got.values()))

    def test_another_version_goes_on_as_before(self):
        with mock.patch.object(ssr_vpak, 'scan', side_effect=AssertionError): self.scan(b'VPAK\x04\x00\x01\x00' + VS[1] + VS[0])
        self.assertFalse(any(b'VPAK\x04\x00\x01\x00'.startswith(b) for _, b in ssr_vpak.MAGICS))

    def test_no_pair_is_made_up(self):
        """The profile's tables pair main's vertex shaders only; a single-stage tag would add the archives' and the tables would never be the profile's"""
        self.assertNotIn('#VPAK@', ss.SINGLE_STAGE)


if __name__ == '__main__': unittest.main()
