// The latest changes of the virtual pools' page tables (hle_nvn.c), by address: what was translated in a range before a mapping request elsewhere still holds.
// Every change raises one generation; a holder of a translation asks whether a change since the generation it knows reaches its range. A ring that no longer goes back that far says
// yes. Plain data under the caller's lock (host/tests/t_android_mapring.c)
#pragma once
#include <stdint.h>
enum { NVN_MAPRING = 1024 };
typedef struct { struct { uint64_t lo, hi, gen; } e[NVN_MAPRING]; uint64_t n; } nvn_mapring;
static inline void nvn_mapring_add(nvn_mapring *r, uint64_t lo, uint64_t hi, uint64_t gen) { unsigned k = (unsigned)(r->n++ % NVN_MAPRING); r->e[k].lo = lo; r->e[k].hi = hi; r->e[k].gen = gen; }   // gen rises from call to call
static inline int nvn_mapring_hit(const nvn_mapring *r, uint64_t since, uint64_t lo, uint64_t hi) {   // 1: a change after since reaches [lo, hi), or may have
    uint64_t m = r->n < NVN_MAPRING ? r->n : NVN_MAPRING;
    for (uint64_t k = 1; k <= m; k++) {
        unsigned i = (unsigned)((r->n - k) % NVN_MAPRING);
        if (r->e[i].gen <= since) return 0;
        if (r->e[i].lo < hi && lo < r->e[i].hi) return 1;
    }
    return r->n > NVN_MAPRING;
}
static inline int nvn_mapring_list(const nvn_mapring *r, uint64_t since, uint64_t *lo, uint64_t *hi, int max) {   // the changes after since; -1: more than max, or not known
    uint64_t m = r->n < NVN_MAPRING ? r->n : NVN_MAPRING; int c = 0;
    for (uint64_t k = 1; k <= m; k++) {
        unsigned i = (unsigned)((r->n - k) % NVN_MAPRING);
        if (r->e[i].gen <= since) return c;
        if (c == max) return -1;
        lo[c] = r->e[i].lo; hi[c++] = r->e[i].hi;
    }
    return r->n > NVN_MAPRING ? -1 : c;
}
