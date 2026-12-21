// Device test of the host's memory below 4 GB for a 32-bit game (a32_low.c) and the heap region's top given to it (a32_os_heap_take): dm/host/a32/test/build.sh
#define _GNU_SOURCE
#include <stdarg.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>
#include "../a32_low.h"
#include "../a32_mem.h"
#include "../a32_os.h"

void a32_host_log(const char *fmt, ...) { va_list a; va_start(a, fmt); vprintf(fmt, a); va_end(a); printf("\n"); }
int a32_host_svc(a32_ctx *c, uint32_t num) { (void)c; (void)num; return 0; }
int a32_host_undef(a32_ctx *c, uint32_t word) { (void)c; (void)word; return 0; }
int a32_host_miss(a32_ctx *c, uint32_t pc) { (void)c; (void)pc; return 0; }
int a32_host_bridge(a32_ctx *c, uint32_t slot) { (void)c; (void)slot; return 0; }
int a32_host_svc64(uint32_t num, uint64_t *regs) { (void)num; (void)regs; return 0; }

static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL line %d: ", __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)
#define MB (1u << 20)

// the access of the page holding a, from /proc/self/maps: "rw-p" and the like, "" if unmapped
static const char *prot_of(uint32_t a) {
    static char prot[8]; unsigned long long lo, hi; char line[512]; FILE *f = fopen("/proc/self/maps", "r");
    prot[0] = 0;
    while (f && fgets(line, sizeof line, f)) if (sscanf(line, "%llx-%llx %7s", &lo, &hi, prot) == 3 && a >= lo && a < hi) { fclose(f); return prot; }
    if (f) fclose(f);
    prot[0] = 0; return prot;
}

static int n_reserve, reserve_on = 1, n_top;
static uint32_t top_lo, top_left;
static uint32_t t_reserve(uint32_t size) { n_reserve++; return reserve_on ? a32_mem_reserve(size, 0x10000) : 0; }
static uint32_t t_top(uint32_t size, uint32_t *got) {
    n_top++;
    uint32_t take = (size + 2 * MB - 1) & ~(2 * MB - 1);
    if (take > top_left) { *got = 0; return 0; }
    top_left -= take; *got = take; return top_lo + top_left;
}

