"""The Mali engine's savings on the recording thread, each behind a switch: address lookups (DM_VK_MALI_LOOKUP), incremental uniform shadows (DM_VK_MALI_UB_INC) and the parts of a submission
(DM_VK_MALI_PARTS). The engine's own C over stand-ins, on this computer: no phone, no GPU."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
MALI, ADRENO = ROOT / 'dm/gfx/vk_android_mali', ROOT / 'dm/gfx/vk_android'
CC = next((c for c in ('clang', 'cc', 'gcc') if shutil.which(c)), None)


def part(text, start, end):
    i = text.index(start)
    return text[i:text.index(end, i)]


HEAD = r'''
#undef NDEBUG
#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static int on;
#define VKA_ENV(k, d) (on)
'''

LOOKUP = r'''
typedef struct { uintptr_t lo, hi; uint64_t bda, boff; } seg_t;
static seg_t g_sg[4096]; static int g_nsg; static _Atomic uint64_t g_sg_gen; static uint64_t searches;
static struct { int n; uint64_t lo, hi; } g_hole;   // one range given back
static pthread_rwlock_t g_rw = PTHREAD_RWLOCK_INITIALIZER; static _Atomic uint64_t g_lkw_rec_ns, g_lkw_oth_ns;
static uint64_t mono_ns(void) { return 0; }
static int sg_find(uintptr_t a) { searches++; int r = -1; for (int i = 0; i < g_nsg && g_sg[i].lo <= a; i++) r = i; return r; }
static int vkh_piece(const void *h, uint64_t lo, uint64_t hi, uint64_t a, uint64_t *plo, uint64_t *phi) {
    (void)h; if (a >= g_hole.lo && a < g_hole.hi) return 0;
    *plo = a >= g_hole.hi && lo < g_hole.hi ? g_hole.hi : lo; *phi = a < g_hole.lo && hi > g_hole.lo ? g_hole.lo : hi; return 1;
}
#define __builtin_thread_pointer() ((void *)&g_sg)
%s
static uint32_t rnd(void) { static uint32_t x = 2463534242u; x ^= x << 13; x ^= x >> 17; x ^= x << 5; return x; }
int main(void) {
    uint64_t cost[2] = {0};
    vka_mem_rec_thread();
    for (on = 0; on < 2; on++) for (int round = 0; round < 40; round++) {
        uintptr_t at = 0x4000000000ull; g_nsg = 200 + (int)(rnd() %% 200);   // a new table: segments with gaps between some of them, some 64 MiB apart
        for (int i = 0; i < g_nsg; i++) { at += rnd() %% 3 ? 0 : (uintptr_t)(rnd() %% 64) << 16; if (rnd() %% 16 == 0) at = (at + (64u << 20)) & ~((64ull << 20) - 1);
            g_sg[i].lo = at; at += (uintptr_t)(1 + rnd() %% 40) << 14; g_sg[i].hi = at; g_sg[i].bda = at * 3; g_sg[i].boff = 0; }
        g_hole.n = round & 1; g_hole.lo = g_sg[50].lo + 0x1000; g_hole.hi = g_hole.lo + 0x1000;
        atomic_fetch_add(&g_sg_gen, 1);
        uintptr_t ask[64]; for (int i = 0; i < 64; i++) ask[i] = i %% 2 ? 0x4000000000ull + ((uintptr_t)rnd() << 2) %% (at - 0x4000000000ull) : g_sg[rnd() %% (unsigned)g_nsg].lo + rnd() %% 0x4000;
        ask[0] = g_hole.lo + 8; ask[1] = 0x1000; ask[2] = at + 0x100000;   // in the hole, before every segment, past them all
        uint64_t s0 = searches;
        for (int k = 0; k < 4000; k++) {
            uintptr_t a = ask[rnd() %% 64]; seg_t tmp; const seg_t *g = lookup(a, &tmp);
            const seg_t *w = NULL; for (int i = 0; i < g_nsg; i++) if (a >= g_sg[i].lo && a < g_sg[i].hi) w = &g_sg[i];
            if (w && g_hole.n && a >= g_hole.lo && a < g_hole.hi) w = NULL;
            assert(!g == !w);
            if (w) assert(a >= g->lo && a < g->hi && g->lo >= w->lo && g->hi <= w->hi && g->boff == g->lo - w->lo && g->bda == w->bda + g->boff);
        }
        cost[on] += searches - s0;
    }
    printf("%%llu searches without, %%llu with\n", (unsigned long long)cost[0], (unsigned long long)cost[1]);
    assert(cost[1] * 4 < cost[0]);   // the repeated misses no longer search
    return 0;
}
'''

PARTS = r'''
static int g_nx;
%s
static int left_at(int draws, int n) {   // the draw after which no part is left, n draws a part; -1: some are left
    g_nx = 0; uint64_t in = 0;
    for (int d = 0; d < draws; d++) { if (g_nx >= parts_max()) return d; if (in >= part_draws(n)) { g_nx++; in = 0; } in++; }
    return -1;
}
int main(void) {
    on = 0; int a = left_at(6800, 150); assert(a >= 4800 && a <= 4801);   /* as it was: 32 parts of 150 */
    on = 1; assert(left_at(6800, 150) == -1 && left_at(19000, 150) == -1 && left_at(20000, 150) > 19000); return 0;
}
'''


@unittest.skipUnless(CC, 'no C compiler')
class MaliCpu(unittest.TestCase):
    def run_c(self, src):
        with tempfile.TemporaryDirectory() as t:
            c, exe = Path(t) / 't.c', Path(t) / 't.exe'
            c.write_text(HEAD + src, encoding='utf-8')
            r = subprocess.run([CC, '-std=gnu11', '-O1', '-w', '-o', str(exe), str(c), '-lpthread'], capture_output=True, text=True, encoding='utf-8')
            self.assertEqual(r.returncode, 0, r.stderr)
            r = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_lookup(self):   # the right segment on and off, and far fewer searches on
        s = (MALI / 'vka_mem.c').read_text(encoding='utf-8')
        self.run_c(LOOKUP.replace('%s', part(s, 'enum { NLC = 1024 };', 'int vka_addr(uint64_t addr'), 1).replace('%%', '%'))

    def test_parts(self):
        s = (MALI / 'vka_exec.c').read_text(encoding='utf-8')
        code = part(s, 'enum { NCHUNK = 80', 'static struct { VkCommandBuffer') + re.search(r'^static uint64_t part_draws.*$', s, re.M).group(0)
        self.run_c(PARTS.replace('%s', code, 1))

    def test_uniform_shadows(self):   # t_android_ubdefer.c tests the Adreno engine's header: this engine has the same one, and starts as before (8 scanned slots, no incremental shadow)
        self.assertEqual((MALI / 'vka_ub_defer.h').read_bytes(), (ADRENO / 'vka_ub_defer.h').read_bytes())
        s = (MALI / 'vka_draw.c').read_text(encoding='utf-8')
        self.assertIn('int inc = VKA_ENV("DM_VK_MALI_UB_INC", 0) > 0; UB.q.m_hash = inc;', s)


if __name__ == '__main__': unittest.main()
