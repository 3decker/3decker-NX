"""The second screen's window for games with one picture (SecondWindow): its guide and its magnifier, and GameCube and Wii's side of it (GcPanel)"""
import re
import shutil
import tempfile
import unittest
from pathlib import Path

import javarun  # UTF-8 javac/java and a timeout on every OS

SRC = Path(__file__).resolve().parents[3] / 'android/app/src'
JAVA = SRC / 'main/java/dev/nxnative/android'
TESTS = SRC / 'jvmtest/java/dev/nxnative/android'


def read(name):
    return (JAVA / f'{name}.java').read_text(encoding='utf-8')


class Wiring(unittest.TestCase):
    def test_window(self):
        """Only on the device's own second screen, never the focus, and black after a while but for the magnifier"""
        s = read('SecondWindow')
        for w in ('Display d = EmuScreens.second(a);', 'EmuScreens.window(getWindow());', 'GuardCover.of(', 'rest.on(p != ZOOM);', 'if (game.playing()) { game.press(button);'):
            self.assertIn(w, s)

    def test_guide_asks_for_nothing(self):
        """Android's own picker and the one file it gives: no storage permission, no network"""
        s = read('SecondGuide')
        self.assertIn('Intent.ACTION_OPEN_DOCUMENT', s)
        for w in ('requestPermissions', 'READ_EXTERNAL', 'java.net', 'http'):
            self.assertNotIn(w, s)

    def test_gamecube(self):
        """Off until the player asks, in Dolphin's process only, gone with the game's screen; a load asks twice, and the speed is never kept"""
        s = read('GcPanel')
        for w in ('getBoolean("panel", false)', 'p.started = false; p.close();', 'if (!sure())', 'THIS_RUN = 4;'):
            self.assertIn(w, s)
        self.assertIn('p.endsWith(":gc")) { GcPanel.install(app); return; }', read('EmuScreens'))
        self.assertIn('GcPanel second = GcPanel.of(a);', read('EmuMenus'))
        rules = (SRC.parent / 'proguard-rules.pro').read_text(encoding='utf-8')
        self.assertIn('-keep class org.dolphinemu.dolphinemu.**', rules, 'looked up by name')

    def test_texts(self):
        """Every text these screens show is in the three tables"""
        words = set()
        for n in ('SecondWindow', 'SecondGuide', 'GcPanel'):
            words |= set(re.findall(r'(?:Lang\.any\([^";]*|say\()"([A-Z][^"]+)"', read(n)))
        words |= {'Choose a guide', 'Another guide', 'Tap again to load', 'Quick load', 'Buttons on the second screen'}
        self.assertGreater(len(words), 15)
        for lang in ('es', 'pt', 'id'):
            rows = {l.split('\t')[0] for l in (SRC / f'main/assets/3decker-nx/i18n/{lang}.tsv').read_text(encoding='utf-8').splitlines()}
            self.assertEqual(sorted(words - rows), [], lang)


@unittest.skipUnless(shutil.which('javac'), 'no JDK')
class Rules(unittest.TestCase):
    def jvm(self, name):
        with tempfile.TemporaryDirectory() as d:
            c = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', d, str(JAVA / f'{name}.java'), str(TESTS / f'{name}JvmTest.java')], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = javarun.run(['java', '-cp', d, f'dev.nxnative.android.{name}JvmTest'], capture_output=True, text=True)
            self.assertEqual(r.stdout.strip(), 'ok', r.stderr)

    def test_part_of_the_picture(self):
        self.jvm('ZoomArea')

    def test_text_guide(self):
        self.jvm('GuideText')


if __name__ == '__main__':
    unittest.main()
