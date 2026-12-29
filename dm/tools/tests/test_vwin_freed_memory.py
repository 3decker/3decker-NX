"""The sparse windows over a virtual pool (vka_mem.c vka_vwin_run) when pool memory is given back: both engines' own windows and bind queue (vka_sparse.c), cut out, with a GPU
that lags behind and runs each submission and bind batch as late or as early as its semaphores let it. A window nothing uses may stay bound to memory given back; no submission
that names a window may read such memory."""
from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[3]
PRELUDE = r"""
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define VKA_ENV(n, d) (!strcmp(n, "DM_VK_VWIN_SEG") ? SEG_ID : (d))
#define VLOG(...) ((void)0)
#define VRED(...) ((void)0)
#define VRED_ONCE(...) ((void)0)
#define VK_NULL_HANDLE 0
typedef uint64_t VkBuffer, VkImage, VkSemaphore, VkFence, VkDeviceMemory, VkDeviceSize, VkDeviceAddress, VkPipelineStageFlags; typedef int VkResult;
typedef struct { uint64_t resourceOffset, size, memory, memoryOffset; } VkSparseMemoryBind;
typedef struct { struct { int arrayLayer, mipLevel; } subresource; struct { int x, y; } offset; } VkSparseImageMemoryBind;
typedef struct { VkBuffer buffer; uint32_t bindCount; const VkSparseMemoryBind *pBinds; } VkSparseBufferMemoryBindInfo;
typedef struct { VkImage image; uint32_t bindCount; const VkSparseMemoryBind *pBinds; } VkSparseImageOpaqueMemoryBindInfo;
typedef struct { VkImage image; uint32_t bindCount; const VkSparseImageMemoryBind *pBinds; } VkSparseImageMemoryBindInfo;
typedef struct { int sType; const void *pNext; int waitSemaphoreValueCount; const uint64_t *pWaitSemaphoreValues; int signalSemaphoreValueCount; const uint64_t *pSignalSemaphoreValues; int semaphoreType; } VkTimelineSemaphoreSubmitInfo;
typedef struct { int sType; const void *pNext; int waitSemaphoreCount; const VkSemaphore *pWaitSemaphores; const VkPipelineStageFlags *pWaitDstStageMask; int signalSemaphoreCount; const VkSemaphore *pSignalSemaphores; } VkSubmitInfo;
typedef struct { int sType; const void *pNext; int waitSemaphoreCount; const VkSemaphore *pWaitSemaphores; uint32_t bufferBindCount; const VkSparseBufferMemoryBindInfo *pBufferBinds; uint32_t imageOpaqueBindCount;
    const VkSparseImageOpaqueMemoryBindInfo *pImageOpaqueBinds; uint32_t imageBindCount; const VkSparseImageMemoryBindInfo *pImageBinds; int signalSemaphoreCount; const VkSemaphore *pSignalSemaphores; } VkBindSparseInfo;
typedef struct { int sType; const void *pNext; int semaphoreType; } VkSemaphoreTypeCreateInfo; typedef struct { int sType; const void *pNext; } VkSemaphoreCreateInfo;
enum { VK_STRUCTURE_TYPE_TIMELINE_SEMAPHORE_SUBMIT_INFO, VK_STRUCTURE_TYPE_SUBMIT_INFO, VK_STRUCTURE_TYPE_BIND_SPARSE_INFO, VK_STRUCTURE_TYPE_SEMAPHORE_TYPE_CREATE_INFO, VK_STRUCTURE_TYPE_SEMAPHORE_CREATE_INFO,
       VK_SEMAPHORE_TYPE_TIMELINE, VK_PIPELINE_STAGE_ALL_COMMANDS_BIT = 1, VK_ERROR_DEVICE_LOST = -4 };
typedef struct vks_img { VkImage img; uint64_t last; } vks_img;
typedef struct { uint64_t sg, sp; } vka_gmem_gen_t;
static struct { int dev, q, sparse_buf; } V = {0, 0, 1};
static int vka_hung(void) { return 0; } static void vka_device_lost(const char *w) { (void)w; } static void slot_give(uint32_t s, uint64_t at) { (void)s; (void)at; } static void blocks_trim(void) {}
static void mtl_pool_need(const void *a, uint64_t n, const char *w) { (void)a; (void)n; (void)w; }
// ---- The queue: what was handed over, in order; an entry starts once what it waits for has signalled
enum { G = 65536, NB = 64, NW = 32, NOP = 1 << 16, MAXM = 1 << 16 };
typedef struct { int kind, started, done; uint64_t wait, signal, fence; int nb; struct { uint64_t buf, at, n, mem; } b[256]; int nu; struct { uint64_t buf, off, n; } u[8]; } op;   // kind 0 signal, 1 bind, 2 work
static op *Q; static int nq, first; static uint64_t sem, g_last, g_done;
static uint64_t map[NW][NB];   // the windows' pages now: the serial of the memory each is bound to, 0 none
static uint64_t handle_mem[MAXM]; static uint8_t gone[MAXM]; static uint64_t nmem;   // handle -> the memory made last with it; memory given back
static VkResult q_submit(int q, int n, const VkSubmitInfo *s, VkFence f) { (void)q; (void)n; (void)f; const VkTimelineSemaphoreSubmitInfo *t = s->pNext; op *o = &Q[nq++]; memset(o, 0, sizeof *o); o->wait = s->waitSemaphoreCount ? *t->pWaitSemaphoreValues : 0; o->signal = *t->pSignalSemaphoreValues; return 0; }
static VkResult q_bind(int q, int n, const VkBindSparseInfo *s, VkFence f) { (void)q; (void)n; (void)f; const VkTimelineSemaphoreSubmitInfo *t = s->pNext; op *o = &Q[nq++]; memset(o, 0, sizeof *o); o->kind = 1; o->wait = *t->pWaitSemaphoreValues; o->signal = *t->pSignalSemaphoreValues;
    for (uint32_t i = 0; i < s->bufferBindCount; i++) for (uint32_t k = 0; k < s->pBufferBinds[i].bindCount; k++) { const VkSparseMemoryBind *b = &s->pBufferBinds[i].pBinds[k]; if (o->nb == 256) abort();
        if (b->memory && gone[handle_mem[b->memory]]) { printf("memory given back is bound\n"); exit(2); }
        o->b[o->nb].buf = s->pBufferBinds[i].buffer; o->b[o->nb].at = b->resourceOffset; o->b[o->nb].n = b->size; o->b[o->nb++].mem = b->memory ? handle_mem[b->memory] : 0; }
    return 0; }
static VkResult mksem(int d, const VkSemaphoreCreateInfo *c, void *a, VkSemaphore *s) { (void)d; (void)c; (void)a; *s = 1; return 0; }
static struct { VkResult (*vkQueueSubmit)(int, int, const VkSubmitInfo *, VkFence); VkResult (*vkQueueBindSparse)(int, int, const VkBindSparseInfo *, VkFence); VkResult (*vkCreateSemaphore)(int, const VkSemaphoreCreateInfo *, void *, VkSemaphore *); } vk = {q_submit, q_bind, mksem};
"""
MIDDLE = r"""
// ---- Guest memory: segments (one VkDeviceMemory each) over physical addresses, the virtual pool's map, and what waits for a fence
typedef struct { uintptr_t lo, hi; VkDeviceMemory mem; VkDeviceSize boff; uint64_t id; } seg_t;
enum { NS = 12, SB = 4, PHYS = 0x10000000, VIRT = 0x40000000 };
static seg_t S[NS]; static uint64_t g_sg_gen = 1, g_sp_gen = 1, g_ids, vmap[NB];
static uint64_t freeh[MAXM]; static int nfreeh; static uint64_t nexth = 1;
static struct { uint64_t f, h, m; } F[NOP]; static int nF;
static vka_gmem_gen_t vka_gmem_gen(void) { return (vka_gmem_gen_t){g_sg_gen, g_sp_gen}; }
static int vka_gmem_gen_eq(vka_gmem_gen_t a, vka_gmem_gen_t b) { return a.sg == b.sg && a.sp == b.sp; }
static uint64_t nvn_sparse_run(uint64_t a, uint64_t len, uint64_t *ph) { uint64_t p = (a - VIRT) / G, o = (a - VIRT) % G; if (p >= NB || !vmap[p]) return 0; *ph = vmap[p] + o; return len < G - o ? len : G - o; }
static const seg_t *lookup(uintptr_t a, seg_t *tmp) { for (int i = 0; i < NS; i++) if (S[i].mem && a >= S[i].lo && a < S[i].hi) { *tmp = S[i]; return tmp; } return NULL; }
static void place(int i) { S[i].lo = PHYS + (uintptr_t)i * SB * G; S[i].hi = S[i].lo + SB * G; S[i].mem = nfreeh ? freeh[--nfreeh] : nexth++; if (nmem + 1 == MAXM) abort(); handle_mem[S[i].mem] = ++nmem; S[i].id = ++g_ids; g_sg_gen++; }   // the handle freed last comes back first, as an allocator gives them
static void let(int at) { gone[F[at].m] = 1; freeh[nfreeh++] = F[at].h; F[at] = F[--nF]; }
static void unplace(int i) { F[nF].f = g_last; F[nF].h = S[i].mem; F[nF].m = handle_mem[S[i].mem]; nF++; S[i].mem = 0; g_sg_gen++; }   // freed once the last fence reserved is done (the engine's unplace)
"""
MAIN = r"""
static long bad, idle, reads;
static void look(void) {   // every page a running submission may read now
    for (int i = first; i < nq; i++) if (Q[i].kind == 2 && Q[i].started && !Q[i].done) for (int u = 0; u < Q[i].nu; u++)
        for (uint64_t p = Q[i].u[u].off / G; p < (Q[i].u[u].off + Q[i].u[u].n + G - 1) / G; p++) { uint64_t m = map[Q[i].u[u].buf][p]; if (m) { reads++; if (gone[m]) bad++; } }
}
static void gpu(int steps) {
    while (steps-- > 0) {
        int c[64], nc = 0;
        for (int i = first; i < nq && nc < 64; i++) {
            op *o = &Q[i]; if (o->done) continue;
            if (o->started) { int before = 0; for (int k = first; k < i && !before; k++) before = Q[k].kind == 2 && !Q[k].done; if (!before) c[nc++] = i; continue; }   // work ends in order
            if (o->wait > sem) { if (o->kind == 2) break; continue; }   // work starts in order
            if (!o->kind) { int all = 1; for (int k = first; k < i && all; k++) all = Q[k].kind != 2 || Q[k].done; if (!all) continue; }   // a signal: all submissions before it are done
            c[nc++] = i;
        }
        if (!nc) return;
        op *o = &Q[c[rand() % nc]];
        if (o->kind == 0) { o->done = 1; sem = o->signal; }
        else if (o->kind == 1) { for (int k = 0; k < o->nb; k++) for (uint64_t p = 0; p < o->b[k].n / G; p++) map[o->b[k].buf][o->b[k].at / G + p] = o->b[k].mem; o->done = 1; sem = o->signal; }
        else if (!o->started) o->started = 1;
        else { look(); o->done = 1; g_done = o->fence; for (int k = 0; k < nF;) if (F[k].f <= g_done) let(k); else k++; }
        while (first < nq && Q[first].done) first++;
        look();
    }
}
int main(int argc, char **argv) {
    int again = argc > 1 && atoi(argv[1]); srand(3); Q = calloc(NOP, sizeof *Q);
    if (!vks_timeline()) return 1;
    for (int i = 0; i < NS; i++) place(i);
    for (int p = 0; p < NB; p++) vmap[p] = S[(NB - 1 - p) / SB % NS].lo + (uint64_t)(p % SB) * G;   // the pools in the opposite order (Monster Hunter Rise)
    for (int step = 0; step < 6000; step++) {
        uint64_t fence = ++g_last; op w = {.kind = 2, .fence = fence};   // the submission's fence is reserved before it is recorded
        for (int d = 0; d < 4; d++) {
            if (rand() % 3) {
                int r = rand() % 6; uint64_t a = VIRT + (uint64_t)r * 9 * G, n = (uint64_t)(12 + r) * G - 256; if (r == 5) n = 8 * G;
                VkBuffer b = 0; VkDeviceSize o = 0; if (vka_vwin_run(a, n, &b, &o)) { w.u[w.nu].buf = b; w.u[w.nu].off = o; w.u[w.nu++].n = n; }
            }
            int i = rand() % NS;   // the game meanwhile: a pool finalized, one made at the same place, the virtual pool's map changed
            if (rand() % 12 == 0) { if (S[i].mem) unplace(i); else place(i); }
            if (again && rand() % 40 == 0 && S[i].mem) { unplace(i); while (nF) { int k = nq; gpu(1); if (k == nq && first == nq) break; } if (!nF || F[nF - 1].f <= g_done) place(i); }   // finalized and made again before any window is asked for
            if (rand() % 25 == 0) { int p = rand() % NB / SB * SB; uint64_t s = PHYS + (uint64_t)(rand() % NS) * SB * G; for (int k = 0; k < SB; k++) vmap[p + k] = rand() % 6 ? s + (uint64_t)k * G : 0; g_sp_gen++; }
        }
        uint32_t nw = 0; VkSemaphore ws[4]; uint64_t wv[4]; VkPipelineStageFlags wst[4];
        vks_queue_locked(&nw, ws, wv, wst); w.wait = nw ? wv[0] : 0; Q[nq++] = w; if (nq > NOP - 8) abort();
        gpu(rand() % 8);
        while (g_last - g_done > 4) gpu(1);
        for (int x = 0; x < NW; x++) for (int p = 0; p < NB; p++) idle += map[x][p] && gone[map[x][p]];
    }
    if (reads < 10000 || idle < 100) { printf("the test does not reach the case (%ld reads, %ld idle)\n", reads, idle); return 3; }
    printf("%ld\n", bad); return 0;
}
"""


