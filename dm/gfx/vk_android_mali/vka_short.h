// 3DECKER-NX: ranges the GPU is given that go on past the end of the placed segment they start in (vka_mem.c vka_mem_short, vka_draw.c short_fix). A storage buffer was bound
// up to that end and the shader read past it (robustBufferAccess is off: undefined), an indexed draw was skipped, and a join of the parts that was refused or lost
// was not asked for again by the thread that records (pool_need's record of asks with nothing left to place). Two parts, both off with DM_VK_SHORT_RANGE=0:
// - the join is asked for again, at once and then after growing waits (each ask waits the queue idle once), and only where the range lies in one pool of the game;
// - until the range is whole, a shader that only reads it reads a copy of the CPU's bytes, one copy a submission.
// The arithmetic alone, so that the host tests run it (dm/tools/tests/test_short_ranges.py)
#pragma once
#include <stdint.h>
enum { VKSR_ASKS = 64, VKSR_PROBE = 8, VKSR_COPIES = 64, VKSR_TRIES = 8 };
#define VKSR_COPY_MAX (2ull << 20)    // a larger range is not copied (a copy a submission)
#define VKSR_JOIN_MAX (64ull << 20)   // nor is a larger one asked for again
#define VKSR_WAIT0 250000000ull       // the wait after the first ask, doubled at each to VKSR_WAIT1; after VKSR_TRIES asks VKSR_WAIT2
#define VKSR_WAIT1 8000000000ull
#define VKSR_WAIT2 60000000000ull
typedef struct { uint64_t a, n, next, wait; int tries, in; } vksr_ask;   // in: the range lies in one pool of the game (as of the last ask)
// The entry of [a, a + n) with *due = 1 when it is to be asked for now (its next time is set); NULL: no room (no ask: entries come free once their time is long past)
static inline vksr_ask *vksr_at(vksr_ask *t, uint64_t a, uint64_t n, uint64_t now, int *due) {
    vksr_ask *e = 0; uint32_t h = (uint32_t)((a ^ n << 32) * 0x9E3779B97F4A7C15ull >> 58);
    *due = 0;
    for (uint32_t i = 0; i < VKSR_PROBE; i++) {
        vksr_ask *s = &t[(h + i) % VKSR_ASKS];
        if (s->n == n && s->a == a) {
            if (now < s->next) return s;
            s->tries++; s->wait = s->tries >= VKSR_TRIES ? VKSR_WAIT2 : s->wait * 2 > VKSR_WAIT1 ? VKSR_WAIT1 : s->wait * 2; s->next = now + s->wait; *due = 1; return s;
        }
        if (!e && (!s->n || now > s->next + VKSR_WAIT1)) e = s;
    }
    if (e) { *e = (vksr_ask){a, n, now + VKSR_WAIT0, VKSR_WAIT0, 1, 0}; *due = 1; }
    return e;
}
// What to do with a binding of [addr, addr + want) of which run bytes are in one segment: 1 = a copy may stand for it. writes: the shader may store into it (a store into
// a copy would be lost); in: vksr_ask.in; whole_pool: only a range in one pool of the game (vertex and index ranges: many games bind more than their pool holds)
static inline int vksr_copy_ok(uint64_t want, uint64_t run, int writes, int in, int whole_pool) {
    return run && run < want && want <= VKSR_COPY_MAX && !writes && (in || !whole_pool);
}
