"""Overcooked! All You Can Eat (0100F28011892000) has a shader_map.tsv of 104 MB, and a phone prepares only the shaders its shader_seen.tsv names (reports #423, #424):
the split compares a table with the profile's without a second copy of it, the app reads the map within a small heap, and the selection holds every shader of the
pipelines players recorded (pso_manifest.tsv). No game files needed."""
import os
import random
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(REPO / 'dm/gfx/tools'), str(Path(__file__).resolve().parent)]
_had = os.environ.get('DM_GAME'); os.environ['DM_GAME'] = '01007BB017812000'   # shader_split loads a profile at import
import shader_split as ss  # noqa: E402
if _had is None: del os.environ['DM_GAME']
else: os.environ['DM_GAME'] = _had
import javarun  # noqa: E402

PROFILE = REPO / 'dm/games/0100F28011892000'
APP = REPO / 'android/app/src'


class SameRows(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, self.d, True)

    def same(self, table, text):
        p = self.d / 't.tsv'; p.write_text(table, encoding='utf-8', newline='')
        return ss.same_rows(p, text)

    def test_cases(self):
        r = 'a\t0\nb\t1\n'
        for table, text, want in ((r, r, True), ('# x\n' + r, '# other\n# words\n' + r, True), ('a\t0\n# in between\nb\t1\n', r, True), (r, r + '# end', True), (r + '# end', r, True),
                                  (r, r + 'c\n', False), (r + 'c\n', r, False), (r, r.replace('1', '2'), False), ('', '', True), ('# only\n', '', True), (r, '', False), ('', r, False),
                                  ('a\nb', 'a\nbc\n', False), ('a\nbc\n', 'a\nb', False), ('é\t1\n', 'é\t1\n', True), ('a\n\nb\n', 'a\nb\n', False)):
            self.assertEqual(self.same(table, text), want, (table, text))

    def test_never_says_same_when_the_old_comparison_did_not(self):
        rnd = random.Random(423)
        for _ in range(3000):
            table, text = (''.join(rnd.choice(('a\n', 'b\n', '#c\n', '\n', 'a', '#', '\r\n')) for _ in range(rnd.randrange(5))) for _ in range(2))
            old = ss.tables_data(table) == ss.tables_data(text)
            if self.same(table, text): self.assertTrue(old, (table, text))
            elif '\r' not in table + text and table[-1:] in ('', '\n') and text[-1:] in ('', '\n'): self.assertFalse(old, (table, text))


class Selection(unittest.TestCase):
    def test_every_recorded_pipeline_is_prepared(self):
        with open(PROFILE / 'shader_map.tsv', encoding='utf-8') as f:
            stage = {c[3]: c[2] for c in (l.split('\t', 4) for l in f) if len(c) > 4 and c[0].endswith('.bin')}
        seen = {l[:16] for l in (PROFILE / 'shader_seen.tsv').read_text(encoding='utf-8').splitlines() if re.match(r'[0-9a-f]{16}', l)}
        self.assertLessEqual(seen, stage.keys(), 'a selected key the map lacks is left out in silence')
        rows = 0
        for l in (PROFILE / 'pso_manifest.tsv').read_text(encoding='utf-8').splitlines():
            if not l.startswith('R\t'): continue
            rows += 1; b = bytes.fromhex(l[2:])
            for at, want in ((0, 'vertex'), (24, 'pixel')):
                name = b[at:at + 24].rstrip(b'\0').decode('ascii')
                if at and not name: continue   # a depth-only pipeline
                self.assertEqual((name[16:], stage.get(name[:16])), ('_b', want), name)
                self.assertIn(name[:16], seen)
        self.assertGreater(rows, 2900)


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class SmallHeap(unittest.TestCase):
    def test_the_app_reads_the_map_in_160_mb(self):
        with tempfile.TemporaryDirectory() as d:
            c = javarun.run(['javac', '-d', d, str(APP / 'main/java/dev/nxnative/android/ShaderLibs.java'), str(APP / 'jvmtest/java/dev/nxnative/android/ShaderLibsJvmTest.java')],
                            capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            m = str(PROFILE / 'shader_map.tsv')
            for a in (['same', m, m], ['selection', str(PROFILE)], ['missing', m, m]):
                r = javarun.run(['java', '-Xmx160m', '-cp', d, 'dev.nxnative.android.ShaderLibsJvmTest', *a], capture_output=True, text=True, encoding='utf-8')
                self.assertEqual(r.returncode, 0, (a[0], r.stderr[-300:]))
                if a[0] == 'same': self.assertEqual(r.stdout.strip(), 'same true')
                if a[0] == 'selection': self.assertGreater(r.stdout.count(','), 2500)


if __name__ == '__main__': unittest.main()
