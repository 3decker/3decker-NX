// Pools whose address alone does not place them (gfx/nvn/nvn_latepool.h, DM_VK_PLACE_LATE): noted at the ask, placed whole by the first buffer or command in them, and before
// the draw that misses them or a shader that reads addresses from memory; failing that, at the game's next recorded address
#include "../../gfx/nvn/nvn_latepool.h"
#include <stdio.h>
#include <sched.h>
static int bad; static nvn_lates t = {.mu = PTHREAD_MUTEX_INITIALIZER}; static int placed; static uint64_t at, size;
static void place(uint64_t lo, uint64_t n) { placed++; at = lo; size = n; }
#define CHECK(c, what) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, what); bad++; } } while (0)
enum { A = 0x10000, B = 0x40000, N = 0x10000 };
// A game that makes, asks for and lets go of pools in one slot while the replay looks them up. A pool's size follows from its address, but A has two
static _Atomic int go = 1; static nvn_lates s = {.mu = PTHREAD_MUTEX_INITIALIZER};
static void *game(void *u) {
    for (int i = 0; i < 200000; i++) { uint64_t m = i % 3 ? A : B; nvn_late_add(&s, m, i % 3 == 1 ? N : 2 * N); nvn_late_ask(&s, m); if (!(i & 63)) sched_yield(); nvn_late_del(&s, m); }
    atomic_store(&go, 0); return NULL;
}
int main(void) {
    uint64_t a = 0, n = 0;
    CHECK(!nvn_late_ask(&t, A) && !nvn_late_missed(&t, A, &a, &n) && !nvn_late_next(&t, &a, &n), "nothing listed");
    nvn_late_add(&t, A, N); nvn_late_add(&t, B, N);
    CHECK(nvn_late_ask(&t, A) && !placed, "an ask places nothing");
    CHECK(!nvn_late_ask(&t, 0x900000), "another pool is placed as before");
    nvn_late_use(&t, A - 1, 1, place); nvn_late_use(&t, A + N, 0, place);
    CHECK(!placed && t.n == 2, "its neighbours do not touch it");
    nvn_late_use(&t, B + 64, 64, place);
    CHECK(!placed && t.n == 1 && !nvn_late_ask(&t, B), "a use of a pool never asked for takes it out only");
    nvn_late_use(&t, A + N - 4, 0, place);
    CHECK(placed == 1 && at == A && size == N && !t.n, "a command places the whole pool");
    nvn_late_use(&t, A, 4, place);
    CHECK(placed == 1, "once");
    nvn_late_add(&t, A, N); nvn_late_ask(&t, A);
    CHECK(nvn_late_missed(&t, A + 8, &a, &n) && a == A && n == N && !nvn_late_missed(&t, A + 8, &a, &n) && !nvn_late_missed(&t, B, &a, &n) && placed == 1 && t.missed == 1,
          "a draw that misses it gets the whole pool to place, once: one wait a pool");
    nvn_late_use(&t, 0x800000, 16, place);
    CHECK(placed == 2 && at == A && !t.n && !t.missed, "the next recorded address, wherever it is, places it");
    nvn_late_add(&t, A, N); nvn_late_ask(&t, A); nvn_late_missed(&t, A, &a, &n); nvn_late_del(&t, A);
    nvn_late_use(&t, A, 4, place);
    CHECK(placed == 2 && !t.n && !t.missed, "a finalized pool goes");
    nvn_late_add(&t, A, N); nvn_late_add(&t, B, N); nvn_late_ask(&t, B);
    CHECK(nvn_late_next(&t, &a, &n) && a == B && n == N && !nvn_late_next(&t, &a, &n) && t.n == 2, "raw global memory: each pool whose address the game took, once; not the others");
    nvn_late_ask(&t, A);
    CHECK(nvn_late_next(&t, &a, &n) && a == A && !nvn_late_next(&t, &a, &n), "one asked for later, before the next such shader");
    nvn_late_all(&t, place);
    CHECK(placed == 4 && !t.n && !t.missed, "a command whose addresses are not looked at: every pool asked for");
    // The replay read the address of a pool that is gone when it marks it: the next pool in that place is not taken for missed
    nvn_late_add(&t, A, N); nvn_late_ask(&t, A); nvn_late_del(&t, A);
    CHECK(!nvn_late_take(&t, &t.e[0], A, &a, &n) && !t.e[0].missed && !t.missed, "a pool that is gone is not taken");
    nvn_late_add(&t, B, 2 * N); nvn_late_ask(&t, B);
    CHECK(!nvn_late_take(&t, &t.e[0], A, &a, &n) && !t.e[0].missed && !t.missed, "nor another that has its place, with the old address");
    CHECK(nvn_late_next(&t, &a, &n) && a == B && n == 2 * N, "that one is placed when its turn comes");
    nvn_late_del(&t, B); atomic_store(&t.e[0].missed, 1); atomic_fetch_add(&t.missed, 1); nvn_late_add(&t, A, N);   // (the mark came after the pool went, its check not yet)
    CHECK(!t.missed && nvn_late_missed(&t, A + 8, &a, &n) && a == A && n == N, "a mark left on a free place goes with the next pool");
    nvn_late_del(&t, A); CHECK(!t.n && !t.missed, "none listed");
    { pthread_t th; pthread_create(&th, NULL, game, NULL); int wrong = 0;
      while (atomic_load(&go)) { if (nvn_late_next(&s, &a, &n)) wrong += !((a == A && (n == N || n == 2 * N)) || (a == B && n == 2 * N)); if (nvn_late_missed(&s, B + 8, &a, &n)) wrong += a != B || n != 2 * N; }
      pthread_join(th, NULL); CHECK(!wrong && !s.n && !s.missed, "with threads: no pair of two pools, no mark left over"); }
    for (uint64_t i = 1; i <= NVN_NLATE + 1; i++) nvn_late_add(&t, i << 20, N);
    CHECK(t.n == NVN_NLATE && !nvn_late_ask(&t, (uint64_t)(NVN_NLATE + 1) << 20), "a full table: placed for its address");
    printf("t_nvn_latepool: %s\n", bad ? "FAILED" : "ok"); return bad != 0;
}
