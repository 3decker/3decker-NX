"""3DECKER-NX: a report of a crash, a wrong picture or a slow game first asks to try at least 3 GPU drivers (DriversTried.java, with android/app/src/jvmtest's
DriversTriedJvmTest), and never stops the player from sending it. The JVM part is skipped without a JDK."""
import shutil
import tempfile
import unittest
from pathlib import Path
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / 'android/app/src/main/java/dev/nxnative/android'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/DriversTriedJvmTest.java'


class Wiring(unittest.TestCase):
    def test_flow(self):
        f = (SRC / 'FeedbackFlow.java').read_text(encoding='utf-8')
        ask = f[f.index('private static boolean triedFirst('):f.index('private static void questions(')]
        self.assertIn('send.run()', ask, 'Send it anyway goes on with the report')
        self.assertIn('if (id == null && !s2) return false;', ask, "not for the other consoles' emulators")
        self.assertIn('endsWith("GameActivity")', ask, 'no driver page over a running game')

    def test_a_report_says_only_how_many(self):
        f = (SRC / 'FeedbackFlow.java').read_text(encoding='utf-8')
        facts = f[f.index('static Map<String, String> facts('):f.index('static final String STUTTER_NOTE')]
        self.assertIn('f.put("drivers_tried", String.valueOf(tried))', facts)
        self.assertNotIn('DriversTried.names', facts, 'never their names')
        for words in ('cuántos drivers diferentes probaste', 'how many different drivers you tried'):
            self.assertIn(words, (REPO / 'PRIVACY.md').read_text(encoding='utf-8'))

    def test_only_play_counts(self):
        g = (SRC / 'GameActivity.java').read_text(encoding='utf-8')
        self.assertIn('if (!dev.peanuts.build.ShaderCapture.active(this)) SessionStats.started(this, id);', g)


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class DriversTriedJvm(unittest.TestCase):
    def test_jvm(self):
        with tempfile.TemporaryDirectory() as d:
            r = javarun.run(['javac', '-encoding', 'UTF-8', '-sourcepath', str(SRC.parents[2]), '-d', d, str(SRC / 'DriversTried.java'), str(SRC / 'Feedback.java'), str(TEST)],
                            capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            r = javarun.run(['java', '-cp', d, 'dev.nxnative.android.DriversTriedJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.strip(), 'ok')


if __name__ == '__main__':
    unittest.main()
