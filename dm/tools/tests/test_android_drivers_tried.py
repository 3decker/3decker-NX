"""3DECKER-NX: a report of a crash, a wrong picture or a slow game first asks to try at least 3 GPU drivers (DriversTried.java, with android/app/src/jvmtest's
DriversTriedJvmTest), and never stops the player from sending it. The JVM part is skipped without a JDK."""
import shutil
import tempfile
import unittest
from pathlib import Path
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / 'android/app/src/main/java/dev/nxnative/android'
S2 = REPO / 's2/android/app/src/main/java/dev/nxnative/android'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/DriversTriedJvmTest.java'


class Wiring(unittest.TestCase):
    def test_flow(self):
        f = (SRC / 'FeedbackFlow.java').read_text(encoding='utf-8')
        ask = f[f.index('private static void driverLine('):f.index('private static void show(')]
        self.assertIn('DriversTried.advise(k, ', ask)
        self.assertNotIn('Sheet(a)', ask, 'one line on the report, never a window before it')
        self.assertIn('if (id == null && !s2) return;', ask, "not for the other consoles' emulators")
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

    def test_switch2_play_counts(self):
        """The Switch 2 side says the driver of each play session once: in start() itself, past the GPU check (it reads the settings too, then starts again) and the shader
        layer's own wait; no Prepare step says one"""
        g = (S2 / 'GameActivity.java').read_text(encoding='utf-8')
        call = 'S2Hooks.played(this, id, pack.application);'
        self.assertEqual(g.count(call), 1)
        start = g[g.index('    private void start() {'):]
        at = start.index(call)
        for before in ('if (readinessHold(id)) return;', 'if (!layerReady) { prepareLayer(', 'String gpuNote = settingsEnv(id, env);'):
            self.assertLess(start.index(before), at, before)
        others = [f.name for f in S2.rglob('*.java') if f.name not in ('GameActivity.java', 'S2Hooks.java') and 'S2Hooks.played' in f.read_text(encoding='utf-8')]
        self.assertEqual(others, [])
        hooks = (S2 / 'S2Hooks.java').read_text(encoding='utf-8')
        self.assertIn('BiConsumer<Context, String[]> played;', hooks)
        self.assertIn('GpuDriver.selected(c, titleId)', hooks[hooks.index('static void played('):])
        app = (SRC / 'S2.java').read_text(encoding='utf-8')
        self.assertIn('getField("played")', app)
        self.assertIn('SessionStats.started(c, x[0], x[1])', app)

    def test_switch2_report_says_how_many(self):
        f = (SRC / 'FeedbackFlow.java').read_text(encoding='utf-8')
        s2 = f[f.index('static void switch2('):f.index('static final Feedback.Kind[] OTHER_KINDS')]
        self.assertIn('int tried = SessionStats.driversTried(a, id);', s2)
        self.assertIn('if (tried > 0) f.put("drivers_tried", String.valueOf(tried));', s2)
        self.assertNotIn('DriversTried.names', s2, 'never their names')
        ask = f[f.index('private static void driverLine('):f.index('private static void show(')]
        self.assertIn('DriversTried.count(f.get("drivers_tried"))', ask, 'the notice shows and stops by the same number')
        self.assertNotIn('s2 ? -1', ask)

    def test_notice_names_the_recommended_driver(self):
        """For Switch 1 only: the advice comes from reports of Switch 1 games"""
        f = (SRC / 'FeedbackFlow.java').read_text(encoding='utf-8')
        ask = f[f.index('private static void driverLine('):f.index('private static void show(')]
        self.assertIn('s2 ? null : FirstSteps.advice(a, id)', ask)
        self.assertIn('!SessionStats.triedAdvised(a, id, adv)', ask)
        row = 'Recommended for this phone, and not tried with this game yet: {}'
        self.assertIn('"' + row + '"', ask)
        for lang in ('ar', 'vi', 'ru', 'es', 'fr', 'id', 'ko', 'pt', 'th'):
            table = (REPO / f'android/app/src/main/assets/3decker-nx/i18n/{lang}.tsv').read_text(encoding='utf-8')
            rows = [l.split('\t') for l in table.splitlines() if l.startswith(row + '\t')]
            self.assertEqual(len(rows), 1, lang)
            self.assertIn('{}', rows[0][1], lang)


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
