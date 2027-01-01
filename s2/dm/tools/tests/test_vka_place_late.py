"""DM_VK_PLACE_LATE: a pool left unplaced is placed before the draw that reads it, by the placing thread while the replay waits; when that cannot be, the wait ends.
The two switches together have one placing thread; a structure build or copy places its pools before its record."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

GFX = Path(__file__).resolve().parents[2] / 'gfx'
HEAD = r'''
#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>
#include <sys/resource.h>
#include "nvn/nvn_latepool.h"
#include "vk_android/vka_placesoon.h"
typedef uint64_t VkBuffer, VkDeviceSize;
typedef struct { uint64_t buffer, offset, range; } VkDescriptorBufferInfo;
enum { VKA_VP_CS_SSBO, VKA_VP_SSBO, VKA_NSTAGE = 6, VKA_R_BUF = 1, VK_DESCRIPTOR_TYPE_STORAGE_BUFFER = 7, LATE_NS = 500000000 };
typedef struct { int what, desc; uint64_t addr, size; } vka_res;
static struct { int n[VKA_NSTAGE]; vka_res r[VKA_NSTAGE][4]; } g_wk; static uint64_t g_late_left;   // (walk_all: LATE_NS at each draw)
#define DM_VK_SPARSE_GEOMETRY 0
#define vka_vp_maybe(a) 0
#define vka_vp_on(u) 0
#define vka_buffer_range(a, n, use, soft, b, o, p, whole) (uint64_t)0
#define short_fix(...) 0
#define VRED_ONCE(...) ((void)0)
#define VLOGQ(...) ((void)0)
#define VKA_ENV(n, d) 1
static struct { uint64_t sb_range; } V = {1 << 27}; static uint64_t ssbo_piece; static int unbound;
static void ssbo_unplaced(uint64_t a, uint64_t n, int mapped) { unbound++; }
enum { A = 0x10000000, B = 0x20000000, C = 0x30000000, D = 0x40000000, N = 0x4000000, PART = 0x10000 };
static _Atomic uint64_t is_lo[16], is_hi[16]; static _Atomic int nis, asks; static _Atomic int hold, slow = 20, helpers; static _Atomic int g_nlazy = 1; static __thread int t_ps; static __thread int replay;
static uint64_t seg(uint64_t a, uint64_t n) { for (int i = nis; i-- > 0;) if (a >= is_lo[i] && a < is_hi[i]) return n < is_hi[i] - a ? n : is_hi[i] - a; return 0; }
static int vka_addr(uint64_t a, uint64_t n, void *b, void *o, void *d) { return seg(a, n) == n; }
static uint64_t vka_buffer_run(uint64_t a, uint64_t n, VkBuffer *b, VkDeviceSize *o, uint64_t *p) { *b = 1; *o = a; *p = a; return seg(a, n); }
static uint64_t mono_ns(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (uint64_t)t.tv_sec * 1000000000 + (uint64_t)t.tv_nsec; }
static vkps g_ps = VKPS_INIT; static int g_ps_up;
typedef struct { uintptr_t mem; uint64_t size; int lazy, part; } pool_ent; static pool_ent g_pool[1] = {{D, N, 1, 0}}; static int g_npool = 1; static pthread_mutex_t g_pmu = PTHREAD_MUTEX_INITIALIZER, g_pendmu = PTHREAD_MUTEX_INITIALIZER;
static uintptr_t pg_align(void) { return 65536; } static int pend_overlaps(uintptr_t a, uintptr_t e) { return 0; } static void pool_need(const void *a, uint64_t n, const char *why, int s) { assert(0); }
static void placed(uint64_t a, uint64_t n) { static pthread_mutex_t mu = PTHREAD_MUTEX_INITIALIZER; assert(!replay); pthread_mutex_lock(&mu); int i = nis; is_lo[i] = a; is_hi[i] = a + n; nis = i + 1; pthread_mutex_unlock(&mu); }   // never on the replay's own thread
static void *ps_main(void *u) {
    t_ps = 1; helpers++;
    for (;;) { vkps_ask k = vkps_next(&g_ps); asks++; vkps_stuck(&g_ps, hold); while (hold) usleep(1000); vkps_stuck(&g_ps, 0); usleep(slow * 1000); if (k.e) placed(k.a, k.e - k.a); vkps_done(&g_ps); }
}
static void ps_start(void) { pthread_t th; g_ps_up = !pthread_create(&th, NULL, ps_main, NULL); }
static int nvn_pool_missed(uint64_t a, uint64_t *left); static int nvn_pools_raw(uint64_t *left);
static nvn_lates g_pool_late = {.mu = PTHREAD_MUTEX_INITIALIZER};
'''
MAIN = r'''
static void late_place(uint64_t lo, uint64_t n) { if (!vka_addr(lo, n, 0, 0, 0)) placed(lo, n); }
static void *game(void *u) { nvn_late_use(&g_pool_late, 0x900000, 4, late_place); return NULL; }
static uint64_t since(uint64_t t) { return (mono_ns() - t) / 1000000; }
static void idle(void) { while (!vkps_idle(&g_ps)) usleep(1000); }
int main(void) {
    VkDescriptorBufferInfo bi; uint64_t p; replay = 1;
    nvn_late_add(&g_pool_late, A, N); nvn_late_add(&g_pool_late, B, N); nvn_late_add(&g_pool_late, C, N); nvn_late_ask(&g_pool_late, A); g_late_left = LATE_NS;
    nvn_pools_raw(&g_late_left); assert(seg(A, N) == N && !seg(B, 1) && asks == 1);          // a shader that reads addresses from memory: the pools asked for, and no others
    nvn_pools_raw(&g_late_left); assert(asks == 1);
    assert(ssbo_desc(A + 64, 256, 0, 0, &bi, &p) && bi.offset == A + 64 && bi.range == 256 && asks == 1);
    nis++; is_lo[1] = B; is_hi[1] = B + PART;                                    // B: only a part is placed (a linear texture in it)
    assert(ssbo_desc(B + 64, 256, 0, 0, &bi, &p) && asks == 1);                 // what is there is used
    assert(ssbo_desc(B + 64, 0, 0, 0, &bi, &p) && bi.range == N - 64 && asks == 2);   // a buffer of unknown size is not cut at the part's end
    g_late_left = LATE_NS; hold = 1; uint64_t t = mono_ns();
    assert(!ssbo_desc(C + 64, 256, 0, 0, &bi, &p) && unbound == 1); t = since(t); assert(t >= 450 && t < 700);   // the placement waits for what the replay has to do: the replay goes on
    t = mono_ns(); assert(!ssbo_desc(C + 64, 256, 0, 0, &bi, &p) && unbound == 2 && mono_ns() - t < 20000000);   // and waits once only
    hold = 0; idle(); nis--; assert(!seg(C, 1)); pthread_t th; pthread_create(&th, NULL, game, NULL); pthread_join(th, NULL);   // the game's next recorded address, wherever it is
    assert(seg(C, N) == N && ssbo_desc(C + 64, 256, 0, 0, &bi, &p) && !atomic_load(&g_pool_late.n));
    assert(!ssbo_desc(0x50000000, 256, 0, 0, &bi, &p) && asks == 3);            // memory of no pool: as before
    enum { E = 0x60000000 };                                                     // helper at work, not stuck, for longer than the draw may wait
    nvn_late_add(&g_pool_late, E, N); g_late_left = LATE_NS; slow = 1500; t = mono_ns();
    assert(!ssbo_desc(E + 64, 256, 0, 0, &bi, &p)); t = since(t); assert(t >= 450 && t < 700); idle();
    assert(ssbo_desc(E + 64, 256, 0, 0, &bi, &p));                              // (the next draw has it)
    for (uint64_t k = 1; k <= 4; k++) { nvn_late_add(&g_pool_late, E + k * N, N); nvn_late_ask(&g_pool_late, E + k * N); }
    g_late_left = LATE_NS; slow = 300; asks = 0; t = mono_ns(); nvn_pools_raw(&g_late_left); t = since(t); assert(t >= 450 && t < 700); idle();   // one limit for all the pools of a draw
    assert(asks == 4); for (uint64_t k = 1; k <= 4; k++) assert(seg(E + k * N, N) == N);                                                          // and all are asked for
    slow = 20; nvn_late_all(&g_pool_late, late_place); nvn_late_use(&g_pool_late, E, 4, late_place); assert(!atomic_load(&g_pool_late.n));
    enum { F = 0x80000000u };                                                    // raw global memory and a storage buffer in a pool whose address was never asked for, in another stage
    nvn_late_add(&g_pool_late, F, N); g_wk.n[1] = 2; g_wk.r[1][0] = (vka_res){2, 7, F, 0}; g_wk.r[1][1] = (vka_res){VKA_R_BUF, VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, F + 64, 256};
    g_late_left = LATE_NS; if (nvn_pools_raw(&g_late_left)) late_buffers(); assert(seg(F, N) == N);   // placed before the table
    nvn_late_use(&g_pool_late, F, 4, late_place); assert(!nvn_pools_raw(&g_late_left));
    puts("ok"); return 0;
}
'''

SOON = r"""
int main(void) {
    uint64_t left = LATE_NS;
    vka_pool_need_soon((void *)D, N, "soon"); while (!vkps_idle(&g_ps)) usleep(1000);
    assert(seg(D, N) == N && helpers == 1);
    assert(vka_pool_need_now(B, N, "late", &left) && seg(B, N) == N); usleep(100000);
    assert(helpers == 1 && g_ps.in == 2 && g_ps.out == 2 && asks == 2);
    left = LATE_NS; assert(vka_pool_need_now(C, N, "late", &left) && asks == 3);
    puts("ok"); return 0;
}
"""
STRUCT = r"""
#include <assert.h>
#include <stdio.h>
#include "nvn/nvn_latepool.h"
typedef int NVNcommandBuffer; typedef struct { int x; } nvn_as_build, nvn_as_post;
typedef struct { uint64_t source, destination; } p_as_copy; typedef struct { uint64_t count; const nvn_as_build *b; uint64_t pn; const nvn_as_post *p; } p_as_build;
enum { A = 0x10000, B = 0x40000, N = 0x10000 };
static nvn_lates g_pool_late = {.mu = PTHREAD_MUTEX_INITIALIZER}; static int placed, recs; static union { p_as_copy c; p_as_build b; } rec;
static void late_place(uint64_t lo, uint64_t n) { placed++; }
static void late_use(uint64_t a, uint64_t n) { nvn_late_use(&g_pool_late, a, n, late_place); }
static int as_refused(void) { return 0; }
static void *record(void) { assert(placed == 2); recs++; return &rec; }   // both pools are there before the record is
#define REC(c, op, t) ((t *)record())
#define NVN_NOPROTO(name, ret, ...) static ret name(__VA_ARGS__)
"""
STRUCT_MAIN = r"""
int main(void) {
    nvn_as_build b = {0};
    for (int copy = 0; copy < 2; copy++) {
        placed = 0; nvn_late_add(&g_pool_late, A, N); nvn_late_add(&g_pool_late, B, N); nvn_late_ask(&g_pool_late, A); nvn_late_ask(&g_pool_late, B);
        if (copy) as_copy_rec(NULL, A + 16, B + 16); else nvnCommandBufferBuildAccelerationStructures(NULL, 1, &b, 0, NULL);
        assert(recs == copy + 1 && !g_pool_late.n);
    }
    puts("ok"); return 0;
}
"""


def function(text, head):
    at = text.index(head)
    return text[at:text.index('\n}', at) + 3]


@unittest.skipIf(sys.platform == 'win32', 'the sanitizers and time calls of the host build')
class PlaceLate(unittest.TestCase):
    def parts(self):
        mem, draw, nvn = ((GFX / p).read_text(encoding='utf-8') for p in ('vk_android/vka_mem.c', 'vk_android/vka_draw.c', 'nvn/hle_nvn.c'))
        once = mem[mem.index('static pthread_once_t g_ps_once'):]
        return (HEAD + once[:once.index('\n') + 1] + function(mem, 'void vka_pool_need_soon(') + function(mem, 'int vka_pool_need_now(') + function(nvn, 'int nvn_pool_missed(') + function(nvn, 'int nvn_pools_raw(')
                + function(draw, 'static int ssbo_desc(') + function(draw, 'static __attribute__((cold, noinline)) void late_buffers(void)')), nvn

    def run_c(self, code, sans=('address,undefined', 'thread')):
        with tempfile.TemporaryDirectory() as d:
            c, x = Path(d) / 't.c', Path(d) / 't'
            c.write_text(code, encoding='utf-8')
            for san in sans:
                b = subprocess.run(['clang', '-std=gnu11', '-O1', '-g', '-w', f'-fsanitize={san}', '-I', str(GFX), str(c), '-o', str(x), '-lpthread'], capture_output=True, text=True)
                self.assertEqual(b.returncode, 0, b.stderr[-3000:])
                r = subprocess.run([str(x)], capture_output=True, text=True, timeout=60)
                self.assertEqual((r.returncode, r.stdout), (0, 'ok\n'), (san, r.stderr[-3000:]))

    def test_before_the_draw(self):
        self.run_c(self.parts()[0] + MAIN)

    def test_with_place_soon(self):   # DM_VK_PLACE_SOON=1 too: one placing thread, whichever asks first
        self.run_c(self.parts()[0] + SOON)

    def test_structures(self):   # acceleration structures: their pools are placed when the command is recorded
        nvn = self.parts()[1]
        self.run_c(STRUCT + function(nvn, 'static void as_copy_rec(') + function(nvn, 'NVN_NOPROTO(nvnCommandBufferBuildAccelerationStructures,') + STRUCT_MAIN, ('address,undefined',))


if __name__ == '__main__':
    unittest.main()
