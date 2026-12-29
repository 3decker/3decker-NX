"""Tilt with buttons as the Android input gives it (input_android.c, both consoles): letting go of everything (a pause, the app left, the text box) also levels the sensor, and the right
stick tilts to the side it is pushed to, also for a controller whose right stick is inverted for the camera. The host's own functions with stand-ins, on this computer."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
CC = next((c for c in ('clang', 'cc', 'gcc') if shutil.which(c)), None)


def function(root, start):
    s = (REPO / root / 'host/android/input_android.c').read_text(encoding='utf-8'); i = s.index(start)
    return s[i:s.index('\n}\n', i) + 3]


def run(root, code):
    host = REPO / root / 'host'
    with tempfile.TemporaryDirectory() as d:
        d = Path(d); (d / 't.c').write_text(code, encoding='utf-8')
        subprocess.run([CC, '-std=gnu11', '-w', *(['-DHAVE_STICKS'] if root == 'dm' else []), f'-I{host}', f'-I{host / "android"}', str(d / 't.c'), str(host / 'android/input_map.c'), '-o', str(d / 't.exe'),
                        *([] if shutil.which('cmd') else ['-lm'])], check=True)
        return subprocess.run([str(d / 't.exe')], capture_output=True, text=True, check=True).stdout


HEAD = '''#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include "input_map.h"
#ifndef DM_PLAYERS
#define DM_PLAYERS 2
#endif
#ifndef HAVE_STICKS   // Switch 2 has no setup per controller
typedef struct { int invert; } nxin_sticks;
#endif
static nxin_pad g_pad[DM_PLAYERS]; static nxin_touch g_touch; static uint64_t g_shake_btn; static float tilt_now[DM_PLAYERS]; static int mode, invert;
static struct { const void *owner[DM_PLAYERS]; } g_slots;
static struct { nxin_sticks sticks; } g_setup[1];
static int setup_of_owner(const void *o) { return o ? 0 : -1; }
static float deadzone(void) { return 0.1f; }
static void anti_deadzone(float *l, float *r) { *l = *r = 0; }
static int tilt_mode(void) { return mode; }
void dm_motion_tilt(int p, float t) { tilt_now[p] = t; }
void dm_pad_set_player(int p, uint64_t b, int32_t lx, int32_t ly, int32_t rx, int32_t ry) { if (!p) printf("stick %d ", rx); }
static void touch_release_all(void) {}
static const nxin_map *map_for(const void *o) { return 0; }
static const nxin_map *pad_map(void) { return 0; }
#define pthread_mutex_lock(m) ((void)0)
#define pthread_mutex_unlock(m) ((void)0)
'''


@unittest.skipUnless(CC, 'no C compiler')
class TiltInput(unittest.TestCase):
    def test_letting_go_levels_the_sensor(self):
        for root in ('dm', 's2/dm'):
            with self.subTest(root):
                self.assertEqual(run(root, HEAD + function(root, 'static void input_release(') + '''
int main(void) { g_slots.owner[0] = g_slots.owner[1] = &mode; tilt_now[0] = 1; tilt_now[1] = -0.5f; input_release(); printf("tilt %.1f %.1f", tilt_now[0] + 0.0f, tilt_now[1] + 0.0f); return 0; }'''), 'stick 0 tilt 0.0 0.0')

    def test_the_stick_tilts_to_its_side(self):
        out = run('dm', HEAD + function('dm', 'static void publish_pad(') + '''
int main(void) {
    g_slots.owner[0] = &mode; mode = NXIN_TILT_STICK;
    for (int i = 0; i < 5; i++) {
        if (i == 4) mode = NXIN_TILT_OFF;
        g_setup[0].sticks = (nxin_sticks){{-1, -1}, {0, 0}, {0, 0}, i & 3 ? i & 3 : i ? NXIN_INVERT_RX : 0};
        g_pad[0].rx = 1; publish_pad(0); if (mode) printf("tilt %.1f, ", tilt_now[0]);
    }
    return 0;
}''')
        self.assertEqual(out[:out.rindex('stick')], 'stick 0 tilt 1.0, ' * 4, out)   # no axis, left and right, up and down, both inverted
        self.assertRegex(out, r'stick -\d+ $')   # without tilt the camera's stick stays inverted
        self.assertNotIn('invert', function('s2/dm', 'static void publish_pad('))   # Switch 2 games have no inverted stick: one that gets it needs the same line


if __name__ == '__main__':
    unittest.main()
