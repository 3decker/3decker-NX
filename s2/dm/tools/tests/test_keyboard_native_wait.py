"""The software keyboard's input box is a native wait of the game's thread, as the user picker is: a pause of the game's threads, a stop of all of them or a thread of the
same core that woke this one does not wait until the player closes the box. After peanuts-native #4183 (thehobbit85). android_text_input runs as written over
stand-ins; skipped without a C compiler."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

HOST = Path(__file__).resolve().parents[2] / 'host'
MAIN = r"""
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef int (*nxhost_text_input_fn)(void *, const char *, const char *, const char *, const char *, int, int, char *, int);
static nxhost_text_input_fn _Atomic g_ti_fn; static void *_Atomic g_ti_ctx;
static int waiting, held, seen = -1;
static void input_hold(int on) { held = on; }
void dm_thread_native_wait(int entering) { waiting += entering ? 1 : -1; }
CUT
static int box(void *c, const char *t, const char *s, const char *g, const char *i, int max, int min, char *out, int cap) { seen = waiting && held; strcpy(out, "ok"); return 1; }
int main(void) { char b[8]; int r = android_text_input(0, 0, 0, 0, 4, 0, b, 8); atomic_store(&g_ti_fn, box); int r2 = android_text_input(0, 0, 0, 0, 4, 0, b, 8); printf("%d %d %d %d %d %s", r, r2, seen, waiting, held, b); return 0; }
"""


@unittest.skipUnless(shutil.which('cc'), 'needs a C compiler')
class Keyboard(unittest.TestCase):
    def test_the_box_is_a_native_wait(self):
        s = (HOST / 'android/input_android.c').read_text(encoding='utf-8')
        a = s.index('int android_text_input('); w = s.index('static int g_ui_native_wait;')
        cut = s[min(a, w):s.index('static nxhost_user_select_fn _Atomic g_us_fn;')]
        with tempfile.TemporaryDirectory() as t:
            c, exe = Path(t) / 't.c', Path(t) / 't'
            c.write_text(MAIN.replace('CUT', cut), encoding='utf-8')
            subprocess.run(['cc', '-std=gnu11', '-w', '-o', str(exe), str(c), '-lpthread'], check=True)
            self.assertEqual(subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout, '-1 1 1 0 0 ok')


if __name__ == '__main__':
    unittest.main()
