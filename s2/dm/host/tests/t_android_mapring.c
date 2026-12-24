// The changes of the virtual pools' page tables (nvn_mapring.h) against a page array that remembers when each page changed: a hit is never missed, and while the ring still goes back
// far enough there is no false one
#include <stdio.h>
#include <stdlib.h>
#include "../../gfx/nvn/nvn_mapring.h"
enum { PAGES = 4096 };
int main(void) {
    static nvn_mapring r; static uint64_t at[PAGES]; uint64_t gen = 1; int fails = 0; long hits = 0, clean = 0, lost = 0;
    for (int round = 0; round < 300000; round++) {
        if (rand() % 3 == 0) { uint64_t a = (uint64_t)(rand() % PAGES), n = 1 + (uint64_t)(rand() % 40); if (a + n > PAGES) n = PAGES - a; gen++; for (uint64_t i = 0; i < n; i++) at[a + i] = gen; nvn_mapring_add(&r, a, a + n, gen); }
        uint64_t back = (uint64_t)(rand() % (rand() % 8 ? 60 : 3000)), since = gen > back ? gen - back : 0, a = (uint64_t)(rand() % PAGES), n = 1 + (uint64_t)(rand() % 60); if (a + n > PAGES) n = PAGES - a;
        int want = 0; for (uint64_t i = 0; i < n; i++) want |= at[a + i] > since;
        int got = nvn_mapring_hit(&r, since, a, a + n), known = gen - since < NVN_MAPRING;
        if ((want && !got) || (known && got != want)) { if (fails++ < 10) printf("FAIL round %d: since %llu of %llu, want %d got %d\n", round, (unsigned long long)since, (unsigned long long)gen, want, got); }
        static uint64_t lo[64], hi[64]; int c = nvn_mapring_list(&r, since, lo, hi, 64), in = 0;
        for (int i = 0; i < c; i++) in |= lo[i] < a + n && a < hi[i];
        if (c >= 0 ? in != want || (uint64_t)c != gen - since - (since == 0) : known && gen - since <= 64) { if (fails++ < 10) printf("FAIL round %d: list of %d\n", round, c); }
        if (got && !want) lost++; else if (got) hits++; else clean++;
    }
    printf("t_android_mapring: %s (%ld changed, %ld kept, %ld past the ring)\n", fails ? "FAIL" : "ok", hits, clean, lost);
    return fails != 0;
}
