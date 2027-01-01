// What the largest free range below 4 GB would be with ART's ranges given back (dm/host/a32/a32_mem.c a32_mem_largest_joined), on the memory maps of reports
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include "../a32/a32_mem.h"
#include "a32_join_body.h"   // cut from a32_mem.c by the Makefile: that file needs Linux
static int fails;
static void is(const char *what, uint32_t got, uint32_t mb) { int ok = got >> 20 == mb; fails += !ok; printf("%s %s: %u MB (want %u)\n", ok ? "ok" : "FAIL", what, got >> 20, mb); }
#define N(a) (int)(sizeof a / sizeof *a)
// The free ranges of a /proc/self/maps listing, as a32_mem_gaps finds them
static int gaps(const char *maps, a32_gap *g) {
    int n = 0; unsigned long long prev = 0x01000000, lo, hi;
    for (const char *l = maps; l && *l; l = strchr(l, '\n') ? strchr(l, '\n') + 1 : NULL) {
        if (sscanf(l, "%llx-%llx", &lo, &hi) != 2) continue;
        if (lo > prev) g[n++] = (a32_gap){(uint32_t)prev, (uint32_t)lo};
        if (hi > prev) prev = hi;
    }
    if (prev < 0xfffff000) g[n++] = (a32_gap){(uint32_t)prev, 0xfffff000};
    return n;
}
#define MB (1u << 20)
enum { ENOUGH = 0x6A000000, SPARE = 0x15800000 };   // HEAP_ENOUGH and 344 MB, as a32_host_app.c asks
static const a32_gap k_page = {0xebad6000, 0xebad7000};
// What a start would do with the free ranges g: the host's blocks in their order, the page given back first or after the second one, the modules' own size, the heap region
// from the largest range down in 2 MB steps, then 9 MB for the main thread's stack. Returns the heap region, 0 when the start would stop; *second: the largest range left
static uint32_t boot(const a32_gap *g, int n, int first, uint32_t modules, uint32_t *second) {
    a32_block b[7] = {{0x10000, 0x10000}, {0x1000000, 0x10000}, {modules, 0x200000}};
    int before = first ? 0 : 2; *second = 0;
    a32_after a = a32_mem_after(g, n, k_page, before, b, 3); uint32_t lo = (a.lo + 0x1FFFFF) & ~0x1FFFFFu;
    if (!a.size || a.size < 0x18200000) return 0;
    for (uint32_t heap = (a.lo + a.size - lo) & ~0x1FFFFFu; heap >= 0x18000000; heap -= 0x200000) {
        b[3] = (a32_block){heap, 0x200000}; b[4] = (a32_block){A32_STACK_REGION, 0x200000}; b[5] = (a32_block){A32_ALIAS_REGION, 0x200000}; b[6] = (a32_block){0x100000, 0x10000};
        if (!a32_mem_after(g, n, k_page, before, b, 7).size) continue;
        b[6].size += 9 * MB; a = a32_mem_after(g, n, k_page, before, b, 7);
        *second = a.size; return a.size ? heap : 0;
    }
    return 0;
}
static void after(const char *what, const char *maps, uint32_t was, uint32_t now, int first) {
    a32_gap g[64]; int n = gaps(maps, g); char t[200]; a32_after w, a; uint32_t s;
    int got = a32_mem_sentinel_first(g, n, k_page, ENOUGH, SPARE, &w, &a);
    fails += got != first; printf("%s %s: the page is given back %s the blocks\n", got == first ? "ok" : "FAIL", what, got ? "before" : "after");
    snprintf(t, sizeof t, "%s, heap region with the page after the blocks", what); is(t, boot(g, n, 0, 64 * MB, &s), was);
    snprintf(t, sizeof t, "%s, with the page before them", what); is(t, boot(g, n, 1, 64 * MB, &s), now);
}
// What a32_host_app.c itself does (region_tail_early, heap_place, heap_short), on a phone made of g_free: what it gives back is added, what it reserves is taken away
static a32_gap g_free[300]; static int g_nfree, g_sentinel, g_touched, g_given; static uint32_t g_space_lo, g_space_hi;
typedef struct a32_os { uint32_t heap_lo, heap_max; } a32_os;
static a32_os g_os; static uint32_t g_heap_region; static int g_rt;
static int by_size(const void *a, const void *b) { const a32_gap *x = a, *y = b; uint32_t p = x->hi - x->lo, q = y->hi - y->lo; return (p < q) - (p > q); }
static void join(void) {
    int k = 0, n = g_nfree; if (!n) return;
    qsort(g_free, (size_t)n, sizeof *g_free, by_lo);
    for (int i = 1; i < n; i++) if (g_free[i].lo <= g_free[k].hi) { if (g_free[i].hi > g_free[k].hi) g_free[k].hi = g_free[i].hi; } else g_free[++k] = g_free[i];
    g_nfree = k + 1; qsort(g_free, (size_t)g_nfree, sizeof *g_free, by_size);
}
int a32_mem_gaps(a32_gap *g, int max) { join(); int n = g_nfree < max ? g_nfree : max; memcpy(g, g_free, (size_t)n * sizeof *g); return n; }
int a32_mem_has_sentinel(void) { return g_sentinel; }
int a32_mem_region_tail(uint32_t keep, uint32_t *lo, uint32_t *hi, const char **why) {
    *why = "test";
    if (!g_space_hi || g_space_hi - g_space_lo < keep + 64 * MB || g_touched) return 0;
    *lo = g_space_lo + keep; *hi = g_space_hi; return 1;
}
int a32_mem_give_back(uint32_t lo, uint32_t hi) {
    if (hi == g_space_hi) { g_given = 1; g_space_hi = lo; }
    g_free[g_nfree++] = (a32_gap){lo, hi}; join(); return 1;
}
int a32_mem_drop_sentinel(void) { int s = g_sentinel; if (s) a32_mem_give_back(k_page.lo, k_page.hi); g_sentinel = 0; return s; }
uint32_t a32_mem_reserve(uint32_t size, uint32_t align) {
    join();
    for (int i = g_nfree - 1; i >= 0; i--) {
        uint64_t a = ((uint64_t)g_free[i].lo + align - 1) & ~(uint64_t)(align - 1); uint32_t end = (uint32_t)a + size, hi = g_free[i].hi;
        if (a + size > hi) continue;
        g_free[i].hi = (uint32_t)a; if (end < hi) g_free[g_nfree++] = (a32_gap){end, hi};
        if (g_free[i].lo == g_free[i].hi) g_free[i] = g_free[--g_nfree];
        join(); return (uint32_t)a;
    }
    return 0;
}
static int a32_os_init(a32_os *os, int *rt, uint32_t heap, uint32_t stack, uint32_t alias) {
    a32_gap keep[300]; int n = (join(), g_nfree); memcpy(keep, g_free, sizeof keep); (void)rt;
    os->heap_max = heap;
    if ((os->heap_lo = a32_mem_reserve(heap, 0x200000)) && a32_mem_reserve(stack, 0x200000) && a32_mem_reserve(alias, 0x200000) && a32_mem_reserve(0x100000, 0x10000)) return 0;
    memcpy(g_free, keep, sizeof keep); g_nfree = n; return -1;
}
static long page_size(int n) { (void)n; return 0x1000; }
#define sysconf page_size
#define _SC_PAGESIZE 0
#define errno 0
static int g_quiet;
#define LOG(...) (g_quiet ? 0 : (printf("  "), printf(__VA_ARGS__), printf("\n")))
#include "a32_tail_body.h"   // cut from a32_host_app.c by the Makefile
static void phone(const char *maps) {
    g_nfree = gaps(maps, g_free); g_sentinel = strstr(maps, "Sentinel") != NULL; g_touched = g_given = 0; g_space_lo = g_space_hi = 0; g_os = (a32_os){0, 0}; g_heap_cap = 0x80000000u;
    for (const char *l = maps; l && *l; l = strchr(l, '\n') ? strchr(l, '\n') + 1 : NULL) {
        const char *e = strchr(l, '\n'), *r = strstr(l, "region space"); unsigned lo, hi;
        if (r && e && r < e && sscanf(l, "%x-%x", &lo, &hi) == 2) { g_space_lo = lo; g_space_hi = hi; }
    }
}
// A start as a32_app_preload does it (fit: the profile's DM_A32_HEAP_FIT), then the game's first SetHeapSize of want bytes as a32_os.c serves it (0: none). The heap region's size
static uint32_t start(const char *maps, const char *fit, int touched, uint32_t want) {
    if (fit) setenv("DM_A32_HEAP_FIT", fit, 1); else unsetenv("DM_A32_HEAP_FIT");
    phone(maps); g_touched = touched; region_tail_early();
    if (!a32_mem_reserve(0x10000, 0x10000) || !a32_mem_reserve(0x1000000, 0x10000)) return 0;
    a32_mem_drop_sentinel();
    if (!a32_mem_reserve(74 * MB, 0x200000) || !(g_heap_region = heap_place())) return 0;
    a32_mem_reserve(9 * MB, 0x10000);   // the main thread's stack
    if (want > g_os.heap_max) heap_short(&g_os, want);
    return g_os.heap_max;
}
static void tail(const char *what, const char *maps, const char *fit, int touched, uint32_t want, uint32_t mb, int given) {
    char t[200]; uint32_t heap = start(maps, fit, touched, want * MB);
    snprintf(t, sizeof t, "%s, DM_A32_HEAP_FIT %s, a game that asks %u MB: heap region", what, fit ? fit : "not set", want); is(t, heap, mb);
    fails += g_given != given; printf("%s %s: the end of the region space %s\n", g_given == given ? "ok" : "FAIL", what, g_given ? "given back" : "left alone");
}
// Report 7819, Rune Factory 4 Special on an AYN Thor: its SetHeapSize is 906 MB, a constant of its code
static const char k_7819[] = "00010000-38013000 rw-p 00000000 00:00 0\n70635000-76880000 rw-p 00000000 00:00 0\n"
    "76880000-d6880000 rw-p 00000000 00:00 0 [anon:dalvik-main space (region space)]\nebad6000-ebad7000 ---p 00000000 00:00 0 [anon:Sentinel fault page]\n";
