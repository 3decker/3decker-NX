"""3DECKER-NX: the lines of the Controllers page and the Players window that are made from parts. PadText makes all of them, each as a whole phrase; every line it can make
is looked up in the language tables as the pages do it (Lang.text), and none may keep a word in English. The controller's own name and its kept set-ups too."""
import os
import pathlib
import re
import shutil
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'dm/tools/tests'))
import javarun   # noqa: E402
from test_android_hud import jar   # noqa: E402

MAIN = ROOT / 'android/app/src/main'
CTL = MAIN / 'java/dev/peanuts/controllers'
JVM = ROOT / 'android/app/src/jvmtest/java/dev/peanuts'
# a piece of an English sentence beside a +: a word in small letters, or a space or comma at the joined end of a text
JOINED = re.compile(r'"(?=[^"\n]*[a-z]{2})[^"\n]*[ ,:.]" \+ (?!")|[^"] \+ "[ ,.][^"\n]*[a-z]{2}[^"\n]*"')


class Lines(unittest.TestCase):
    @unittest.skipUnless(shutil.which('javac') and jar(), 'no JDK or android.jar')
    def test_every_line_in_every_language(self):
        ui = MAIN / 'java/dev/peanuts/ui'
        with tempfile.TemporaryDirectory() as d:
            d = pathlib.Path(d)
            srcs = [CTL / f for f in ('PadText.java', 'PadKind.java', 'PadSetup.java', 'SetupSteps.java')] + [ui / f for f in ('Lang.java', 'ProgressWords.java', 'ArabicText.java', 'RussianText.java', 'Rtl.java', '../SafePrefs.java', '../PrefsXml.java', '../PrefsFiles.java', '../LogTags.java')]
            srcs += [JVM / 'controllers/PadTextJvmTest.java', JVM / 'ui/JoinedLinesJvmTest.java']
            c = javarun.run(['javac', '-encoding', 'UTF-8', '-Xlint:-deprecation', '-cp', str(jar()), '-d', str(d), *map(str, srcs)], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stdout + c.stderr)
            cp = str(d) + os.pathsep + str(jar())
            r = javarun.run(['java', '-Dfile.encoding=UTF-8', '-Dstdout.encoding=UTF-8', '-Dsun.stdout.encoding=UTF-8', '-cp', cp, 'dev.peanuts.controllers.PadTextJvmTest'], capture_output=True, text=True, encoding='utf-8')
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            lines = r.stdout.splitlines()
            self.assertGreater(len(lines), 150)
            for must in ('Xbox: A at the bottom, found by the set-up', '14 found, 0 skipped', 'Rumble no, motion yes', 'D-pad'):
                self.assertIn(must, lines)
            (d / 'lines.txt').write_text('\n'.join(lines), encoding='utf-8')
            tables = sorted((MAIN / 'assets/3decker-nx/i18n').glob('*.tsv'))
            self.assertGreaterEqual(len(tables), 7)
            r = javarun.run(['java', '-Dfile.encoding=UTF-8', '-Dstdout.encoding=UTF-8', '-Dstderr.encoding=UTF-8', '-Dsun.stderr.encoding=UTF-8', '-cp', cp, 'dev.peanuts.ui.JoinedLinesJvmTest', str(d / 'lines.txt'), *map(str, tables)],
                            capture_output=True, text=True, encoding='utf-8')
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_the_page_s_own_lines(self):
        """The lines with the app's name in them (the lookup above takes it for English), and no colour for the dead zone's circle: it follows the theme"""
        for t in (MAIN / 'assets/3decker-nx/i18n').glob('*.tsv'):
            rows = dict(l.split('\t', 1) for l in t.read_text(encoding='utf-8').splitlines() if '\t' in l and not l.startswith('#'))
            for s in ('3decker-NX cannot use this button yet. Skip it.', '3decker-NX cannot use this button yet. Pick another.'):
                self.assertTrue(rows.get(s), t.name)
        self.assertNotIn('yellow circle', (CTL / 'ControllersActivity.java').read_text(encoding='utf-8'))

    def test_no_line_is_joined_beside_its_view(self):
        for f in ('ControllersActivity.java', 'JoinScreen.java'):
            for i, l in enumerate((CTL / f).read_text(encoding='utf-8').splitlines(), 1):
                if 'Log.' in l or 'Native.note' in l:
                    continue
                m = JOINED.search(l.split('   // ')[0])
                self.assertIsNone(m, '%s:%d: %s: a line made from parts goes in PadText, where the test looks it up in every language' % (f, i, m and m[0]))
        self.assertRegex('t.setText("Rumble " + x)', JOINED)   # what the check is for
        self.assertRegex('s + ", found by the set-up"', JOINED)

    def test_a_spoken_tab_takes_the_rows_with_a_name(self):
        self.assertIn('String ec = cached(cd.toString(), m);', (MAIN / 'java/dev/peanuts/ui/Lang.java').read_text(encoding='utf-8'))

    def test_the_name_shown_is_the_controllers_own(self):
        page = (CTL / 'ControllersActivity.java').read_text(encoding='utf-8')
        self.assertIn('String n = PadText.name(d.getName());', page)
        self.assertIn('PadText.name(slot.name)', (CTL / 'JoinScreen.java').read_text(encoding='utf-8'))
        prefs = (CTL / 'PadPrefs.java').read_text(encoding='utf-8')
        self.assertIn('PadSetup.kept(k -> p.getString(k, null), what', prefs)
        self.assertIn('PadSetup.keep(k -> p.getString(k, null), what', prefs)
        self.assertNotIn('.getName())', (MAIN / 'java/dev/nxnative/android/N64PadUi.java').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
