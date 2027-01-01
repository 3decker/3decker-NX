"""3DECKER-NX (issue #123): a cover of the player's own for a game of another console (OwnCover): chosen on the game's page in All consoles, shown before any downloaded
or built-in one, on Home and on the game's home-screen icon too. OwnCover on a JVM (skipped without a JDK), and static checks of where it is used."""
import re
import shutil
import tempfile
import unittest
from pathlib import Path
import javarun  # UTF-8 javac/java and a timeout on every OS

SRC = Path(__file__).resolve().parents[3] / 'android/app/src'
NX = SRC / 'main/java/dev/nxnative/android'
JT = SRC / 'jvmtest/java/dev/nxnative/android'


def read(p):
    return p.read_text(encoding='utf-8')


def body(src, head):
    at = src.index(head)
    return src[at:src.index('\n    }\n', at)]


class Static(unittest.TestCase):
    def test_before_any_other_cover(self):
        pic = body(read(NX / 'GameArt.java'), '    static Bitmap picture(')
        own = pic.index('OwnCover.file(c.getFilesDir(), ShortcutKeys.otherKey(g.console, g.path))')
        self.assertLess(own, pic.index('gbaPicture('))
        self.assertLess(own, pic.index('fetch('))

    def test_nothing_is_sent(self):
        for src in (read(NX / 'OwnCover.java'), body(read(NX / 'GameArt.java'), '    static void keepOwn(')):
            self.assertFalse(re.search(r'URL|http|openConnection', src))

    def test_chosen_on_the_page(self):
        a = read(NX / 'AllGamesActivity.java')
        self.assertIn('Lang.any(this, "Choose a cover")', body(a, '    private void page(Item it)'))
        self.assertIn('if (request == PICK_COVER) { coverPicked(', body(a, '    @Override protected void onActivityResult('))
        now = body(a, '    private void coverNow(')
        self.assertIn('ConsoleShortcuts.coverChanged(c, g, now)', now)
        self.assertIn('HomeFront.coverChanged(g, now)', now)
        picks = [int(n) for n in re.findall(r'PICK_\w+ = (\d+)', a)]
        self.assertEqual(len(picks), len(set(picks)), 'each picker its own request code')

    def test_no_cover_left_behind(self):
        o = read(NX / 'OtherGames.java')
        self.assertIn('tidyCovers(c, ext, sorted, unread)', body(o, '    static List<Game> scan('))
        self.assertIn('unread.contains(k)', body(o, '    private static void tidyCovers('))   # a card that is out keeps its covers

    def test_nothing_until_a_picture_is_picked(self):
        a = read(NX / 'AllGamesActivity.java')
        self.assertNotIn('OwnCover', body(a, '    private void page(Item it)'))
        picked = body(a, '    private void coverPicked(')
        self.assertLess(picked.index('if (picture == null || r == null) return;'), picked.index('keepOwn('))
        self.assertIn('own != null && own.isFile()', body(read(NX / 'GameArt.java'), '    static Bitmap picture('))

    def test_only_a_pinned_icon_changes(self):
        c = body(read(NX / 'ConsoleShortcuts.java'), '    static void coverChanged(')
        self.assertIn('getPinnedShortcuts()', c)
        self.assertNotIn('requestPinShortcut', c)

    def test_texts_translated(self):
        for t in ('Choose a cover', 'Use the usual cover', 'Choose a picture…', 'That file is not a picture this phone can read.', 'No app on this device can pick a picture.'):
            for f in sorted((SRC / 'main/assets/3decker-nx/i18n').glob('*.tsv')): self.assertIn('\n' + t + '\t', read(f), (t, f.name))


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Jvm(unittest.TestCase):
    def test_own_cover(self):
        with tempfile.TemporaryDirectory() as d:
            srcs = [NX / 'ShortcutKeys.java', NX / 'OwnCover.java', JT / 'OwnCoverJvmTest.java']
            c = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', d] + [str(s) for s in srcs], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = javarun.run(['java', '-cp', d, 'dev.nxnative.android.OwnCoverJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.strip(), 'ok')


if __name__ == '__main__':
    unittest.main()
