"""dm/host/tests/t_hid.c on Linux too: its Makefile target builds on an arm64 Mac only (the take-overs' arm64 jumps to the big stack). Here the take-overs are plain functions, as
in test_touch_after_mode_switch.py. Among its checks: a game that takes no full key controller gets the Joy-Cons it takes (peanuts-native #4123). Skipped without cc."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_touch_after_mode_switch import GAME, PLAIN, REPO

HOST = REPO / 'dm/host'


@unittest.skipUnless(os.name != 'nt' and shutil.which('cc'), 'needs a C compiler')
class Hid(unittest.TestCase):
    def test_t_hid(self):
        with tempfile.TemporaryDirectory() as t:
            b = Path(t)
            subprocess.run([sys.executable, str(REPO / 'dm/games/game.py'), 'header', GAME, str(b / 'game_profile.h')], check=True, capture_output=True)
            (b / 't.c').write_text(PLAIN + '#include "tests/t_hid.c"\nint plat_sort_stable(void *b, size_t n, size_t size, int (*cmp)(const void *, const void *)) { qsort(b, n, size, cmp); return 0; }\n'
                                   'int dm_gfx_ctl(const char *line) { return 0; }\nvoid dm_gfx_ctl_env(const char *k, const char *v) {}\nvoid dm_state_ctl(int load, const char *path) {}\n', encoding='utf-8')
            r = subprocess.run(['cc', '-std=gnu11', '-O1', '-w', '-D_GNU_SOURCE', '-D__ANDROID__=1', '-D__aarch64__=1', '-D_ASM_X86_SIGCONTEXT_H', '-include', 'stdbool.h', '-I', str(b), '-I', str(HOST),
                                '-o', str(b / 't'), str(b / 't.c'), str(HOST / 'hle_haptics.c'), '-lpthread', '-lm'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr[-3000:])
            r = subprocess.run([str(b / 't')], capture_output=True, text=True, cwd=b, env={**os.environ, 'TMPDIR': t}, timeout=120)
            self.assertEqual(r.returncode, 0, (r.stdout + r.stderr)[-3000:])


if __name__ == '__main__':
    unittest.main()
