"""Invert motion after the axes of Sony's and Nintendo's controllers were corrected: a start asks once for each game (MotionFixed.java, MotionFixedJvmTest), the button turns it off and
nothing clears it without the player. The JVM part is skipped without a JDK."""
import re
import shutil
import tempfile
import unittest
from pathlib import Path
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
APP = REPO / 'android/app/src'
NX = APP / 'main/java/dev/nxnative/android'
I18N = APP / 'main/assets/3decker-nx/i18n'


def src(n): return (NX / n).read_text(encoding='utf-8')


class MotionFixed(unittest.TestCase):
    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
    def test_who_is_asked(self):
        with tempfile.TemporaryDirectory() as d:
            c = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', d, *(str(NX / n) for n in ('PadFrame.java', 'MotionFixed.java')),
                             str(APP / 'jvmtest/java/dev/nxnative/android/MotionFixedJvmTest.java')], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = javarun.run(['java', '-cp', d, 'dev.nxnative.android.MotionFixedJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.stdout.strip(), 'ok', r.stderr)

    def test_every_start_asks(self):
        main = src('MainActivity.java')
        start = main[main.index('private void startWithDriver(Game g) {'):main.index('private void startWithDriver(Game g, ProgramSwitchActivity')]
        self.assertIn('asksInvert(this, g.titleId)', start)   # Play, after any question about the driver
        self.assertEqual(src('FrontendLaunch.java').count('asked(ready('), 2)   # a frontend and a shortcut go to Home, which asks

    def test_only_the_player_clears_it(self):
        calls = []
        for p in (APP / 'main/java').rglob('*.java'):
            for l in p.read_text(encoding='utf-8').splitlines():
                if re.search(r'Prefs\.motionInvert\(\w+, g\.titleId, ', l): calls.append((p.name, l.strip()))
        self.assertEqual([(n, l.split('(')[0]) for n, l in calls], [('GameSettings.java', '.setPositiveButton'), ('GameSettings.java', '.setNeutralButton'), ('MainActivity.java', '.setPositiveButton')])
        self.assertIn('MotionFixed.OFF', calls[2][1])
        ask = src('MainActivity.java'); ask = ask[ask.index('private void motionAsk('):]; ask = ask[:ask.index('\n    }\n')]
        self.assertIn('.setNeutralButton(MotionFixed.KEEP, (d, w) -> { Prefs.motionInvertAnswered(this, g.titleId, true); startWithDriver(g, null); })', ask)
        self.assertIn('.setNegativeButton("Cancel", null)', ask)

    def test_the_words_in_every_language(self):
        s = src('MotionFixed.java'); body = s[s.index('TITLE ='):s.index('/**\n     * inverted')]
        text = [''.join(re.findall(r'"((?:[^"\\]|\\.)*)"', part)) for part in re.split(r';|", KEEP', body.replace('", KEEP', '" ; KEEP')) if '"' in part]
        self.assertEqual(len(text), 4)
        files = sorted(I18N.glob('*.tsv')); self.assertGreaterEqual(len(files), 7)
        for f in files:
            rows = dict(l.split('\t')[:2] for l in f.read_text(encoding='utf-8').splitlines() if '\t' in l and not l.startswith('#'))
            for t in text:
                with self.subTest(f.name, text=t[:40]): self.assertTrue(rows.get(t))


if __name__ == '__main__':
    unittest.main()
