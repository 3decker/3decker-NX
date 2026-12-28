"""Save states of a game whose threads take turns (dm/host/hle_thread.c core_lock_*, ss_turns; Super Mario Maker 2, Xenoblade Chronicles: Definitive Edition). The lock's own code, cut out of the
host and built for this computer: one thread of a core at a time, a thread that waits for its turn can be stopped there, and a loaded state's order is the one they go on in."""
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]

HEAD = r'''
#define _GNU_SOURCE
#include <errno.h>
#include <pthread.h>
#include <signal.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#define pthread_kill(t, s) ((void)0)
enum { SS_NOT, SS_CODE, SS_DONE, SS_WAIT, SS_NEW, SS_QUIT };
typedef struct ss_thr { int cls, tk_c; uint64_t tk_r; } ss_thr;
struct ss_threads { int n; ss_thr *v; };
typedef struct thr { pthread_t pt; pthread_cond_t pcv; int clk, tk_c, tk_pre, host_owned, prio, rs_cls, paused; uint64_t tk_n, mask; struct thr *all; _Atomic int preempt_req, pause_req; struct ss_thr *_Atomic rst; } thr_t;
static pthread_mutex_t G = PTHREAD_MUTEX_INITIALIZER; static thr_t *g_all; static uint64_t g_core_lock_end; static int on = 1;
static int core_lock_on(void) { return on; }
static uint64_t now_ns(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (uint64_t)t.tv_sec * 1000000000ull + (uint64_t)t.tv_nsec; }
'''

MAIN = r'''
static void preempt_install(void) {}
static int pause_park(thr_t *t, void *uc) {   // as the host's, a state applied in the place of the registers
    (void)uc; if (!t->pause_req) return 0;
    t->paused = 1; pthread_cond_broadcast(&t->pcv); while (t->pause_req) pthread_cond_wait(&t->pcv, &G); t->paused = 0;
    ss_thr *s = atomic_exchange(&t->rst, NULL); if (!s) return 0; t->rs_cls = s->cls; return 1;
}
static _Atomic int in, most, rounds, quit; static int order[8]; static _Atomic int norder;
static void *worker(void *p) {   // the game's code, stopped in the middle of its turns
    thr_t *t = p; int uc;
    while (!atomic_load(&quit)) {
        core_lock_take_uc(t, &uc); if (t->clk < 0) { fprintf(stderr, "no turn\n"); _exit(3); }
        if (atomic_load(&norder) < 8 && atomic_load(&rounds) < 0) order[atomic_fetch_add(&norder, 1)] = t->prio;
        int n = atomic_fetch_add(&in, 1) + 1; if (n > atomic_load(&most)) atomic_store(&most, n); usleep(1000); atomic_fetch_sub(&in, 1);
        pthread_mutex_lock(&G); int loaded = pause_park(t, &uc); pthread_mutex_unlock(&G);   // stopped while it is its turn
        if (loaded && t->rs_cls == SS_CODE && t->tk_pre) core_lock_take_uc(t, &uc);
        core_lock_give(t);
    }
    return NULL;
}
static void stop(thr_t *t, int n) { pthread_mutex_lock(&G); for (int i = 0; i < n; i++) t[i].pause_req = 1; for (int i = 0; i < n; i++) while (!t[i].paused) pthread_cond_wait(&t[i].pcv, &G); }
static void go(thr_t *t, int n) { for (int i = 0; i < n; i++) { t[i].pause_req = 0; pthread_cond_broadcast(&t[i].pcv); } pthread_mutex_unlock(&G); }
int main(void) {
    enum { N = 5 }; static thr_t t[N]; thr_t *now[N]; ss_thr v[N];
    for (int i = 0; i < N; i++) { t[i].clk = -1; t[i].mask = 1; t[i].prio = i; now[i] = &t[i]; pthread_cond_init(&t[i].pcv, NULL); t[i].all = g_all; g_all = &t[i]; }
    for (int i = 0; i < N; i++) pthread_create(&t[i].pt, NULL, worker, &t[i]);
    for (int k = 0; k < 60; k++) {   // each time another order is put back
        usleep(1000 + k % 3 * 1000); stop(t, N); int held = 0, seen = 0;
        for (int i = 0; i < N; i++) { held += t[i].clk >= 0; if (t[i].tk_c) { uint64_t r = t[i].tk_n - g_core_lk[0].serving; if (r >= N || seen >> r & 1) return 4; seen |= 1 << r; } }
        if (held > 1) return 5;
        for (int i = 0; i < N; i++) v[i] = (ss_thr){SS_CODE, 1, (uint64_t)((i * 2 + k) % N)};
        struct ss_threads o = {N, v}; for (int i = 0; i < N; i++) atomic_store(&t[i].rst, &v[i]);
        ss_turns(&o, now); if (g_core_lk[0].next != N || g_core_lk[0].serving) return 6;
        for (int i = 0; i < N; i++) if (t[i].clk >= 0 || t[i].tk_n != v[i].tk_r) return 7;
        atomic_store(&norder, 0); atomic_store(&rounds, -1); go(t, N);
        for (int w = 0; atomic_load(&norder) < 8 && w < 5000; w++) usleep(1000);
        if (atomic_load(&norder) < 8) { fprintf(stderr, "stuck in round %d\n", k); return 8; }
        atomic_store(&rounds, 0);
    }
    // past the time the lock is for: nobody gets a place, and all run free
    stop(t, N); g_core_lock_end = 1; for (int i = 0; i < N; i++) atomic_store(&t[i].rst, &v[i]); struct ss_threads o = {N, v}; ss_turns(&o, now); int r = 0; for (int i = 0; i < N; i++) r |= t[i].tk_pre | t[i].tk_c; if (r || g_core_lk[0].next) return 9;
    if (atomic_load(&most) != 1) { fprintf(stderr, "%d at once\n", atomic_load(&most)); return 10; }
    _exit(0);
}
'''


def between(s, a, b):
    i = s.index(a)
    return s[i:s.index(b, i + len(a))]


def program():
    c = (REPO / 'dm/host/hle_thread.c').read_text(encoding='utf-8')
    lk = between(c, 'static struct { pthread_mutex_t m; pthread_cond_t c; uint64_t next, serving;', 'static uint64_t g_core_lock_end')
    take = between(c, 'static pthread_once_t g_preempt_once', 'static void thr_free(thr_t *t);')
    return HEAD + lk + take + between(c, 'static void ss_turns(', '\n}\n') + '\n}\n' + MAIN


class Turns(unittest.TestCase):
    def test_stopped_and_put_back(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t); (d / 't.c').write_text(program(), encoding='utf-8', newline='')
            r = subprocess.run(['cc', '-std=gnu11', '-w', '-O1', '-o', str(d / 't'), str(d / 't.c'), '-lpthread'], capture_output=True, text=True, encoding='utf-8', errors='replace')
            self.assertEqual(r.returncode, 0, r.stderr[-6000:])
            r = subprocess.run([str(d / 't')], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=120)
            self.assertEqual(r.returncode, 0, r.stderr[-4000:])

    def test_turn_after_a_load(self):
        c = (REPO / 'dm/host/hle_thread.c').read_text(encoding='utf-8')
        load = between(c, 'void dm_ss_threads_load(', '// (save states end)')
        self.assertLess(load.index('atomic_store(&t->rst, s)'), load.index('ss_turns(o, now)'), 'a waiting thread must find its state before its old ticket')
        self.assertIn('core_lock_take_uc(t, dm_ss_on() ? uc : NULL)', c, 'without the switch a preempted thread waits as before')


if __name__ == '__main__': unittest.main()
