"""3DECKER-NX 1.7.0: All consoles' Game Boy, Nintendo DS and Nintendo 64 boxes found when the game file is not named the No-Intro way (CoverMatch,
GameArt.gbaPicture). The matcher on a JVM (CoverMatchJvmTest: "Paper Mario 64.z64", "Super Mario 64 DS.nds", "The Legend of Zelda - Spirit Tracks.nds",
"pokemon_emerald.gba", ROM header titles, GitHub's tree answer, and names that must find nothing); static checks that the list is fetched off the main
thread, only with Download covers on, kept a week, and that nothing about the player is sent."""
import re
import tempfile
import unittest
from pathlib import Path
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / 'android/app/src'
NX = SRC / 'main/java/dev/nxnative/android'
JT = SRC / 'jvmtest/java'


def read(p):
    return p.read_text(encoding='utf-8')


class Static(unittest.TestCase):
    def test_list_is_fetched_carefully(self):
        art = read(NX / 'GameArt.java')
        names = art[art.index('static synchronized CoverMatch.Index boxNames'):art.index('private static String github(')]
        self.assertIn('downloads(c)', names)   # Download covers off: no request, a kept list still works
        self.assertIn('RETRY_MS', names)   # at most once a week
        self.assertIn('NAMES_ASKED.add(system)', names)   # offline: once per start, not once per tile
        self.assertIn('CoverMatch.truncated(tree)', names)
        self.assertIn('/git/trees/master', names)
        gh = art[art.index('private static String github('):]
        gh = gh[:gh.index('\n    }\n') + 6]
        self.assertEqual(re.findall(r'setRequestProperty\("([^"]+)"', gh), ['User-Agent', 'Accept'])
        self.assertIn('"User-Agent", "3decker-NX"', gh)
        self.assertNotIn('getOutputStream', gh)

    def test_exact_name_first(self):
        art = read(NX / 'GameArt.java')
        pic = art[art.index('private static Bitmap gbaPicture('):art.index('private static Bitmap box(')]
        self.assertLess(pic.index('box(c, url, maxPx)'), pic.index('boxNames(c, system)'))
        self.assertIn('CoverMatch.best(ix, g.file, g.sub)', pic)
        self.assertIn('"GB".equals(g.sub)', pic)   # the other Game Boy list too
        self.assertIn('if (!downloads(c)', art[art.index('private static Bitmap box('):])

    def test_matcher_is_plain_java(self):
        cm = read(NX / 'CoverMatch.java')
        self.assertNotIn('import android', cm)


class Jvm(unittest.TestCase):
    def test_cover_match(self):
        with tempfile.TemporaryDirectory() as d:
            srcs = [NX / 'CoverMatch.java', JT / 'dev/nxnative/android/CoverMatchJvmTest.java']
            c = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', d] + [str(s) for s in srcs], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = javarun.run(['java', '-cp', d, 'dev.nxnative.android.CoverMatchJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.strip(), 'ok')


if __name__ == '__main__':
    unittest.main()