int main(void) {
    uint32_t pg = (uint32_t)sysconf(_SC_PAGESIZE);
    a32_low l; a32_low_init(&l, pg, 4 * MB, t_reserve, t_top);

    // a block below 4 GB, writable, a page without access below it
    char *a = a32_low_get(&l, MB);
    CHECK(a && (uintptr_t)a < 0x100000000ull && (uintptr_t)a % pg == 0, "a block below 4 GB: %p", (void *)a);
    if (!a) { printf("%d failed\n", fails + 1); return 1; }
    memset(a, 0x5A, MB);
    CHECK(!strcmp(prot_of((uint32_t)(uintptr_t)a), "rw-p") && !strcmp(prot_of((uint32_t)(uintptr_t)a - 1), "---p"), "rw block, guard below: %s / %s",
          prot_of((uint32_t)(uintptr_t)a), prot_of((uint32_t)(uintptr_t)a - 1));
    CHECK(n_reserve == 1, "one 4 MB piece reserved: %d", n_reserve);

    // three 1 MB stacks fit in the 4 MB piece (one page of guard each); a fourth needs another piece
    char *b = a32_low_get(&l, MB), *c = a32_low_get(&l, MB);
    CHECK(b && c && n_reserve == 1, "three in one piece: reserves %d", n_reserve);
    CHECK(b == a + MB + pg && c == b + MB + pg, "packed: %p %p %p", (void *)a, (void *)b, (void *)c);

    // a block given back: no access, its pages dropped, its range reused for the next of the same size
    a32_low_put(&l, a, MB);
    CHECK(!strcmp(prot_of((uint32_t)(uintptr_t)a), "---p"), "no access once given back: %s", prot_of((uint32_t)(uintptr_t)a));
    char *a2 = a32_low_get(&l, MB);
    CHECK(a2 == a && a2[0] == 0 && a2[MB - 1] == 0, "reused, zero: %p %d", (void *)a2, a2 ? a2[0] : -1);

    // any size: two neighbours given back make one range a larger block fits in, without more reserved
    a32_low_put(&l, a2, MB); a32_low_put(&l, b, MB);
    int r0 = n_reserve;
    char *big = a32_low_get(&l, 2 * MB + pg);
    CHECK(big == a && n_reserve == r0, "merged neighbours hold a larger block: %p (want %p), reserves %d→%d", (void *)big, (void *)a, r0, n_reserve);
    a32_low_put(&l, big, 2 * MB + pg);
    char *small = a32_low_get(&l, 64 << 10);
    CHECK(small == c + MB + pg && n_reserve == r0, "and a smaller one: best fit, the rest of the piece after c: %p (want %p)", (void *)small, (void *)(c + MB + pg));
    a32_low_put(&l, small, 64 << 10);
    a32_low_stats s = a32_low_stats_get(&l);
    CHECK(s.used_n == 1 && s.used == MB + pg && s.free_n == 2 && s.free_largest == 2 * (MB + pg), "stats: used %u in %u, free %u in %u",
          s.used, s.used_n, s.free_largest, s.free_n);

    // larger than a piece: reserved as asked
    char *m = a32_low_get(&l, 8 * MB);
    CHECK(m && n_reserve == r0 + 1, "an 8 MB block: %p, reserves %d", (void *)m, n_reserve);
    if (m) { m[0] = 1; m[8 * MB - 1] = 2; }

    // no free range: the heap region's top, then nothing
    top_lo = a32_mem_reserve(16 * MB, 2 * MB); top_left = 16 * MB; reserve_on = 0;
    CHECK(top_lo, "a stand-in heap region");
    char *h1 = a32_low_get(&l, 6 * MB);
    CHECK(h1 && n_top == 1 && (uint32_t)(uintptr_t)h1 >= top_lo && (uint32_t)(uintptr_t)h1 < top_lo + 16 * MB, "from the heap top: %p", (void *)h1);
    if (h1) h1[6 * MB - 1] = 3;
    char *h2 = a32_low_get(&l, 12 * MB);
    CHECK(!h2, "nothing left: refused");
    s = a32_low_stats_get(&l);
    CHECK(s.fails == 1 && s.from_heap == 8 * MB && s.from_heap_n == 1, "stats: fails %u, from heap %u", s.fails, s.from_heap);

    // a32_os_heap_take: only once the game has set a heap, only above it, and SetHeapSize then stops below what was taken
    a32_rt rt; memset(&rt, 0, sizeof rt);
    a32_os os;
    CHECK(a32_os_init(&os, &rt, 64 * MB, 8 * MB, 8 * MB) == 0, "os init");
    uint32_t got = 1;
    CHECK(a32_os_heap_take(&os, MB, 8 * MB, &got) == 0 && got == 0, "no heap set yet: nothing taken");
    a32_ctx x; memset(&x, 0, sizeof x); x.r[1] = 40 * MB;
    CHECK(a32_os_svc(&os, &x, 0x01) == 1 && x.r[0] == 0, "SetHeapSize 40 MB");
    uint32_t t = a32_os_heap_take(&os, MB + pg, 8 * MB, &got);
    CHECK(t == os.heap_lo + 56 * MB && got == 8 * MB && os.heap_max == 56 * MB && os.heap_taken == 8 * MB, "8 MB from the top: %#x got %u max %u", t, got, os.heap_max);
    CHECK(a32_os_heap_take(&os, 17 * MB, 0, &got) == 0 && os.heap_max == 56 * MB, "never into the game's heap");
    memset(&x, 0, sizeof x); x.r[1] = 58 * MB;
    CHECK(a32_os_svc(&os, &x, 0x01) == 1 && x.r[0] != 0, "SetHeapSize past what is left refused: %#x", x.r[0]);
    memset(&x, 0, sizeof x); x.r[1] = 56 * MB;
    CHECK(a32_os_svc(&os, &x, 0x01) == 1 && x.r[0] == 0, "SetHeapSize up to it");
    CHECK(mprotect((void *)(uintptr_t)t, 8 * MB, PROT_READ | PROT_WRITE) == 0, "the taken range is the host's");
    *(volatile uint32_t *)(uintptr_t)t = 7; *(volatile uint32_t *)(uintptr_t)(os.heap_lo + 56 * MB - 4) = 8;
    CHECK(*(volatile uint32_t *)(uintptr_t)t == 7, "both usable");

    printf(fails ? "%d failed\n" : "a32_low_test: all passed\n", fails);
    return fails != 0;
}
