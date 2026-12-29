"""The texture cache's limit does not wait for the phone's memory files under the texture lock (3DECKER-NX, report #3030: a long frame every 60 frames).

The part of img_limit_update (vka_tex.c) that decides when the memory is read, and by whom, is compiled as it is for the three engines with their vka_memsample.h, over a stand-in for the
reading that can take long. The same program runs with the switch at 0, which is the update as it was: it shows what the cases measure.
"""
from pathlib import Path
import os
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
ENGINES = {'Adreno': ROOT / 'dm/gfx/vk_android', 'Mali': ROOT / 'dm/gfx/vk_android_mali', 'Switch2': ROOT / 's2/dm/gfx/vk_android'}

PRELUDE = r'''
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#define CHECK(c, ...) do { if (!(c)) { fprintf(stderr, "line %d: %s: ", __LINE__, #c); fprintf(stderr, __VA_ARGS__); fprintf(stderr, "\n"); exit(2); } } while (0)
static int g_no_thread; static int t_create(pthread_t *t, const pthread_attr_t *a, void *(*f)(void *), void *p) { return g_no_thread ? 11 : pthread_create(t, a, f, p); }
#define pthread_create t_create
#include "vka_memsample.h"
#undef pthread_create
static uint64_t now_ns(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (uint64_t)t.tv_sec * 1000000000ull + (uint64_t)t.tv_nsec; }
static void sleep_ms(int ms) { struct timespec t = {ms / 1000, ms % 1000 * 1000000l}; nanosleep(&t, NULL); }

// The phone: memory pressure, and how long a reading takes
static _Atomic int g_pressure, g_slow_ms, g_reads; static pthread_t g_main; static _Atomic int g_here;   // g_here: the readings on the caller's own thread
static void img_mem_read(vkms_sample *q) {
    if (g_slow_ms) sleep_ms(g_slow_ms);
    q->psi = g_pressure; q->mem_total = 12; q->mem_avail = 6; g_reads++; if (pthread_equal(pthread_self(), g_main)) g_here++;
}
typedef void *(*PFN_vkGetPhysicalDeviceMemoryProperties2)(void); static PFN_vkGetPhysicalDeviceMemoryProperties2 g_gmp2;
static struct { int mem_budget; void *inst; } V; static struct { void *(*vkGetInstanceProcAddr)(void *, const char *); } vk;
static int g_bg = 1, g_fixed, g_saver;
static int env_of(const char *k, int d) { return !strcmp(k, "DM_VK_IMG_BG") ? g_bg : !strcmp(k, "DM_VK_RAM_SAVER") ? g_saver : d; }
#define VKA_ENV(k, d) env_of(k, d)
static struct { int pressed; } g_psi; static struct { uint64_t frame; } g_img_load; static struct { uint64_t cap; } g_img_saver; static vkms g_ms; static int g_lim_sync;
static uint64_t g_img_lim, g_lim_frame, g_img_bytes = 1000;
static uint64_t vka_imem_zbytes(void) { return 0; } static uint64_t vka_fb_bytes(void) { return 7; } static uint64_t img_fb_bytes(void) { return 7; }
static int g_acted, g_want; static uint64_t g_acted_frame; static vkms_sample g_last;   // the updates that decided
static void update(uint64_t cur_frame) {
    struct { int psi; } cfg = {1}; int env = g_fixed, ums = 0, saver = g_saver, saver_log_due = 0; static uint64_t lim_ns; uint64_t tnow = 0;
    (void)cfg; (void)ums; (void)saver; (void)saver_log_due; (void)lim_ns; (void)tnow;
'''
MAIN = r'''
    g_img_lim = 1; g_img_saver.cap = (uint64_t)g_saver; g_acted++; g_acted_frame = cur_frame; g_last = q; g_want = want; g_psi.pressed = want && q.psi >= 10;
}
static void settle(void) { while (vkms_state(&g_ms) == VKMS_ASKED) sleep_ms(0); }   // the reading is over before the next frame
static uint64_t g_f = 1000;
static void frames(int n) { while (n--) { update(g_f++); settle(); } }
int main(int argc, char **argv) {
    const char *c = argv[1]; g_bg = atoi(argv[2]); g_main = pthread_self(); (void)argc;
    if (!strcmp(c, "waits")) {   // prints the longest update, in microseconds, while a reading takes 40 ms
        update(g_f++); g_slow_ms = 40; uint64_t most = 0; int acted = g_acted;
        for (int i = 0; i < 200; i++) { uint64_t t = now_ns(); update(g_f++); t = now_ns() - t; if (t > most) most = t; sleep_ms(1); }
        CHECK(g_acted > acted, "no update"); printf("%llu\n", (unsigned long long)(most / 1000));
    } else if (!strcmp(c, "reaction")) {   // prints the most frames from a rise, and from an ease, of the pressure to the update that acts on it, over every phase
        int rise = 0, ease = 0;
        for (int p = 0; p < 61; p++) {
            frames(200 + p); uint64_t at = g_f; g_pressure = 50; while (!g_psi.pressed) frames(1); if ((int)(g_f - at) > rise) rise = (int)(g_f - at);
            frames(40 + p % 16); at = g_f; g_pressure = 0; while (g_psi.pressed) frames(1); if ((int)(g_f - at) > ease) ease = (int)(g_f - at);
        }
        printf("%d %d\n", rise, ease);
    } else if (!strcmp(c, "same")) {   // every update has the whole answer, and the bytes of the images at the moment the memory was read
        for (int i = 0; i < 1000; i++) {
            g_img_bytes = 1000 + g_f; int a = g_acted; frames(1);
            if (g_acted != a) CHECK(g_last.mem_total == 12 && g_last.mem_avail == 6 && g_last.imgs == 1000 + g_last.frame && g_acted_frame - g_last.frame <= 1, "frame %llu", (unsigned long long)g_acted_frame);
        }
        CHECK(g_acted >= 16 && g_acted <= 18 && g_reads <= g_acted + 1, "%d updates, %d readings", g_acted, g_reads);
        printf("%d\n", g_here);
    } else if (!strcmp(c, "no_thread")) {
        g_no_thread = 1; frames(300); CHECK(g_acted == 5 && g_here == 5, "%d updates, %d readings", g_acted, g_here);
    } else if (!strcmp(c, "switches")) {   // switches changed while a reading is under way: its answer to another question is never used for the new one
        frames(3); g_slow_ms = 30; int asked = 0; for (int i = 0; i < 70 && !asked; i++) { update(g_f++); asked = vkms_state(&g_ms) == VKMS_ASKED; } CHECK(asked, "nothing asked");
        g_saver = 1; g_slow_ms = 0; int a = g_acted; frames(130); CHECK(g_acted > a && (g_last.want & g_want) == g_want, "%d of %d", g_last.want, g_want);
        g_bg = 0; a = g_acted; int h = g_here; frames(130); CHECK(g_acted > a && g_here - h == g_acted - a, "%d", g_here - h);
        g_bg = 1; h = g_here; frames(130); CHECK(g_here == h, "%d", g_here - h);
        g_fixed = 1; g_saver = 0; a = g_acted; frames(130); CHECK(g_acted > a && !g_psi.pressed, "%d", g_acted - a);
    } else return 1;
    return 0;
}
'''


