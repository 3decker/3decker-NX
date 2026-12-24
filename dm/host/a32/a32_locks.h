/* 3DECKER-NX: DM_A32_LOCKS=1: who took and gave back each nn::os::MutexType of a 32-bit game, for the state dump (a32_host_app.c hooks the SDK's LockMutex, TryLockMutex and
   UnlockMutex). A lock that nobody contends never reaches an svc, so a ring of svcs cannot show where the holder of a stuck mutex took it. For each mutex: the last LK_EV
   events, and for each thread that used it the count of its locks and unlocks and the lock it has not given back (the outermost one) with its callers.
   No host or guest calls here: tests/t_a32_locks.c runs the same code on a PC */
#pragma once
#include <stdatomic.h>
#include <stdint.h>
#include <string.h>

enum { LK_SLOTS = 2048, LK_EV = 16, LK_THR = 6, LK_STK = 6 };   /* LK_SLOTS: a power of two */
/* kind: L locked, T TryLock got it, t TryLock did not, U about to unlock, A svc ArbitrateLock, a it returned, B svc ArbitrateUnlock, C svc WaitProcessWideKey gives the lock up */
typedef struct { uint64_t t, waited; uint32_t thr, stk[LK_STK], nest, owner, word; char kind; } lk_ev;
typedef struct { uint32_t thr, locks, unlocks; int held; lk_ev outer; } lk_thr;
typedef struct { _Atomic uint32_t at; atomic_flag mu; uint32_t n, lost_thr; lk_ev ev[LK_EV]; lk_thr th[LK_THR]; } lk_mutex;

/* the entry of the mutex at guest address at; NULL when it has none (and make is 0, or the table is full) */
static inline lk_mutex *lk_find(lk_mutex *tab, uint32_t at, int make) {
    uint32_t h = (at >> 2) * 2654435761u >> 21;
    for (uint32_t i = 0; i < 64; i++) {
        lk_mutex *m = &tab[(h + i) & (LK_SLOTS - 1)];
        uint32_t v = atomic_load_explicit(&m->at, memory_order_acquire);
        if (v == at) return m;
        if (v) continue;
        if (!make) return NULL;
        if (atomic_compare_exchange_strong(&m->at, &v, at) || v == at) return m;
    }
    return NULL;
}
static inline void lk_enter(lk_mutex *m) { while (atomic_flag_test_and_set_explicit(&m->mu, memory_order_acquire)) ; }
static inline void lk_leave(lk_mutex *m) { atomic_flag_clear_explicit(&m->mu, memory_order_release); }
static inline void lk_note(lk_mutex *m, const lk_ev *e) {
    lk_enter(m);
    m->ev[m->n++ % LK_EV] = *e;
    if (e->kind == 'L' || e->kind == 'T' || e->kind == 'U') {
        lk_thr *t = NULL, *idle = NULL;
        for (int i = 0; i < LK_THR && !t; i++) { if (m->th[i].thr == e->thr) t = &m->th[i]; else if (!m->th[i].held && (!idle || (idle->thr && !m->th[i].thr))) idle = &m->th[i]; }   /* an empty place before another thread's */
        if (!t && idle) { if (idle->thr) m->lost_thr++; t = idle; memset(t, 0, sizeof *t); t->thr = e->thr; }   /* a thread that holds it is never dropped */
        if (!t) m->lost_thr++;
        else if (e->kind == 'U') { t->unlocks++; if (t->held > 0) t->held--; }
        else { t->locks++; if (!t->held++) t->outer = *e; }
    }
    lk_leave(m);
}

/* the first instruction of a hooked function, done by the host (the hook replaced its translation): push {...}, str lr, [sp, #-n]!, ldr rt, [rn, #n], mov rd, rm and
   mov rd, #n. 0: another one, nothing done. r: r0-r14; rd / wr: the guest's memory */
static inline int lk_first(uint32_t w, uint32_t *r, uint32_t (*rd)(uint32_t), void (*wr)(uint32_t, uint32_t)) {
    uint32_t d = w >> 12 & 15, n = w >> 16 & 15, m = w & 15;
    if ((w & 0xFFFF0000u) == 0xE92D0000u && (w & 0xFFFF) && !(w & 0xA000)) {   /* push without sp and pc */
        uint32_t sp = r[13] - 4 * (uint32_t)__builtin_popcount(w & 0xFFFF), a = sp;
        for (int i = 0; i < 15; i++) if (w >> i & 1) { wr(a, r[i]); a += 4; }
        r[13] = sp; return 1;
    }
    if ((w & 0xFFFFF000u) == 0xE52DE000u) { r[13] -= w & 0xFFF; wr(r[13], r[14]); return 1; }   /* str lr, [sp, #-n]! */
    if ((w & 0xFFF00000u) == 0xE5900000u && d < 13 && n != 15) { r[d] = rd(r[n] + (w & 0xFFF)); return 1; }
    if ((w & 0xFFFF0FF0u) == 0xE1A00000u && d < 13 && m != 15) { r[d] = r[m]; return 1; }
    if ((w & 0xFFFF0F00u) == 0xE3A00000u && d < 13) { r[d] = w & 0xFF; return 1; }
    return 0;
}
static inline int lk_first_known(uint32_t w) {   /* lk_first can do it */
    return ((w & 0xFFFF0000u) == 0xE92D0000u && (w & 0xFFFF) && !(w & 0xA000)) || (w & 0xFFFFF000u) == 0xE52DE000u || ((w & 0xFFF00000u) == 0xE5900000u && (w >> 12 & 15) < 13 && (w >> 16 & 15) != 15)
        || ((w & 0xFFFF0FF0u) == 0xE1A00000u && (w >> 12 & 15) < 13 && (w & 15) != 15) || ((w & 0xFFFF0F00u) == 0xE3A00000u && (w >> 12 & 15) < 13);
}
