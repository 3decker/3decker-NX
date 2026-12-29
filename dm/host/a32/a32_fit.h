/* 3DECKER-NX: a block for a game's code that asked for `want` bytes and got none: the largest whole number of `step` under want, at least `floor`, that the game's own
   allocator can give and still have `spare` bytes in one piece after it (the block is asked for with the spare on top, given back, and asked for again without it).
   *size: what was given. 0: not even the floor fits with the spare; the floor alone is then tried once. No host or guest calls here: tests/t_a32_fit.c runs it on a PC */
#pragma once
#include <stdint.h>
#include <stdlib.h>

static inline uint32_t a32_fit_block(uint32_t want, uint32_t floor, uint32_t step, uint32_t spare, uint32_t *size,
                                     uint32_t (*get)(void *u, uint32_t size), void (*put)(void *u, uint32_t at), void *u) {
    for (uint32_t n = want > step ? want - step : 0; n >= floor && n; n = n > step ? n - step : 0) {
        uint32_t p = get(u, n + spare);
        if (!p) continue;
        put(u, p);
        if ((p = get(u, n))) { *size = n; return p; }
    }
    uint32_t p = get(u, floor);
    if (p) *size = floor;
    return p;
}
/* Whether a large pool is put in a free range outside the game's heap: always on a region under `least`, where the game cannot start without; from there up to `want`, where it
   starts and runs short later, only when it is asked for (DM_A32_POOL_OUT) */
static inline int a32_pool_outside(uint32_t region, uint32_t least, uint32_t want, int asked) { return region < least || (asked && region < want); }
/* Whether a game is not started at all: its region is no larger than one it was seen to close on with all that can be cut (closes; 0: none seen), so the player gets the reason
   and not a crash. A preparation's own start (capture) goes on, it keeps what it got until the game closes; anyway is DM_A32_SHORT_START=1, the way back */
static inline int a32_too_short(uint32_t region, uint32_t closes, const char *anyway, const char *capture) {
    return region <= closes && !(anyway && *anyway == '1') && !(capture && *capture);
}
/* Who asks for it: 1 the player's option (DM_A32_POOL_OUT=1), 2 a preparation's own start (capture: DM_GLSLC_CAPTURE's folder, which no play session has) with nothing said about
   the option, 0 nobody. DM_A32_POOL_OUT=0 in the Extra environment keeps the pool in the heap in both */
static inline int a32_pool_asked(const char *option, const char *capture) { return option && *option ? atoi(option) == 1 : capture && *capture ? 2 : 0; }
