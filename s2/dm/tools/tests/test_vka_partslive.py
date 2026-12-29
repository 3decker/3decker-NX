"""Exercise the store loader and the sweep with a counted memory reader and a stand-in driver."""
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

import hostcc  # noqa: E402

VK = Path(__file__).resolve().parents[2] / 'gfx/vk_android'
PSO = (VK / 'vka_pso.c').read_text()
PARTS = (VK / 'vka_parts.inc').read_text()


def function(src, name):
    return re.search(r'^static [^\n]*\b' + name + r'\([^\n]*\) \{.*?^}\n', src, re.M | re.S)[0]


MODEL = r'''
#include "vka_partslive.h"
#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#define VKA_ENV(k,d) (d)
#define VKA_ENVF(k,d) (d)
#define VK_SUCCESS 0
#define VK_NULL_HANDLE NULL
typedef void *VkPipeline;
static uint64_t now = 70000000000ull, avail = 4096;
static int reads, destroyed, loads;
static uint64_t now_ns(void) { return now; }
static uint64_t mem_avail_mb(void) { reads++; return avail; }
static int la_compile(void) { return 0; }
static pthread_mutex_t g_mu = PTHREAD_MUTEX_INITIALIZER;
static pthread_rwlock_t g_lib_use = PTHREAD_RWLOCK_INITIALIZER, g_pc_access = PTHREAD_RWLOCK_INITIALIZER;
static int g_pc, g_lib[4];
static _Atomic uint64_t g_la_made_pre, g_la_made_fs;
static int pc_host_sync(void) { return 0; }
static struct { int dev; } V;
static void destroy(int dev, void *p, void *a) { destroyed++; }
static void drop(int dev, void *p, void *a) {}
static struct { int (*vkGetPipelineCacheData)(int, int, size_t *, void *); void (*vkDestroyPipeline)(int,void*,void*), (*vkDestroyPipelineCache)(int,void*,void*); } vk = {NULL, destroy, drop};
static void **km_slot(int *lib, const void *k, uint64_t h) { return NULL; }
typedef struct { int chash; } vka_shader;
typedef struct { vka_shader *sh[5]; struct { int id; } fs_lay, pre_lay; int picked[2]; } pstate;
typedef struct { int len, raw; } ptrec;
typedef int gpl_parts, vka_gkey;
static pthread_once_t g_pt_open = PTHREAD_ONCE_INIT;
static void pt_open_play(void) {}
static int parts_on(void) { return 1; }
static int made;
static int gpl_made(gpl_parts *g) { return made; }
static ptrec g_pt[2] = {{1, 100}, {1, 100}};
static uint32_t g_pt_n = 2, slots[] = {1, 2};
static uint32_t *pt_find(int id) { return slots + id; }
#define pt_name(p, k, g, i) (i)
static void *pt_cache(const ptrec *r) { loads++; return (void *)r; }
static void *t_part_pc[2];
static uint32_t t_part_raw[2];
enum { LATE_ABSENT, LATE_TIME, LATE_OTHER, PART_CACHED, PT_WINDOW_NS = 16000000 };
static _Atomic uint64_t g_late[3], g_pt_raw, g_pt_loads, g_pt_bad, g_pt_other, g_pt_max, g_pt_ns;
static int gpl_shader_parts(pstate *p, gpl_parts *g, VkPipeline *part, uint32_t *n, int mode) {
    if (!t_part_pc[0] && t_part_pc[1]) { made = 2; return 0; }
    return mode == PART_CACHED;
}
'''


class PartsLive(unittest.TestCase):
    def test_memory(self):
        code = MODEL + PARTS[PARTS.index('static uint64_t parts_bytes('):PARTS.index('static int parts_line(')]
        code += PSO[PSO.index('static vkpl_state g_pl;'):PSO.index('static void la_hold(')]
        code += function(PSO, 'la_sweep') + function(PARTS, 'parts_load')
        code += r'''
int main(void) {
    for (int i = 1; i <= 4096; i++) vkpl_note(&g_pl, (void *)((uintptr_t)i << 8), 1, 1, "key", 4, i, 100, i);
    g_pt_raw = g_pl.n * 100;
    assert(!la_over_budget());
    la_sweep();
    assert(g_pl.n == 4096 && !destroyed && reads == 1);
    g_pt_raw = 448ull << 20; now += 1000000000;   // near the 512 MiB that may be loaded ahead, with memory to spare
    la_sweep();
    assert(g_pl.n == 3840 && destroyed == 256 && !la_over_budget());
    for (int i = 5001; i <= 5256; i++) vkpl_note(&g_pl, (void *)((uintptr_t)i << 8), 1, 1, "key", 4, i, 100, 4096);
    g_pt_raw = g_pl.n * 100; destroyed = 0; reads = 1;
    now += 1000000000; avail = 2047; la_sweep();
    assert(la_over_budget() && reads == 2 && g_pl.n == 4096 && !destroyed);   // nothing more is loaded, nothing goes back
    now += 1000000000; avail = 1535;
    la_sweep();
    assert(la_over_budget() && reads == 3 && g_pl.n == 3840 && destroyed == 256 && parts_bytes() == 384000);
    for (int i = 0; i < 10000; i++) la_sweep();
    assert(g_pl.n == 3840 && reads == 3);
    now += 1000000000; avail = 1663; la_sweep();
    assert(g_pl.n == 3584 && la_over_budget() && reads == 4);
    now += 1000000000; avail = 1664; la_sweep();
    assert(g_pl.n == 3584 && reads == 5);
    now += 1000000000; avail = 0; la_sweep();
    assert(g_pl.n == 3328 && !la_over_budget() && reads == 6);
    // Both a link and the time-limited frame load, each with the next memory reading overdue.
    vka_shader sh = {1}; pstate p = {.sh = {&sh, &sh}}; gpl_parts g = 0; vka_gkey k = 0;
    for (int i = 0; i < 1000; i++) { now += 1000000000; assert(parts_load(&p, &k, &g, i & 1)); }
    assert(loads == 2000 && reads == 6);
    p.sh[2] = &sh;
    assert(parts_load(&p, &k, &g, 1) && loads == 2002 && reads == 6);
    // An old store only has the pixel part. The frame defers the draw and the worker
    // still takes that part, without counting a usable cache as a state mismatch.
    slots[0] = 0;
    assert(!parts_load(&p, &k, &g, 1) && loads == 2002);
    assert(!parts_load(&p, &k, &g, 0) && loads == 2003 && made == 2);
    assert(g_pt_loads == 1002 && !g_pt_bad && !g_pt_other);
    while (g_pl.n) vkpl_free(vkpl_take(&g_pl, now, 0, 0));
}
'''
        with tempfile.TemporaryDirectory() as d:
            c, x = Path(d) / 't.c', Path(d) / 't'
            c.write_text(code)
            hostcc.run(['clang', '-O1', '-Wall', '-Werror', '-fsanitize=address,undefined', '-I', str(VK), str(c), '-o', str(x)], check=True)
            subprocess.run([str(x)], check=True, timeout=30)


if __name__ == '__main__':
    unittest.main()
