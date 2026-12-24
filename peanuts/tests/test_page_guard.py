"""A game's page stays open when one of its parts fails (PageGuard, public issue 25: a frame rate cap of the player's own closed the app at each tap on the game),
and the keyboard of every form's text fields (FieldKeyboard)."""
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / 'dm/tools/tests'))
import javarun  # noqa: E402  UTF-8 javac/java and a timeout on every OS

J = REPO / 'android/app/src/main/java'
UI = J / 'dev/peanuts/ui'
NX = J / 'dev/nxnative/android'
TEST = REPO / 'android/app/src/jvmtest/java/dev/peanuts/ui/PageFaultJvmTest.java'


def read(p):
    return p.read_text(encoding='utf-8')


class Page(unittest.TestCase):
    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
    def test_where(self):
        with tempfile.TemporaryDirectory() as tmp:
            javarun.run(['javac', '-encoding', 'UTF-8', '-d', tmp, str(UI / 'PageFault.java'), str(TEST)], check=True)
            r = javarun.run(['java', '-cp', tmp, 'dev.peanuts.ui.PageFaultJvmTest'], capture_output=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stderr)
        out = dict(line.split('\t', 1) for line in r.stdout.splitlines())
        self.assertRegex(out['own'], r'^\w+Exception, PageFaultJvmTest\.java:\d+$')
        self.assertRegex(out['library'], r'^\w+Exception, PageFaultJvmTest\.java:\d+$', "the app's own line, not the library's")
        self.assertEqual(out['none'], 'IllegalStateException', 'never the message: it can hold a path')

    def test_a_choice_with_none_picked(self):
        """PerfCard shows Custom as none of its modes picked (indexOf: -1)"""
        self.assertIn('new Ui.Segmented(a, labels, sel,', read(NX / 'PerfCard.java'))
        for p in (NX / 'Ui.java', UI / 'PUi.java'):
            body = read(p).split('class Segmented')[1]
            body = body[body.index('void select(int k)'):][:1500]
            self.assertIn('if (k >= 0 && k < items.length) ThemeParts.slide(this, items[k],', body, p.name)
            self.assertEqual(body.count('items[k]'), 1, p.name)

    def test_parts_are_guarded(self):
        port, perf, page = read(NX / 'GamePagePort.java'), read(NX / 'PerfCard.java'), read(UI / 'GamePage.java')
        for s, want in ((port, 'PageGuard.part(a, () -> GameAbout.card('), (port, 'failed[0] = dev.peanuts.ui.PageGuard.line(a, e)'), (perf, 'PageGuard.part(a, () -> RecCard.build('),
                        (perf, 'PageGuard.part(a, () -> build('), (page, 'try { areaPage(a, p, got, f, area, wide); } catch (RuntimeException e)')):
            self.assertIn(want, s)


class Keyboard(unittest.TestCase):
    def test_every_sheet_and_the_search_dialogs(self):
        self.assertIn('FieldKeyboard.attach(d.getWindow(), content);', read(UI / 'Sheet.java'))
        for f in ('GameFinder.java', 'HistoryCard.java'):
            self.assertIn('dev.peanuts.ui.FieldKeyboard.attach(', read(NX / f), f)

    def test_the_touch_stays_the_fields(self):
        s = read(UI / 'FieldKeyboard.java')
        self.assertIn('return false;\n        });', s, 'it only watches the tap')
        for p in J.rglob('*.java'):   # a field with a touch listener of its own would lose it here
            t = read(p)
            for name in re.findall(r'EditText (\w+) = new ', t):
                if p.name != 'FieldKeyboard.java':
                    self.assertNotRegex(t, rf'\b{name}\.setOnTouchListener\(', p.name)

    def test_texts(self):
        for lang in ('es', 'pt'):
            keys = {line.split('\t')[0] for line in read(REPO / f'android/app/src/main/assets/3decker-nx/i18n/{lang}.tsv').splitlines()}
            for k in ('This part could not be shown ({}). Send us a picture of this line.', 'The keyboard is hidden', "Open Android's settings", "Android's keyboard settings did not open"):
                self.assertIn(k, keys, lang)


if __name__ == '__main__':
    unittest.main()