def block(src):
    """img_limit_update from where it says how often to the answer."""
    at = re.search(r'^static void img_limit_update\([^;{]*\) \{', src, re.M).start()
    i = src.index('    uint64_t every = ', at)
    return src[i:src.index('    #undef IMG_ASK\n', i)] + '    #undef IMG_ASK\n'


class MemSample(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cc = shutil.which('cc')
        if not cc or os.name == 'nt':
            raise unittest.SkipTest('needs a C compiler and Linux')
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.exe = {}
        for name, vk in ENGINES.items():
            src = Path(cls.tmp.name) / f'{name}.c'
            src.write_text(PRELUDE + block((vk / 'vka_tex.c').read_text(encoding='utf-8')) + MAIN, encoding='utf-8')
            for san in ('address,undefined', 'thread'):
                exe = Path(cls.tmp.name) / f'{name}-{san[:6]}'
                r = subprocess.run([cc, '-std=gnu11', '-O1', '-g', '-w', '-Werror=implicit-function-declaration', f'-fsanitize={san}', '-fno-sanitize-recover=all', '-pthread',
                                    '-I', str(vk), str(src), '-o', str(exe)], capture_output=True, text=True)
                if r.returncode:
                    raise AssertionError(r.stderr)
                cls.exe[name, san] = exe

    def run_case(self, exe, case, bg):
        r = subprocess.run([str(exe), case, str(bg)], capture_output=True, text=True, timeout=60, env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0'})
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.split()

    def test_the_three_engines_have_the_same_file(self):
        self.assertEqual(len({(vk / 'vka_memsample.h').read_bytes() for vk in ENGINES.values()}), 1)

    def test_a_slow_reading_holds_no_frame(self):
        for (name, san), exe in self.exe.items():
            with self.subTest(name, san=san):
                self.assertGreaterEqual(int(self.run_case(exe, 'waits', 0)[0]), 40000)   # as it was
                self.assertLess(int(self.run_case(exe, 'waits', 1)[0]), 20000)

    def test_pressure_is_acted_on_no_later(self):
        for name in ENGINES:
            with self.subTest(name):
                exe = self.exe[name, 'address,undefined']
                old, new = (list(map(int, self.run_case(exe, 'reaction', bg))) for bg in (0, 1))
                self.assertLessEqual(new[0], old[0])
                self.assertLessEqual(new[1], old[1])

    def test_the_answers_are_the_same(self):
        for (name, san), exe in self.exe.items():
            with self.subTest(name, san=san):
                self.run_case(exe, 'same', 0)
                self.assertEqual(self.run_case(exe, 'same', 1), ['1'])   # (the first one is read where it is needed)

    def test_without_a_thread_the_update_reads_for_itself(self):
        for name in ENGINES:
            with self.subTest(name):
                self.run_case(self.exe[name, 'address,undefined'], 'no_thread', 1)

    def test_switches_changed_during_a_reading(self):
        for (name, san), exe in self.exe.items():
            with self.subTest(name, san=san):
                self.run_case(exe, 'switches', 1)


if __name__ == '__main__':
    unittest.main()
