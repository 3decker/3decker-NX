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
