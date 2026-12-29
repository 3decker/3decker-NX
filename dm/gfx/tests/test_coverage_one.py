"""3DECKER-NX: shader_coverage_one (Plants vs. Zombies: Battle for Neighborville): the read of the coverage mask as a constant in one title's shader package, under the shader's own key.
DMSH_TEST_XLATE (the translator, dmsh_xlate or dmsh_xlate.dll) also runs both forms through it"""
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'dm/gfx/tools'))
os.environ.setdefault('DM_GAME', '010015100B514000')
import shader_split as ss  # noqa: E402

PT, RZ = 7, 0xff
SPH = struct.pack('<20I', 5 << 10 | 2, *([0] * 17), 1, 0)   # a pixel shader's header: R0 to the first colour component
EXIT = 0xe30000000007000f
def pixld(rd, mode=1, pred=PT): return 0xefe8000000000000 | PT << 45 | mode << 31 | pred << 16 | RZ << 8 | rd
def code(*ins):
    body = b''
    for k in range(0, len(ins), 3): body += struct.pack('<4Q', 0x001ffc00ffe007f0, *(tuple(ins[k:k + 3]) + (EXIT,) * 3)[:3])
    return ss.GFX_MAGIC + bytes(0x2c) + SPH + body
def control(c): return ss.CTL_MAGIC + bytes(0x1c) + struct.pack('<I', 0x880) + bytes(0x704 - 0x24) + struct.pack('<I', len(c)) + bytes(0x880 - 0x708)
def words(c): return struct.unpack_from(f'<{(len(c) - 0x80) // 8}Q', c, 0x80)


class CoverageOne(unittest.TestCase):
    def test_only_the_reads_of_the_mask_change(self):
        c = code(pixld(0), pixld(3, 5), 0x5c98078000370002, pixld(12), EXIT)   # the mask, the sample index, a move, the mask again
        new, done, left = ss.covered_code('ps', c)
        self.assertEqual((done, left, len(new)), (2, 0, len(c)))
        changed = {k: w for k, (w, v) in enumerate(zip(words(new), words(c))) if w != v}
        self.assertEqual(changed, {1: 0x010000000017fa00, 5: 0x010000000017fa0c})
        for w in changed.values():   # mov32i, predicate always, immediate 1, every byte of the register
            self.assertEqual((w >> 52, w >> 16 & 0xf, w >> 20 & 0xffffffff, w >> 12 & 0xf), (0x010, PT, 1, 0xf))

    def test_the_key_is_the_games_own(self):
        c = code(pixld(0), pixld(200), EXIT); ctl = control(c); new = ss.covered_code('ps', c)[0]
        self.assertNotEqual(new, c); self.assertEqual(ss.skey(ctl, new), ss.skey(ctl, c))
        import hashlib
        self.assertEqual(ss.skey(ctl, c), hashlib.sha256(ctl + c).hexdigest()[:16])   # and is what it was before, as the host's
        self.assertNotEqual(ss.skey(ctl, code(0x010000000017f000, pixld(200), EXIT)), ss.skey(ctl, c))   # a game's own mov32i r0, 1 is another shader

    def test_what_is_not_changed(self):
        other = pixld(0) ^ (RZ ^ 4) << 8   # an address register: a form nothing is known of
        self.assertEqual(ss.covered_code('ps', code(other, EXIT))[1:], (0, 1))
        c = code(pixld(0), EXIT)
        self.assertEqual(ss.covered_code('vs', c), (c, 0, 0))
        sched = bytearray(code(EXIT)); struct.pack_into('<Q', sched, 0x80, pixld(0)); self.assertEqual(ss.covered_code('ps', bytes(sched))[1:], (0, 0))   # a scheduling word is no instruction

    def test_the_library_build_finds_the_changed_record(self):
        import ast, hashlib
        src = ast.parse((ROOT / 'dm/gfx/tools/vk_android_build.py').read_text(encoding='utf-8'))
        ns = {'struct': struct, 'hashlib': hashlib, 'ast': ast, 'sys': sys, 'SPLIT': str(ROOT / 'dm/gfx/tools/shader_split.py')}
        names = ('borrow_key', 'record_key', 'locate')
        keep = [n for n in src.body if isinstance(n, ast.FunctionDef) and n.name in names or isinstance(n, ast.Assign) and 'KEY_FNS' in ast.dump(n.targets[0])]
        exec(compile(ast.Module(body=keep, type_ignores=[]), 'vk_android_build.py', 'exec'), ns)
        real = open
        ns['open'] = lambda p, *a: real(p, *a, encoding='utf-8')
        c = code(pixld(0), EXIT); ctl = control(c); key = ss.skey(ctl, c)
        rec = bytes(ss.package_record(ctl, ss.covered_code('ps', c)[0]))
        self.assertEqual(ns['locate']([key], {key: ('ps_data.bin', 0)}, {'ps_data.bin': [rec]}, ns['borrow_key']((0, 0))), ({key: ('ps_data.bin', 0)}, []))

    def test_a_profile_has_to_ask(self):
        self.assertFalse(ss.COVERAGE_ONE)
        on = [p.parent.name for p in (ROOT / 'dm/games').glob('*/game.tsv') if '\nshader_coverage_one\ton' in p.read_text(encoding='utf-8')]
        self.assertLessEqual(set(on), {'0100C56010FD8000'})

    @unittest.skipUnless(os.environ.get('DMSH_TEST_XLATE'), 'set DMSH_TEST_XLATE to the translator')
    def test_the_translator_writes_one(self):
        tool = os.environ['DMSH_TEST_XLATE']; cmd = ['dotnet', tool] if tool.endswith('.dll') else [tool]
        c = code(pixld(0), EXIT); got = {}
        with tempfile.TemporaryDirectory() as d:
            jobs = []
            for name, x in (('was', c), ('one', ss.covered_code('ps', c)[0]), ('own', code(0x010000000017f000, EXIT))):   # own: a plain mov32i r0, 1
                Path(d, name + '.bin').write_bytes(x[0x30:])
                jobs.append(dict(key=name, stage='ps', code=str(Path(d, name + '.bin')), tex={}, img={}, attr={}, fout={'0': 'float'}))
            Path(d, 'jobs.json').write_text(json.dumps(jobs))
            r = subprocess.run([*cmd, str(Path(d, 'jobs.json')), d], capture_output=True, text=True)
            for j in jobs: got[j['key']] = Path(d, j['key'] + '.spv').read_bytes()
        self.assertEqual(got['one'], got['own'], r.stderr); self.assertNotEqual(got['was'], got['one'])


if __name__ == '__main__': unittest.main()
