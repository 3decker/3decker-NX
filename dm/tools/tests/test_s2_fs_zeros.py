"""The Switch 2 host: many game files that begin with zeros are named before the game's own abort, in the line the launcher reads as a damaged game file (fs_zeros.h)."""  # 3DECKER-NX
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
HOST = ROOT / 's2/dm/host'


class FsZeros(unittest.TestCase):
    def test_count(self):
        cc = shutil.which('clang') or shutil.which('gcc')
        if not cc: self.skipTest('no C compiler')
        with tempfile.TemporaryDirectory() as t:
            exe = Path(t) / 't.exe'; subprocess.run([cc, '-std=gnu11', '-Wall', '-Wextra', '-Werror', '-I', str(HOST), str(HOST / 'tests/t_fs_zeros.c'), '-o', str(exe)], check=True)
            subprocess.run([str(exe)], check=True)

    def test_the_launcher_reads_the_line(self):
        src = (HOST / 'hle_fs.c').read_text(encoding='utf-8')
        say = src[src.index('void fs_missing_say(void)'):src.index('void fs_missing_crash(void)')]
        line = '[dm] ' + re.search(r'LOG\("(\[RED\] fs: the game file [^"]*)"', say)[1].replace('%s', 'content:/Tex/A.bntx.zs').replace('%u', '7')
        java = (ROOT / 'android/app/src/main/java/dev/nxnative/android/LogDigest.java').read_text(encoding='utf-8')
        rx = re.search(r'FILE_DAMAGED_RX = Pattern\.compile\("((?:[^"\\]|\\.)*)"', java)[1].replace('\\\\', '\\')
        self.assertRegex(line, rx)
        self.assertEqual(src.count('fs_zeros_note(&g_fszeros, path, h);'), 2)   # a folder's file and an image's


if __name__ == '__main__': unittest.main()
