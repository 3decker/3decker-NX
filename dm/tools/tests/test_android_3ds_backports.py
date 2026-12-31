"""Two of Azahar's later fixes (android/3dslib/azahar-2127.1.1-fixes.patch) hold the intended lines and leave saved states alone. The new stop-aware wait is compiled
and raced when a C++ compiler is found. NX_AZAHAR_SRC (2127.1.1 with our two earlier patches applied) makes it a dry run of git apply too."""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ANDROID = Path(__file__).resolve().parents[3] / 'android'
AZAHAR = ANDROID / '3dslib/azahar-2127.1.1-fixes.patch'


def read(p):
    return p.read_bytes().decode('utf-8').replace('\r\n', '\n')


def files(patch):
    """name -> the patch's text for that file"""
    return {part.split('\n', 1)[0].split(' b/')[-1]: part for part in re.split(r'^diff --git ', read(patch), flags=re.M)[1:]}


def lines(text, sign):
    return [l[1:].strip() for l in text.split('\n') if l.startswith(sign) and not l.startswith(sign * 3)]


class Azahar(unittest.TestCase):
    def test_the_wait_holds_a_lock_until_it_sleeps(self):
        added = lines(files(AZAHAR)['src/common/polyfill_thread.h'], '+')
        self.assertIn('std::scoped_lock stop_lock{stop_mutex};', added)
        self.assertIn('cv.wait(both, [&] { return stopped || pred(); });', added)

    def test_sound_stops_while_paused(self):
        f = files(AZAHAR)
        self.assertIn('system.DSP().SetOutputPaused(true);', lines(f['src/android/app/src/main/jni/native.cpp'], '+'))
        self.assertIn('system.DSP().SetOutputPaused(false);', lines(f['src/android/app/src/main/jni/native.cpp'], '+'))
        for sink in ('cubeb', 'openal', 'sdl2'):
            self.assertIn(f'src/audio_core/{sink}_sink.cpp', f)

    def test_saved_states_untouched(self):
        for name, part in files(AZAHAR).items():
            self.assertNotIn('savestate', name)
            for line in lines(part, '+') + lines(part, '-'):
                self.assertIsNone(re.match(r'ar\s*(&|<<|>>)', line), (name, line))


class Pinned(unittest.TestCase):
    def test_applies(self):
        src = os.environ.get('NX_AZAHAR_SRC')
        if not src:
            self.skipTest('NX_AZAHAR_SRC not set')
        r = subprocess.run(['git', '-C', src, 'apply', '--check', str(AZAHAR)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)


MAIN = r'''
#include <condition_variable>
#include <cstdio>
#include <mutex>
#include <stop_token>
#include <thread>
namespace Common {
WAIT
}
int main() {
    for (int i = 0; i < 4000; i++) {
        std::condition_variable_any cv;
        std::mutex m;
        std::stop_source stop;
        std::thread waiter([&] { std::unique_lock lock{m}; Common::CondvarWait(cv, lock, stop.get_token(), [] { return false; }); });
        if (i & 1) std::this_thread::yield();
        stop.request_stop();
        waiter.join();   // a lost stop hangs here
    }
    std::puts("ok");
}
'''
CXX = next((c for c in map(shutil.which, ('clang++', 'g++')) if c), None)


@unittest.skipUnless(CXX, 'no C++ compiler')
class Wait(unittest.TestCase):
    def test_a_stop_is_never_lost(self):
        part = files(AZAHAR)['src/common/polyfill_thread.h']
        # the new side of the hunk that holds the wait
        hunk = next(h for h in re.split(r'^@@.*\n', part, flags=re.M)[1:] if 'struct StopWaitLock' in h)
        new = '\n'.join(l[1:] for l in hunk.split('\n') if l.startswith((' ', '+')))
        wait = new[new.index('template <typename Lock>\nstruct StopWaitLock'):new.index('template <typename Rep')]
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 'main.cpp').write_text(MAIN.replace('WAIT', wait))
            exe = Path(d) / 't.exe'
            b = subprocess.run([CXX, '-std=c++20', '-static', '-pthread', str(Path(d) / 'main.cpp'), '-o', str(exe)], capture_output=True, text=True, timeout=180)
            self.assertEqual(b.returncode, 0, b.stderr[-3000:])
            r = subprocess.run([str(exe)], capture_output=True, text=True, timeout=120)
            self.assertEqual(r.stdout.strip(), 'ok', r.stderr)


if __name__ == '__main__':
    unittest.main()
