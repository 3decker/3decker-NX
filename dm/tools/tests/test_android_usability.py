"""3DECKER-NX: the launcher's usability helpers, run on the JVM (android/app/src/jvmtest): each has no Android classes."""
import shutil
import tempfile
import unittest
from pathlib import Path

import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / 'android/app/src/main/java/dev/nxnative/android'
TESTS = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android'


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Usability(unittest.TestCase):
    def run_jvm(self, test, *sources):
        with tempfile.TemporaryDirectory() as d:
            files = [SRC / f'{s}.java' for s in sources] + [TESTS / f'{test}.java']
            if 'Readiness' in sources:   # it reads OnlineEnv and BuildConfig
                stub = Path(d) / 'BuildConfig.java'
                stub.write_text('package dev.nxnative.android;\npublic final class BuildConfig { public static final String NX_FLAVOR = "standard"; }\n', encoding='utf-8', newline='')
                files += [stub, REPO / 'android/app/src/main/java/dev/peanuts/online/OnlineEnv.java']
            r = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', d, *map(str, files)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = javarun.run(['java', '-cp', d, f'dev.nxnative.android.{test}'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(r.stdout.strip(), 'ok')

    def test_driver_for_another_gpu(self):
        self.run_jvm('DriverGpuJvmTest', 'DriverGpu')

    def test_which_apk(self):
        self.run_jvm('ApkFitJvmTest', 'ApkFit')

    def test_retro_buttons_look(self):
        self.run_jvm('RetroPadLookJvmTest', 'RetroPadLook')

    def test_report_answers_and_hints(self):
        self.run_jvm('ReportHintsJvmTest', 'ReportHints', 'Feedback', 'Recommend', 'FrameCap', 'Upscalers', 'Readiness', 'SettingKeys', 'KnownDrivers')


class Wiring(unittest.TestCase):
    def test_a_start_without_mods_has_no_cheats(self):
        """Play without cheats (the notice after a crash) sets no_mods: the player's own cheats must stay out of that start too"""
        src = (SRC / 'GameActivity.java').read_text(encoding='utf-8')
        body = src[src.index('private void cheatsEnv('):]
        self.assertIn('ModRuntime.skipStart) return;', body[:body.index('Cheats.builds16')])
        self.assertLess(src.index('ModRuntime.skipStart = getIntent()'), src.index('cheatsEnv(id, pack, packDir, env);'))

    def test_the_report_is_what_the_sheet_shows(self):
        src = (SRC / 'FeedbackFlow.java').read_text(encoding='utf-8')
        self.assertEqual(src.count('Feedback.url(k, title, report.get())'), 2)
        self.assertIn('withElsewhere(report.get(), other[0]', src)


if __name__ == '__main__':
    unittest.main()
