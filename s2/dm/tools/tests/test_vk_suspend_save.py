"""3DECKER-NX: the pipeline cache's save when the game goes to the background (dm/gfx/vk_android/vka_pso.c, vka_pso_saver.h): asked of the saver thread, so the app's main
thread does not wait for it; two saves never overlap; one asked for during another is made after it; the end of the process waits for it, with a limit. The functions are
compiled as they are in the engine, with a slow save in place of the real one."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
VK = REPO / 'dm/gfx/vk_android'
CC = shutil.which('cc') or shutil.which('clang') or shutil.which('gcc')


def func(text, head):
    i = text.index(head)
    return text[i:text.index('\n}\n', i) + 3]


def read(p):
    return p.read_text(encoding='utf-8').replace('\r\n', '\n')


SAVE = r'''
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include <unistd.h>
#include "vka_pso_saver.h"
#define assert(x) do { if (!(x)) { printf("line %d: %s\n", __LINE__, #x); exit(1); } } while (0)
static uint64_t now_ns(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (uint64_t)t.tv_sec * 1000000000ull + t.tv_nsec; }
#define VKA_ENV(n, d) (d)
#define VLOGQ(...) ((void)0)
static void vka_fp_host(const char *n) { (void)n; }
#define pthread_setname_np(a, b) ((void)0)
static int g_pc = 1, g_pred_on, g_sv_up; static size_t g_pc_size; static _Atomic int g_prep, trim;
static _Atomic uint64_t g_made, g_saved_at, g_save_ns;
static pthread_mutex_t g_save_mu = PTHREAD_MUTEX_INITIALIZER; static vka_save_queue g_save_queue = VKA_SAVE_QUEUE_INIT;
static int vka_mem_trim_active(void) { return trim; }
static void vka_compute_report_log(void) {} static void pred_poke(uint64_t t) { (void)t; }
static void pred_files_load_once(void) {} static void pred_files_save(void) {} static int pw_save(void) { return 0; }
static _Atomic int in, most; static _Atomic uint64_t disk;
static int save_now(void) {
    int n = atomic_fetch_add(&in, 1) + 1; if (n > atomic_load(&most)) atomic_store(&most, n);
    uint64_t m = g_made; if (m != g_saved_at) { usleep(300000); g_saved_at = m; disk = m; }
    atomic_fetch_sub(&in, 1); return 1;
}
// the session segments (vka_pcdelta.inc) on a big cache: a save of the new pipelines alone
static int apart; static _Atomic uint64_t g_pd_made, seg;
static enum vka_save_work pd_work(int calm) { (void)calm; return apart ? VKA_SAVE_DELTA : VKA_SAVE_ALL; }
static int pd_save(void) { usleep(300000); uint64_t m = g_made; seg = m; g_pd_made = m; return 1; }
static void guesses_drop(void) {} static void spec_crashed(void) {}
@FUNCS@
static double since(uint64_t t) { return (now_ns() - t) / 1e6; }
int main(void) {
    uint64_t t;
    assert(vka_pso_save_wait(0) == 1);                                      // nothing asked for
    // no saver thread yet: the suspend saves it itself, as before
    g_made = 1; vka_pso_save(3); assert(disk == 1);
    pthread_t th; pthread_create(&th, NULL, saver_main, NULL); g_sv_up = 1;
    // the suspend does not wait for the save; the exit does
    g_made = 2; t = now_ns(); vka_pso_save(3); assert(since(t) < 100); assert(disk == 1);
    assert(vka_pso_save_wait(20) == 0);                                     // the limit
    assert(vka_pso_save_wait(5000) == 1); assert(disk == 2);
    // a cache over 32 MiB, which is not saved on a schedule in play, and a memory warning: the suspend still saves
    g_pc_size = 64u << 20; g_made = 3; vka_pso_save(0); assert(vka_pso_save_wait(0) == 1 && disk == 2);
    trim = 1; vka_pso_save(3); trim = 0; assert(vka_pso_save_wait(5000) == 1); assert(disk == 3);
    // resumed and suspended again while the first save is written: made after it, with what is new, never beside it
    g_made = 4; vka_pso_save(3); usleep(100000); g_made = 5; vka_pso_save(3); vka_pso_save(3);
    assert(vka_pso_save_wait(5000) == 1); assert(disk == 5); assert(most == 1);
    // the resume's own call (each submission) returns at once during a save
    g_made = 6; vka_pso_save(3); usleep(50000); t = now_ns(); for (int i = 0; i < 1000; i++) vka_pso_save(0); assert(since(t) < 100);
    assert(vka_pso_save_wait(5000) == 1);
    // recipes alone (their own batch window) are nothing to wait for
    vka_save_request(&g_save_queue, VKA_SAVE_RECIPES); assert(vka_pso_save_wait(0) == 1);
    // force 1 stays on the caller, after a save in progress
    g_made = 7; vka_pso_save(3); usleep(50000); g_made = 8; vka_pso_save(1); assert(disk == 8); assert(most == 1);
    // segments: the big cache's new pipelines are saved in play too, on the schedule, and suspend waits for them as for a full save; nothing new, nothing asked
    apart = 1; g_made = 9; g_save_ns = now_ns() - 21000000000ull; vka_pso_save(0); assert(vka_pso_save_wait(20) == 0 && vka_pso_save_wait(5000) == 1 && seg == 9 && disk == 8);
    g_save_ns = now_ns() - 21000000000ull; vka_pso_save(0); assert(vka_pso_save_wait(0) == 1);
    g_made = 10; vka_pso_save(3); assert(vka_pso_save_wait(5000) == 1 && seg == 10 && disk == 8);
    return 0;
}
'''


class SuspendSave(unittest.TestCase):
    @unittest.skipUnless(CC, 'no C compiler')
    def test_saver(self):
        s = read(VK / 'vka_pso.c')
        funcs = (re.search(r'^int vka_pso_save_wait\(int ms\) .*$', s, re.M)[0] + '\n' + func(s, 'static void *saver_main(void *a) {') + func(s, 'void vka_pso_save(int force) {'))
        with tempfile.TemporaryDirectory() as t:
            c, exe = Path(t) / 't.c', Path(t) / 't.exe'
            c.write_text(SAVE.replace('@FUNCS@', funcs), encoding='utf-8')
            r = subprocess.run([CC, '-std=gnu11', '-O1', '-pthread', '-I', str(VK), '-o', str(exe), str(c)], capture_output=True, text=True, encoding='utf-8', errors='replace')
            self.assertEqual(r.returncode, 0, r.stderr)
            r = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_wiring(self):
        self.assertIn('vka_queue_idle(); vka_pso_pause(1); }', read(VK / 'vka_exec.c'))
        # every end of the process that follows a suspend waits for it
        life = read(REPO / 'dm/host/hle_lifecycle.c')
        self.assertLess(life.index('dm_gfx_suspend(1);'), life.index('vka_pso_save_wait(1400)'))
        self.assertIn('if (ev == 7) {', read(REPO / 'dm/host/android/input_android.c'))
        game = read(REPO / 'android/app/src/main/java/dev/nxnative/android/GameActivity.java')
        self.assertIn('Native.EVENTS.lifecycle(1); Native.EVENTS.lifecycle(7);', game)


if __name__ == '__main__':
    unittest.main()
