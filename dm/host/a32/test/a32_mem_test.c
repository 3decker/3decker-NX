// Device test of the a32 guest regions below 4 GB (dm/host/a32/test/build.sh).
#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/prctl.h>
#include "../a32_mem.h"

#ifndef PR_SET_VMA
#define PR_SET_VMA 0x53564d41
#define PR_SET_VMA_ANON_NAME 0
#endif
static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL line %d: ", __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

// ART's sentinel page cuts the space at 0xebad6000: one page nobody has access to is given back, anything else there stays
static void test_sentinel(void) {
    char *page = (char *)(uintptr_t)A32_ART_SENTINEL; a32_gap g[64]; int n, cut = 0;
    CHECK(a32_mem_drop_sentinel() == 0, "nothing mapped there: nothing to give back");
    CHECK(mmap(page, 0x1000, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_FIXED_NOREPLACE, -1, 0) == page, "map a page in use");
    strcpy(page, "mine");
    CHECK(a32_mem_drop_sentinel() == 0 && !strcmp(page, "mine"), "a page with access stays");
    munmap(page, 0x1000);
    CHECK(mmap(page, 0x2000, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_FIXED_NOREPLACE, -1, 0) == page, "map a larger reservation");
    CHECK(a32_mem_drop_sentinel() == 0, "a reservation of more than the one page stays");
    munmap(page, 0x2000);
    CHECK(mmap(page, 0x1000, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_FIXED_NOREPLACE, -1, 0) == page, "map the sentinel");
    n = a32_mem_gaps(g, 64);
    for (int i = 0; i < n; i++) cut += g[i].hi == A32_ART_SENTINEL;
    CHECK(cut == 1, "the page ends a free range");
    CHECK(a32_mem_drop_sentinel() == 1, "the sentinel is given back");
    n = a32_mem_gaps(g, 64); cut = 0;
    for (int i = 0; i < n; i++) cut += g[i].lo < A32_ART_SENTINEL && g[i].hi > A32_ART_SENTINEL + 0x1000;
    CHECK(cut == 1, "the ranges on both sides are one");
}

// The unused upper part of ART's large object space is taken only next to the largest free range, only under that name, only what was never touched, at most half of it
#define MB (1u << 20)
static char *los_map(uint32_t at, uint32_t size, const char *name) {
    char *p = mmap((void *)(uintptr_t)at, size, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE | MAP_FIXED_NOREPLACE, -1, 0);
    CHECK(p == (char *)(uintptr_t)at, "map the large object space");
    if (p != (char *)(uintptr_t)at) { printf("FAIL (%d), the rest not run\n", fails); exit(1); }   // the tests write to it
    if (name) CHECK(!prctl(PR_SET_VMA, PR_SET_VMA_ANON_NAME, p, size, name), "name it");
    return p;
}
static void test_los(void) {
    const char *name = "dalvik-free list large object space"; a32_gap g[64]; char why[1024]; uint32_t got;
    a32_mem_gaps(g, 64);
    uint32_t lo = (g[0].lo + 0x1FFFFF) & ~0x1FFFFFu, hi = lo + 512 * MB;
    void *fill = NULL; uint32_t fill_size = lo - g[0].lo;
    if (fill_size) CHECK((fill = mmap((void *)(uintptr_t)g[0].lo, fill_size, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_FIXED_NOREPLACE, -1, 0)) != MAP_FAILED, "fill up to it");
    CHECK(a32_mem_take_los(256 * MB, 32 * MB, why, sizeof why) == 0 && strstr(why, "none below 4 GB"), "no such space: nothing taken (%s)", why);
    char *p = los_map(lo, 512 * MB, NULL);
    CHECK(a32_mem_take_los(256 * MB, 32 * MB, why, sizeof why) == 0 && strstr(why, "below the largest free range"), "a mapping without the name stays (%s)", why);
    munmap(p, 512 * MB); p = los_map(lo, 512 * MB, name);
    strcpy(p, "low"); p[500 * MB] = 1;
    CHECK(a32_mem_take_los(256 * MB, 32 * MB, why, sizeof why) == 0 && p[500 * MB] == 1 && strstr(why, "untouched"), "a page in use near its top: all of it stays (%s)", why);
    munmap(p, 512 * MB); p = los_map(lo, 512 * MB, name);
    strcpy(p, "low"); p[400 * MB] = 1;
    void *wall = mmap((void *)(uintptr_t)hi, 0x1000, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_FIXED_NOREPLACE, -1, 0);
    CHECK(a32_mem_take_los(256 * MB, 32 * MB, why, sizeof why) == 0 && strstr(why, "below the largest free range"), "not next to the largest free range: stays (%s)", why);
    munmap(wall, 0x1000);
    got = a32_mem_take_los(256 * MB, 32 * MB, why, sizeof why);
    CHECK(got == 110 * MB && p[400 * MB] == 1 && !strcmp(p, "low") && strstr(why, "110 MB of its top taken"), "a page in use at 400 MB: the 110 MB above it (2 MB steps) taken: %u MB (%s)", got >> 20, why);
    a32_mem_gaps(g, 64);
    CHECK(g[0].lo == hi - 110 * MB, "the largest free range starts 110 MB lower: %#x", g[0].lo);
    munmap(p, 402 * MB); p = los_map(lo, 384 * MB, name); strcpy(p, "low");
    got = a32_mem_take_los(256 * MB, 32 * MB, why, sizeof why);
    CHECK(got == 192 * MB && !strcmp(p, "low"), "a 384 MB space: half of it taken, %u MB (%s)", got >> 20, why);
    munmap(p, 192 * MB); p = los_map(lo, 512 * MB, name); strcpy(p, "low");
    got = a32_mem_take_los(256 * MB, 32 * MB, NULL, 0);
    CHECK(got == 256 * MB && !strcmp(p, "low"), "the unused upper 256 MB taken, the rest stays: %u MB", got >> 20);
    a32_mem_gaps(g, 64);
    CHECK(g[0].lo == hi - 256 * MB, "the largest free range starts 256 MB lower: %#x", g[0].lo);
    munmap(p, 256 * MB);
    if (fill) munmap(fill, fill_size);
}