def cut(s, a, b='\n}\n'):
    i = s.index(a)
    return s[i:s.index(b, i) + len(b)]


def program(engine):
    d = REPO / 'dm/gfx' / engine
    sp, mem = (d / 'vka_sparse.c').read_text(encoding='utf-8'), (d / 'vka_mem.c').read_text(encoding='utf-8')
    queue = 'static pthread_mutex_t g_ks = PTHREAD_MUTEX_INITIALIZER;\n' + sp[sp.index('static VkSemaphore g_stl;'):sp.index('int vks_on(void)')]
    queue += cut(sp, 'int vks_timeline(void) {') + cut(sp, 'int vks_buf_bind(') + sp[sp.index('#define CMPK(x, y)'):sp.index('void vks_stats(')]
    win = cut(mem, 'enum { VW_MAX = 24', 'static vwin *vw_new(').removesuffix('static vwin *vw_new(')
    win += 'static vwin *vw_new(uint64_t lo, uint64_t hi) { if (g_nvw == VW_MAX) return NULL; vwin *w = &g_vw[g_nvw]; memset(w, 0, sizeof *w); w->lo = lo; w->hi = hi; w->buf = 1 + (uint64_t)g_nvw++; return w; }\n'
    return PRELUDE + queue + MIDDLE + win + cut(mem, 'uint64_t vka_vwin_run(') + MAIN


