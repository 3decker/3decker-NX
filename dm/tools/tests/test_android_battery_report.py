"""3DECKER-NX: a report's battery_power and battery_temp lines (BatteryPower.java, BatteryWatch.java): android/app/src/jvmtest's BatteryPowerJvmTest (skipped without a JDK), and
that they are read off the drawing thread, only with a game on the screen, and said to the player in the sheet, in every language and in PRIVACY.md."""
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))   # python -I leaves the script folder out
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / 'android/app/src/main/java/dev/nxnative/android'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/BatteryPowerJvmTest.java'
I18N = REPO / 'android/app/src/main/assets/3decker-nx/i18n'


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Jvm(unittest.TestCase):
    def test_lines(self):
        with tempfile.TemporaryDirectory() as t:
            r = javarun.run(['javac', '-encoding', 'UTF-8', '-sourcepath', str(SRC.parents[2]), '-d', t, str(SRC / 'BatteryPower.java'), str(SRC / 'Feedback.java'), str(TEST)],
                            capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = javarun.run(['java', '-cp', t, 'dev.nxnative.android.BatteryPowerJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertTrue(r.stdout.startswith('ok '), r.stdout)


class Wiring(unittest.TestCase):
    def read(self, n):
        return (SRC / n).read_text(encoding='utf-8')

    def test_every_console_says_it(self):
        f = self.read('FeedbackFlow.java')
        self.assertIn('f.putAll(BatteryPower.facts(last));', f[f.index('static Map<String, String> facts('):])
        self.assertIn('f.putAll(BatteryWatch.switch2(a, id));', f)
        self.assertIn('f.putAll(BatteryWatch.other(a, console, path));', f)
        app = self.read('NxApp.java')
        self.assertLess(app.index('AllGamesPlay.install(this);'), app.index('BatteryWatch.install(this);'))   # it knows the game first

    def test_read_apart_and_seldom(self):
        w = self.read('BatteryWatch.java')
        self.assertIn('THREAD_PRIORITY_BACKGROUND', w)
        self.assertGreaterEqual(int(re.search(r'STEP_MS = ([\d_]+);', w).group(1)), 5000)
        self.assertIn('void pause() { thread().removeCallbacks(this);', w)
        s = self.read('SessionStats.java')
        self.assertIn('now - batteryAt >= BatteryWatch.STEP_MS', s)
        self.assertNotIn('BATTERY_PROPERTY', s)   # no reading on the thread that ticks

    def test_automatic_tuning_takes_the_last_reading(self):
        w, a = self.read('BatteryWatch.java'), self.read('AutoAdjust.java')
        self.assertIn('in.watts = BatteryWatch.watts();', a)
        self.assertRegex(a, r'windowAt < 2_000\) \{ BatteryWatch\.ask\(c\); return; \}')   # between two windows, so each has one of its own
        self.assertRegex(w, r'static double watts\(\) \{ return live\.take\(SystemClock\.elapsedRealtime\(\)\); \}')   # its thread asks the phone nothing
        self.assertEqual(w.count('BATTERY_PROPERTY_CURRENT_NOW'), 1)   # one place reads, at most every 5 s whoever wants it
        self.assertIn('t - lastAt < BatteryPower.READ_MS) return last;', w)
        p = self.read('BatteryPower.java')
        read, fresh = (int(x.replace('_', '')) for x in re.search(r'READ_MS = ([\d_]+), FRESH_MS = ([\d_]+);', p).groups())
        settle = int(re.search(r'SETTLE_MS = ([\d_]+)', self.read('AdjustPlan.java')).group(1).replace('_', ''))
        self.assertGreaterEqual(read, 4900)
        self.assertTrue(read < fresh <= settle - 4000)   # from well after a change

    def test_only_what_was_approved(self):
        both = self.read('BatteryWatch.java') + self.read('BatteryPower.java')
        for no in ('EXTRA_LEVEL', 'EXTRA_HEALTH', 'PROPERTY_CAPACITY', 'CYCLE', 'SERIAL', 'currentTimeMillis'):
            self.assertNotIn(no, both)
        self.assertEqual(set(re.findall(r'"(battery_\w+)"', both)), {'battery_power', 'battery_temp'})

    def test_said_in_every_language(self):
        note = re.search(r'BATTERY_NOTE = "(.*)";', self.read('FeedbackFlow.java')).group(1).replace('\\"', '"')
        self.assertIn('t(a, BATTERY_NOTE)', self.read('FeedbackFlow.java'))
        for table in sorted(I18N.glob('*.tsv')):
            rows = [l.split('\t') for l in table.read_text(encoding='utf-8').splitlines() if l.startswith(note + '\t')]
            self.assertEqual(len(rows), 1, table.name)
            for word in ('battery_', 'not available', 'charging'):
                self.assertIn(word, rows[0][1], table.name)
        p = (REPO / 'PRIVACY.md').read_text(encoding='utf-8')
        for words in ('cuánta energía gastó el teléfono en la última partida', 'how much power the phone used in the last session'):
            self.assertIn(words, p)
        self.assertEqual(p.count('battery_power'), 2)


if __name__ == '__main__':
    unittest.main()
