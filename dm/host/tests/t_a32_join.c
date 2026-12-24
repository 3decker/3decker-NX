// What the largest free range below 4 GB would be with ART's ranges given back (dm/host/a32/a32_mem.c a32_mem_largest_joined), on the memory maps of reports
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
typedef struct a32_gap { uint32_t lo, hi; } a32_gap;
#include "a32_join_body.h"   // cut from a32_mem.c by the Makefile: that file needs Linux
static int fails;
static void is(const char *what, uint32_t got, uint32_t mb) { int ok = got >> 20 == mb; fails += !ok; printf("%s %s: %u MB (want %u)\n", ok ? "ok" : "FAIL", what, got >> 20, mb); }
#define N(a) (int)(sizeof a / sizeof *a)
int main(void) {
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
