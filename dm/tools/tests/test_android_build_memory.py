"""3DECKER-NX: BuildMemory's worker counts under Android 17's memory limit for each app, on the JVM (BuildMemoryJvmTest): nothing changes without a limit, a limit
only takes workers away, and which files the limit is read from. Skipped without a JDK."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
APP = REPO / 'android/app/src'
SRC = APP / 'main/java/dev/peanuts/build/BuildMemory.java'
TEST = APP / 'jvmtest/java/dev/peanuts/build/BuildMemoryJvmTest.java'


class BuildMemory(unittest.TestCase):
    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
    def test_plan(self):
        with tempfile.TemporaryDirectory(prefix='buildmemory_') as t:
            javarun.run(['javac', '-Xlint:all', '-Werror', '-d', t + '/classes', str(SRC), str(TEST)], check=True)
            r = javarun.run(['java', '-cp', t + '/classes', 'dev.peanuts.build.BuildMemoryJvmTest', t + '/cgroup'], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr)

    def test_callers(self):   # every plan of the packer is made for the limit
        s = (APP / 'ondevice/java/dev/nxnative/android/PackService.java').read_text(encoding='utf-8')
        self.assertEqual(s.count('BuildMemory.plan('), s.count('BuildMemory.limitNow('))


if __name__ == '__main__':
    unittest.main()
