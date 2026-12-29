// Present pacer (pure function, shared by Mac / iOS; unit test tests/t_pace.c).
// Semantics as vsync: present slot = previous present slot + period. Early → wait until the present slot; late by less than one period → present immediately and keep the original phase;
// behind by one period or more (stutter) → restart the cadence from the current time, no burst of presents to catch up. Period 0 = no wait (the present slot follows the current time).
#pragma once
#include <stdint.h>

typedef struct { uint64_t target; } nvn_pacer;

// now: monotonic clock (ns); period: this frame's period (ns, 0 = no wait). Returns the ns to wait (0 = present immediately) and updates the internal target time.
static inline uint64_t nvn_pace(nvn_pacer *p, uint64_t now, uint64_t period) {
    if (!period || !p->target) { p->target = now; return 0; }
    uint64_t next = p->target + period;
    if (now <= next) { p->target = next; return next - now; }
    p->target = now - next < period ? next : now;
    return 0;
}

// 3DECKER-NX: when a window's texture may be acquired again: one period after its slot. A present late by less than a period keeps the cadence (target) but its slot
// is its own time, so the texture came back that much late too. With two textures the frame after next then started late by the same amount, and a game whose frames
// vary around the period (12 / 20 ms at 60 Hz, 16 on average) never caught up: 54.6 fps in the model of tests/t_pace.c, 60 counted from the cadence (grid).
// slot: the present's slot (its time plus nvn_pace's wait), after nvn_pace. The rate stays the cadence's: nvn_pace holds an early frame to its own slot as before
static inline uint64_t nvn_pace_free(const nvn_pacer *p, uint64_t slot, uint64_t period, int grid) {
    return !period ? 0 : (grid && p->target < slot ? p->target : slot) + period;
}
// The part of an acquire's wait that a late present's slot added: what grid would not wait
static inline uint64_t nvn_pace_late_wait(uint64_t avail, uint64_t late, uint64_t now) {
    uint64_t w = avail > now ? avail - now : 0; return w < late ? w : late;
}
