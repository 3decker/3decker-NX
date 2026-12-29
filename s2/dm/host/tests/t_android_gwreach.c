// The images a done GPU write reaches (dm/gfx/vk_android/vka_gwreach.h): over random sets of storage ranges, exactly those that meet the write, from the last start address down, each once
#include <stdio.h>
#include <string.h>
#include "../../gfx/vk_android/vka_gwreach.h"   // (the same file as the Switch 1 engines')
static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; if (fails < 10) { printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } } while (0)
static uint32_t rs = 2463534242u; static uint32_t rnd(void) { rs ^= rs << 13; rs ^= rs >> 17; rs ^= rs << 5; return rs; }
int main(void) {
    static vkgr_ent e[300]; static uint64_t A[300], B[300]; static int seen[300]; uint64_t found = 0;
    for (int r = 0; r < 4000; r++) {
        int n = rnd() % 5 ? (int)(rnd() % 40) : (int)(rnd() % 300);
        for (int i = 0; i < n; i++) {
            A[i] = 1000 + rnd() % 50000; B[i] = A[i] + (rnd() % 10 ? rnd() % 300 : rnd() % 30000);   // (some empty, a few that span many others)
            e[i] = (vkgr_ent){A[i], B[i], 0, (void *)(uintptr_t)(i + 1)};
        }
        vkgr_order(e, n);
        for (int q = 0; q < 40; q++) {
            uint64_t lo = rnd() % 60000, hi = lo + 1 + rnd() % 2000, last = UINT64_MAX; int got = 0, want = 0;
            memset(seen, 0, sizeof seen);
            for (int j = vkgr_last(e, n, lo, hi); j >= 0; j = vkgr_next(e, j, lo)) {
                int i = (int)(uintptr_t)e[j].im - 1; got++;
                CHECK(!seen[i] && A[i] < hi && B[i] > lo && e[j].a == A[i] && e[j].b == B[i] && A[i] <= last, "range %d [%llu, %llu) for the write [%llu, %llu)", i,
                      (unsigned long long)A[i], (unsigned long long)B[i], (unsigned long long)lo, (unsigned long long)hi);
                seen[i] = 1; last = A[i];
            }
            for (int i = 0; i < n; i++) want += A[i] < hi && B[i] > lo;
            CHECK(got == want, "%d ranges found, %d meet the write", got, want); found += (uint64_t)got;
        }
    }
    CHECK(found > 10000, "the sets meet the writes (%llu)", (unsigned long long)found);
    if (fails) { printf("t_android_gwreach: %d failed\n", fails); return 1; }
    printf("t_android_gwreach: ok\n"); return 0;
}
