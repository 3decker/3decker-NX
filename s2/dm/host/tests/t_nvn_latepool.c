// Pools whose address alone does not place them (gfx/nvn/nvn_latepool.h, DM_VK_PLACE_LATE): noted at the ask, placed whole by the first buffer or command in them, and before
// the draw that misses them or a shader that reads addresses from memory; failing that, at the game's next recorded address
#include "../../gfx/nvn/nvn_latepool.h"
#include <stdio.h>
static int bad; static nvn_lates t = {.mu = PTHREAD_MUTEX_INITIALIZER}; static int placed; static uint64_t at, size;
static void place(uint64_t lo, uint64_t n) { placed++; at = lo; size = n; }
#define CHECK(c, what) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, what); bad++; } } while (0)
enum { A = 0x10000, B = 0x40000, N = 0x10000 };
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
    for (uint64_t i = 1; i <= NVN_NLATE + 1; i++) nvn_late_add(&t, i << 20, N);
    CHECK(t.n == NVN_NLATE && !nvn_late_ask(&t, (uint64_t)(NVN_NLATE + 1) << 20), "a full table: placed for its address");
    printf("t_nvn_latepool: %s\n", bad ? "FAILED" : "ok"); return bad != 0;
}
