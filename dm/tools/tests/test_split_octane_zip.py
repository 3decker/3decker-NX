"""Cars 3: Driven to Win's shaders.zip ('PK\\xff\\xff' index before an ordinary zip) reaches the split, its other archives are left out, and a broken one stops it."""
import io
import os
import struct
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'dm/gfx/tools'))
_had = os.environ.get('DM_GAME'); os.environ['DM_GAME'] = '01008D1001512000'   # shader_split loads a profile at import; other tests expect no default game
import shader_split as ss
import shader_readers
if _had is None: del os.environ['DM_GAME']
else: os.environ['DM_GAME'] = _had


def shader(stage, nctl, ncode=0x200):
    ctl = bytearray(nctl); code = bytearray(ncode)
    struct.pack_into('<I', ctl, 0, 0x98761234); struct.pack_into('<I', ctl, 0x20, nctl); struct.pack_into('<I', ctl, 0x704, ncode)
    if stage == 'cs': struct.pack_into('<3I', ctl, 0x748, 64, 1, 1); code[:4] = b'\xf0\x07\x20\xe2'
    else: struct.pack_into('<I', code, 0, 0x12345678); struct.pack_into('<I', code, 0x30, {'vs': 1, 'ps': 5}[stage] << 10 | 0x61)
    return struct.pack('<Q', nctl) + bytes(ctl) + bytes(code)


def archive(path, members):
    b = io.BytesIO()
    with zipfile.ZipFile(b, 'w', zipfile.ZIP_DEFLATED) as z:
        for n, d in members.items(): z.writestr(n, d)
    path.write_bytes(b'PK\xff\xff' + struct.pack('<I', len(members)) + bytes(8 * len(members)) + b.getvalue())


class T(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.d = Path(t.name)

    def split(self, files):
        jobs, claimed = ss.zip_jobs([(str(self.d / r), r) for r in files]); out = []
        for path, rel, tag in jobs:
            r = ss.scan_file_in((path, rel, tag))
            out += [(k[0] if isinstance(k, tuple) else k) for k in r[1]]
        return claimed, jobs, out

    def test_shaders_of_both_control_lengths(self):
        sh = {'a.vp': shader('vs', 0x7d1), 'b.fp': shader('ps', 0x838), 'c.cp': shader('cs', 0x838)}
        archive(self.d / 'shaders.zip', {'shaderPrograms.list': b'a.vp\0b.fp\0c.cp\0', 'v.vtxf': b'return {}', **sh})
        archive(self.d / 'car.zip', {'body.tbody': bytes(128)})
        claimed, jobs, _ = self.split(['shaders.zip', 'car.zip'])
        self.assertEqual(claimed, {str(self.d / 'shaders.zip'), str(self.d / 'car.zip')})
        self.assertEqual({n for _, _, (_, ns) in jobs for n in ns}, set(sh))
        found = []
        for p, r, tag in jobs: shader_readers.ssr_octane_zip.scan(ss, p, r, b'', (p, r, tag), found, None)
        self.assertEqual({(f[0], f[1], len(f[2])) for f in found}, {('/shaders.zip/a.vp#LENCTL', 'vs', 0x7d1), ('/shaders.zip/b.fp#LENCTL', 'ps', 0x838), ('/shaders.zip/c.cp#LENCTL', 'cs', 0x838)})

    def test_the_files_own_reader_takes_the_job(self):
        archive(self.d / 'shaders.zip', {'a.vp': shader('vs', 0x838)})
        _, _, keys = self.split(['shaders.zip'])
        self.assertEqual(len(keys), 1)

    def test_a_listed_shader_that_is_missing_stops(self):
        archive(self.d / 'shaders.zip', {'shaderPrograms.list': b'x.vp\0', 'o.txt': b'hi'})
        with self.assertRaises(SystemExit): ss.zip_jobs([(str(self.d / 'shaders.zip'), 'shaders.zip')])

    def test_an_unreadable_archive_is_left_to_the_whole_file_scan(self):
        (self.d / 'car.zip').write_bytes(b'PK\xff\xff' + bytes(64)); archive(self.d / 'shaders.zip', {'a.vp': shader('vs', 0x838)})
        jobs, claimed = ss.zip_jobs([(str(self.d / r), r) for r in ('car.zip', 'shaders.zip')])
        self.assertEqual(claimed, {str(self.d / 'shaders.zip')}); self.assertEqual(len(jobs), 1)
        ss.scan_file_in((str(self.d / 'car.zip'), 'car.zip'))   # no stop either

    def test_a_cut_shader_stops(self):
        archive(self.d / 'shaders.zip', {'a.vp': shader('vs', 0x838)[:0x600]})
        with self.assertRaises(SystemExit): self.split(['shaders.zip'])


if __name__ == '__main__': unittest.main()
