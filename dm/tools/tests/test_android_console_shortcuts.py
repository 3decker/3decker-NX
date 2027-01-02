"""3DECKER-NX: Add to home screen for every console's game (report #284): ShortcutKeys on a JVM (ShortcutKeysJvmTest; skipped without a JDK), and static checks
that a shortcut carries only its key (never a path or a document URI), that the place is kept in the app's private preferences, that the launch activity
is not exported, and that Switch shortcuts go through it too."""
import re
import shutil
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
    def test_launch_not_exported(self):
        man = read(SRC / 'main/AndroidManifest.xml')
        m = re.search(r'<activity\s+android:name="\.ShortcutLaunch"([^>]*)/>', man)
        self.assertIsNotNone(m)
        self.assertIn('android:exported="false"', m.group(1))
        self.assertNotIn('intent-filter', m.group(1))

    def test_intent_carries_only_the_key(self):
        cs = read(NX / 'ConsoleShortcuts.java')
        intent = re.search(r'static Intent intent\(Context c, String key\) \{(.*?)\n    \}', cs, re.S).group(1)
        self.assertEqual(re.findall(r'putExtra\("([^"]+)"', intent), ['key'])
        self.assertNotIn('setData', intent)
        self.assertIn('getSharedPreferences(PREFS, Context.MODE_PRIVATE)', cs)
        self.assertIn('CONSOLE_SHORTCUTS = "console_shortcuts"', read(SRC / 'main/java/dev/peanuts/PrefsFiles.java'))
        self.assertIn('PREFS = "console_shortcuts"', cs)

    def test_switch_goes_through_the_launch(self):
        gs = read(SRC / 'main/java/dev/peanuts/launch/GameShortcuts.java')
        self.assertIn('"dev.nxnative.android.ShortcutLaunch").putExtra("key", "s1-" + titleId.toUpperCase(Locale.ROOT))', gs)
        self.assertIn('LAUNCH = "dev.nxnative.android.ShortcutLaunch"', read(NX / 'ConsoleShortcuts.java'))
        self.assertIn('private static final String S1 = "s1-", S2 = "s2-";', read(NX / 'ShortcutKeys.java'))
        self.assertIn('ConsoleShortcuts.intent(c, ShortcutKeys.switchKey(g.titleId))', read(NX / 'Shortcuts.java'))

    def test_offered_on_all_consoles(self):
        a = read(NX / 'AllGamesActivity.java')
        self.assertIn('Lang.any(this, "Add to home screen")', a)
        self.assertIn('ConsoleShortcuts.pinOther(this, it.other, c)', a)
        self.assertIn('ConsoleShortcuts.pinSwitch2(this, it.s2.titleId, it.name, c)', a)
        self.assertIn('shortcutGone(', a)

    def test_screens_match_the_play_counter(self):
        keys = read(NX / 'ShortcutKeys.java')
        play = read(NX / 'AllGamesPlay.java')
        for screen in re.findall(r'"((?:org|info)\.[\w.]+EmulationActivity)"', play):
            self.assertIn('"%s"' % screen, keys)
        self.assertIn('SCREEN = "dev.nxnative.android.GbaActivity"', read(NX / 'Gba.java'))
        self.assertIn('case "dev.nxnative.android.GbaActivity": return GBA;', keys)

    def test_texts_translated(self):
        i18n = SRC / 'main/assets/3decker-nx/i18n'
        for t in ('A game is running', 'Go back to the game', 'A {} game is running. Close it first, then use the shortcut again. One game runs at a time.',
                  'Cannot start the game'):
            for lang in ('es.tsv', 'pt.tsv', 'id.tsv', 'ko.tsv', 'th.tsv', 'fr.tsv', 'ar.tsv', 'vi.tsv', 'ru.tsv'):
                self.assertIn('\n' + t + '\t', read(i18n / lang), (t, lang))


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Jvm(unittest.TestCase):
    def test_keys(self):
        with tempfile.TemporaryDirectory() as d:
            srcs = [NX / 'ShortcutKeys.java', JT / 'dev/nxnative/android/ShortcutKeysJvmTest.java']
            c = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', d] + [str(s) for s in srcs], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = javarun.run(['java', '-cp', d, 'dev.nxnative.android.ShortcutKeysJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.strip(), 'ok')


if __name__ == '__main__':
    unittest.main()
