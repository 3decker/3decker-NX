"""DM_HLE_LAST (hle_last.h, hle_count.c): the newest calls, newest first, and the two instructions a stub stores the time with. Skipped without a C compiler."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

HOST = Path(__file__).resolve().parents[2] / 'host'
CC = next((c for c in ('clang', 'cc', 'gcc') if shutil.which(c)), None)
MAIN = r"""
#include <stdio.h>
#include "hle_last.h"
static void show(const uint64_t *at, unsigned count, int n) { unsigned o[HLE_LAST_MAX]; int k = hle_last_pick(at, count, n, o); printf("%d:", k); for (int i = 0; i < k; i++) printf(" %u", o[i]); printf("\n"); }
int main(void) {
    uint64_t at[] = {50, 0, 70, 10, 60, 0, 90, 20};
    show(at, 8, 3); show(at, 8, 24); show(at, 8, 1); show(at, 8, 0); show(at, 0, 5);
    uint64_t many[200]; for (int i = 0; i < 200; i++) many[i] = 1 + (i * 37) % 200;
    unsigned o[HLE_LAST_MAX]; int k = hle_last_pick(many, 200, 1000, o), ok = k == HLE_LAST_MAX; for (int i = 0; i < k; i++) ok &= many[o[i]] == (uint64_t)(200 - i);
    printf("%d\n", ok); return 0;
}
"""
WANT = '3: 6 2 4\n6: 6 2 4 0 7 3\n1: 6\n0:\n0:\n1\n'


class HleLast(unittest.TestCase):
    @unittest.skipUnless(CC, 'no C compiler')
    def test_pick(self):
        with tempfile.TemporaryDirectory() as t:
            c, exe = Path(t) / 't.c', Path(t) / 't.exe'; c.write_text(MAIN, encoding='utf-8')
            subprocess.run([CC, '-std=gnu11', '-Wall', '-Werror', '-I', str(HOST), '-o', str(exe), str(c)], check=True)
            self.assertEqual(subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout, WANT)

    @unittest.skipUnless(shutil.which('clang'), 'no clang')
    def test_words(self):
        s = (HOST / 'hle_last.h').read_text(encoding='utf-8')
        words = re.findall(r'#define HLE_LAST_W\d 0x([0-9A-F]{8})u\s+// (.+)', s)
        self.assertEqual(len(words), 2)
        with tempfile.TemporaryDirectory() as t:
            o = Path(t) / 't.o'
            r = subprocess.run(['clang', '--target=aarch64-linux-gnu', '-c', '-x', 'assembler', '-o', str(o), '-'], input=''.join(a + '\n' for _, a in words), capture_output=True, text=True)
            if r.returncode:
                self.skipTest('this clang has no arm64')
            self.assertIn(b''.join(int(w, 16).to_bytes(4, 'little') for w, _ in words), o.read_bytes())

    def test_off_by_default_and_after_the_count(self):
        s = (HOST / 'hle_count.c').read_text(encoding='utf-8')
        self.assertIn('g_hlast = !g_hpath && l ? atoi(l) : 0;', s)
        self.assertLess(s.index('w[2] = 0xF8200000'), s.index('w[2] = HLE_LAST_W2'))


if __name__ == '__main__':
    unittest.main()
