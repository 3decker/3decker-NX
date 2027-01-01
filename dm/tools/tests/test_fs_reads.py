"""The crash report's lines about the game files read last (dm/host/fs_reads.h): dm/host/tests/t_fs_reads.c on any PC with a C compiler, and the line with the newest reads goes whole
through the report's cleaner's patterns for a file's and a path's name (Feedback.java FILE_EXT)."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
CC = next((c for c in ('clang', 'cc', 'gcc') if shutil.which(c)), None)


@unittest.skipUnless(CC, 'no C compiler')
class Reads(unittest.TestCase):
    def test_c(self):
        with tempfile.TemporaryDirectory() as d:
            exe = str(Path(d) / 't.exe')
            subprocess.run([CC, '-std=gnu11', '-O1', '-w', '-o', exe, str(REPO / 'dm/host/tests/t_fs_reads.c'), str(REPO / 'dm/peanuts/import/nx_crypto.c'), '-lpthread'], check=True)
            r = subprocess.run([exe], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stdout)
        lines = [l for l in r.stdout.splitlines() if 'last reads of game files' in l]
        self.assertTrue(lines)
        for l in lines: self.assertNotRegex(l, r'[/\\]|\.\w')


if __name__ == '__main__':
    unittest.main()
