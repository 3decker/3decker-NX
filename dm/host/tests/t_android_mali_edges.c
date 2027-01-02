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
static uintptr_t g_block = PG;   // the tracker's block: it only grows (vkmb_block)
static uintptr_t nvn_dirty_block_bytes(void) { return g_block; }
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
static int g_lanes = 1;   // DM_VK_EDGE_HASH
#define VKA_ENV(n, d) (g_lanes)
#include "../../gfx/vk_android_mali/vka_edges.h"

static uint64_t g_s = 0x9e3779b97f4a7c15ull;
static uint32_t rnd(uint32_t n) { g_s ^= g_s << 13; g_s ^= g_s >> 7; g_s ^= g_s << 17; return (uint32_t)(g_s >> 32) % n; }
static void cpu_write(world *w, size_t a, uint8_t v) { size_t k = a / PG; if (w->prot[k]) { w->prot[k] = 0; w->gen[k] = ++w->now; } g_base[a] = v; }
// The tracker's blocks grow while textures are followed, a write or a protection takes a whole block, and a quick "clean" is still never said of a texture with a byte changed since its upload
static void grow(void) {
    static world a; static _Alignas(PG * 4) uint8_t mem[PG * NP], up[PG * NP]; g_base = mem; W = &a; long clean = 0, dirty = 0, grown = 0;
    for (int round = 0; round < 20000; round++) {
        memset(&a, 0, sizeof a); a.now = 1; g_block = PG; for (size_t i = 0; i < sizeof mem; i++) mem[i] = (uint8_t)rnd(4);
        size_t lo = rnd(PG * 4), n = 1 + rnd(round % 3 ? PG * 7 : PG);
        vka_img x = {.mem = mem + lo, .span = &a, .L = {n}, .stamp = a.now, .tf = round & 1};
        nvn_dirty_protect(x.mem, n); img_edges_take(&x); memcpy(up, mem, sizeof mem);
        for (int step = 0; step < 16; step++) {
            if (g_block < PG * 4 && !rnd(8)) { g_block *= 2; grown++; }
            for (uint32_t k = rnd(3); k; k--) {
                size_t at = rnd(sizeof mem), b = at & ~(size_t)(g_block - 1);
                if (a.prot[at / PG]) { a.now++; for (size_t p = b / PG; p < (b + g_block) / PG; p++) if (a.prot[p]) { a.prot[p] = 0; a.gen[p] = a.now; } }
                mem[at] = (uint8_t)rnd(4);
            }
            if (!rnd(16)) g_lanes = !g_lanes;   // the option moved while the game runs
            int same = !memcmp(mem + lo, up + lo, n), d = nvn_dirty_since_span(x.span, x.mem, n, x.stamp);
            if (!d) { CK(same); continue; }
            if (img_edges_clean_(&x, 1)) { CK(same); clean++; for (size_t p = lo / PG; p <= (lo + n - 1) / PG; p++) CK(a.prot[p]); continue; }
            dirty++; x.stamp = a.now; nvn_dirty_protect(x.mem, n); img_edges_take(&x); memcpy(up, mem, sizeof mem);
        }
    }
    CK(clean > 1000 && dirty > 1000 && grown > 1000); g_block = PG;
    printf("t_android_mali_edges: blocks that grow ok (%ld clean, %ld written)\n", clean, dirty);
}
// Every single byte counts, at any length and place
static void hash(void) {
    static uint8_t m[300];
    for (size_t i = 0; i < sizeof m; i++) m[i] = (uint8_t)rnd(256);
    for (size_t n = 1; n <= sizeof m - 8; n++) { size_t o = n & 7; uint64_t h = ft_hash((uintptr_t)m + o, (uintptr_t)m + o + n);
        for (size_t i = 0; i < n; i++) { m[o + i] ^= 0x10; CK(ft_hash((uintptr_t)m + o, (uintptr_t)m + o + n) != h); m[o + i] ^= 0x10; } }
}
int main(void) {
    grow(); g_lanes = 0; hash(); g_lanes = 1; hash();
    static world a, b; static _Alignas(PG) uint8_t mem[PG * NP]; g_base = mem;
    long clean = 0, dirty = 0, pa = 0, pb = 0; uint64_t ha = 0, hb = 0;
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
            uint64_t h0 = g_edge_bytes; W = &a; long p0 = a.nprot; int ra = img_edges_clean_(&x, 0); pa += a.nprot - p0; ha += g_edge_bytes - h0; h0 = g_edge_bytes;
            W = &b; p0 = b.nprot; int rb = img_edges_clean_(&y, 1); pb += b.nprot - p0; hb += g_edge_bytes - h0;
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
    CK(clean > 1000 && dirty > 1000 && pb < pa && hb < ha);
    printf("t_android_mali_edges: ok (%ld clean, %ld written, protections %ld -> %ld, bytes hashed %llu -> %llu)\n", clean, dirty, pa, pb, (unsigned long long)ha, (unsigned long long)hb);
    return 0;
}
