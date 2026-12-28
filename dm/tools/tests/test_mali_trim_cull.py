"""The Mali replay's per-vertex block within 8 clip and cull distances (dm/host/tests/t_android_mali_trimcull.c), built and run with the PC's compiler."""
import pathlib
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[3]
CC = next((c for c in ('cc', 'clang', 'gcc') if shutil.which(c)), None)


class TrimCull(unittest.TestCase):
    @unittest.skipUnless(CC, 'no C compiler')
    def test_trim(self):
        with tempfile.TemporaryDirectory() as t:
            exe = pathlib.Path(t) / 't.exe'
            r = subprocess.run([CC, '-O1', '-w', '-o', str(exe), str(ROOT / 'dm/host/tests/t_android_mali_trimcull.c'),
                                str(ROOT / 'dm/gfx/vk_android_mali/vka_spvpatch.c')], capture_output=True, text=True, encoding='utf-8', errors='replace')
            self.assertEqual(r.returncode, 0, r.stderr[-2000:])
            r = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stdout)


if __name__ == '__main__':
    unittest.main()
