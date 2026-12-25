// 3DECKER-NX: vka_vwidx.h: the sparse window of an index buffer in several pieces of memory
#include <stdio.h>
#ifdef MALI
#include "../../gfx/vk_android_mali/vka_vwidx.h"
#else
#include "../../gfx/vk_android/vka_vwidx.h"
#endif
static int fails;
#define CHECK(c, m) do { if (!(c)) { printf("FAILED line %d: %s\n", __LINE__, m); fails++; } } while (0)
enum { G = 65536 };
int main(void) {
    const uint64_t base[2] = {UINT64_C(0x7100000000), UINT64_C(0x7100008000)};   // a virtual pool on a granule, and one 32 KiB into it
    unsigned bad = 0, n = 0;
    for (int b = 0; b < 2; b++)
        for (uint64_t at = 0; at < 3 * VWIX_BLOCK; at += 999982)
            for (uint64_t len = 6; len < 12 * VWIX_BLOCK / 4; len = len * 5 + 2) {
                uint64_t addr = base[b] + at, phase = at % G, lo, hi, blo, bhi; vwix_small(addr, len, phase, G, &lo, &hi); n++;
                if (lo > addr || addr + len > hi || addr + len + G <= hi || (hi - lo) % G || (lo - base[b]) % G || addr - lo != phase) bad++;
                blo = lo; bhi = hi; vwix_block(G, &blo, &bhi);
                if (blo > lo || bhi < hi || (blo - base[b]) % G || (bhi - blo) % G || bhi - blo < VWIX_BLOCK || bhi - blo > VWIX_BLOCK + len + 2 * G) bad++;
                uint64_t lo2, hi2, a2 = addr + 4 * G; vwix_small(a2, 6, phase, G, &lo2, &hi2); vwix_block(G, &lo2, &hi2);   // a neighbour shares the block unless it is in the next one
                if (lo2 != blo && lo2 != blo + VWIX_BLOCK) bad++;
            }
    CHECK(!bad && n > 100, "a window does not hold its range, starts off the granule or is not shared");
    const vwix_piece p[] = {{1000, 500}, {1500, 100}, {1700, 300}};   // a hole at 1600
    CHECK(vwix_holds(p, 3, 1000, 600), "two pieces that follow each other do not hold the range over both");
    CHECK(vwix_holds(p, 3, 1499, 2), "a range across the edge of two pieces is not held");
    CHECK(vwix_holds(p, 3, 1700, 300), "a whole piece is not held");
    CHECK(!vwix_holds(p, 3, 1550, 100), "a range that ends in a hole counts as held");
    CHECK(!vwix_holds(p, 3, 1500, 300), "a range over a hole counts as held (its indices would read 0)");
    CHECK(!vwix_holds(p, 3, 999, 10) && !vwix_holds(p, 3, 1600, 10) && !vwix_holds(p, 3, 1999, 2), "a range outside the pieces counts as held");
    CHECK(!vwix_holds(p, 3, 1000, 0) && !vwix_holds(p, 0, 1000, 1), "nothing counts as held");
    printf("%s: %s\n", __FILE__, fails ? "FAILED" : "ok");
    return fails != 0;
}
