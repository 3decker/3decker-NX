"""A dispatch waits for its compute pipeline, whoever makes it, and is skipped only after the limit (vka_pso.c cs_obtain, csw_wait; DM_VK_CS_WAIT_MS)"""
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

import hostcc  # noqa: E402

VK = Path(__file__).resolve().parents[2] / 'gfx/vk_android'

STUBS = r'''
#include <assert.h>
#include <errno.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/resource.h>
#include <time.h>
#include <unistd.h>
#define pthread_setname_np(...)
#define gettid() 0
#define VLOGQ(...)
#define VK_NULL_HANDLE 0
#define VK_PIPELINE_CREATE_FAIL_ON_PIPELINE_COMPILE_REQUIRED_BIT 1
#define VKA_ENV(name, d) (!strcmp(name, "DM_VK_CS_WAIT_MS") ? wait_ms : (d))
typedef int VkPipeline, VkPipelineCache, VkPipelineCreateFlags;
typedef struct { uint32_t shared; } entry; typedef struct { uint64_t key; const entry *e; } vka_shader; typedef struct { int layout; } vka_layout;
typedef struct { const void *cs; int layout; uint64_t umask, smask; } ckey;
typedef struct { int p, fb, result; } cs_result;
typedef struct gval { VkPipeline p; uint8_t linked, busy, pw, late; pid_t tid; uint32_t drawn; uint64_t pw_hash; } gval;
static struct { struct { struct { uint32_t maxComputeSharedMemorySize; } limits; } props; int cache_ctl; } V = {.cache_ctl = 1};
static pthread_mutex_t g_mu = PTHREAD_MUTEX_INITIALIZER; static pthread_cond_t g_busy_cv = PTHREAD_COND_INITIALIZER;
static _Atomic int g_csw_run; static _Atomic uint64_t g_csw_n, g_csw_late, g_csw_ns, g_as_skips;
static uint64_t g_pw_build_hash, g_create_ns, g_ncs, g_made, g_frame_made, g_probe_hit, g_probe_miss, g_probe_miss_ns; static double g_create_ms;
static int g_pc, vka_pso_wait, wait_ms, built, queued; enum { CS_FRAME };
static struct { const void *cs; gval *g; } g_cs[16];
static uint64_t now_ns(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (uint64_t)t.tv_sec * 1000000000u + (uint64_t)t.tv_nsec; }
static uint64_t fnv(const void *p, size_t n, uint64_t h) { return h; }
static gval *km_get(void *m, const ckey *k, uint64_t h) { for (int i = 0; i < 16; i++) if (g_cs[i].cs == k->cs) return g_cs[i].g; return NULL; }
static void km_put(void *m, const ckey *k, uint64_t h, gval *g) { int i = 0; while (g_cs[i].cs) i++; g_cs[i].cs = k->cs; g_cs[i].g = g; }
static uint32_t vka_shader_cs_shared(vka_shader *s, uint32_t max) { return s->e ? s->e->shared : 0; }   // 3DECKER-NX
static int vka_is_ndve_key(uint64_t k) { return 0; }
static int vka_shader_img_ok(vka_shader *s, uint64_t a, uint64_t b) { return 1; }
static int cs_async_on(void) { return 1; }
static void pc_open(void) {} static void pw_used(gval *g) {} static void vka_fp_host(const char *n) {}
static void pw_note_cs(vka_shader *s, uint64_t a, uint64_t b, uint64_t ns) {} static void cs_measure(int a, int b, int c, uint64_t d, int e) {}
static cs_result cs_create(int c, int f, vka_shader *cs, const vka_layout *l, uint64_t a, uint64_t b, int t) { return (cs_result){0}; }   // the driver's cache lacks every one
static int cwaits; static void cwait_enter(void) { cwaits++; } static void cwait_leave(void) { cwaits--; }   // (DM_VK_SYNC_COMPILE)
static void busy_wait(gval *g) { while (g->busy) pthread_cond_wait(&g_busy_cv, &g_mu); }
static int vka_compiler_thread(pthread_t *t, void *(*f)(void *), void *a) { return pthread_create(t, NULL, f, a); }
// A key's last three digits are its compile time in ms; one from 1000000 on is refused
static void cs_build(gval *g, vka_shader *cs, const vka_layout *l, uint64_t a, uint64_t b, int prewarm, int async) {
    usleep((useconds_t)(cs->key % 1000) * 1000);
    pthread_mutex_lock(&g_mu); built++; g->p = cs->key < 1000000 ? (int)cs->key : 0; g->busy = 0; pthread_cond_broadcast(&g_busy_cv); pthread_mutex_unlock(&g_mu);
}
// The prepared programs fetched ahead (vka_csahead.inc): the keys in work
enum { CA_MAX = 8 }; static pthread_mutex_t g_ca_mu = PTHREAD_MUTEX_INITIALIZER; static pthread_cond_t g_ca_done = PTHREAD_COND_INITIALIZER;
static uint64_t g_ca_now[CA_MAX], g_ca_late[CA_MAX]; static _Atomic int g_ca_busy; static _Atomic uint64_t g_ca_waits, g_ca_wait_ns, g_pw_wait_ns;
static void ca_now(int slot, uint64_t key) { pthread_mutex_lock(&g_ca_mu); g_ca_now[slot] = key; g_ca_late[slot] = 0; pthread_cond_broadcast(&g_ca_done); pthread_mutex_unlock(&g_ca_mu); }
static void *fetched(void *a) { usleep(100000); ca_now(2, 0); return NULL; }
typedef struct { gval *g; vka_shader *cs; } job;
static void *run(void *a) { job j = *(job *)a; free(a); cs_build(j.g, j.cs, NULL, 0, 0, 0, 1); return NULL; }
static void beside(gval *g, vka_shader *cs) { job *j = malloc(sizeof *j); *j = (job){g, cs}; pthread_t t; pthread_create(&t, NULL, run, j); pthread_detach(t); }
static void cs_queue(gval *g, vka_shader *cs, const vka_layout *l, uint64_t a, uint64_t b) { queued++; beside(g, cs); }
'''