// The end of ART's region space: only under its name, only past what the runtime keeps, only when no page there was ever touched; nothing is given back by looking
static void test_region(void) {
    const char *name = "dalvik-main space (region space)"; a32_gap g[64]; uint32_t lo = 0, hi = 0;
    a32_mem_gaps(g, 64);
    uint32_t at = (g[0].lo + 0x1FFFFF) & ~0x1FFFFFu;
    CHECK(!a32_mem_region_tail(A32_ART_KEEP, &lo, &hi, NULL), "no such space");
    char *p = los_map(at, 1024 * MB, NULL);
    CHECK(!a32_mem_region_tail(A32_ART_KEEP, &lo, &hi, NULL), "a mapping without the name stays");
    munmap(p, 1024 * MB); p = los_map(at, 544 * MB, name);
    CHECK(!a32_mem_region_tail(A32_ART_KEEP, &lo, &hi, NULL), "32 MB past what is kept: not worth it");
    munmap(p, 544 * MB); p = los_map(at, 1024 * MB, name); strcpy(p, "low"); p[511 * MB] = 1;
    CHECK(a32_mem_region_tail(A32_ART_KEEP, &lo, &hi, NULL) && lo == at + 512 * MB && hi == at + 1024 * MB, "the upper half: %#x-%#x", lo, hi);
    p[900 * MB] = 1;
    CHECK(!a32_mem_region_tail(A32_ART_KEEP, &lo, &hi, NULL) && p[900 * MB] == 1, "a page in use there: all of it stays");
    munmap(p, 1024 * MB); p = los_map(at, 1024 * MB, name); strcpy(p, "low");
    CHECK(a32_mem_region_tail(A32_ART_KEEP, &lo, &hi, NULL) && a32_mem_give_back(lo, hi) && !strcmp(p, "low"), "given back");
    a32_mem_gaps(g, 64); CHECK(g[0].lo == at + 512 * MB, "the largest free range starts there: %#x", g[0].lo);
    munmap(p, 512 * MB);
}

// Whether a mapping can have a name that /proc/self/maps shows: not in QEMU's user emulation (its prctl refuses PR_SET_VMA), nor on a kernel without CONFIG_ANON_VMA_NAME.
// ART's spaces are known by their names alone, so nothing can stand in for them there
static int names_work(void) {
    char line[512]; int seen = 0; void *p = mmap(NULL, 0x1000, PROT_READ, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0); FILE *f;
    if (prctl(PR_SET_VMA, PR_SET_VMA_ANON_NAME, p, 0x1000, "a32 mem test") || !(f = fopen("/proc/self/maps", "r"))) { munmap(p, 0x1000); return 0; }
    while (fgets(line, sizeof line, f)) seen |= strstr(line, "[anon:a32 mem test]") != NULL;
    fclose(f); munmap(p, 0x1000);
    return seen;
}

