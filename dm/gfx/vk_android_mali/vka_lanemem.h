// 3DECKER-NX: when the compute lane (vka_pso.c cq_main, DM_VK_CS_LANE) may build with little memory free, free of Vulkan so a host test can check it
// (dm/host/tests/t_android_lanemem.c). The lane is outside the background compiles' gate (vka_psogate.h), so it adds compiles to the gate's own; that is why it waited
// for 1024 MiB of MemAvailable. But it waited with no end: a phone of 6 or 8 GB that never has that much free while a game runs made no compute pipeline again, and
// every dispatch of those was skipped for the rest of the game (Immortals Fenyx Rising, report #1071: 435 of 7213 MiB free, 529 queued and 401 made, the same two counts
// 300 frames later). The graphics pipelines never waited: the gate always lets one compile run. So now, with little memory:
//  - the lane first waits for the memory to come back, VKLM_GRACE_MS at most;
//  - then it builds one pipeline at a time and through the gate, so with no graphics compile beside it: never more compiles at once than the gate alone allows;
//  - with a pause after each, longer when hardly any memory is left, so what a compile freed is given back before the next;
//  - the pipelines the game asked for in the last second first, and one the frame itself waits for at once;
//  - under a floor (a quarter of the threshold) nothing starts until memory is back: Android is then near closing the game, and a skipped effect costs less than that. Only one
//    the frame waits for still goes, after VKLM_GRACE_MS of the spell: the game would hang otherwise. The floor's size is a guess, no phone has measured it
#ifndef VKA_LANEMEM_H
#define VKA_LANEMEM_H
#include <stdint.h>

enum { VKLM_FREE_MB = 1024,        // MemAvailable from which the lane builds beside the gate, as before ...
       VKLM_FREE_DIV = 8,          // ... or this part of the phone's memory when that is less (8 GB phones: about 900, 6 GB: about 700)
       VKLM_GRACE_MS = 2000,       // how long a spell of little memory holds the lane before it builds one at a time
       VKLM_PAUSE_MS = 100,        // between two builds of such a spell ...
       VKLM_PAUSE_LOW_MS = 1000,   // ... and under a third of the threshold
       VKLM_OPT_MS = 5000,         // the optimizer's wait before each of its builds under a third of the threshold ...
       VKLM_OPT_LANE_MS = 20000,   // ... and for the lane's queue to end, with little memory
       VKLM_RECENT_MS = 1000 };    // a pipeline asked for this recently is one the game wants now
#define VKLM_URGENT UINT64_MAX     // asked: the frame waits for it (a dispatch that is not skipped)

typedef enum { VKLM_WAIT, VKLM_ONE, VKLM_FREE } vklm_go;   // wait; build one, through the gate; build beside the gate
typedef struct { uint64_t low_t0, last_end; int busy; } vklm_state;   // when this spell of little memory began (0: none), the end of its last build, one building (the caller's lock)

// The threshold: DM_VK_CS_LANE mem=<MiB> as given (0: the lane never waits), else (set < 0) by the phone's memory
static inline uint64_t vklm_threshold(int64_t set, uint64_t total_mb) {
    if (set >= 0) return (uint64_t)set;
    uint64_t t = total_mb / VKLM_FREE_DIV;
    return total_mb && t < VKLM_FREE_MB ? t : VKLM_FREE_MB;
}
// Under this much nothing starts in the background (thr_mb 0: the player asked for no wait)
static inline uint64_t vklm_floor(uint64_t thr_mb) { return thr_mb / 4; }
static inline int vklm_starved(uint64_t avail_mb, uint64_t thr_mb) { return avail_mb && avail_mb < vklm_floor(thr_mb); }
// avail_mb 0: not known, not held. urgent: the frame waits for one of the queue. VKLM_ONE sets busy: the caller calls vklm_done when that build ends
static inline vklm_go vklm_next(vklm_state *s, uint64_t avail_mb, uint64_t thr_mb, int urgent, uint64_t now) {
    if (!thr_mb || !avail_mb || avail_mb >= thr_mb) { s->low_t0 = 0; return VKLM_FREE; }
    if (!s->low_t0) { s->low_t0 = now ? now : 1; }
    if (s->busy) return VKLM_WAIT;
    if (vklm_starved(avail_mb, thr_mb) && !(urgent && now - s->low_t0 >= VKLM_GRACE_MS * 1000000ull)) return VKLM_WAIT;
    uint64_t pause = (avail_mb < thr_mb / 3 ? VKLM_PAUSE_LOW_MS : VKLM_PAUSE_MS) * 1000000ull;
    if (!urgent && (now - s->low_t0 < VKLM_GRACE_MS * 1000000ull || (s->last_end && now - s->last_end < pause))) return VKLM_WAIT;
    s->busy = 1;
    return VKLM_ONE;
}
static inline void vklm_done(vklm_state *s, uint64_t now) { s->busy = 0; s->last_end = now; }

// Whether job a goes before job b: one the frame waits for, then (little memory) one asked for lately, then the cheapest; equal: 0, the one found first stays
static inline int vklm_before(uint64_t ask_a, uint64_t cost_a, uint64_t ask_b, uint64_t cost_b, int low, uint64_t now) {
    int a = ask_a == VKLM_URGENT, b = ask_b == VKLM_URGENT;
    if (a != b) return a;
    if (low) {
        a = ask_a + VKLM_RECENT_MS * 1000000ull >= now || a; b = ask_b + VKLM_RECENT_MS * 1000000ull >= now || b;
        if (a != b) return a;
    }
    return cost_a < cost_b;
}
#endif
