"""The app's one JSON reader and writer (dev.peanuts.ctl.Json with android/app/src/jvmtest's JsonJvmTest): what it writes it reads back, the typed reads the
updater and the cheats import use, the depth limit, and text that is not JSON refused. The launcher package keeps no second copy (it had its own reader,
dev.nxnative.android.Json, until the two were merged). The JVM part is skipped without a JDK."""
import shutil
import tempfile
import unittest
from pathlib import Path
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
JAVA = REPO / 'android/app/src/main/java'
SRC = JAVA / 'dev/peanuts/ctl/Json.java'
TEST = REPO / 'android/app/src/jvmtest/java/dev/peanuts/ctl/JsonJvmTest.java'


class One(unittest.TestCase):
    def test_no_second_reader(self):
        self.assertFalse((JAVA / 'dev/nxnative/android/Json.java').exists())
        for n in ('Cheats.java', 'UpdateCheck.java'):
            self.assertIn('import dev.peanuts.ctl.Json;', (JAVA / 'dev/nxnative/android' / n).read_text(encoding='utf-8'), n)


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class JsonJvm(unittest.TestCase):
    def test_jvm(self):
        with tempfile.TemporaryDirectory() as d:
            javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', d, str(SRC), str(TEST)], check=True, capture_output=True, text=True)
            r = javarun.run(['java', '-cp', d, 'dev.peanuts.ctl.JsonJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.strip(), 'ok')


if __name__ == '__main__':
    unittest.main()
