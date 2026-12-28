// What the largest free range below 4 GB would be with ART's ranges given back (dm/host/a32/a32_mem.c a32_mem_largest_joined), on the memory maps of reports
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
typedef struct a32_gap { uint32_t lo, hi; } a32_gap;
enum { A32_AFTER_MAX = 260 };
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
// The host's two blocks (64 KB and 16 MB) and ART's sentinel page: given back after them as before, or before them
static void after(const char *what, const char *maps, uint32_t was, uint32_t now) {
    static const uint32_t blocks[] = {0x10000, 0x1000000}; a32_gap g[64], page = {0xebad6000, 0xebad7000}; int n = gaps(maps, g); char t[200];
    snprintf(t, sizeof t, "%s, page after the blocks", what); is(t, a32_mem_largest_after(g, n, page, 0, blocks, 2), was);
    snprintf(t, sizeof t, "%s, page before them", what); is(t, a32_mem_largest_after(g, n, page, 1, blocks, 2), now);
}
int main(void) {
    // reports 3376 and 3377, OnePlus PKG110 on Android 17: the log's mappings; a7ddc000-ab624000 stands for the smaller ones it does not list
    after("3376", "02000000-22000000 rw-p 00000000 00:00 0 [anon:dalvik-main space]\n"
                  "52000000-72000000 rw-p 00000000 00:00 0 [anon:dalvik-free list large object space]\n"
                  "72000000-7a11c000 r--s 00000000 00:01 4119 /memfd:jit-zygote-cache (deleted)\n"
                  "a7ddc000-ab624000 r--p 00000000 00:00 0\n"
                  "ab624000-b1eed000 ---p 00000000 00:00 0 [anon:dalvik-non moving space]\n"
                  "b1eed000-b2eec000 rw-p 00000000 00:00 0 [anon:dalvik-non moving space]\n"
                  "ebad6000-ebad7000 ---p 00000000 00:00 0 [anon:Sentinel fault page]\n", 907, 1233);
    // report 484, Android 13: the 16 MB go to the 267 MB range, nothing to gain
    after("484", "01000000-02010000 ---p 00000000 00:00 0\n12c00000-52c00000 rw-p 00000000 00:00 0 [anon:dalvik-main space (region space)]\n"
                 "6fd6a000-9dfae000 rw-p 00000000 00:00 0\nebad6000-ebad7000 ---p 00000000 00:00 0 [anon:Sentinel fault page]\n", 1568, 1568);
    // report 618: the largest range is not the one the page cuts, nothing to gain
    after("618", "01000000-38010000 rw-p 00000000 00:00 0\n6f726000-d5980000 rw-p 00000000 00:00 0\nebad6000-ebad7000 ---p 00000000 00:00 0 [anon:Sentinel fault page]\n", 887, 887);
    // no range for the 16 MB at all: 0, and nothing is decided from it
    after("full", "01000000-ff800000 rw-p 00000000 00:00 0\n", 0, 0);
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
