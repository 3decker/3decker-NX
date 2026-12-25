// 3DECKER-NX: a tracked texture's shared edge pages (vka_edges.h): DM_VK_MALI_DIRTY_OPT's quick answer is the full one, with the same stamp, hashes and mark kept, over random
// writes to a small tracked memory, and its pages are protected whenever the caller may go on without an upload
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define CK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); exit(1); } } while (0)
enum { PG = 256, NP = 12 };
typedef struct { uint8_t m[PG * NP]; uint64_t gen[NP]; uint8_t prot[NP]; uint64_t now; long nprot; } world;   // the write tracking: a write to a protected page moves the clock and stamps the page
static world *W; static uint8_t *g_base;
typedef struct { const void *mem; void *vpool, *span; struct { uint64_t size; } L; struct { int format; } d; uint64_t stamp, serial, edge_h[2]; int edged, tf; uint32_t w, h; } vka_img;
static uintptr_t nvn_dirty_block_bytes(void) { return PG; }
static int getpagesize(void) { return PG; }
static int dm_guest_unmapped(uintptr_t a, uint64_t n) { (void)a; (void)n; return 0; }
static uint64_t nvn_dirty_now(void) { return W->now; }
static void nvn_dirty_protect(const void *p, size_t n) {
    size_t a = (size_t)((const uint8_t *)p - g_base); W->nprot++;
    for (size_t k = a / PG; k <= (a + n - 1) / PG; k++) W->prot[k] = 1;
}
static int nvn_dirty_since_span(const void *span, const void *p, size_t n, uint64_t st) {
    (void)span; if (!n) return 0;
    size_t a = (size_t)((const uint8_t *)p - g_base);
    for (size_t k = a / PG; k <= (a + n - 1) / PG; k++) if (W->gen[k] > st) return 1;
    return 0;
}
#define VLOG(...) ((void)0)
#define VKA_ENV(n, d) (d)
#include "../../gfx/vk_android_mali/vka_edges.h"

static uint64_t g_s = 0x9e3779b97f4a7c15ull;
static uint32_t rnd(uint32_t n) { g_s ^= g_s << 13; g_s ^= g_s >> 7; g_s ^= g_s << 17; return (uint32_t)(g_s >> 32) % n; }
static void cpu_write(world *w, size_t a, uint8_t v) { size_t k = a / PG; if (w->prot[k]) { w->prot[k] = 0; w->gen[k] = ++w->now; } g_base[a] = v; }
int main(void) {
    static world a, b; static _Alignas(PG) uint8_t mem[PG * NP]; g_base = mem;
    long clean = 0, dirty = 0, pa = 0, pb = 0;
    for (int round = 0; round < 20000; round++) {
        memset(&a, 0, sizeof a); a.now = 1; for (size_t i = 0; i < sizeof mem; i++) mem[i] = (uint8_t)rnd(4);
        size_t lo = rnd(PG * 4), n = 1 + rnd(round % 3 ? PG * 7 : PG);
        vka_img x = {.mem = mem + lo, .span = &a, .L = {n}, .stamp = 1, .tf = round & 1};
        W = &a; x.stamp = nvn_dirty_now(); nvn_dirty_protect(x.mem, n); img_edges_take(&x);
        b = a; vka_img y = x;
        for (int step = 0; step < 12; step++) {
            for (uint32_t k = rnd(3); k; k--) {   // one write, seen by both: around the texture mostly
                size_t at = rnd(4) ? (rnd(2) ? lo + n + rnd(PG) : lo - (lo ? rnd((uint32_t)lo) : 0)) : lo + rnd((uint32_t)n); uint8_t v = (uint8_t)rnd(4);
                if (at >= sizeof mem) continue;
                cpu_write(&a, at, v); cpu_write(&b, at, v);
            }
            W = &a; int da = nvn_dirty_since_span(x.span, x.mem, n, x.stamp); W = &b; int db = nvn_dirty_since_span(y.span, y.mem, n, y.stamp); CK(da == db);
            if (!da) continue;
            W = &a; long p0 = a.nprot; int ra = img_edges_clean_(&x, 0); pa += a.nprot - p0;
            W = &b; p0 = b.nprot; int rb = img_edges_clean_(&y, 1); pb += b.nprot - p0;
            CK(ra == rb && x.stamp == y.stamp && x.edged == y.edged && x.edge_h[0] == y.edge_h[0] && x.edge_h[1] == y.edge_h[1]);
            if (ra || x.tf) CK(!memcmp(a.prot, b.prot, sizeof a.prot));   // no upload has to follow: protected as before
            if (ra) clean++; else {
                dirty++; if (x.tf && rnd(2)) continue;   // (tf_skip_locked: left as it is)
                W = &a; x.stamp = nvn_dirty_now(); nvn_dirty_protect(x.mem, n); img_edges_take(&x);   // the upload
                W = &b; y.stamp = nvn_dirty_now(); nvn_dirty_protect(y.mem, n); img_edges_take(&y);
            }
            CK(!memcmp(a.prot, b.prot, sizeof a.prot) && !memcmp(a.gen, b.gen, sizeof a.gen) && a.now == b.now);
        }
    }
    CK(clean > 1000 && dirty > 1000 && pb < pa);
    printf("t_android_mali_edges: ok (%ld clean, %ld written, protections %ld -> %ld)\n", clean, dirty, pa, pb);
    return 0;
}