MAIN = r'''
static const entry E; static vka_layout L = {1};
static vka_shader S[] = {{1030, &E}, {2100, &E}, {1000020, &E}, {3400, &E}, {4400, &E}, {5400, &E}, {6050, &E}, {7300, &E}, {8010, &E}, {9010, &E}, {10010, &E}};
static int dispatch(int i) { int made; return cs_obtain(&S[i], &L, 0, &made, 0, 0, 1); }
int main(void) {
    wait_ms = 3000;
    assert(dispatch(0) == 1030 && !vka_pso_wait && built == 1 && dispatch(0) == 1030 && built == 1);
    // one that another thread is making is waited for too
    gval *g = calloc(1, sizeof *g); g->busy = 1; ckey k = {.cs = &S[1]}; km_put(g_cs, &k, 0, g); beside(g, &S[1]);
    assert(dispatch(1) == 2100 && !vka_pso_wait);
    // a refused one is skipped at once from then on, and is no pipeline still being made
    assert(!dispatch(2) && !vka_pso_wait); uint64_t t = now_ns(); assert(!dispatch(2) && !vka_pso_wait && now_ns() - t < 10000000);
    assert(g_csw_n == 3 && !g_csw_late && !g_as_skips && !queued);
    // past the limit: skipped, and the next dispatches of it don't wait again
    wait_ms = 50; assert(!dispatch(3) && vka_pso_wait == 1 && g_csw_late == 1);
    t = now_ns(); assert(!dispatch(3) && vka_pso_wait == 1 && now_ns() - t < 10000000 && g_as_skips == 2);
    // two compiles have outlived their wait: a further miss goes to the queue, and is waited for all the same
    assert(!dispatch(4)); wait_ms = 3000; assert(dispatch(6) == 6050 && queued == 1 && !vka_pso_wait);
    usleep(500000); assert(dispatch(3) == 3400 && dispatch(4) == 4400 && !g_csw_run);
    // DM_VK_CS_WAIT_MS=0: as ever, skipped until made
    wait_ms = 0; t = now_ns(); assert(!dispatch(7) && vka_pso_wait == 1 && queued == 2 && now_ns() - t < 10000000);
    usleep(400000); assert(dispatch(7) == 7300);
    // one being fetched ahead is waited for; a fetch that outlives the limit is waited for once, and its program is there when it ends
    wait_ms = 3000; g_ca_busy = 1; g_ca_now[2] = 8010; pthread_t th; pthread_create(&th, NULL, fetched, NULL);
    t = now_ns(); assert(dispatch(8) == 8010 && now_ns() - t > 80000000); pthread_join(th, NULL);
    wait_ms = 50; g_ca_now[2] = 9010; t = now_ns(); assert(!dispatch(9) && vka_pso_wait == 1 && now_ns() - t > 40000000 && now_ns() - t < 1000000000);
    t = now_ns(); assert(!dispatch(9) && vka_pso_wait == 1 && now_ns() - t < 10000000);
    // two that outlive it: each is waited for once, also when they take turns
    ca_now(3, 10010); t = now_ns(); assert(!dispatch(10) && now_ns() - t > 40000000);
    t = now_ns(); assert(!dispatch(9) && !dispatch(10) && !dispatch(9) && now_ns() - t < 20000000); ca_now(3, 0);
    ca_now(2, 0); assert(dispatch(9) == 9010 && !vka_pso_wait);
    // made, and its fetch not signed off yet: used, not skipped
    wait_ms = 0; ca_now(2, 9010); assert(dispatch(9) == 9010 && !vka_pso_wait);
    // and without a wait, with a limit as without one (a caller off the frame path, which waits for as long as it takes)
    wait_ms = 3000; t = now_ns(); int made; assert(dispatch(9) == 9010 && cs_obtain(&S[9], &L, 0, &made, 0, 0, 0) == 9010 && now_ns() - t < 100000000); ca_now(2, 0);
    return 0;
}
'''


class ComputeWait(unittest.TestCase):
    def test_waits_then_skips(self):
        code = (VK / 'vka_pso.c').read_text()
        wait = code[code.index('enum { CSW_RUN_MAX'):code.index('// All compute builds and cache-only probes use the same module')]
        start = code.rindex('static VkPipeline cs_obtain('); obtain = code[start:code.index('\n}', start) + 2]
        with tempfile.TemporaryDirectory() as d:
            c, exe = Path(d) / 't.c', Path(d) / 't'
            ahead = (VK / 'vka_csahead.inc').read_text(); at = ahead.index('static int ca_wait(')
            c.write_text(STUBS + ahead[at:ahead.index('\n}', at) + 2] + '\n' + wait + obtain + MAIN)
            hostcc.run(['cc', '-std=gnu11', '-g', '-fsanitize=address,undefined', '-Werror=implicit-function-declaration', '-w', '-o', exe, c, '-pthread'], check=True)
            subprocess.run([exe], check=True, timeout=60)

    def test_the_limit_is_for_a_compile_that_never_ends(self):
        n = re.search(r'X\(DM_VK_CS_WAIT_MS,\s*(\d+)', (VK / 'vka_switches.h').read_text())
        self.assertGreater(int(n[1]), 4400, 'the slowest compute program known took 4.4 s')
        self.assertIn(f'"DM_VK_CS_WAIT_MS", {n[1]})', (VK / 'vka_pso.c').read_text())


if __name__ == '__main__':
    unittest.main()