class WindowsAndFreedMemory(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cc = shutil.which('cc') or shutil.which('gcc')
        if not cls.cc:
            raise unittest.SkipTest('needs a C compiler')

    def read_freed(self, engine, seg_id, again):
        with tempfile.TemporaryDirectory() as tmp:
            c, x = Path(tmp) / 't.c', Path(tmp) / 't'
            c.write_text(program(engine), encoding='utf-8', newline='')
            b = subprocess.run([self.cc, '-std=gnu11', '-O1', '-g', '-fsanitize=address,undefined', '-fno-sanitize=nonnull-attribute', '-fno-sanitize-recover=all', '-pthread', f'-DSEG_ID={seg_id}', str(c), '-o', str(x)], capture_output=True, text=True)
            self.assertEqual(b.returncode, 0, b.stderr[:6000])
            r = subprocess.run([str(x), str(again)], capture_output=True, text=True, env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0'})
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr[:4000])
            return int(r.stdout)

    def test_no_submission_reads_memory_given_back(self):
        for engine in ('vk_android_mali', 'vk_android'):
            for again in (0, 1):
                with self.subTest(engine, again=again):
                    self.assertEqual(self.read_freed(engine, 1, again), 0)

    def test_the_fault_shows_with_the_switch_off(self):   # memory made again with the freed handle, at the same place
        for engine in ('vk_android_mali', 'vk_android'):
            with self.subTest(engine):
                self.assertGreater(self.read_freed(engine, 0, 1), 100)


if __name__ == '__main__':
    unittest.main()
