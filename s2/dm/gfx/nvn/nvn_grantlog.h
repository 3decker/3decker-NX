// 3DECKER-NX: the last pieces of command memory that went to a command buffer, the game's (nvnCommandBufferAddCommandMemory) and the host's own (hostseg_take), to say which one covers a list the replay found recorded over
// (vka_worker.c vka_list_damage). A few stores a grant; read only then. Pure C; tested by dm/tools/tests/test_record_once.py
#ifndef NVN_GRANTLOG_H
#define NVN_GRANTLOG_H
#include <stdatomic.h>
#include <stdint.h>
enum { NVN_GRANTS = 1024 };
typedef struct { _Atomic uint64_t lo, hi, ns; uint64_t frame, fence; int lent; } nvn_grant;   // ns: when; frame: the game's; fence: the last one reserved by then; lent: a host segment
typedef struct { nvn_grant g[NVN_GRANTS]; _Atomic uint64_t n; } nvn_grantlog;
static inline void nvn_grant_add(nvn_grantlog *l, uint64_t lo, uint64_t n, uint64_t ns, uint64_t frame, uint64_t fence, int lent) {
    nvn_grant *e = &l->g[atomic_fetch_add_explicit(&l->n, 1, memory_order_relaxed) % NVN_GRANTS];
    atomic_store_explicit(&e->hi, 0, memory_order_relaxed);   // (not found while half written)
    atomic_store_explicit(&e->lo, lo, memory_order_release);
    atomic_store_explicit(&e->ns, ns, memory_order_relaxed); e->frame = frame; e->fence = fence; e->lent = lent;
    atomic_store_explicit(&e->hi, lo + n, memory_order_release);
}
// The k-th newest grant that covers a (0: the newest), or NULL. *seen: how many grants the log still holds
static inline const nvn_grant *nvn_grant_find(nvn_grantlog *l, uint64_t a, int k, uint64_t *seen) {
    uint64_t n = atomic_load_explicit(&l->n, memory_order_acquire), m = n < NVN_GRANTS ? n : NVN_GRANTS; *seen = m;
    for (uint64_t i = 1; i <= m; i++) {
        const nvn_grant *e = &l->g[(n - i) % NVN_GRANTS];
        if (a < atomic_load_explicit(&e->hi, memory_order_acquire) && a >= atomic_load_explicit(&e->lo, memory_order_relaxed) && !k--) return e;
    }
    return NULL;
}
#endif
