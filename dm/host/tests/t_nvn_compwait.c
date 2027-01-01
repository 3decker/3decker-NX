// A game's fence wait does not count the time the replay thread waits for a shader to be compiled (dm/gfx/nvn/nvn_compwait.h; hle_nvn.c sync_wait_limit, vka_pso.c cwait_enter). On a
// clock of its own: the fence is done at done_at, the replay compiles from from[i] to to[i]. 3DECKER-NX
#include <stdio.h>
#ifndef COMPWAIT_H
#define COMPWAIT_H "../../gfx/nvn/nvn_compwait.h"
#endif
#include COMPWAIT_H

static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)
#define MS 1000000ull

static uint64_t t, done_at, from[4], to[4]; static int ncomp, on, calls;
static uint64_t compiled(void) {
    ncw_clock c = NCW_CLOCK_INIT; if (!on) return NCW_OFF;
    for (int i = 0; i < ncomp; i++) { if (t >= from[i]) ncw_enter(&c, from[i]); if (t >= to[i]) ncw_leave(&c, to[i]); }
    return ncw_elapsed(&c, t);
}
static int wait(uint64_t fence, uint64_t timeout) {
    (void)fence; calls++;
    if (done_at <= t) return 1;
    if (done_at - t <= timeout) { t = done_at; return 1; }
    t += timeout; return 0;
}
// The wait's answer; *ms: when it came, *more: by how much the limit grew
static int run(uint64_t limit, uint64_t done, int sw, uint64_t *ms, uint64_t *more) {
    t = 100 * MS; done_at = t + done; on = sw; calls = 0; uint64_t t0 = t; for (int i = 0; i < ncomp; i++) { from[i] += t; to[i] += t; }
    int r = ncw_wait(wait, 1, limit, compiled, more); *ms = (t - t0) / MS; *more /= MS;
    for (int i = 0; i < ncomp; i++) { from[i] -= t0; to[i] -= t0; }
    return r;
}

int main(void) {
    uint64_t ms, more;
    // Kirby Air Riders' 4 s, with a compile of 6 s in it: the work is done at 7 s
    ncomp = 1; from[0] = 500 * MS; to[0] = 6500 * MS;
    CHECK(!run(4000 * MS, 7000 * MS, 0, &ms, &more) && ms == 4000 && !more && calls == 1, "with the switch off the wait is not the game's own");
    CHECK(run(4000 * MS, 7000 * MS, 1, &ms, &more) && ms == 7000, "the compile counted: %llu ms", (unsigned long long)ms);
    // a GPU that never finishes is told of after the limit and the compile, no later
    CHECK(!run(4000 * MS, 1000000 * MS, 1, &ms, &more) && ms == 10000 && more == 6000, "a hang is told of after %llu ms", (unsigned long long)ms);
    // several compiles, one of them from before the wait
    ncomp = 3; from[0] = 0; to[0] = 1000 * MS; from[1] = 2000 * MS; to[1] = 3000 * MS; from[2] = 4500 * MS; to[2] = 5000 * MS;
    CHECK(!run(4000 * MS, 1000000 * MS, 1, &ms, &more) && ms == 6500 && more == 2500, "three compiles: %llu ms, %llu more", (unsigned long long)ms, (unsigned long long)more);
    // no compile, a poll and a wait without an end: as they were
    ncomp = 0; CHECK(!run(4000 * MS, 9000 * MS, 1, &ms, &more) && ms == 4000 && !more && calls == 1, "a wait with no compile grew");
    ncomp = 1; from[0] = 0; to[0] = 5000 * MS;
    CHECK(!run(999 * MS, 9000 * MS, 1, &ms, &more) && ms == 999 && !more, "a wait under a second grew");
    CHECK(!run(0, 9000 * MS, 1, &ms, &more) && !ms && !more, "a poll grew");
    CHECK(run(UINT64_MAX, 9000 * MS, 1, &ms, &more) && ms == 9000 && calls == 1, "a wait without an end was asked about twice");
    // a compile that began just before the limit: few further waits, not a tight loop
    from[0] = 4000 * MS - 1000; to[0] = 4500 * MS;
    CHECK(run(4000 * MS, 4600 * MS, 1, &ms, &more) == (4600 <= 4000 + more) && calls < 600, "%d waits for one compile", calls);
    // nested waits count once, and a leave too many is nothing
    ncw_clock c = NCW_CLOCK_INIT; ncw_enter(&c, 10); ncw_enter(&c, 20); ncw_leave(&c, 30); CHECK(ncw_elapsed(&c, 40) == 30, "an inner wait ended the outer one");
    ncw_leave(&c, 50); ncw_leave(&c, 90); CHECK(ncw_elapsed(&c, 100) == 40 && !c.depth, "nested waits: %llu", (unsigned long long)ncw_elapsed(&c, 100));
    if (!fails) printf("t_nvn_compwait: ok\n");
    return fails != 0;
}
