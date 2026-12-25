// 3DECKER-NX: the compute lane with little memory free (dm/gfx/vk_android/vka_lanemem.h; the Mali copy is the same file)
#include <stdio.h>
#ifdef LANEMEM_MALI
#include "../../gfx/vk_android_mali/vka_lanemem.h"
#else
#include "../../gfx/vk_android/vka_lanemem.h"
#endif

static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)
#define MS 1000000ull

// Two lane threads, polling every 50 ms, n jobs of build_ms each at a constant avail: how many were made in run_ms, the most at once while memory was low
static int play(uint64_t avail, uint64_t thr, int n, int build_ms, int run_ms, int *most) {
    vklm_state s = {0}; int made = 0, taken = 0; uint64_t end[2] = {0, 0}; int one[2] = {0, 0}; *most = 0;
    for (int ms = 0; ms < run_ms; ms += 10) {
        uint64_t now = (uint64_t)(ms + 5000) * MS;
        for (int i = 0; i < 2; i++) if (end[i] && now >= end[i]) { if (one[i]) vklm_done(&s, now); end[i] = 0; made++; }
        for (int i = 0; i < 2; i++) if (!end[i] && taken < n && ms % 50 == 0) {
            vklm_go g = vklm_next(&s, avail, thr, 0, now);
            if (g == VKLM_WAIT) continue;
            one[i] = g == VKLM_ONE; end[i] = now + (uint64_t)build_ms * MS; taken++;
        }
        int busy = !!end[0] + !!end[1]; if (busy > *most) *most = busy;
    }
    return made;
}

int main(void) {
    CHECK(vklm_threshold(-1, 7213) == 901 && vklm_threshold(-1, 5600) == 700, "8 and 6 GB phones: %llu", (unsigned long long)vklm_threshold(-1, 7213));
    CHECK(vklm_threshold(-1, 11500) == 1024 && vklm_threshold(-1, 15000) == 1024 && vklm_threshold(-1, 0) == 1024, "more memory, or not known: 1024 as before");
    CHECK(vklm_threshold(0, 7213) == 0 && vklm_threshold(512, 7213) == 512, "mem= as given");

    int most, m;
    // report #1071: 435 MiB free of 7213, 128 compute pipelines waiting. Before: none, ever
    m = play(435, 901, 128, 150, 60000, &most); CHECK(m == 128 && most == 1, "435 MiB: %d of 128 in 60 s, %d at once", m, most);
    printf("lane: 435 of 7213 MiB free: %d of 128 pipelines of 150 ms in 60 s, %d at once\n", m, most);
    m = play(120, 901, 128, 150, 60000, &most); CHECK(m == 0, "120 MiB, under the floor: %d started", m);
    m = play(260, 901, 128, 150, 60000, &most); CHECK(m > 30 && m < 60 && most == 1, "260 MiB: %d in 60 s, %d at once", m, most);
    printf("lane: 260 of 7213 MiB free: %d of 128 pipelines of 150 ms in 60 s, %d at once\n", m, most);
    m = play(3000, 1024, 128, 150, 60000, &most); CHECK(m == 128 && most == 2, "enough: both threads (%d, %d)", m, most);
    m = play(100, 0, 8, 150, 5000, &most); CHECK(m == 8 && most == 2, "mem=0: never held (%d, %d)", m, most);
    m = play(0, 1024, 8, 150, 5000, &most); CHECK(m == 8 && most == 2, "not known: not held (%d, %d)", m, most);

    // the wait is bounded, starts again with each spell, and ends at once when the memory is back or the frame waits
    vklm_state s = {0};
    CHECK(vklm_next(&s, 400, 900, 0, 1000 * MS) == VKLM_WAIT && vklm_next(&s, 400, 900, 0, 2999 * MS) == VKLM_WAIT, "grace");
    CHECK(vklm_next(&s, 1000, 900, 0, 2999 * MS) == VKLM_FREE && !s.low_t0, "back");
    CHECK(vklm_next(&s, 400, 900, 0, 3100 * MS) == VKLM_WAIT && vklm_next(&s, 400, 900, 0, 5100 * MS) == VKLM_ONE, "a new spell");
    CHECK(vklm_next(&s, 400, 900, 1, 5200 * MS) == VKLM_WAIT, "one at a time, the frame's too");
    vklm_done(&s, 5300 * MS);
    CHECK(vklm_next(&s, 400, 900, 0, 5350 * MS) == VKLM_WAIT && vklm_next(&s, 400, 900, 1, 5350 * MS) == VKLM_ONE, "the frame's does not pause");
    vklm_done(&s, 5400 * MS);
    CHECK(vklm_next(&s, 250, 900, 0, 6300 * MS) == VKLM_WAIT && vklm_next(&s, 250, 900, 0, 6400 * MS) == VKLM_ONE, "hardly any memory: 1 s apart");
    vklm_done(&s, 6500 * MS);

    // under the floor nothing starts, but the frame's after the grace; and it goes on when memory is back over it
    CHECK(vklm_floor(900) == 225 && vklm_starved(224, 900) && !vklm_starved(225, 900) && !vklm_starved(0, 900) && !vklm_starved(10, 0), "the floor");
    CHECK(vklm_next(&s, 200, 900, 0, 600000 * MS) == VKLM_WAIT, "under the floor, however long");
    CHECK(vklm_next(&s, 300, 900, 0, 600050 * MS) == VKLM_ONE, "back over it");
    vklm_state u = {0};
    CHECK(vklm_next(&u, 100, 900, 1, 1000 * MS) == VKLM_WAIT && vklm_next(&u, 100, 900, 1, 3000 * MS) == VKLM_ONE, "the frame's under the floor: 2 s, then it goes");

    // the order: the frame's, then what the game asks for now, then the cheapest; with memory as before (the cheapest)
    uint64_t now = 100000 * MS;
    CHECK(vklm_before(VKLM_URGENT, 90, now, 1, 0, now) && !vklm_before(now, 1, VKLM_URGENT, 90, 1, now), "urgent first");
    CHECK(vklm_before(now - 10 * MS, 90, now - 5000 * MS, 1, 1, now) && !vklm_before(now - 10 * MS, 90, now - 5000 * MS, 1, 0, now), "asked lately first, with little memory only");
    CHECK(vklm_before(now, 1, now, 2, 1, now) && !vklm_before(now, 2, now, 2, 1, now), "then the cheapest");
    if (fails) return 1;
    puts("compute lane with little memory: passed");
    return 0;
}