int main(void) {
    int names = names_work();
    if (!names) printf("NOT TESTED here: the large object space and the region space (this system does not name mappings: QEMU's emulation, or an old kernel)\n");
    test_sentinel();
    if (names) { test_los(); test_region(); }
    // again as the published app runs: not dumpable, so /proc/self/pagemap is root's (report 1041); the flag is as it was afterwards
    CHECK(!prctl(PR_SET_DUMPABLE, 0, 0, 0, 0), "not dumpable");
    if (names) test_region();
    CHECK(prctl(PR_GET_DUMPABLE, 0, 0, 0, 0) == 0, "the dumpable flag was not put back");
    prctl(PR_SET_DUMPABLE, 1, 0, 0, 0);
    a32_gap g[64];
    int n = a32_mem_gaps(g, 64);
    CHECK(n > 0, "no free range below 4 GB");
    for (int i = 0; i < n; i++) {
        CHECK(g[i].hi > g[i].lo && (uint64_t)g[i].hi <= 0x100000000ull && g[i].lo >= A32_MEM_FLOOR, "gap %d %#x-%#x", i, g[i].lo, g[i].hi);
        if (i) CHECK(g[i].hi - g[i].lo <= g[i - 1].hi - g[i - 1].lo, "gaps not largest first at %d", i);
    }
    printf("largest free range below 4 GB: %#x-%#x (%u MB), %d ranges\n", g[0].lo, g[0].hi, (g[0].hi - g[0].lo) >> 20, n);

    // something already mapped where the first reservation would go is left alone
    uint32_t first = (g[0].lo + 0x1FFFFF) & ~0x1FFFFFu;
    char *pre = mmap((void *)(uintptr_t)first, 0x10000, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_FIXED_NOREPLACE, -1, 0);
    CHECK(pre == (void *)(uintptr_t)first, "pre-map");
    strcpy(pre, "mine");

    uint32_t a = a32_mem_reserve(64u << 20, 0x200000), b = a32_mem_reserve(64u << 20, 0x200000);
    CHECK(a && b && a != b, "reserve: %#x %#x", a, b);
    CHECK(a % 0x200000 == 0 && b % 0x200000 == 0, "alignment %#x %#x", a, b);
    CHECK(!(a < first + 0x10000 && first < a + (64u << 20)) && !(b < first + 0x10000 && first < b + (64u << 20)), "overlaps the pre-map");
    CHECK(!(a < b + (64u << 20) && b < a + (64u << 20)), "the two reservations overlap");
    CHECK(strcmp(pre, "mine") == 0, "pre-map clobbered");

    CHECK(a32_mem_commit(a + 0x1000, 0x2000, PROT_READ | PROT_WRITE) == 0, "commit");
    volatile uint32_t *p = (uint32_t *)(uintptr_t)(a + 0x1000);
    p[0] = 0x12345678; p[0x7FF] = 0x9ABCDEF0;
    CHECK(p[0] == 0x12345678 && p[0x7FF] == 0x9ABCDEF0, "committed memory");
    n = a32_mem_gaps(g, 64);
    CHECK(a32_mem_reserve(g[0].hi - g[0].lo + 0x400000, 0x200000) == 0, "a reservation larger than every free range must fail");

    // a reservation takes the smallest range it fits in: the largest stays whole for the heap
    n = a32_mem_gaps(g, 64);
    uint32_t split = (g[0].lo + (96u << 20) + 0x1FFFFF) & ~0x1FFFFFu;   // cuts about 96 MB off the largest range
    CHECK(mmap((void *)(uintptr_t)split, 0x1000, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_FIXED_NOREPLACE, -1, 0) == (void *)(uintptr_t)split, "split");
    a32_gap cut = {g[0].lo, split};
    n = a32_mem_gaps(g, 64); a32_gap large = g[0];
    uint32_t c = a32_mem_reserve(80u << 20, 0x200000);
    CHECK(c && !(c >= large.lo && c < large.hi) && (c >= cut.lo && c < cut.hi), "80 MB at %#x: want it in %#x-%#x, not in the largest range %#x-%#x", c, cut.lo, cut.hi, large.lo, large.hi);

    printf(fails ? "FAIL (%d)\n" : "PASS\n", fails);
    return fails != 0;
}
