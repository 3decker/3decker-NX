"""3DECKER-NX: a full storage said to the player (PhoneRoom.java, the same file in both launchers): before Play, under 3 GiB free where RAM saver writes, once a game and day, and
the game can always go on; after an unexpected end, when the run's log says that something found no room. The rules on the JVM, the wiring by reading the sources."""
import shutil
import tempfile
import unittest
from pathlib import Path

import javarun

REPO = Path(__file__).resolve().parents[3]
J = 'android/app/src/main/java/dev/nxnative/android'
TREES = {'Switch 1': REPO, 'Switch 2': REPO / 's2'}
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/PhoneRoomJvmTest.java'


def read(p): return p.read_text(encoding='utf-8')


class PhoneRoom(unittest.TestCase):
    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'JDK required')
    def test_rules(self):
        with tempfile.TemporaryDirectory() as t:
            r = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', t, str(REPO / J / 'PhoneRoom.java'), str(TEST)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = javarun.run(['java', '-cp', t, 'dev.nxnative.android.PhoneRoomJvmTest', t], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr)

    def test_wiring(self):
        self.assertEqual(read(REPO / J / 'PhoneRoom.java'), read(REPO / 's2' / J / 'PhoneRoom.java'))
        for name, tree in TREES.items():
            with self.subTest(launcher=name):
                # the folder asked about is the one the host gets as TMPDIR, where RAM saver's file is made
                self.assertIn('"TMPDIR=" + getCacheDir()', read(tree / J / 'GameActivity.java'))
                self.assertIn('getenv("TMPDIR")', read(tree / 'dm/gfx/vk_android/vka_mem.c'))
                m = read(tree / J / 'MainActivity.java')
                ask = m[m.index('private boolean littleRoom('):]
                ask = ask[:ask.index('\n    }\n')]
                self.assertIn('PhoneRoom.free(getCacheDir())', ask)
                self.assertLess(ask.index('putLong('), ask.index('.show()'))   # said: not again today, whatever is answered
                self.assertRegex(ask, r'setPositiveButton\([^\n]*(Play anyway|home_play_anyway)[^\n]*-> go\.run\(\)')
                self.assertIn('if (littleRoom(card, () -> launch(', m)
                w = read(tree / J / 'ExitWatch.java')
                self.assertLess(w.index('new Thread(() -> {\n            LogDigest.Verdict v = digest(a, log, rec, end);'), w.index('PhoneRoom.full(log)'))   # on the digest's thread

    def test_every_language(self):
        s = read(REPO / J / 'PhoneRoom.java')
        import re
        texts = re.findall(r'(?:TITLE|ASK|FULL_SAVER|FULL) = "([^"]+)"', s)
        self.assertEqual(len(texts), 4)
        for f in sorted((REPO / 'android/app/src/main/assets/3decker-nx/i18n').glob('*.tsv')):
            rows = dict(l.split('\t', 1) for l in read(f).splitlines() if '\t' in l and not l.startswith('#'))
            for x in texts + ['Free up space', 'Play anyway', 'Cancel']:
                self.assertTrue(rows.get(x), f'{f.name}: {x}')
                self.assertEqual(rows[x].count('{}'), x.count('{}'), f'{f.name}: {x}')


if __name__ == '__main__':
    unittest.main()
