"""3DECKER-NX: Try without a profile: a Switch 1 game that has no profile goes to the Switch 2 side, whose engine prepares a game from its files alone (GameRequestUi.canTry,
tryAsk, tryNow; S2.tryHere; the Switch 2 side's MainActivity.tryHere and cannotTry; GameSettings.noProfile). Source checks: what the player has to be told before anything starts, where
the button must not be, and that every text is in the seven languages."""
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
APP = REPO / 'android/app/src/main/java/dev/nxnative/android'
S2 = REPO / 's2/android/app/src/main/java/dev/nxnative/android'
I18N = REPO / 'android/app/src/main/assets/3decker-nx/i18n'


def read(p): return p.read_text(encoding='utf-8')


def body(text, start):   # a method, to the line that closes it
    i = text.index(start)
    return text[i:text.index('\n    }\n', i)]


class TryWithoutProfile(unittest.TestCase):
    ui, s2, main = read(APP / 'GameRequestUi.java'), read(APP / 'S2.java'), read(S2 / 'MainActivity.java')

    def test_where_it_is_offered(self):
        can = body(self.ui, 'static boolean canTry(')
        for c in ('GameRequest.SWITCH1.equals(e.console)', '!e.part', '!e.file.isEmpty()', 'S2.code()', 'S2.present() || dev.peanuts.update.PieceStore.inPieces(a)'):
            self.assertIn(c, can)
        self.assertRegex(read(REPO / 'android/settings.gradle') if (REPO / 'android/settings.gradle').is_file() else read(REPO / 'android/app/settings.gradle'), r"legacy|mali",
                         'the Legacy and Mali apps are made without the Switch 2 side, so S2.code() is false there')

    def test_nothing_starts_before_the_warning(self):
        sheet = body(self.ui, 'static void sheet(Activity a')
        self.assertIn('tryAsk(a, e)', sheet)
        self.assertNotIn('tryNow', sheet)
        self.assertEqual(self.ui.count('tryNow(a, e)'), 1)
        self.assertIn('.setPositiveButton(t(a, "Try it anyway"), (d, w) -> tryNow(a, e))', body(self.ui, 'private static void tryAsk('))

    def test_engine_not_installed(self):
        now = body(self.ui, 'private static void tryNow(')
        self.assertLess(now.index('S2.present()'), now.index('ConsolesPage.need(a, AllGamesActivity.SWITCH2'))

    def test_word_goes_by_a_call(self):   # the Switch 2 side's activity is exported: no extra of an intent may skip its question
        self.assertIn('getMethod("tryHere", String.class, String.class)', self.s2)
        self.assertIn('public static void tryHere(String titleId, String name)', self.main)
        self.assertEqual(len(re.findall(r'keepSwitch1 = ', self.main)), 3, 'tryHere, and Add here anyway twice')
        self.assertEqual(self.main.count('.equals(keepSwitch1)'), 2, 'only for that very game: before an import, and when it is added')

    def test_32_bit(self):
        self.assertIn('if (k.bits32 && k.id.equals(tried)) { cannotTry(k.id); return; }', self.main)
        self.assertEqual(read(S2 / 'DumpLayout.java').count('throw new Bits32('), 2)
        self.assertIn('requestGame(name, id, null, null)', body(self.main, 'private void cannotTry('), 'no file: the request sheet then has no Try button')

    def test_label(self):
        g = read(S2 / 'GameSettings.java')
        self.assertIn('if (noProfile(g)) {', body(g, 'private static void topBar('))
        self.assertIn('if (Profile.curated(g.titleId) != null) return false;', body(g, 'static boolean noProfile('))

    def test_translated(self):
        texts = ['{} does not have a profile in 3decker-NX yet. Without one we do not know if it works.', 'Try without a profile',
                 'The app will try to prepare {} from its files alone, with no settings made for it.', 'Before you try', 'It may not open, may close, look wrong or run slowly.',
                 'Preparing it can take long and use several GB.', 'Its save is kept apart. If it gets a profile one day, the save may not move over by itself.',
                 'Your other games and saves do not change. This game will show in the Switch 2 list, because it uses that engine.', 'It may not open', 'Try it anyway',
                 'A game without a profile uses the Switch 2 engine. Once it is installed, add the game again to try it.', 'Switch 2 is not in your app. Add it in Settings, Installed consoles.',
                 'This game cannot be tried', '{} is a 32-bit game, and without a profile the app cannot prepare it.',
                 'You can request it: that tells us how many players are waiting for it.', 'No profile \u00b7 not tested',
                 'The report will say \u201cno profile\u201d, so it is not mixed with the games that have one.']
        code = (self.ui + self.main + read(S2 / 'GameSettings.java')).replace('\\u00b7', '\u00b7').replace('\\u201c', '\u201c').replace('\\u201d', '\u201d')
        for t in texts: self.assertIn(t.removeprefix('{}'), code)
        for lang in ('es', 'pt', 'fr', 'id', 'ar', 'ko', 'th'):
            rows = dict(l.split('\t', 1) for l in read(I18N / (lang + '.tsv')).splitlines() if '\t' in l and not l.startswith('#'))
            for t in texts: self.assertEqual(rows[t].count('{}'), t.count('{}'), (lang, t))


if __name__ == '__main__':
    unittest.main()
