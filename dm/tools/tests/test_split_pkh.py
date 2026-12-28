"""3DECKER-NX: Shift / Marvelous' .pkh / .pk archives with KPKy containers of BNSH files (GOD EATER 3), after Polar's reader (MIT) and nxnative's test_split_shift.py (MIT). Synthetic
bytes only: the labels are the ones the profile's shader_map.tsv has."""
import contextlib
import io
import struct
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest import mock

from test_split_gzip import REPO, fz, ss
import ssr_pkh


def bnsh(slot, stage):
    """A BNSH file of one variation with one stage, in its program's slot (0 vertex, 4 pixel)"""
    ctl, code = stage
    d = bytearray(0x300); d[:8] = b'BNSH\0\0\0\0'; d[0x60:0x64] = b'grsc'
    struct.pack_into('<IQ', d, 0x7c, 1, 0x100); struct.pack_into('<Q', d, 0x110, 0x140); struct.pack_into('<Q', d, 0x148 + 8 * slot, 0x200)
    struct.pack_into('<QQII', d, 0x208, len(d), len(d) + len(ctl), len(code), len(ctl)); d += ctl + code
    struct.pack_into('<I', d, 0x1c, len(d))
    return bytes(d)


def other(stage, n): ctl, code = stage; return ctl, code[:-8] + struct.pack('<Q', n)


def kpky(files):
    head = 12 + 8 * len(files); offs = [head + sum(map(len, files[:i])) for i in range(len(files))]
    return struct.pack(f'<4sII{2 * len(files)}I', b'KPKy', len(files), 0, *offs, *map(len, files)) + b''.join(files)


def archive(entries):
    """[(hash, bytes, compressed)] → (.pkh, .pk)"""
    idx, pk = b'PKH\0' + struct.pack('>I', len(entries)), b''
    for h, d, packed in entries:
        z = zlib.compress(d) if packed else d
        idx += struct.pack('>IIQII', h, 0, len(pk), len(d), len(z) if packed else 0); pk += z
    return idx, pk


VS, PS = bnsh(0, fz.VS), bnsh(4, fz.PS)
ENTRIES = [(0x00eba06a, kpky([VS, PS, bnsh(0, other(fz.VS, 1)), bnsh(4, other(fz.PS, 1))]), True), (2, b'BNTX' + VS, True), (3, bnsh(4, other(fz.PS, 2)), False),
           (4, b'\xff' * 0x80, False), (5, b'', False)]


