"""What the log says of the threads once no picture comes (hle_thread.c stopped_report, dm/host/tests/t_stopped.c): the main thread's stack while it yields, who holds a mutex another thread
waits for, and where a thread runs that makes no system call. Reports #4006 (Dying Light), #4254 and #3144 (Crysis 2 and Remastered) had these three blank. The real hle_thread.c runs, for arm64.
And the lines stay on the phone: Feedback.java's logKinds has not their word."""
from pathlib import Path
import platform
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
ARM = platform.machine() == 'aarch64'
CC = 'cc' if ARM else 'aarch64-linux-gnu-gcc'


class StoppedPicture(unittest.TestCase):
    @unittest.skipUnless(shutil.which(CC) and (ARM or shutil.which('qemu-aarch64')), 'needs a Linux arm64 compiler and qemu-aarch64')
    def test_lines(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            shutil.copy(ROOT / 'dm/peanuts/profile/game_profile_generic.h', d / 'game_profile.h')
            subprocess.run([CC, '-O1', '-w', '-D__ANDROID__=1', '-DDM_RUNTIME_PROFILE', '-include', 'stdbool.h', f'-I{ROOT}/dm/host', f'-I{d}', f'-I{ROOT}/dm/peanuts/profile', '-static', '-Wl,--unresolved-symbols=ignore-all', '-o', d / 't',
                            ROOT / 'dm/host/tests/t_stopped.c', '-lpthread', '-lm'], check=True)
            r = subprocess.run(([] if ARM else ['qemu-aarch64']) + [str(d / 't')], capture_output=True, text=True, timeout=120)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_started_and_kept_on_the_phone(self):
        self.assertIn('dm_stopped_watch_start();', (ROOT / 'dm/host/main.c').read_text(encoding='utf-8'))
        j = (ROOT / 'android/app/src/main/java/dev/nxnative/android/Feedback.java').read_text(encoding='utf-8')
        kind = re.search(r'KIND_WAITS = Pattern.compile\("(.*?)"\)', j)[1].replace('\\\\', '\\')
        for f, said in (('dm/host/hle_thread.c', 'stopped picture: %.0f s: %s'), ('dm/gfx/nvn/nvn_dirty.c', 'write that never ended: page %#lx'), ('s2/dm/gfx/nvn/nvn_dirty.c', 'write that never ended: page %#lx')):
            self.assertIn('LOG("' + said, (ROOT / f).read_text(encoding='utf-8'))
            self.assertRegex('[dm] ' + said, kind)
        # With DM_STALL_DUMP the stack of a thread that is in no wait is new since 2.0.4: of the same kind. A waiting thread's line is as it was
        c = (ROOT / 'dm/host/hle_thread.c').read_text(encoding='utf-8')
        old, new = '[dm]   %#x guest stack:', '[dm] stopped picture: %#x guest stack:'
        self.assertIn(f'waits ? "{old}" : "{new}"', c)
        self.assertRegex(new, kind)
        self.assertNotRegex(old, kind)
        self.assertNotIn('waits', re.search(r'logKinds = "(.*?)"', j)[1].split())


if __name__ == '__main__':
    unittest.main()
