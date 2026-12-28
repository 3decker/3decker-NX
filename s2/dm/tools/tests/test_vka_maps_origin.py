"""The log says once, before the process runs out of memory maps, whose the maps are (Ocarina of Time on Qualcomm's driver, #3457: 65,056 maps outside the guest block, then
std::bad_alloc, and nothing about what they were). The policy and the sums: dm/host/tests/t_android_mapbudget.c, run here too, since its Makefile is not run on Windows."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
import hostcc  # the POSIX calls a Windows C library lacks

ROOT = Path(__file__).resolve().parents[3]


class MapsOrigin(unittest.TestCase):
    @unittest.skipUnless(shutil.which('clang'), 'no clang')
    def test_the_budget_and_the_origins(self):
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / 'maps.exe'
            r = hostcc.run(['clang', '-O1', '-g', '-Wall', '-Werror', '-Wno-unused-function', '-fsanitize=address,undefined', '-I', str(ROOT / 'dm/host'), '-o', str(exe),
                            str(ROOT / 'dm/host/tests/t_android_mapbudget.c')], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            r = subprocess.run([str(exe)], capture_output=True, text=True, timeout=120)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_the_line_is_in_every_log(self):
        s = (ROOT / 'dm/gfx/vk_android/vka_mem.c').read_text(encoding='utf-8')
        tick = s[s.index('static void maps_tick('):s.index('static void *maps_main(')]
        self.assertIn(' VLOG("memory maps by origin: ', tick)   # not VLOGQ: that one only prints with its log group on
        self.assertLess(tick.index('memory maps by origin: '), tick.index('vkmb_shed('))   # before the budget's work, which can take long
        java = ROOT.parent / 'android/app/src/main/java/dev/nxnative/android/Feedback.java'
        if java.exists(): self.assertIn('bmemory maps by origin: ', java.read_text(encoding='utf-8'))   # and in a report


if __name__ == '__main__': unittest.main()
