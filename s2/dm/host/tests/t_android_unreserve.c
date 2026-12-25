// The memory probes' reservation given back without the hole the driver left (vka_unreserve.h). A stand-in for the driver maps 64 KiB over a reservation and unmaps it, as
// Turnip's vkUnmapMemory2 does; another map then takes the hole before the reservation goes. The old way (munmap over all of it) is run too: it has to lose that map, or this
// test shows nothing. Runs where mmap exists: Linux, or the phone through /data/local/tmp
#include <stdio.h>
#include <string.h>
#include "../../gfx/vk_android/vka_unreserve.h"
#ifndef MAP_FIXED_NOREPLACE
#define MAP_FIXED_NOREPLACE 0x100000
#endif
static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %s:%d ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)
static int there(void *p, size_t n) { return !msync(p, n, MS_ASYNC); }   // every page of [p, p + n) mapped (ENOMEM otherwise)
enum { N = 65536 };
static void round_(size_t align, int old) {
    size_t total = N + align; char *res = mmap(NULL, total, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    CHECK(res != MAP_FAILED, "reserve"); if (res == MAP_FAILED) return;
    uintptr_t a = (uintptr_t)res, at = a + (align - a % align) % align;
    void *drv = mmap((void *)at, N, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_FIXED, -1, 0);
    CHECK(drv == (void *)at, "placed"); munmap(drv, N);                                    // the driver's map and unmap: the hole
    char *other = mmap((void *)at, N, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_FIXED_NOREPLACE, -1, 0);   // another thread's map, in the hole
    CHECK(other == (void *)at, "the other thread's map"); memset(other, 0x5a, N);
    if (old) { munmap(res, total); CHECK(!there(other, N), "the old way was expected to take the other map away"); }
    else {
        vka_unreserve(res, total, at, N, 1);
        CHECK(there(other, N), "align %zu: the other thread's map is gone", align);
        if (there(other, N)) CHECK(other[0] == 0x5a && other[N - 1] == 0x5a, "its bytes changed");
        if (at > a) CHECK(!there(res, 4096), "align %zu: the part before was left", align);
        if (a + total > at + N) CHECK(!there((void *)(at + N), 4096), "align %zu: the part after was left", align);
    }
    munmap(other, N);
}
int main(void) {
    round_(4096, 1);
    static const size_t al[] = {4096, 16384, 65536, 2u << 20};
    for (int k = 0; k < 200; k++) for (int i = 0; i < 4; i++) round_(al[i], 0);
    char *res = mmap(NULL, N + 4096, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);       // no placed map tried: all of it goes
    vka_unreserve(res, N + 4096, (uintptr_t)res, N, 0); CHECK(!there(res, N + 4096) && !there(res, 4096), "an unused reservation was left");
    printf("t_android_unreserve: %s\n", fails ? "FAILED" : "ok"); return fails != 0;
}