// Report 6221, Ni no Kuni on a vivo V2361A, Android 16: a region space of 2,304 MB, and no room for any heap
static const char k_6221[] = "02010000-0fea0000 rw-p 00000000 00:00 0\n18000000-a8000000 rw-p 00000000 00:00 0 [anon:dalvik-main space (region space)]\n"
    "a8000000-e8000000 rw-p 00000000 00:00 0\nebad6000-ebad7000 ---p 00000000 00:00 0 [anon:Sentinel fault page]\nebad7000-f3d73000 rw-p 00000000 00:00 0\n";
// Report 2201 and most AYN Thors: the space at 300 MB, nothing larger comes of it
static const char k_2201[] = "12c00000-52c00000 rw-p 00000000 00:00 0 [anon:dalvik-main space (region space)]\n6f925000-9db69000 rw-p 00000000 00:00 0\n"
    "ebad6000-ebad7000 ---p 00000000 00:00 0 [anon:Sentinel fault page]\n";
static void tails(void) {
    tail("7819", k_7819, NULL, 0, 906, 1360, 1);
    tail("7819, a game that fits", k_7819, NULL, 0, 900, 900, 0);          // one that starts today: nothing is given back
    tail("7819, a game that takes what there is", k_7819, NULL, 0, 0, 900, 0);
    tail("7819, more than there would be", k_7819, NULL, 0, 1400, 900, 0);  // it would stop all the same
    tail("7819, a page in use there", k_7819, NULL, 1, 906, 900, 0);
    tail("7819", k_7819, "1", 0, 906, 1684, 1);                            // the option: at the start, as before
    tail("6221", k_6221, NULL, 0, 0, 1792, 1);
    tail("2201", k_2201, NULL, 0, 1824, 1570, 0); tail("2201", k_2201, "1", 0, 1824, 1570, 0);
}
static uint32_t g_rnd = 1;
static uint32_t R(uint32_t m) { g_rnd = g_rnd * 1664525u + 1013904223u; return (g_rnd >> 8) % m; }
// Random layouts: where the page is given back first, no start that worked stops, no heap region gets smaller, and 344 MB beside it stay
static void random_layouts(void) {
    uint32_t early = 0, bad = 0, gain = 0;
    for (int i = 0; i < 200000; i++) {
        a32_gap g[16]; int n = 0; uint32_t at = 0x01000000 + R(64) * MB; a32_after w, a;
        while (n < 12) {
            uint32_t len = (R(3) ? R(400) : R(1400)) * MB; len += R(256) * 0x1000u; uint32_t end = at + len;
            if (end < at || end > k_page.lo) end = k_page.lo;
            if (end > at) g[n++] = (a32_gap){at, end};
            uint32_t next = end + (1 + (R(2) ? R(64) : R(1200))) * MB;
            if (next < end || next >= k_page.lo) break;
            at = next;
        }
        uint32_t top = R(4) ? 0xfffff000u : k_page.hi + R(325) * MB + 0x1000; g[n++] = (a32_gap){k_page.hi, top};
        uint32_t modules = (16 + 2 * R(57)) * MB, s0, s1;   // up to 128 MB
        if (!a32_mem_sentinel_first(g, n, k_page, ENOUGH, SPARE, &w, &a)) continue;
        uint32_t h0 = boot(g, n, 0, modules, &s0), h1 = boot(g, n, 1, modules, &s1);
        early++; gain += h1 > h0;
        if (h1 < h0 || (s0 >= SPARE && s1 < SPARE)) { if (bad++ < 5) { printf("  modules %u MB: heap %u -> %u MB, beside it %u -> %u MB;", modules >> 20, h0 >> 20, h1 >> 20, s0 >> 20, s1 >> 20);
            for (int k = 0; k < n; k++) printf(" %x-%x", g[k].lo, g[k].hi); printf("\n"); } }
    }
    fails += bad || !early; printf("%s random layouts: the page first in %u, a larger heap region in %u, worse in %u\n", bad || !early ? "FAIL" : "ok", early, gain, bad);
}
// Random layouts and games: whoever starts today (its first heap fits, or it asks for none) has no page given back and the region it had; whoever is refused is served or is left as it was
static void random_tails(void) {
    uint32_t today = 0, saved = 0, stops = 0, bad = 0;
    for (int i = 0; i < 200000; i++) {
        char m[1024] = ""; size_t at = 0; uint32_t a = 0x01000000 + R(900) * MB, space = (1024 + 512 * R(3)) * MB;
        for (int k = 0, big = (int)R(3); k < 3; k++) {
            uint32_t len = k == big ? space : (1 + R(600)) * MB; if (a + len < a || a + len > k_page.lo) break;
            at += (size_t)snprintf(m + at, sizeof m - at, "%08x-%08x rw-p 00000000 00:00 0%s\n", a, a + len, k == big ? " [anon:dalvik-main space (region space)]" : ""); a += len + R(900) * MB; if (a >= k_page.lo) break;
        }
        snprintf(m + at, sizeof m - at, "ebad6000-ebad7000 ---p 00000000 00:00 0 [anon:Sentinel fault page]\n");
        phone(m); if (!g_space_hi) continue;
        uint32_t want = (R(4) ? 2 * R(900) : 0) * MB, was = start(m, NULL, 1, want), lo = g_os.heap_lo, now = start(m, NULL, 0, want);   // was: with the end in use, as without this code
        int ok;
        if (was && want <= was) { today++; ok = !g_given && now == was && g_os.heap_lo == lo; }
        else if (now && want <= now) { saved++; ok = g_given; }
        else { stops++; ok = !was || (now == was && !g_given); }   // refused as before, or no start at all without it
        if (!ok && bad++ < 5) printf("  asks %u MB, heap %u -> %u MB, given %d:\n%s", want >> 20, was >> 20, now >> 20, g_given, m);
    }
    fails += bad || !today || !saved || !stops; printf("%s random region spaces: %u start as today with nothing given back, %u start now, %u stop as before, wrong in %u\n",
        bad || !today || !saved || !stops ? "FAIL" : "ok", today, saved, stops, bad);
}
int main(void) {
    // reports 3376 and 3377, OnePlus PKG110 on Android 17: the log's mappings; a7ddc000-ab624000 stands for the smaller ones it does not list
    after("3376", "02000000-22000000 rw-p 00000000 00:00 0 [anon:dalvik-main space]\n"
                  "52000000-72000000 rw-p 00000000 00:00 0 [anon:dalvik-free list large object space]\n"
                  "72000000-7a11c000 r--s 00000000 00:01 4119 /memfd:jit-zygote-cache (deleted)\n"
                  "a7ddc000-ab624000 r--p 00000000 00:00 0\n"
                  "ab624000-b1eed000 ---p 00000000 00:00 0 [anon:dalvik-non moving space]\n"
                  "b1eed000-b2eec000 rw-p 00000000 00:00 0 [anon:dalvik-non moving space]\n"
                  "ebad6000-ebad7000 ---p 00000000 00:00 0 [anon:Sentinel fault page]\n", 906, 1230, 1);
    // report 484, Android 13: the 16 MB go to the 267 MB range, nothing to gain
    after("484", "01000000-02010000 ---p 00000000 00:00 0\n12c00000-52c00000 rw-p 00000000 00:00 0 [anon:dalvik-main space (region space)]\n"
                 "6fd6a000-9dfae000 rw-p 00000000 00:00 0\nebad6000-ebad7000 ---p 00000000 00:00 0 [anon:Sentinel fault page]\n", 1566, 1566, 0);
    // report 618: the largest range is not the one the page cuts, nothing to gain
    after("618", "01000000-38010000 rw-p 00000000 00:00 0\n6f726000-d5980000 rw-p 00000000 00:00 0\nebad6000-ebad7000 ---p 00000000 00:00 0 [anon:Sentinel fault page]\n", 884, 884, 0);
    // no range for the 16 MB at all: 0, and nothing is decided from it
    after("full", "01000000-ff800000 rw-p 00000000 00:00 0\n", 0, 0, 0);
    // no other range: the page first would leave no room for the main thread's stack beside the heap (0: the start stops)
    after("one range", "01000000-a0000000 rw-p 00000000 00:00 0\nebad6000-ebad7000 ---p 00000000 00:00 0 [anon:Sentinel fault page]\n", 1210, 0, 0);
    random_layouts();
    tails();
    g_quiet = 1; random_tails();
    // report 618, AYN Thor: region space 0x75980000-0xd5980000, ART's page at 0xebad6000
    a32_gap a[] = {{0x38010000, 0x6f726000}, {0xd5980000, 0xebad6000}, {0xebad7000, 0xfffff000}, {0xebad6000, 0xebad7000}};
    is("618 as it is", a32_mem_largest_joined(a, N(a)), 887);
    a32_gap b[] = {{0x38010000, 0x6f726000}, {0xd5980000, 0xebad6000}, {0xebad7000, 0xfffff000}, {0xebad6000, 0xebad7000}, {0x95980000, 0xd5980000}};
    is("618 with the end of the region space", a32_mem_largest_joined(b, N(b)), 1702);
    // report 327: region space 0x08d40000-0x68d40000, the free range above the JIT caches stays the largest
    a32_gap c[] = {{0xae5e7000, 0xebad6000}, {0xebad6000, 0xebad7000}, {0xebad7000, 0xfffff000}, {0x1000000, 0x8d40000}, {0x68d40000, 0x703a2000}};
    is("327 as it is", a32_mem_largest_joined(c, N(c)), 1306);
    a32_gap d[] = {{0xae5e7000, 0xebad6000}, {0xebad6000, 0xebad7000}, {0xebad7000, 0xfffff000}, {0x1000000, 0x8d40000}, {0x68d40000, 0x703a2000}, {0x28d40000, 0x68d40000}};
    is("327 with it: nothing larger", a32_mem_largest_joined(d, N(d)), 1306);
    // reports 422, 484: region space 0x12c00000-0x52c00000
    a32_gap e[] = {{0x9dfae000, 0xebad6000}, {0xebad6000, 0xebad7000}, {0xebad7000, 0xfffff000}, {0x52c00000, 0x6fd6a000}, {0x2010000, 0x12c00000}, {0x32c00000, 0x52c00000}};
    is("484 with it: nothing larger", a32_mem_largest_joined(e, N(e)), 1568);
    is("none", a32_mem_largest_joined(e, 0), 0);
    return fails != 0;
}
