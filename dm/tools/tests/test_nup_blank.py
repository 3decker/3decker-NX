"""3DECKER-NX: a .nup whose copy was cut is told apart (Nup.blank, FileCheck): NupBlankJvmTest on the JVM. Skipped without a JDK or a Python with zstd"""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
import javarun
import test_nup

REPO = Path(__file__).resolve().parents[3]


@unittest.skipUnless(shutil.which('javac') and shutil.which('java') and test_nup.have_zstd(), 'no JDK, or no zstd')
class Blank(unittest.TestCase):
    def test_jvm(self):
        src = REPO / 'android/app/src/main/java/dev/nxnative/android'
        tst = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android'
        with tempfile.TemporaryDirectory() as d:
            t = Path(d)
            (t / 'BuildConfig.java').write_text(test_nup.Launcher.STUB, encoding='utf-8', newline='')
            r = javarun.run(['javac', '-encoding', 'UTF-8', '-d', str(t / 'classes')]
                            + [str(src / f'{c}.java') for c in ('Nup', 'Lz4b', 'Nsp', 'Zstd', 'Pack', 'DumpLayout', 'BuildCheck', 'RomfsCheck', 'Profile', 'ShaderLibs', 'PickedPath', 'CopyPlan', 'FileCheck')]
                            + [str(tst / 'NupJvmTest.java'), str(tst / 'NupBlankJvmTest.java'), str(t / 'BuildConfig.java')], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            (t / 'run').mkdir()
            r = javarun.run(['java', '-cp', str(t / 'classes'), 'dev.nxnative.android.NupBlankJvmTest', str(REPO), str(t / 'run'), sys.executable], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout[-2000:] + r.stderr[-2000:])
            self.assertRegex(r.stdout, r'^ok \d+')


if __name__ == '__main__':
    unittest.main()
