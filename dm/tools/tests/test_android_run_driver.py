"""3DECKER-NX: a report's driver line names the driver the run had (RunDriver.java, from the run's log, with android/app/src/jvmtest's RunDriverJvmTest), not one the
player picked since (report #7919). The JVM part is skipped without a JDK."""
import shutil
import tempfile
import unittest
from pathlib import Path
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / 'android/app/src/main/java/dev/nxnative/android'
S2 = REPO / 's2/android/app/src/main/java/dev/nxnative/android'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/RunDriverJvmTest.java'


class Wiring(unittest.TestCase):
    def test_every_report_asks_the_log_first(self):
        f = (SRC / 'FeedbackFlow.java').read_text(encoding='utf-8')
        facts = f[f.index('static Map<String, String> facts('):f.index('static final String STUTTER_NOTE')]
        self.assertIn('RunDriver.of(lastLog(c, id))', facts)
        self.assertIn('f.put("driver", ran != null ? ran :', facts)
        s2 = f[f.index('static void switch2('):f.index('static final Feedback.Kind[] OTHER_KINDS')]
        self.assertIn('RunDriver.of(in.get("log")', s2)
        self.assertIn('f.put("driver", ran != null ? ran :', s2)
        crash = f[f.index('Map<String, String> extra, java.io.File log) {'):f.index('private static void show(Activity a, String id')]
        self.assertLess(crash.index('f.putAll(extra)'), crash.index('RunDriver.of(log)'))

    def test_the_lines_it_reads_are_written(self):
        """The launchers' and the engines' own words: a change there has to come here too"""
        for s in (SRC, S2):
            self.assertIn('" (picked in the launcher;', (s / 'GameActivity.java').read_text(encoding='utf-8'), s)
            g = (s / 'GpuDriver.java').read_text(encoding='utf-8')
            self.assertIn('"GPU driver: " + i.label() + " (" + i.dir + ")"', g, s)
            self.assertIn('env.add("DM_VK_DRIVER=" + i.dir.getPath());', g, s)
        for c in ('dm/gfx/vk_android', 'dm/gfx/vk_android_mali', 's2/dm/gfx/vk_android'):
            t = (REPO / c / 'vka_dev.c').read_text(encoding='utf-8')
            self.assertIn('"driver: %s (%s), driver ID %d, conformance', t, c)
            self.assertIn('"custom (DM_VK_DRIVER)" : "the system\'s"', t, c)
        self.assertIn('"[nxlaunch] env %s=%s\\n"', (REPO / 'android/app/src/main/cpp/nxlaunch.c').read_text(encoding='utf-8'))

    def test_the_lines_it_reads_still_go_in_a_report(self):
        """report_lines.py would take a long text of this class for a new line of the log, and keep the old line out"""
        n = (SRC / 'NewLines.java').read_text(encoding='utf-8')
        for l in ('env DM_VK_DRIVER=', 'picked in the launcher', 'the system driver is used"'): self.assertNotIn(l, n)


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class RunDriverJvm(unittest.TestCase):
    def test_jvm(self):
        with tempfile.TemporaryDirectory() as d:
            r = javarun.run(['javac', '-encoding', 'UTF-8', '-d', d, str(SRC / 'RunDriver.java'), str(TEST)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            r = javarun.run(['java', '-cp', d, 'dev.nxnative.android.RunDriverJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.strip(), 'ok')


if __name__ == '__main__':
    unittest.main()
