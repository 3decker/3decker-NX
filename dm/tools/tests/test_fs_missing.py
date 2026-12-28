"""The files a game asked for and did not get, named before its own abort (dm/host/fs_missing.h, the same file in s2/): dm/host/tests/t_fs_missing.c on any PC with a C compiler"""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
CC = next((c for c in ('clang', 'cc', 'gcc') if shutil.which(c)), None)


class Missing(unittest.TestCase):
    @unittest.skipUnless(CC, 'no C compiler')
    def test_c(self):
        with tempfile.TemporaryDirectory() as d:
            exe = str(Path(d) / 't.exe')
            subprocess.run([CC, '-std=gnu11', '-O1', '-Wall', '-Werror', '-o', exe, str(REPO / 'dm/host/tests/t_fs_missing.c'), '-lpthread'], check=True)
            r = subprocess.run([exe], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 't_fs_missing: ok'), r.stdout + r.stderr)

    def test_wired(self):
        for t in ('dm', 's2/dm'):
            fs = (REPO / t / 'host/hle_fs.c').read_text(encoding='utf-8'); sdk = (REPO / t / 'host/hle_sdk16.c').read_text(encoding='utf-8')
            self.assertIn('fs_missing_note(&g_fsmiss, path);', fs, t); self.assertIn('fs_container_note(&g_fsmiss, path);', fs, t); self.assertIn('fs_missing_say();', sdk, t)
            self.assertEqual((REPO / t / 'host/fs_missing.h').read_bytes().replace(b'\r', b''), (REPO / 'dm/host/fs_missing.h').read_bytes().replace(b'\r', b''))


if __name__ == '__main__': unittest.main()
