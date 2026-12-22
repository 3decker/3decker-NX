"""SettingsCode.java: a game's performance settings as a shareable code and back; only the settings and types the app reads get in. The reports
repository's tools/weekly.py reads the same codes for community.json. Skipped without a JDK."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / 'android/app/src/main/java/dev/nxnative/android/SettingsCode.java'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/SettingsCodeJvmTest.java'


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Code(unittest.TestCase):
    def test_round_trip_and_refusals(self):
        with tempfile.TemporaryDirectory() as t:
            javarun.run(['javac', '-encoding', 'UTF-8', '-d', t, str(SRC), str(SRC.with_name('SettingKeys.java')), str(SRC.with_name('FrameCap.java')), str(TEST)], check=True)
            r = javarun.run(['java', '-cp', t, 'dev.nxnative.android.SettingsCodeJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            out = dict(l.split('\t', 1) for l in r.stdout.splitlines())
            self.assertTrue(out['code'].startswith('3DNX1.'))
            self.assertEqual(out['back'], '0100000000010000 {fps_cap=30, ndsr_sharp=0.5, opt_DM_FAST=false, ram_saver=true, scene_res=720p}')
            self.assertEqual(out['none'], 'null')
            self.assertEqual(out['bad'], ' '.join(['null'] * 8))


if __name__ == '__main__':
    unittest.main()
