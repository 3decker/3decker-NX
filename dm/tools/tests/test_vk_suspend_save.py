"""3DECKER-NX: the pipeline cache's save when the game goes to the background (dm/gfx/vk_android*/vka_pso.c): asked of the saver thread, so the app's main thread does not wait
for it; two saves never overlap; one asked for during another is made after it; the exit waits for it, with a limit. The functions are compiled as they are in the engine,
with a slow save in place of the real one. And the companion's read cache (dm/peanuts/peanuts.c rt_range_has): the range each thread keeps answers as the table does."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
CC = shutil.which('cc') or shutil.which('clang') or shutil.which('gcc')


def func(text, head):
    i = text.index(head)
    return text[i:text.index('\n}\n', i) + 3]


def run_c(case, src):
    with tempfile.TemporaryDirectory() as t:
        c, exe = Path(t) / 't.c', Path(t) / 't.exe'
        c.write_text(src, encoding='utf-8')
        r = subprocess.run([CC, '-std=gnu11', '-O1', '-pthread', '-o', str(exe), str(c)], capture_output=True, text=True, encoding='utf-8', errors='replace')
        case.assertEqual(r.returncode, 0, r.stderr)
        r = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60)
        case.assertEqual(r.returncode, 0, r.stdout + r.stderr)


SAVE = r'''
#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include <unistd.h>
#undef assert
#define assert(x) do { if (!(x)) { printf("line %d: %s\n", __LINE__, #x); exit(1); } } while (0)
static uint64_t now_ns(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (uint64_t)t.tv_sec * 1000000000ull + t.tv_nsec; }
#define VKA_ENV(n, d) (d)
static void vka_fp_host(const char *n) { (void)n; }
#define pthread_setname_np(a, b) ((void)0)
static int g_pc = 1; static uint64_t g_made, g_saved_at, g_save_ns; static size_t g_pc_bytes; static _Atomic int g_pcl_due, g_pl_due, g_sw_dirty;
static int left; static void pf_leave(void) { left++; }   // (the program the background thread is in is no longer noted)
static pthread_mutex_t g_save_mu = PTHREAD_MUTEX_INITIALIZER;
@PACE@
@STATE@
static _Atomic int in, most, saves; static _Atomic uint64_t disk; static _Atomic int ms = 300; static _Atomic int rests;   // rests: a save in play writes so many pieces with a rest of about 100 ms each
static void save_now(void) {
    int n = atomic_fetch_add(&in, 1) + 1; if (n > atomic_load(&most)) atomic_store(&most, n);
    uint64_t m = __atomic_load_n(&g_made, __ATOMIC_RELAXED); int due = atomic_exchange(&g_pcl_due, 0);
    if (m != g_saved_at || due) {
        if (!t_pace) usleep(atomic_load(&ms) * 1000);
        else for (int i = 0; i < atomic_load(&rests) && vka_pcw_paces(t_pace); i++) { t_pace->paced_ns += 100000000; for (int k = 0; k < 10 && vka_pcw_paces(t_pace); k++) usleep(10000); }
        g_saved_at = m; atomic_store(&disk, m); atomic_fetch_add(&saves, 1); }
    atomic_fetch_sub(&in, 1);
}
@FUNCS@
static double since(uint64_t t) { return (now_ns() - t) / 1e6; }
int main(void) {
    uint64_t t;
    assert(vka_pso_save_wait(0) == 1);                                      // nothing asked for
    // no saver thread yet: the suspend saves itself, as before
    g_made = 1; vka_pso_save(3); assert(disk == 1);
    pthread_t th; pthread_create(&th, NULL, saver_main, NULL); g_sv_up = 1;
    // the suspend does not wait for the save; the exit does
    g_made = 2; t = now_ns(); vka_pso_save(3); assert(since(t) < 100); assert(disk == 1); assert(left == 2);   // (with the saver thread too)
    assert(vka_pso_save_wait(20) == 0);                                     // the limit
    assert(vka_pso_save_wait(5000) == 1); assert(disk == 2);
    // resumed and suspended again while the first save is written: made after it, with what is new, never beside it
    g_made = 3; vka_pso_save(3); usleep(100000); g_made = 4; vka_pso_save(3); vka_pso_save(3);
    assert(vka_pso_save_wait(5000) == 1); assert(disk == 4); assert(most == 1);
    // the resume's own call (each submission) returns at once during a save
    g_made = 5; vka_pso_save(3); usleep(50000); t = now_ns(); int l = left; for (int i = 0; i < 1000; i++) vka_pso_save(0); assert(since(t) < 100); assert(left == l);
    assert(vka_pso_save_wait(5000) == 1);
    // force 1 stays on the caller, after a save in progress
    g_made = 6; vka_pso_save(3); usleep(50000); g_made = 7; vka_pso_save(1); assert(disk == 7); assert(most == 1);
    // DM_VK_PCACHE_PACE: a save in play rests (20 pieces, 2 s). Meanwhile no other is asked for; the suspend's ends the rests and is made after it, with what is new
    g_save_ns = 0; atomic_store(&rests, 20); atomic_store(&ms, 1); g_made = 8; vka_pso_save(0); usleep(100000); assert(disk == 7);
    unsigned asked = atomic_load(&g_sv_req); g_made = 9; g_save_ns = 0; vka_pso_save(0); vka_pso_save(2); assert(atomic_load(&g_sv_req) == asked);
    t = now_ns(); vka_pso_save(3); assert(vka_pso_save_wait(5000) == 1); assert(since(t) < 500); assert(disk == 9); assert(!atomic_load(&g_sv_hurry));
    // one left alone takes its time, and the next in play keeps four times as long from its end
    g_save_ns = 0; atomic_store(&rests, 3); g_made = 10; vka_pso_save(0); usleep(700000); assert(disk == 10); assert(atomic_load(&g_sv_gap_s) == 1); assert(since(g_save_ns) < 600);
    atomic_store(&g_sv_gap_s, 600); g_save_ns = now_ns() - 100000000000ull; g_made = 11; asked = atomic_load(&g_sv_req); vka_pso_save(0); assert(atomic_load(&g_sv_req) == asked);
    // the exit and a forced save do not wait for the rests either
    atomic_store(&g_sv_gap_s, 0); g_save_ns = 0; atomic_store(&rests, 50); vka_pso_save(0); usleep(50000); t = now_ns(); assert(vka_pso_save_wait(5000) == 1); assert(since(t) < 500); assert(disk == 11);
    g_save_ns = 0; g_made = 12; atomic_store(&g_sv_gap_s, 0); vka_pso_save(0); usleep(50000); g_made = 13; t = now_ns(); vka_pso_save(1); assert(since(t) < 500); assert(disk == 13); assert(!atomic_load(&g_sv_hurry));
    return 0;
}
'''

RANGE = r'''
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
typedef struct { uint64_t a, b; } range_t;
static range_t g_rd[256]; static int g_nrd; static pthread_mutex_t g_rd_mu = PTHREAD_MUTEX_INITIALIZER;
@GEN@
@FUNC@
static int slow(uint64_t addr, size_t len) { for (int i = 0; i < g_nrd; i++) if (addr >= g_rd[i].a && addr < g_rd[i].b) return len <= g_rd[i].b - addr; return 0; }
int main(void) {
    srand(7); long hit = 0;
    for (int round = 0; round < 300; round++) {
        uint64_t at = 0x1000; g_nrd = round % 7 ? rand() % 256 : 0;          // a refresh: other ranges, the table changed under the kept one
        for (int i = 0; i < g_nrd; i++) { at += 1 + rand() % 500; g_rd[i].a = at; at += 1 + rand() % 500; g_rd[i].b = at; }
        atomic_fetch_add(&g_rd_gen, 1);
        uint64_t p = 0x1000;
        for (int k = 0; k < 4000; k++) {
            p = rand() % 4 ? p + rand() % 9 : 0x1000 + (uint64_t)rand() % (at + 600 - 0x1000);
            size_t len = 1 + rand() % 40; int want = slow(p, len), got = rt_range_has(p, len); hit += want;
            if (want != got) { printf("round %d: %llx+%zu: %d, not %d\n", round, (unsigned long long)p, len, got, want); return 1; }
        }
    }
    if (hit < 1000) { printf("too few hits: %ld\n", hit); return 1; }
    return 0;
}
'''


class SuspendSave(unittest.TestCase):
    @unittest.skipUnless(CC, 'no C compiler')
    def test_saver(self):
        for e in ('vk_android', 'vk_android_mali'):
            with self.subTest(engine=e):
                s = (REPO / 'dm/gfx' / e / 'vka_pso.c').read_text(encoding='utf-8')
                state = '\n'.join(re.findall(r'^static (?:pthread_mutex_t g_sv_mu|_Atomic unsigned g_sv_req|int g_sv_now).*$', s, re.M))
                funcs = re.search(r'^static void sv_ask\(int now\) .*$', s, re.M)[0] + '\n' + func(s, 'int vka_pso_save_wait(int ms) {') + func(s, 'static void *saver_main(void *a) {') + func(s, 'void vka_pso_save(int force) {')
                run_c(self, SAVE.replace('@PACE@', (REPO / 'dm/gfx' / e / 'vka_pcwrite.h').read_text(encoding='utf-8')).replace('@STATE@', state).replace('@FUNCS@', funcs))

    def test_wiring(self):
        for e in ('vk_android', 'vk_android_mali'):
            s = (REPO / 'dm/gfx' / e / 'vka_exec.c').read_text(encoding='utf-8')
            self.assertIn('void mtl_drain(void) { vka_pso_save(3);', s)
        # every end of the process that follows a suspend waits for it
        for f in ('dm/host/hle_lifecycle.c', 'dm/host/hle_oe.c'):
            self.assertRegex((REPO / f).read_text(encoding='utf-8'), r'dm_gfx_suspend\(1\);\n    if \(&vka_pso_save_wait\) vka_pso_save_wait\(')
        j = REPO / 'android/app/src/main/java/dev'
        # the launcher's stops all go through ExitRequest, which waits for it before the stop's own end; the two that finish the screen first (that suspends) wait again
        self.assertIn('ExitRequest::ask, Native::saved, ExitRequest::kill', (j / 'nxnative/android/ExitRequest.java').read_text(encoding='utf-8'))
        for f in ('nxnative/android/GameActivity.java', 'nxnative/android/InGamePanel.java', 'nxnative/android/ModsPanel.java', 'peanuts/ctl/GameLink.java'):
            self.assertIn('ExitRequest.then(', (j / f).read_text(encoding='utf-8'))
        for f in ('nxnative/android/GameActivity.java', 'peanuts/ctl/GameLink.java'):
            self.assertRegex((j / f).read_text(encoding='utf-8'), r'postDelayed\(\(\) -> \{ (Native|Up)\.saved\(\); (ExitRequest\.kill|android\.os\.Process\.killProcess)')

    @unittest.skipUnless(CC, 'no C compiler')
    def test_kept_range(self):
        s = (REPO / 'dm/peanuts/peanuts.c').read_text(encoding='utf-8')
        run_c(self, RANGE.replace('@GEN@', re.search(r'^static _Atomic unsigned g_rd_gen = 1;', s, re.M)[0]).replace('@FUNC@', func(s, 'static int rt_range_has(uint64_t addr, size_t len) {')))


if __name__ == '__main__':
    unittest.main()
