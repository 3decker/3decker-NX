// Device test of the a32 OS layer (svc adapter, memory model, counter): dm/host/a32/test/build.sh.
#include <stdarg.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include "../a32_os.h"

static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL line %d: ", __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

int a32_host_svc(a32_ctx *c, uint32_t num) { (void)c; (void)num; return 0; }
int a32_host_undef(a32_ctx *c, uint32_t word) { (void)c; (void)word; return 0; }
int a32_host_miss(a32_ctx *c, uint32_t pc) { (void)c; (void)pc; return 0; }
int a32_host_bridge(a32_ctx *c, uint32_t slot) { (void)c; (void)slot; return 0; }   // no host functions here: a bridge call stops the run
void a32_host_log(const char *fmt, ...) { va_list a; va_start(a, fmt); vprintf(fmt, a); va_end(a); printf("\n"); }

static uint64_t seen[8]; static uint32_t seen_num;
int a32_host_svc64(uint32_t num, uint64_t *regs) {   // the 64-bit svc handler as the app's host would run it
    memcpy(seen, regs, sizeof seen); seen_num = num;
    if (num == 0x29 && regs[1] == 0x11) { regs[0] = 0; regs[1] = 0x1122334455667788ull; return 1; }   // GetInfo, an id the OS layer delegates
    if (num == 0x18) { regs[0] = 0; regs[1] = 2; return 1; }   // WaitSynchronization: index 2
    return 0;
}

// 3DECKER-NX: the first heap that does not fit: a32_os_heap_short may move the region, once, and only while nothing of it is placed or told
static int g_asked, g_moves;
static int mover(a32_os *os, uint32_t want) {
    g_asked++; if (!g_moves) return 0;
    uint32_t at = a32_mem_reserve(want, 0x200000); munmap((void *)(uintptr_t)os->heap_lo, os->heap_max); os->heap_lo = at; os->heap_max = want; return 1;
}
static uint32_t set_heap(a32_os *os, uint32_t mb, uint32_t *at) {
    a32_ctx x; memset(&x, 0, sizeof x); x.r[1] = mb << 20; CHECK(a32_os_svc(os, &x, 0x01) == 1, "SetHeapSize served"); *at = x.r[1]; return x.r[0];
}
static void test_heap_short(a32_rt *rt) {
    static a32_os o; a32_ctx x; uint32_t at; a32_os_heap_short = mover;
    CHECK(!a32_os_init(&o, rt, 64u << 20, 8u << 20, 64u << 20), "init");
    CHECK(set_heap(&o, 80, &at) == 0xD001 && g_asked == 1 && o.heap_max == 64u << 20, "not moved: refused as before");
    g_moves = 1; uint32_t was = o.heap_lo;
    CHECK(set_heap(&o, 80, &at) == 0 && g_asked == 2 && at == o.heap_lo && at != was && o.heap_size == 80u << 20, "moved and served: %#x", at);
    *(volatile uint32_t *)(uintptr_t)(at + (80u << 20) - 4) = 7;
    CHECK(set_heap(&o, 96, &at) == 0xD001 && g_asked == 2, "a heap is placed: never asked again");
    CHECK(!a32_os_init(&o, rt, 64u << 20, 8u << 20, 64u << 20), "init");
    CHECK(set_heap(&o, 64, &at) == 0 && g_asked == 2, "a heap that fits: never asked");
    CHECK(!a32_os_init(&o, rt, 64u << 20, 8u << 20, 64u << 20), "init");
    memset(&x, 0, sizeof x); x.r[1] = 4; x.r[2] = 0xFFFF8001; a32_os_svc(&o, &x, 0x29);
    CHECK(set_heap(&o, 80, &at) == 0xD001 && g_asked == 2, "the game knows where the region is: it stays");
    a32_os_heap_short = NULL;
}

