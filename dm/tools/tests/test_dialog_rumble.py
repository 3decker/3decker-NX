"""A vibration the game began just before the keyboard's box or the user picker opens ends with the box, and none starts until it closes: its thread waits for the box and could
not end it. input_hold and the two calls of each engine's input_android.c run as written over the real hle_haptics.c; also each engine's t_haptics.c. Skipped without a C compiler."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
CC = next((c for c in ('clang', 'cc', 'gcc') if shutil.which(c)), None)
MAIN = r"""
#include "hle_haptics.h"
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define LOG(...) ((void)0)
#define LOGQ(...) ((void)0)
typedef int (*nxhost_text_input_fn)(void *, const char *, const char *, const char *, const char *, int, int, char *, int);
typedef int (*nxhost_user_select_fn)(void *, const char *const *, const int *, int, int);
static nxhost_text_input_fn _Atomic g_ti_fn; static void *_Atomic g_ti_ctx;
static pthread_mutex_t g_mu = PTHREAD_MUTEX_INITIALIZER;
static int g_held; static struct { int map; } g_pad[DM_PLAYERS]; static struct { int owner[DM_PLAYERS]; } g_slots;
#define pad_slot_mask(s) 0u
#define map_for(o) 0
#define pad_map() 0
#define publish_pad(p) ((void)0)
static void touch_release_all(void) {}
void dm_thread_native_wait(int entering) { (void)entering; }
@CUT@
static float heard[DM_PLAYERS]; static int quiet;
static void sink(dm_haptic_state s) { heard[s.player] = s.motor[0].amplitude_low; }
static void rumble(float a) { dm_vibration_update u = {0, 0, {a, 160, 0, 320}}; dm_haptics_send(&u, 1); }
static void look(void) { quiet = heard[0] == 0; rumble(0.9f); quiet &= heard[0] == 0; }
static int box(void *c, const char *t, const char *s, const char *g, const char *i, int max, int min, char *out, int cap) { look(); strcpy(out, "ok"); return 1; }
static int pick(void *c, const char *const *names, const int *o, int n, int def) { look(); return 0; }
int main(void) {
    char b[8]; dm_haptics_init(sink, 1); dm_haptics_route(0, 1);
    atomic_store(&g_ti_fn, box); atomic_store(&g_us_fn, pick);
    rumble(0.5f); int began = heard[0] == 0.5f;
    android_text_input(0, 0, 0, 0, 4, 0, b, 8); int kb = quiet; rumble(0.5f); int back = heard[0] == 0.5f;
    android_user_select(0, 0, 0, 0); int us = quiet; rumble(0.5f);
    printf("%d %d %d %d %d", began, kb, back, us, heard[0] == 0.5f); return 0;
}
"""


def cut(s):   # from input_hold to the end of android_user_select
    a = s.index('static void input_hold('); b = s.index('int android_user_select('); return s[a:s.index('\n}\n', b) + 3]


@unittest.skipUnless(CC, 'no C compiler')
class DialogRumble(unittest.TestCase):
    def run_c(self, host, src):
        with tempfile.TemporaryDirectory() as t:
            c, exe = Path(t) / 't.c', Path(t) / 't.exe'
            c.write_text(src, encoding='utf-8')
            subprocess.run([CC, '-std=gnu11', '-D_GNU_SOURCE', '-w', '-I', str(host), '-o', str(exe), str(c), str(host / 'hle_haptics.c'), '-lpthread', '-lm'], check=True)
            r = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60); self.assertEqual(r.returncode, 0, r.stderr); return r.stdout

    def test_both_engines(self):
        for host in (REPO / 'dm/host', REPO / 's2/dm/host'):
            with self.subTest(host=host):
                src = (host / 'android/input_android.c').read_text(encoding='utf-8')
                self.assertEqual(self.run_c(host, MAIN.replace('@CUT@', cut(src))), '1 1 1 1 1')
                self.assertIn('passed', self.run_c(host, re.sub(r'#include <unistd.h>', '#include <unistd.h>\n#undef NDEBUG', (host / 'tests/t_haptics.c').read_text(encoding='utf-8'))))


if __name__ == '__main__':
    unittest.main()
