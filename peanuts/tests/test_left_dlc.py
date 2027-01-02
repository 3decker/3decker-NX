"""3DECKER-NX (issue #157): "Prepare without this DLC" on the card of a build that one DLC's file stopped. The rules are dev.peanuts.build.LeftDlc (LeftDlcJvmTest); the
source checks say that it waits for the tap, that the cards offer it, and that every way to a build reads the same choice."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.append(str(REPO / 'dm/tools/tests'))
import javarun  # noqa: E402  (UTF-8 javac/java and a timeout on every OS)

APP = REPO / 'android/app/src'
PN = APP / 'main/java/dev/peanuts'
SRC = [PN / 'build' / n for n in ('LeftDlc.java', 'Reimport.java', 'FileChoice.java', 'Compressed.java', 'BuildListener.java')]
TEST = APP / 'jvmtest/java/dev/peanuts/build/LeftDlcJvmTest.java'


def read(p): return (PN / p).read_text(encoding='utf-8')


class LeftDlc(unittest.TestCase):
    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
    def test_rules(self):
        with tempfile.TemporaryDirectory() as d:
            c = javarun.run(['javac', '-encoding', 'UTF-8', '-d', d, *map(str, SRC), str(TEST)], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = javarun.run(['java', '-cp', d, 'dev.peanuts.build.LeftDlcJvmTest', d + '/files'], capture_output=True, text=True, timeout=120)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.strip(), 'ok')

    def test_only_after_the_tap(self):
        g = read('ui/GameSheet.java')
        body = g[g.index('static View withoutDlc('):]
        body = body[:body.index('\n    }\n')]
        before, tap = body.split('v -> {', 1)
        self.assertNotIn('skipDlc(a, t.titleId, ', before)
        tap = tap[:tap.index('}));')]
        for w in ('PeanutsPrefs.skipDlc(a, t.titleId, skip);', 'PeanutsPrefs.badDlc(a, t.titleId, LeftDlc.noted(', 'if (t.base.canReimport()) importAgain(', 'else lib.resumeBuild(t);'): self.assertIn(w, tap)
        for w in ('delete', 'rename'): self.assertNotIn(w, body.lower())
        self.assertIn('A save that already used this DLC may need it, so keep a copy of that save first.', body)
        self.assertIn('The game is prepared with this DLC now', body)

    def test_where_it_is(self):
        self.assertIn('b.failed ? GameSheet.withoutDlc(a, this, t, b.code, b.error) : null', read('ui/Library.java'))
        self.assertIn('r.mods ? null : GameSheet.withoutDlc(a, lib, t, code, r.message)', read('ui/BuildsPage.java'))

    def test_every_way_to_a_build(self):
        g = read('ui/GameSheet.java')
        self.assertIn('new FileChoice(LibraryScanner.takeUpdate(a, t), skipped(a, t))', g)
        self.assertEqual(g.count('LeftDlc.noted(bad, '), 2, 'a build and Import again: the good file first')
        self.assertIn('if (c.dlc(id)) notes = LeftDlc.forgotten(notes, id);', g, 'left out on the page: stays out')


if __name__ == '__main__':
    unittest.main()
