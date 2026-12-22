"""Peanuts Local: the room code (dev.peanuts.local.RoomCode, CONTRACT C4). RoomCodeJvmTest checks the contract's vectors both ways and its invalid
inputs, the reading rules (case, spaces, '-', I/L/O), lengths and top bits, every range at its edges, and the Join field's addresses and sentences.
The JVM part is skipped without a JDK."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
import sys as _sys
from pathlib import Path as _Path
_sys.path.append(str(_Path(__file__).resolve().parents[2] / 'dm/tools/tests'))
import javarun  # noqa: E402  (UTF-8 javac/java and a timeout on every OS)

REPO = Path(__file__).resolve().parents[2]
APP = REPO / 'android/app/src'
CODE = APP / 'main/java/dev/peanuts/local/RoomCode.java'
TEST = APP / 'jvmtest/java/dev/peanuts/local/RoomCodeJvmTest.java'


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Jvm(unittest.TestCase):
    def test_room_code(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', str(d), str(CODE), str(TEST)], check=True, capture_output=True, text=True)
            r = javarun.run(['java', '-cp', str(d), 'dev.peanuts.local.RoomCodeJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.strip(), 'ok')


if __name__ == '__main__':
    unittest.main()
