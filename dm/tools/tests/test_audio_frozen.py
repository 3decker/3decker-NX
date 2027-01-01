"""Sound after a long sleep: dm/host/tests/t_audio_frozen.c plays two outputs through a stand-in for Android's shared endpoint, which freezes. Built from both hosts'
hle_audio.c as they are; on Windows with the few POSIX names it lacks. 3DECKER-NX: with the fix ported from Peanuts Native #4072 (GPL-3.0)."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
TEST = ROOT / 'dm/host/tests/t_audio_frozen.c'
CLOSED = ROOT / 'dm/host/tests/t_audio_closed.c'   # the calls on an output that is not open, with the same stand-ins
# the system headers first: mingw's have arm64 assembly of their own, and plat.h asks for an Android arm64 build
PRE = '''
#ifdef _WIN32
#include <windows.h>
#include <mmsystem.h>
#define setenv(k, v, o) _putenv_s(k, v)
#endif
#include <io.h>
#include <pthread.h>
#include <semaphore.h>
#include <signal.h>
#include <math.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <time.h>
#include <unistd.h>
#ifndef __aarch64__
#define __aarch64__ 1
#endif
'''


@unittest.skipUnless(shutil.which('cc'), 'needs a C compiler')
class FrozenEndpoint(unittest.TestCase):
    def run_host(self, tree, game, closed=False):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            r = subprocess.run([sys.executable, str(ROOT / tree / 'games/game.py'), 'header', game, str(d / 'game_profile.h')], capture_output=True, text=True, encoding='utf-8')
            self.assertEqual(r.returncode, 0, r.stderr)
            pre = PRE if sys.platform == 'win32' else PRE.replace('#include <io.h>\n', '')
            (d / 'pre.h').write_text(pre, encoding='utf-8')
            if sys.platform == 'win32': (d / 'ucontext.h').write_text('typedef struct { int unused; } ucontext_t;\n', encoding='utf-8')
            text = TEST.read_text(encoding='utf-8')
            if closed: text = text.replace('int main(', 'static int frozen_main(') + CLOSED.read_text(encoding='utf-8')
            (d / 't.c').write_text(text.replace('"../hle', f'"{(ROOT / tree / "host").as_posix()}/hle') + '\n__attribute__((weak)) int dm_sdk_ounce(void) { return 1; }\n__attribute__((weak)) uint64_t g_t0_ns;\n', encoding='utf-8')
            r = subprocess.run(['cc', '-std=gnu11', '-O1', '-w', '-D_GNU_SOURCE', '-D__ANDROID__', '-include', str(d / 'pre.h'), '-I', str(d), '-I', str(ROOT / 'dm/host/tests/stub_aaudio'),
                                '-I', str(ROOT / tree / 'host'), '-I', str(ROOT / tree / 'gfx/nvn/include'), '-I', str(ROOT / tree), '-o', str(d / 't.exe'), str(d / 't.c'), '-lpthread', *(['-lwinmm'] if sys.platform == 'win32' else [])],
                               capture_output=True, text=True, encoding='utf-8', errors='replace')
            self.assertEqual(r.returncode, 0, r.stderr[:3000])
            r = subprocess.run([str(d / 't.exe')], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=300)
            self.assertEqual(r.returncode, 0, '\n'.join(l for l in r.stdout.splitlines() + r.stderr.splitlines() if not l.startswith('[dm] audio'))[-3000:])

    def test_switch_1_host(self): self.run_host('dm', '010015100B514000')
    def test_switch_2_host(self): self.run_host('s2/dm', '040074A01BF12000')
    def test_closed_output_switch_1(self): self.run_host('dm', '010015100B514000', closed=True)
    def test_closed_output_switch_2(self): self.run_host('s2/dm', '040074A01BF12000', closed=True)


if __name__ == '__main__':
    unittest.main()
