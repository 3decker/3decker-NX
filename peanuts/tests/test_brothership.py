"""Mario & Luigi: Brothership (01006D0017F7A000), reports #7869, #4217 and #4801: freed small Unreal blocks are kept for a while (DM_UE_KEEP_FREED, hle_uemalloc.c), in this game alone."""
import platform, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GAME = '01006D0017F7A000'
ARM = sys.platform.startswith('linux') and platform.machine() in ('aarch64', 'arm64')
CC = 'cc' if ARM else 'aarch64-linux-gnu-gcc'


class Brothership(unittest.TestCase):
    @unittest.skipUnless(shutil.which(CC) and (ARM or shutil.which('qemu-aarch64')), 'needs an ARM64 compiler, and qemu-aarch64 elsewhere than on ARM64 Linux')
    def test_host(self):
        with tempfile.TemporaryDirectory() as d:
            h = subprocess.run([sys.executable, str(ROOT / 'dm/games/game.py'), 'header', GAME, str(Path(d, 'game_profile.h'))], capture_output=True, text=True, encoding='utf-8')
            self.assertEqual(h.returncode, 0, h.stderr)
            exe = str(Path(d, 'kept'))
            b = subprocess.run([CC, '-std=gnu11', '-O1', '-w', '-D_GNU_SOURCE', '-D__ANDROID__=1', '-include', 'stdbool.h', '-ffunction-sections', '-fdata-sections', '-I', d, '-I', str(ROOT / 'dm/host'),
                                str(ROOT / 'dm/host/tests/t_ue_heap_kept.c'), '-o', exe, '-Wl,--gc-sections', '-lpthread', '-lm'], capture_output=True, text=True)
            self.assertEqual(b.returncode, 0, b.stderr[-3000:])
            for how in ([], ['--off'], ['--states']):
                with self.subTest(how=how):
                    r = subprocess.run([*([] if ARM else ['qemu-aarch64', '-L', '/usr/aarch64-linux-gnu']), exe, *how], capture_output=True, text=True, timeout=120)
                    self.assertEqual((r.returncode, r.stdout.strip().splitlines()[-1:]), (0, ['ok']), r.stdout + r.stderr)

    def test_profile(self):
        on = [f.parent.name for f in (ROOT / 'dm/games').glob('*/game.tsv') if any(l.startswith('recommend\t') and 'option.DM_UE_KEEP_FREED=on' in l for l in f.read_text(encoding='utf-8').splitlines())]
        self.assertEqual(on, [GAME])


if __name__ == '__main__':
    unittest.main()
