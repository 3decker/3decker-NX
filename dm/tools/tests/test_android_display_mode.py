"""3DECKER-NX: DisplayMode.java, Game settings › Display in one place (the stored stretch@id, zoompct@id and the first build's zoom@id as fit / stretch / fill /
zoom). DisplayModeJvmTest checks every stored combination against the readers it replaced; the source checks say every reader goes through it. Skipped
without a JDK (the JVM part)."""
import shutil
import tempfile
import unittest
from pathlib import Path
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
JAVA = REPO / 'android/app/src/main/java/dev/nxnative/android'
CTL = REPO / 'android/app/src/main/java/dev/peanuts/ctl'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/DisplayModeJvmTest.java'


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Jvm(unittest.TestCase):
    def test_every_stored_combination_reads_as_before(self):
        with tempfile.TemporaryDirectory() as t:
            r = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', t, str(JAVA / 'DisplayMode.java'), str(TEST)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = javarun.run(['java', '-ea', '-cp', t, 'dev.nxnative.android.DisplayModeJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            out = dict(l.split('\t', 1) for l in r.stdout.splitlines() if '\t' in l)
            self.assertEqual(out['names'], '[fit, stretch, fill, zoom]')
            self.assertGreater(int(out['cases']), 100)


class Wiring(unittest.TestCase):
    def test_readers_go_through_display_mode(self):
        prefs = (JAVA / 'Prefs.java').read_text(encoding='utf-8')
        gs = (JAVA / 'GameSettings.java').read_text(encoding='utf-8')
        act = (JAVA / 'GameActivity.java').read_text(encoding='utf-8')
        self.assertIn('return DisplayMode.zoomPct(', prefs)
        self.assertIn('return DisplayMode.of(filling, stretch(c, titleId), zoomPct(c, titleId));', prefs)
        self.assertIn('setSingleChoiceItems(names, display(a, g),', gs)
        self.assertIn('DisplayMode.atStart(Prefs.stretch(this, id), Prefs.zoomPct(this, id))', act)
        self.assertIn('DISPLAYS = dev.nxnative.android.DisplayMode.NAMES;', (CTL / 'Settings.java').read_text(encoding='utf-8'))
        self.assertIn('case "display": return Settings.DISPLAYS.get(GameSettings.display(c, titleId));', (CTL / 'Up.java').read_text(encoding='utf-8'))
        # the on-disk keys stay as they were
        for key in ('gameKey("stretch", titleId)', 'gameKey("zoompct", titleId)', 'gameKey("zoom", titleId)'):
            self.assertIn(key, prefs)


if __name__ == '__main__':
    unittest.main()