int main(void) {
    static a32_rt rt; static a32_os os; static a32_ctx c;
    test_heap_short(&rt);
    CHECK(a32_os_init(&os, &rt, 64u << 20, 8u << 20, 64u << 20) == 0, "init");

    // GetInfo of a region id comes from the OS layer; a 64-bit value lands in r1:r2
    memset(&c, 0, sizeof c); c.r[1] = 4; c.r[2] = 0xFFFF8001; c.r[0] = 0; c.r[3] = 0;   // HeapRegionAddress
    CHECK(a32_os_svc(&os, &c, 0x29) == 1 && c.r[0] == 0 && c.r[1] == os.heap_lo && c.r[2] == 0, "GetInfo heap: r0 %#x r1 %#x r2 %#x", c.r[0], c.r[1], c.r[2]);
    // the memory a game may take (TotalNonSystemMemorySize 0x15 less UsedNonSystemMemorySize 0x16; the SDK sizes its heap by it) is the heap's
    // room: the 64-bit host's own answer would be a 64-bit game's
    uint32_t tot, used;
    memset(&c, 0, sizeof c); c.r[1] = 0x15; c.r[2] = 0xFFFF8001;
    CHECK(a32_os_svc(&os, &c, 0x29) == 1 && c.r[0] == 0 && c.r[2] == 0, "GetInfo 0x15 r0 %#x r2 %#x", c.r[0], c.r[2]); tot = c.r[1];
    memset(&c, 0, sizeof c); c.r[1] = 0x16; c.r[2] = 0xFFFF8001;
    CHECK(a32_os_svc(&os, &c, 0x29) == 1 && c.r[0] == 0 && c.r[2] == 0, "GetInfo 0x16 r0 %#x r2 %#x", c.r[0], c.r[2]); used = c.r[1];
    CHECK(tot - used == os.heap_max - os.heap_size, "non-system memory free %#x, want the heap's room %#x", tot - used, os.heap_max - os.heap_size);
    memset(&c, 0, sizeof c); c.r[1] = 0x11; c.r[2] = 0xFFFF8001; c.r[0] = 0x89ABCDEF; c.r[3] = 0x01234567;
    CHECK(a32_os_svc(&os, &c, 0x29) == 1, "GetInfo delegated");
    CHECK(seen_num == 0x29 && seen[1] == 0x11 && seen[2] == 0xFFFF8001 && seen[3] == 0x0123456789ABCDEFull, "GetInfo inputs %#llx %#llx %#llx",
          (unsigned long long)seen[1], (unsigned long long)seen[2], (unsigned long long)seen[3]);
    CHECK(c.r[0] == 0 && c.r[1] == 0x55667788 && c.r[2] == 0x11223344, "GetInfo out r1 %#x r2 %#x", c.r[1], c.r[2]);

    // a 64-bit timeout split r0:r3 (WaitSynchronization) reaches x3 whole; the index comes back in r1
    memset(&c, 0, sizeof c); c.r[1] = 0x2000; c.r[2] = 3; c.r[0] = 0xFFFFFFFF; c.r[3] = 0x7FFFFFFF;
    CHECK(a32_os_svc(&os, &c, 0x18) == 1 && seen[3] == 0x7FFFFFFFFFFFFFFFull && seen[1] == 0x2000 && seen[2] == 3 && c.r[1] == 2,
          "WaitSynchronization x3 %#llx r1 %u", (unsigned long long)seen[3], c.r[1]);

    // SetHeapSize gives the heap below 4 GB, usable
    memset(&c, 0, sizeof c); c.r[1] = 0x400000;
    CHECK(a32_os_svc(&os, &c, 0x01) == 1 && c.r[0] == 0 && c.r[1] == os.heap_lo && os.heap_lo % 0x200000 == 0, "SetHeapSize r0 %#x r1 %#x", c.r[0], c.r[1]);
    volatile uint32_t *heap = (uint32_t *)(uintptr_t)c.r[1];
    heap[0] = 1; heap[0x3FFFFF / 4] = 2;
    CHECK(heap[0] == 1 && heap[0x3FFFFF / 4] == 2, "heap memory");

    // QueryMemory of a heap address: Normal, RW, the heap's range
    uint32_t info = os.heap_lo + 0x1000;   // a MemoryInfo written into the heap itself
    memset(&c, 0, sizeof c); c.r[0] = info; c.r[2] = os.heap_lo + 0x8000;
    CHECK(a32_os_svc(&os, &c, 0x06) == 1 && c.r[0] == 0, "QueryMemory");
    volatile uint64_t *mi = (uint64_t *)(uintptr_t)info; volatile uint32_t *mi32 = (uint32_t *)(uintptr_t)(info + 16);
    CHECK(mi[0] == os.heap_lo && mi[1] == 0x400000 && mi32[0] == 5 && mi32[2] == 3, "heap MemoryInfo %#llx %#llx state %u perm %u",
          (unsigned long long)mi[0], (unsigned long long)mi[1], mi32[0], mi32[2]);
    memset(&c, 0, sizeof c); c.r[0] = info; c.r[2] = os.heap_lo + os.heap_size + 0x10000;
    CHECK(a32_os_svc(&os, &c, 0x06) == 1 && mi32[0] == 0, "past the heap: state %u, want Free", mi32[0]);

    // MapMemory of a heap range the kernel holds as two mappings (memory that was a stack before: Pikmin 3 Deluxe's movie thread): mremap takes one mapping only, and has
    // unmapped the destination by the time it says so. UnmapMemory brings the contents back
    {
        uint32_t src = os.heap_lo + 0x40000, dst = os.stack_lo + 0x100000;
        madvise((void *)(uintptr_t)(src + 0x10000), 0x10000, MADV_DONTFORK);   // the second half: a mapping of its own
        *(volatile uint32_t *)(uintptr_t)src = 11; *(volatile uint32_t *)(uintptr_t)(src + 0x1FFFC) = 22;
        memset(&c, 0, sizeof c); c.r[0] = dst; c.r[1] = src; c.r[2] = 0x20000;
        CHECK(a32_os_svc(&os, &c, 0x04) == 1 && c.r[0] == 0, "MapMemory over two mappings: %#x", c.r[0]);
        if (!c.r[0]) {
            CHECK(*(volatile uint32_t *)(uintptr_t)dst == 11 && *(volatile uint32_t *)(uintptr_t)(dst + 0x1FFFC) == 22, "the contents at the destination");
            *(volatile uint32_t *)(uintptr_t)dst = 33;
            c.r[0] = dst; c.r[1] = src; c.r[2] = 0x20000;
            CHECK(a32_os_svc(&os, &c, 0x05) == 1 && c.r[0] == 0 && *(volatile uint32_t *)(uintptr_t)src == 33 && *(volatile uint32_t *)(uintptr_t)(src + 0x1FFFC) == 22, "UnmapMemory: %#x", c.r[0]);
        }
    }

    // 3DECKER-NX: an SDK 0 sdk's fixed stack bounds become the host's stack region, in the sdk's image only, and once
    {
        static uint32_t img[2][16] __attribute__((aligned(4096)));
        if ((uintptr_t)img >> 32 == 0) {   // (a module's base is a 32-bit address)
            for (int i = 0; i < 2; i++) { img[i][5] = 0x200; img[i][6] = 0x40004; img[i][7] = 4; img[i][8] = 0x200; }
            a32_module ms[2] = {{.name = "main", .base = (uint32_t)(uintptr_t)img[0], .size = sizeof img[0]}, {.name = "sdk", .base = (uint32_t)(uintptr_t)img[1], .size = sizeof img[1]}};
            a32_module *m0 = rt.mods; int n0 = rt.n_mods; rt.mods = ms; rt.n_mods = 2;
            CHECK(a32_os_legacy_stack(&os) == 1 && img[1][5] == os.stack_lo >> 12 && img[1][6] == ((os.stack_lo + os.stack_size) >> 12) + 4 && img[1][7] == 4 && img[1][8] == 0x200, "the sdk's stack bounds: %#x %#x", img[1][5], img[1][6]);
            CHECK(img[0][5] == 0x200 && img[0][6] == 0x40004, "another module's data is left alone");
            CHECK(a32_os_legacy_stack(&os) == 0, "a second look finds none");
            rt.mods = m0; rt.n_mods = n0;
        } else printf("SKIP: the legacy stack bounds need a low image (a non-PIE build)\n");
    }

    // mrrc p15, #0, r2, r3, c14 (CNTPCT): a 19.2 MHz count in r2:r3, rising; the guest resumes after it
    memset(&c, 0, sizeof c); c.next_pc = 0x1000;
    CHECK(a32_os_undef(&os, &c, 0xEC532F0E) == 1 && c.next_pc == 0x1004, "mrrc served, next_pc %#x", c.next_pc);
    uint64_t t0 = (uint64_t)c.r[3] << 32 | c.r[2];
    for (volatile int i = 0; i < 2000000; i++) {}
    a32_os_undef(&os, &c, 0xEC532F0E);
    uint64_t t1 = (uint64_t)c.r[3] << 32 | c.r[2];
    CHECK(t1 > t0 && t0 > 0, "counter %llu -> %llu", (unsigned long long)t0, (unsigned long long)t1);
    CHECK(a32_os_undef(&os, &c, 0xE7F000F0) == 0, "udf is not served");

    // a thread's TLR: guest memory, 0x200 bytes, zeroed
    uint32_t tlr = a32_os_tlr_new(&os);
    CHECK(tlr && tlr % 0x200 == 0 && ((volatile uint32_t *)(uintptr_t)tlr)[0x1FC / 4] == 0, "tlr %#x", tlr);

    printf(fails ? "FAIL (%d)\n" : "PASS\n", fails);
    return fails != 0;
}