class Pkh(unittest.TestCase):
    def run_split(self, idx, pk, extra=(), parts=64):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()) as log:
            files = []
            for name, d in (('a.pfs', b'names'), ('a.pk', pk), ('a.pkh', idx), *extra): (Path(tmp) / name).write_bytes(d); files.append((str(Path(tmp) / name), 'pack/' + name))
            jobs, taken = ssr_pkh.jobs(ss, files, parts)
            self.assertLessEqual({Path(p).name for p in taken}, {'a.pk'})
            return jobs, [ss.scan_file(j) for j in jobs], log.getvalue()

    def test_pairs_and_labels(self):
        jobs, res, log = self.run_split(*archive(ENTRIES))
        self.assertEqual(log, '')
        rows = {k: v[0] for _, keys, _, _ in res for k, v in keys.items()}
        self.assertEqual(sorted(rows.values()), ['/pack/a.pk#00000003#BNSH@0x0#var0'] + ['/pack/a.pk#00eba06a#KPKy#var0'] * 2 + ['/pack/a.pk#00eba06a#KPKy#var1'] * 2)
        self.assertEqual(set().union(*(p for _, _, p, _ in res)), {(ss.skey(*fz.VS), ss.skey(*fz.PS)), (ss.skey(*other(fz.VS, 1)), ss.skey(*other(fz.PS, 1)))})
        self.assertGreater(len(jobs), 1)
        one = self.run_split(*archive(ENTRIES), parts=1)[1]
        self.assertEqual(len(one), 1); self.assertEqual({k: v[0] for k, v in one[0][1].items()}, rows)

    def test_the_labels_have_the_form_of_the_profile(self):
        with open(REPO / 'dm/games/01001C700873E000/shader_map.tsv', encoding='utf-8') as f: got = [ln.rstrip('\n').split('\t')[4] for ln in f if '#KPKy' in ln]
        self.assertEqual(len(got), 812)
        for s in got: self.assertRegex(s, r'^/resource/target/nx/pack/mount/retail/archive\w+\.pk#[0-9a-f]{8}#KPKy#var\d+$')

    def test_blocks_that_are_no_pair_keep_their_own_label(self):
        found = ssr_pkh.kpky(ss, kpky([PS, VS, VS]), '/a')
        self.assertEqual([s[0] for s in found], [f'/a#KPKy#0#BNSH@{12 + 24:#x}#var0', f'/a#KPKy#1#BNSH@{12 + 24 + len(PS):#x}#var0', f'/a#KPKy#2#BNSH@{12 + 24 + len(PS) + len(VS):#x}#var0'])
        self.assertEqual(ss.var_pairs(found), set())

    def test_only_shader_entries_are_decoded(self):
        idx, pk = archive([(1, bytes(1 << 20), True), (2, kpky([VS, PS]), True)])
        with mock.patch.object(ssr_pkh, 'kpky', wraps=ssr_pkh.kpky) as k: self.run_split(idx, pk)
        self.assertEqual(k.call_count, 1)

    def test_a_damaged_entry_is_said_and_the_others_are_kept(self):
        idx, pk = archive([(1, kpky([VS, PS]), True), (2, kpky([VS, bnsh(4, other(fz.PS, 3))]), True)])
        bad = bytearray(idx); struct.pack_into('>I', bad, 8 + 16, struct.unpack_from('>I', idx, 8 + 16)[0] - 1)   # the first entry's length: one less than it decodes to
        _, res, log = self.run_split(bytes(bad), pk)
        self.assertEqual({v[0] for _, keys, _, _ in res for v in keys.values()}, {'/pack/a.pk#00000002#KPKy#var0'})
        self.assertRegex(log, r'\[RED\] /pack/a\.pk#00000001: .*left out')

    def test_a_damaged_index_is_unreadable(self):
        idx, pk = archive(ENTRIES)
        for what, bad in (('count', idx[:4] + b'\xff' * 4 + idx[8:]), ('cut', idx[:-1]), ('range', idx[:16] + b'\xff' * 8 + idx[24:]), ('short', b'PKH\0')):
            with self.subTest(what):
                jobs, res, log = self.run_split(bad, pk)
                self.assertEqual(len(jobs), 1); self.assertEqual(res[0][3][0], 'unreadable'); self.assertIn('[RED]', log)

    def test_another_pk_is_not_taken(self):
        for idx in (b'other index', b''): self.assertEqual(self.run_split(idx, b'data')[0], [])
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'alone.pk'; p.write_bytes(b'data'); self.assertEqual(ssr_pkh.jobs(ss, [(str(p), 'alone.pk')]), ([], set()))

    def test_scan_jobs_plans_them_in_a_targeted_scan_too(self):
        idx, pk = archive(ENTRIES)
        with tempfile.TemporaryDirectory() as tmp:
            files = []
            for name, d in (('a.pk', pk), ('a.pkh', idx)): (Path(tmp) / name).write_bytes(d); files.append((str(Path(tmp) / name), name))
            for want in (None, {'a.pk'}):
                big, rest = ss.scan_jobs(files, want)
                self.assertTrue(big); self.assertEqual({(j[1], j[2][0]) for j in big}, {('a.pk', ssr_pkh.JOB)}); self.assertNotIn('a.pk', {f[1] for f in rest})


if __name__ == '__main__': unittest.main()
