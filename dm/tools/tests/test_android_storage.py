"""The launcher's Settings > Storage (StorageScan.java with android/app/src/jvmtest's StorageScanJvmTest; StorageUi shows it on the phone): the save guard, what the
scan lists and keeps, Remove game data, and a deletion that leaves every save as it was. Also checks that the file names StorageScan repeats still match the classes
that write them. The JVM part is skipped without a JDK."""
import re
import shutil
import subprocess
import tempfile
import os
import unittest
from pathlib import Path
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / 'android/app/src/main/java/dev/nxnative/android'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/StorageScanJvmTest.java'


class StorageNames(unittest.TestCase):
    def test_names_match(self):
        scan = (SRC / 'StorageScan.java').read_text(encoding='utf-8')

        def const(text, name):
            m = re.search(r'\b' + name + r'\s*=\s*"([^"]*)"', text)
            self.assertIsNotNone(m, name)
            return m.group(1)
        pz, dz, lp = (SRC / 'PackZip.java').read_text(encoding='utf-8'), (SRC / 'DriverZip.java').read_text(encoding='utf-8'), (SRC / 'LogProvider.java').read_text(encoding='utf-8')
        self.assertEqual(const(scan, 'PACK_PARTIAL'), const(pz, 'PARTIAL'))
        self.assertEqual(const(scan, 'PACK_REPLACED'), const(pz, 'REPLACED'))
        self.assertIn('id.matches(TITLE + "\\\\.[1-9]")', scan)   # tools/pc-prep/phone.ps1's names for what it could not delete
        self.assertIn('"$target.$n.replaced"', (REPO / 'tools/pc-prep/phone.ps1').read_text(encoding='utf-8'))
        self.assertIn('p.importance < ActivityManager.RunningAppProcessInfo.IMPORTANCE_CACHED', (SRC / 'StorageUi.java').read_text(encoding='utf-8'))
        self.assertEqual(const(scan, 'DRIVER_INSTALLING'), const(dz, 'INSTALLING'))
        self.assertEqual(const(scan, 'DRIVER_REPLACED'), const(dz, 'REPLACED'))
        self.assertEqual(const(scan, 'DIGEST'), const(lp, 'DIGEST'))


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class StorageScanJvm(unittest.TestCase):
    @unittest.skipIf(os.name == 'nt', 'StorageScanJvmTest makes symlinks (Windows needs admin or Developer Mode)')
    def test_jvm(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            r = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', str(d / 'classes'), str(SRC / 'StorageScan.java'), str(SRC / 'CopyPlan.java'),
                                str(TEST)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            (d / 'run').mkdir()
            r = javarun.run(['java', '-cp', str(d / 'classes'), 'dev.nxnative.android.StorageScanJvmTest', str(d / 'run')], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(r.stdout.strip(), 'ok')


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class GameFilesJvm(unittest.TestCase):
    """Remove game's check boxes (GameFiles.java with android/app/src/jvmtest's GameFilesJvmTest)"""
    def test_jvm(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            r = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', str(d / 'classes'), str(SRC / 'GameFiles.java'), str(SRC / 'StorageScan.java'),
                                str(SRC / 'CopyPlan.java'), str(REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/GameFilesJvmTest.java')], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            (d / 'run').mkdir()
            r = javarun.run(['java', '-cp', str(d / 'classes'), 'dev.nxnative.android.GameFilesJvmTest', str(d / 'run')], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(r.stdout.strip(), 'ok')


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class BuildCleanJvm(unittest.TestCase):
    """Clear this build (BuildClean.java with android/app/src/jvmtest's BuildCleanJvmTest): what goes, what stays, what is refused"""
    def test_jvm(self):
        build = REPO / 'android/app/src/main/java/dev/peanuts/build'
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            r = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', str(d / 'classes'), *(str(SRC / n) for n in ('BuildClean.java', 'GameFiles.java', 'StorageScan.java', 'CopyPlan.java')),
                             *(str(build / n) for n in ('Reimport.java', 'FileChoice.java')),
                             str(REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/BuildCleanJvmTest.java')], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            (d / 'run').mkdir()
            r = javarun.run(['java', '-cp', str(d / 'classes'), 'dev.nxnative.android.BuildCleanJvmTest', str(d / 'run')], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(r.stdout.strip().splitlines()[-1], 'ok')

    def test_direct_name(self):
        direct = (REPO / 'android/app/src/main/java/dev/peanuts/build/NspDirect.java').read_text(encoding='utf-8')
        clean = (SRC / 'BuildClean.java').read_text(encoding='utf-8')
        self.assertIn('MANIFEST = "nsp-direct.tsv"', direct)
        self.assertIn('DIRECT_MANIFEST = "nsp-direct.tsv"', clean)


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class S2BuildCleanJvm(unittest.TestCase):
    """Clear this build of a Switch 2 game (s2/'s own BuildClean.java with its jvmtest's S2BuildCleanJvmTest)"""
    def test_jvm(self):
        s2 = REPO / 's2/android/app/src'
        src = s2 / 'main/java/dev/nxnative/android'
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            r = javarun.run(['javac', '-Xlint:all,-try', '-Werror', '-encoding', 'UTF-8', '-d', str(d / 'classes'),
                             *(str(src / (n + '.java')) for n in ('BuildClean', 'StorageScan', 'CopyPlan', 'GpuCacheLease', 'SaveStore', 'Words')),
                             str(s2 / 'jvmtest/java/dev/nxnative/android/S2BuildCleanJvmTest.java')], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            (d / 'run').mkdir()
            r = javarun.run(['java', '-cp', str(d / 'classes'), 'dev.nxnative.android.S2BuildCleanJvmTest', str(d / 'run')], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(r.stdout.strip().splitlines()[-1], 'ok', r.stdout)


if __name__ == '__main__':
    unittest.main()
