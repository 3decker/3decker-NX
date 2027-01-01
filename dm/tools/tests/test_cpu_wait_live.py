#!/usr/bin/env python3
"""Two CPU threads wait for the GPU at once (vka_worker.c vka_worker_cpu_wait, both Switch 1 engines). One waits for a late fence and gives up; the other goes on waiting for an
earlier one. By default the late fence goes on counting, so the worker gives up a park or a gate between the two; with DM_VK_CPU_WAIT_LIVE=1 only the wait still going on counts"""
import shutil, subprocess, tempfile, unittest
from pathlib import Path

GFX = Path(__file__).resolve().parents[2] / 'gfx'
CC = shutil.which('cc') or shutil.which('clang') or shutil.which('gcc')
HEAD = r'''
#undef NDEBUG
#include <assert.h>
#include <pthread.h>
#include <sched.h>
#include <stdatomic.h>
#include <stddef.h>
#include <stdint.h>
#define vka_qtrace(...) ((void)0)
#define vka_gate_cpu_wait(f) ((void)0)
static _Atomic uint64_t g_cpu_want; static _Atomic int g_cpu_nwait; static int g_kick, g_wait_live, g_qs_on = 1; static _Thread_local int t_worker;
static pthread_mutex_t g_mu = PTHREAD_MUTEX_INITIALIZER; static pthread_cond_t g_cv = PTHREAD_COND_INITIALIZER;
'''
MAIN = r'''
static _Atomic int step;
static void at(int n) { while (atomic_load(&step) < n) sched_yield(); }
static void *late(void *p) { (void)p; int was = vka_worker_cpu_wait(17); atomic_store(&step, 1); at(2); vka_worker_cpu_wait_end(was); atomic_store(&step, 3); return NULL; }
static void round_(int live) {
    enum { PARKED = 12 };   // the fence a park or a gate holds back
    g_wait_live = live; atomic_store(&step, 0);
    int was = vka_worker_cpu_wait(10); pthread_t t;
    assert(vka_worker_cpu_blocked() == 10);
    assert(!pthread_create(&t, NULL, late, NULL)); at(1);
    assert(vka_worker_cpu_blocked() == 17);      // both wait: the park may go
    atomic_store(&step, 2); at(3);
    assert((vka_worker_cpu_blocked() >= PARKED) == !live);   // the late one gave up: only the old rule still lets the park go
    if (live) assert(vka_worker_cpu_blocked() == 10);
    assert(!pthread_join(t, NULL)); vka_worker_cpu_wait_end(was);
    assert(!vka_worker_cpu_blocked());
}
int main(void) { for (int i = 0; i < 200; i++) { round_(0); round_(1); } return 0; }
'''


class CpuWaitLive(unittest.TestCase):
    def parts(self):
        for d in ('vk_android', 'vk_android_mali'):
            s = (GFX / d / 'vka_worker.c').read_text(encoding='utf-8')
            yield d, s, s[s.index('typedef struct cpu_wait'):s.index('static void qs_step(')]

    @unittest.skipUnless(CC, 'no C compiler')
    def test_two_waiters(self):
        for d, _, part in self.parts():
            with self.subTest(engine=d), tempfile.TemporaryDirectory() as t:
                src, exe = Path(t) / 'w.c', Path(t) / 'w'
                src.write_text(HEAD + part + MAIN, encoding='utf-8')
                subprocess.run([CC, '-std=gnu11', '-Wall', '-Werror', '-O1', '-pthread', str(src), '-o', str(exe)], check=True)
                subprocess.run([str(exe)], check=True, timeout=60)

    def test_off_by_default(self):
        for d, s, _ in self.parts():
            with self.subTest(engine=d): self.assertIn('e = getenv("DM_VK_CPU_WAIT_LIVE"); g_wait_live = e && atoi(e);', s)


if __name__ == '__main__':
    unittest.main()
