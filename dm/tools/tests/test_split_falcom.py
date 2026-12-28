"""The shader split's reader of PH3's deduplicated .pka archives and the Falcom .pkg packages beside them (ssr_falcom.py, Trails into Reverie). Synthetic bytes only.
3DECKER-NX: the archive layout and the cases after seedds/nxnative f1cc3fd's test_split_falcom.py (seedds, MIT)."""
import contextlib
import hashlib
import io
import os
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import lz4.block

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'dm/tools'))
sys.path.insert(0, str(REPO / 'dm/tools/fuzz'))
import fuzz_shader_split as fz  # noqa: E402

ss = fz.ss
import ssr_falcom  # noqa: E402
ZSTD = ss.zstd_mod()


def stage(original, byte):
    ctl, code = original
    return ctl, code[:0x80] + bytes([byte, 0, 0, 0, 0, 0, 0, byte]) * 8


def ryhp(stages):
    return b'RYHP' + bytes(0x3c) + b''.join(fz.glslc([s]) for s in stages)


def pack(raw, flags):
    return raw if flags == 0 else lz4.block.compress(raw, store_size=False) if flags == 1 else ZSTD.compress(raw)


def pkg(entries):
    at, table, data = 8 + 0x50 * len(entries), b'', b''
    for name, raw, flags in entries:
        z = pack(raw, flags)
        table += name.encode().ljust(0x40, b'\0') + struct.pack('<4I', len(raw), len(z), at + len(data), flags)
        data += z
    return struct.pack('<II', 0, len(entries)) + table + data


def pka(packages, blobs):
    out = ssr_falcom.PKA + struct.pack('<I', len(packages))
    for name, entries in packages:
        out += name.encode().ljust(32, b'\0') + struct.pack('<I', len(entries))
        for n, raw in entries: out += n.encode().ljust(64, b'\0') + hashlib.sha256(raw).digest()
    out += struct.pack('<I', len(blobs))
    start, table, data = len(out) + 52 * len(blobs), b'', b''
    for raw, flags, stored in blobs:
        z = pack(raw, flags) if stored is None else stored
        table += hashlib.sha256(raw).digest() + struct.pack('<QIII', start + len(data), len(z), len(raw), flags)
        data += z
    return out + table + data


class Falcom(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.tmp = Path(t.name)

    def jobs(self, **files):
        listed = []
        for n, b in files.items():
            rel = n.replace('_', '.'); (self.tmp / rel).write_bytes(b); listed.append((str(self.tmp / rel), rel))
        return ssr_falcom.jobs(ss._SS, listed)

    def test_the_split_reads_both_forms(self):
        vs, ps, ps2 = stage(fz.VS, 1), stage(fz.PS, 2), stage(fz.PS, 3)
        fx, fx2, tex = ryhp([vs, ps]), ryhp([ps2]), bytes(0x100)
        romfs = self.tmp / 'romfs'; (romfs / 'nx').mkdir(parents=True)
        (romfs / 'nx/assets.pka').write_bytes(pka([('A.pkg', [('t.dds.phyre', tex), ('a.fx.phyre', fx)]), ('B.pkg', [('a.fx.phyre', fx)])],
                                                  [(tex, 0x10, b'never read'), (fx, 0x10, None)]))
        (romfs / 'nx/loose.pkg').write_bytes(pkg([('b.fx.phyre', fx2, 1)]))
        main = self.tmp / 'main'; main.write_bytes(b'NSO0' + bytes(0xfc))
        out = [str(self.tmp / n) for n in ('pkg', 'map.tsv', 'facts.tsv', 'pairs.tsv', 'pso.tsv')]
        env = {k: v for k, v in os.environ.items() if not k.startswith('DM_SPLIT')}
        r = subprocess.run([sys.executable, str(REPO / 'dm/gfx/tools/shader_split.py'), str(romfs), str(main), *out], env=dict(env, J='2', DM_GAME='01008CB0156BC000'), capture_output=True, text=True, encoding='utf-8', errors='replace')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr); self.assertNotIn('[RED]', r.stdout)
        got = {c[3]: c[4] for c in (ln.split('\t') for ln in Path(out[1]).read_text(encoding='utf-8').splitlines()) if c[0].endswith('.bin')}
        self.assertEqual(set(got), {ss.skey(*vs), ss.skey(*ps), ss.skey(*ps2)})
        self.assertTrue(got[ss.skey(*vs)].startswith('/nx/assets.pka/A.pkg/a.fx.phyre#GLSLC@'), got)
        self.assertTrue(got[ss.skey(*ps2)].startswith('/nx/loose.pkg/b.fx.phyre#GLSLC@'), got)

    def test_loose_packages_only_beside_an_archive(self):
        self.assertEqual(self.jobs(a_pkg=pkg([('b.fx.phyre', ryhp([fz.VS]), 0)])), ([], set()))

    def test_a_file_of_another_kind_goes_on(self):
        good = pka([('A.pkg', [('a.fx.phyre', b'1234')])], [(b'1234', 0, None)])
        jobs, taken = self.jobs(a_pka=good, b_pkg=bytes(8) + b'x' * 0x100, c_pka=b'another')
        self.assertEqual({Path(p).name for p in taken}, {'a.pka'}); self.assertEqual(len(jobs), 1)

    def test_damage_is_named_and_does_not_stop_the_split(self):
        good = pka([('A.pkg', [('a.fx.phyre', b'1234')])], [(b'1234', 0, None)])
        cut = bytearray(good); struct.pack_into('<Q', cut, len(good) - 4 - 20, len(good) + 0x100)
        many = ssr_falcom.PKA + struct.pack('<I', 0xffffffff) + bytes(64)
        for what, data, why in (('offset', bytes(cut), 'outside the archive'), ('count', many, 'past the end'),
                                ('lz4', pka([('A.pkg', [('a.fx.phyre', bytes(9000))])], [(bytes(9000), 1, b'\xff')]), 'LZ4')):
            with self.subTest(what), contextlib.redirect_stdout(io.StringIO()):
                jobs, _ = self.jobs(bad_pka=data)
                _, keys, _, extra = ss.scan_file(jobs[0])
                self.assertEqual((keys, extra[0]), ({}, 'unreadable')); self.assertIn(why, extra[1])


if __name__ == '__main__':
    unittest.main()
