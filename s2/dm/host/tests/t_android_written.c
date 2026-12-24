// vka_written.h: the ranges found by runs against a plain page by page translation, over random page tables and segments; and the write queue's repeated ranges
#include "../../gfx/vk_android/vka_written.h"
#include <stdio.h>
enum { NP = 3000, PP = 1500 };                      // virtual and physical pages
static const uint64_t VB = 0x4000000000ull, PB = 0x7000000000ull;
static int64_t pt[NP]; static uint8_t segof[PP], vseg[NP]; static uint8_t lateof[NP];
static uint64_t rnd(void) { static uint64_t x = 88172645463325252ull; x ^= x << 13; x ^= x >> 7; x ^= x << 17; return x; }
static int id(uint64_t a, uint64_t *end) {          // the segment at a (0 none), and the end of its page
    *end = (a | 4095) + 1;
    if (a >= PB && a < PB + PP * 4096ull) return segof[(a - PB) >> 12];
    if (a >= VB && a < VB + NP * 4096ull) return vseg[(a - VB) >> 12] ? 256 + vseg[(a - VB) >> 12] : 0;
    return 0;
}
static uint64_t seg(uint64_t p, uint64_t n, int *placed) {
    uint64_t e, a = p; int s = id(p, &e); *placed = s != 0;
    while (e < p + n) { a = e; uint64_t f; if (id(a, &f) != s) break; e = f; }
    return (e < p + n ? e : p + n) - p;
}
static int runs(uint64_t lo, uint64_t hi, uint64_t *a, uint64_t *b, uint64_t *p, int max) {
    int n = 0; uint64_t s = 0, e = 0, q = 0;
    for (uint64_t v = lo & ~4095ull; v < hi && n < max; v += 4096) {
        int64_t f = v >= VB && v < VB + NP * 4096ull ? pt[(v - VB) >> 12] : -1; if (f < 0) continue;
        uint64_t ph = PB + (uint64_t)f * 4096; if (e == v && q + (e - s) == ph) { e += 4096; continue; }
        if (e) { a[n] = s; b[n] = e; p[n++] = q; }
        s = v; e = v + 4096; q = ph;
    }
    if (e && n < max) { a[n] = s; b[n] = e; p[n++] = q; }
    return n;
}
static void late(uint64_t a, uint64_t n) { for (uint64_t v = a & ~4095ull; v < a + n; v += 4096) lateof[(v - VB) >> 12] = 1; }
static int fails;
#define CK(c, ...) do { if (!(c) && fails++ < 8) { printf("line %d: ", __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)
int main(void) {
    vkwr_list l = {0}, w = {0}; long ranges = 0, pages = 0;
    for (int t = 0; t < 1500; t++) {
        int alone = t % 7 == 0, direct = t % 5 == 0; memset(vseg, 0, sizeof vseg);
        for (int i = 0; i < NP;) {                   // mapped runs, holes, single pages (alone: more runs than one call returns)
            int k = alone ? 1 : 1 + (int)(rnd() % (t % 3 ? 400 : 20)), hole = alone ? 0 : rnd() % 2; int64_t at = (int64_t)(rnd() % PP);
            for (; k-- && i < NP; i++, at++) pt[i] = hole || at >= PP ? -1 : at;
        }
        for (int i = 0, s = 1; i < PP; s = s % 250 + 1) { int k = 1 + (int)(rnd() % 300), v = rnd() % 5 ? s : 0; for (; k-- && i < PP; i++) segof[i] = (uint8_t)v; }
        if (direct) { int i = (int)(rnd() % NP), k = 1 + (int)(rnd() % 200); for (; k-- && i < NP; i++) vseg[i] = 1; }
        uint64_t a = VB + rnd() % (NP * 4096ull), n = 1 + rnd() % (VB + NP * 4096ull - a); if (t % 11 == 0) n = 1 + rnd() % 9000;
        if (a + n > VB + NP * 4096ull) n = VB + NP * 4096ull - a;
        memset(lateof, 0, sizeof lateof);
        vkwr_build(&l, a, n, seg, runs, late);
        w.n = 0; int miss = 0; uint8_t want[NP] = {0};
        for (uint64_t v = a; v < a + n; pages++) {
            uint64_t e = (v | 4095) + 1, f; if (e > a + n) e = a + n; int i = (int)((v - VB) >> 12);
            uint64_t p = vseg[i] ? v : pt[i] < 0 ? 0 : PB + (uint64_t)pt[i] * 4096 + (v & 4095);
            if (p && id(p, &f)) vkwr_add(&w, p, p + (e - v)); else if (p) miss = want[i] = 1;
            v = e;
        }
        CK(l.n == w.n && !memcmp(l.r, w.r, (size_t)w.n * sizeof *w.r), "round %d: %d ranges, the plain walk %d", t, l.n, w.n);
        CK(l.miss == miss && !memcmp(want, lateof, NP), "round %d: missing memory %d, plain %d", t, l.miss, miss);
        ranges += l.n;
    }
    // The queue: against moving each entry by itself, for lists of ranges with other writes between them
    vkwr_rng A[40], B[3] = {{1, 2}, {5, 9}, {20, 30}}; for (int i = 0; i < 40; i++) A[i] = (vkwr_rng){1000u + 10u * (unsigned)i, 1005u + 10u * (unsigned)i};
    gw_t q[400]; int nq = 0; uint64_t seq = 1; memset(q, 0, sizeof q);
    #define ADD(L, N) do { if (!vkwr_again(q, nq, L, N, &seq)) for (int j = 0; j < (N); j++) q[nq++] = (gw_t){(L)[j].lo, (L)[j].hi, 0, seq++, 0, GW_OPAQUE, 0, NULL}; } while (0)
    for (int i = 0; i < 50; i++) { ADD(A, 40); ADD(B, 3); }
    CK(nq == 43, "%d entries, not 43", nq);
    for (int i = 1; i < nq; i++) CK(q[i].seq > q[i - 1].seq, "entry %d out of order", i);
    CK(seq == 1 + 50 * 43, "seq %llu", (unsigned long long)seq);
    CK(q[0].lo == 1000 && q[40].lo == 1, "the lists' places");
    q[nq++] = (gw_t){1, 2, 3, seq++, 0, GW_COPY, 0, NULL}; ADD(B, 3); CK(nq == 47, "past a copy: %d", nq); ADD(B, 3); CK(nq == 47, "after the copy: %d", nq);
    for (int i = 0; i < nq; i++) q[i].fence = 7;
    ADD(B, 3); CK(nq == 50 && q[46].fence == 7 && !q[47].fence, "another submission: %d", nq);
    q[48].value = 1; ADD(B, 3); CK(nq == 53, "an entry that changed: %d", nq);
    printf("t_android_written: %s (%ld ranges, %ld pages by the plain walk)\n", fails ? "FAIL" : "ok", ranges, pages);
    free(l.r); free(w.r); return fails != 0;
}
