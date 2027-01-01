"""3DECKER-NX: an Unreal add-on whose pak names no shader, with the shaders inline in the cooked packages of the IoStore container beside it (DRAGON QUEST X Offline's Version 2 add-on). The split
passed its folder over; with game.tsv's ue_addon_containers it reads the container, and for every other game, and without the add-on, it reads what it read. Synthetic files, no game files."""
import struct
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import test_split_ue_glslc as ue   # its synthetic paks and shader records
ss, fz, uepak = ue.ss, ue.fz, ue.uepak
REPO = Path(__file__).resolve().parents[3]
DQX, BASE, ADDON = '0100E2E0152E4000', 'Holiday/Content/Paks/pakchunk0-Switch.pak', 'aoc/1/Holiday/Content/Paks/pakchunk2-Switch.pak'


def empty_pak(path):
    """A version 11 pak that names no file"""
    index = ue.fstr('../../../') + struct.pack('<iQ', 0, 0)
    path.write_bytes(index + bytes(21) + struct.pack('<IIQQ', uepak.PAK_MAGIC, 11, 0, len(index)) + bytes(20 + 5 * 32))


def container(path, packages, kind=uepak.IO_EXPORT_BUNDLE_427):
    """A version 2 container without compression: one block for each package"""
    size = 1 << 20; ids = ranges = blocks = b''; data = b''
    for i, d in enumerate(packages):
        ids += struct.pack('<QHBB', i + 1, 0, 0, kind); ranges += (i * size).to_bytes(5, 'big') + len(d).to_bytes(5, 'big')
        blocks += len(data).to_bytes(5, 'little') + len(d).to_bytes(3, 'little') * 2 + b'\0'; data += d
    head = bytearray(144); head[:16] = uepak.TOC_MAGIC; head[16] = 2
    struct.pack_into('<9I', head, 20, 144, len(packages), len(packages), 12, 0, 32, size, 0, 1)
    path.write_bytes(bytes(head) + ids + ranges + blocks); path.with_suffix('.ucas').write_bytes(data)


class AddonContainers(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.root = Path(self.tmp.name)
        for r in (BASE, ADDON): (self.root / r).parent.mkdir(parents=True)
        ue.pak(self.root / BASE, {'Holiday/Content/M_Own.uexp': ue.inline((ue.lslg('vs', *fz.VS), True))})
        empty_pak(self.root / ADDON); container((self.root / ADDON).with_suffix('.utoc'), [ue.inline((ue.lslg('ps', *fz.PS), True)), b'no shader'])
        (self.root / 'shader_map.tsv').write_text(f'vs_game.bin\t0\tvs\t{"0" * 16}\t/{BASE}#Holiday/Content/M_Own.uexp\n', encoding='utf-8')

    def tearDown(self): self.tmp.cleanup()

    def files(self, *tops): return [(str(p), p.relative_to(self.root).as_posix()) for t in tops for p in sorted((self.root / t).rglob('*')) if p.is_file()]

    def game(self, row): return SimpleNamespace(id=DQX, get=lambda k, default=None: row if k == 'ue_addon_containers' else default, table=lambda n: str(self.root / n), words=lambda k, default='': [])

    def read(self, jobs):
        got = []
        with mock.patch.object(ss, '_PAKS', {}) as paks:
            for p, r, (tag, items) in jobs:
                out = []; self.assertIsNone((ss.ue_io_shaders if tag == ss.UE_IO else ss.ue_legacy_shaders)(p, r, items, out)); got += [(r, st) for _, st, _, _ in out]
            for x in paks.values():
                if isinstance(x, tuple): [f.close() for f in x[0].files.values()]
                else: x.f.close()
        return got

    def test_only_with_the_row(self):
        files = self.files('Holiday', 'aoc')
        with mock.patch.object(ss, 'GAME', self.game('')): before, took = ss.ue_legacy_jobs(files)
        self.assertEqual(self.read(before), [(BASE, 'vs')], 'the add-on was passed over'); self.assertEqual(took, {str(self.root / BASE)})
        with mock.patch.object(ss, 'GAME', self.game('1')): jobs, took = ss.ue_legacy_jobs(files)
        utoc = ADDON.replace('.pak', '.utoc')
        self.assertEqual(self.read(jobs), [(BASE, 'vs'), (utoc, 'ps')])
        self.assertEqual(took, {str(self.root / BASE), str(self.root / utoc), str((self.root / utoc).with_suffix('.ucas'))}, 'nor read again as plain files')

    def test_without_the_addon_nothing_changes(self):
        files, got = self.files('Holiday'), []
        for row in ('', '1'):
            with mock.patch.object(ss, 'GAME', self.game(row)): got.append(ss.ue_legacy_jobs(files))
        self.assertEqual(got[0], got[1])

    def test_the_phones_scan_of_the_addons_alone(self):
        """addon_jobs: the add-ons' files apart from the game's, for a profile whose map names none of them"""
        with mock.patch.object(ss, 'GAME', self.game('1')), mock.patch.dict('os.environ', DM_SPLIT_ADDONS='1'): big, _ = ss.addon_jobs(self.files('aoc'), (), (), False)
        self.assertEqual(self.read(big), [(ADDON.replace('.pak', '.utoc'), 'ps')])

    def test_a_folder_without_packages_stays_passed_over(self):
        container((self.root / ADDON).with_suffix('.utoc'), [b'bulk data'], kind=3)
        with mock.patch.object(ss, 'GAME', self.game('1')): self.assertEqual(ss.ue_legacy_jobs(self.files('aoc')), ([], set()))

    def test_the_profile(self):
        text = (REPO / f'dm/games/{DQX}/game.tsv').read_text(encoding='utf-8')
        self.assertIn('\nue_addon_containers\t1\n', text); self.assertIn('\nremake_before\t2.1.7+1\n', text)


if __name__ == '__main__':
    unittest.main()
