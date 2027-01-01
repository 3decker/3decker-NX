// 3DECKER-NX: after asterwake c956640b and 9d14b355 (GPL-3.0). The numbers the kernel handle table (hle_thread.c) and the host's service sessions (hle_sf.c) hand out.
// Horizon's handle is a slot in its low 15 bits and, in the 15 above them, a count that changes each time the slot is used again, so a closed handle's number never names what took its place.
// Here the number was the slot alone. DM_HANDLE_GENERATIONS=1 (off; set before the game starts) gives every use of a slot a new number; bits 30 (a mutex's waiters) and 31 (pseudo handles) stay 0.
// The first number of each slot is the old one. Off: every number and every answer is as it was
#pragma once
#include <stdint.h>
#include <stdlib.h>
#include <stdatomic.h>
enum { H_BASE = 0x1000, H_GENERATION = 1 << 15 };
static inline int handle_generations(void) {
    static _Atomic int on = -1; int v = atomic_load_explicit(&on, memory_order_relaxed);
    if (v < 0) { const char *e = getenv("DM_HANDLE_GENERATIONS"); v = e && atoi(e) == 1; atomic_store_explicit(&on, v, memory_order_relaxed); }
    return v;
}
// The number for a slot whose last one was `last` (0: never used) and whose first is `first`; 0: the slot has used all of its numbers and stays closed
static inline uint32_t handle_next(uint32_t last, uint32_t first) {
    if (!last || !handle_generations()) return first;
    return last + H_GENERATION < 1u << 30 ? last + H_GENERATION : 0;
}
// h was handed out for this slot, now or before (the first number, and the last one so far)
static inline int handle_was(uint32_t h, uint32_t last, uint32_t first) { return last && h >= first && h <= last && !((h - first) & (H_GENERATION - 1)); }
