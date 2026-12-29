// DM_MEM_PRETEND_MB: a test on a larger device, which then decides about memory as one with that much RAM would: the total becomes the given one, and what is free shrinks by the difference.
// Only what the host itself reads from /proc/meminfo changes: Android keeps its memory, closes nothing earlier, and the app's own screens and start settings see the real device
#ifndef MEM_PRETEND_H
#define MEM_PRETEND_H
#include <stdint.h>
#include <stdlib.h>
#define MEM_PRETEND_LEAST (UINT64_C(64) << 20)   // never 0: that means "not known"
static inline void mem_pretend_to(uint64_t want, uint64_t *total, uint64_t *avail) {   // bytes; want 0 or no less than the device has, or a device not known: nothing changes
    if (!want || !*total || want >= *total) return;
    uint64_t less = *total - want;
    *total = want;
    if (*avail) *avail = *avail > less + MEM_PRETEND_LEAST ? *avail - less : MEM_PRETEND_LEAST;
}
static inline void mem_pretend(uint64_t *total, uint64_t *avail) {
    static _Atomic int64_t mb = -1; int64_t v = mb;
    if (v < 0) { const char *e = getenv("DM_MEM_PRETEND_MB"); v = e ? strtoll(e, NULL, 10) : 0; mb = v = v > 0 ? v : 0; }
    mem_pretend_to((uint64_t)v << 20, total, avail);
}
#endif
