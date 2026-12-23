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
            r = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', d, *map(str, files)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = javarun.run(['java', '-cp', d, f'dev.nxnative.android.{test}'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(r.stdout.strip(), 'ok')

    def test_driver_for_another_gpu(self):
        self.run_jvm('DriverGpuJvmTest', 'DriverGpu')


if __name__ == '__main__':
    unittest.main()
