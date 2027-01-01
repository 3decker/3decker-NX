// 3DECKER-NX: pools whose address alone does not place them (DM_VK_PLACE_LATE, off). After asterwake c59c0ce2 and cd9e8087 (Link-248), GPL-3.0.
// An engine asks a large pool for its address when it makes it, whatever goes in. Placed for that, the whole pool is GPU memory Android cannot take back, though the host reads
// textures with the CPU: Ocarina of Time's 202 MiB pool, which only ever holds textures (asterwake's measure). Here the ask is only noted, and the pool is placed whole when a
// buffer is made in it or a command names it. An address only the game's own data holds is seen by the replay, before the draw that reads it: a storage buffer that finds no
// placed memory (nvn_late_missed), and raw global memory, whose pointers nobody sees: before the first shader that has it, every pool whose address the game took
// (nvn_late_next). The replay has it placed by vk-place and waits (vka_mem.c vka_pool_need_now), as a placement can wait for submissions the replay itself has to finish; only
// when that wait ends without the pool does the draw go without it, and then the game's next recorded address places it, as asterwake does for every miss.
#pragma once
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
enum { NVN_NLATE = 16 };
typedef struct { _Atomic uint64_t lo, hi; _Atomic int asked, missed; } nvn_late;   // lo 0: free. Written under mu
typedef struct { nvn_late e[NVN_NLATE]; pthread_mutex_t mu; _Atomic int n, missed; } nvn_lates;
static inline void nvn_late_drop(nvn_lates *t, nvn_late *e) {
    if (atomic_exchange(&e->missed, 0)) atomic_fetch_sub(&t->missed, 1);
    atomic_store(&e->lo, 0); atomic_fetch_sub(&t->n, 1);
}
static inline void nvn_late_add(nvn_lates *t, uint64_t mem, uint64_t size) {   // (none free: placed for its address, as without this)
    pthread_mutex_lock(&t->mu);
    for (int i = 0; i < NVN_NLATE; i++) if (!atomic_load(&t->e[i].lo)) {
        if (atomic_exchange(&t->e[i].missed, 0)) atomic_fetch_sub(&t->missed, 1);   // (nvn_late_take for a pool that was gone by then)
        t->e[i].asked = 0; atomic_store(&t->e[i].hi, mem + size); atomic_store(&t->e[i].lo, mem); atomic_fetch_add(&t->n, 1);
        break;
    }
    pthread_mutex_unlock(&t->mu);
}
static inline void nvn_late_del(nvn_lates *t, uint64_t mem) {
    if (!atomic_load(&t->n)) return;
    pthread_mutex_lock(&t->mu);
    for (int i = 0; i < NVN_NLATE; i++) if (atomic_load(&t->e[i].lo) == mem) nvn_late_drop(t, &t->e[i]);
    pthread_mutex_unlock(&t->mu);
}
static inline int nvn_late_ask(nvn_lates *t, uint64_t mem) {   // the pool's address is asked for: 1 = not placed for it, 2 = nor the last time
    int late = 0;
    if (!atomic_load(&t->n)) return 0;
    pthread_mutex_lock(&t->mu);
    for (int i = 0; i < NVN_NLATE; i++) if (atomic_load(&t->e[i].lo) == mem) { late = 1 + t->e[i].asked; t->e[i].asked = 1; }
    pthread_mutex_unlock(&t->mu);
    return late;
}
// A buffer made over [a, a+len), or a command that names it. place runs under mu: another thread's use of the pool waits until it is there. The game's threads only: a placement
// can wait for submissions, which the replay's own thread would never finish
static inline void nvn_late_use(nvn_lates *t, uint64_t a, uint64_t len, void (*place)(uint64_t lo, uint64_t size)) {
    int missed = atomic_load_explicit(&t->missed, memory_order_relaxed);
    for (int i = 0; i < NVN_NLATE; i++) {
        nvn_late *e = &t->e[i]; uint64_t lo = atomic_load_explicit(&e->lo, memory_order_acquire);
        int in = lo && a + (len ? len : 1) > lo && a < atomic_load_explicit(&e->hi, memory_order_relaxed);
        if (!lo || (!in && !(missed && atomic_load_explicit(&e->missed, memory_order_relaxed)))) continue;
        pthread_mutex_lock(&t->mu);
        if (atomic_load(&e->lo) == lo) { if (e->asked || atomic_load(&e->missed)) place(lo, atomic_load(&e->hi) - lo); nvn_late_drop(t, e); }
        pthread_mutex_unlock(&t->mu);
    }
}
static inline void nvn_late_all(nvn_lates *t, void (*place)(uint64_t lo, uint64_t size)) {   // the game's threads: a command whose addresses are not looked at one by one
    if (!atomic_load_explicit(&t->n, memory_order_relaxed)) return;
    pthread_mutex_lock(&t->mu);
    for (int i = 0; i < NVN_NLATE; i++) { nvn_late *e = &t->e[i]; uint64_t lo = atomic_load(&e->lo); if (lo && atomic_load(&e->asked)) { place(lo, atomic_load(&e->hi) - lo); nvn_late_drop(t, e); } }
    pthread_mutex_unlock(&t->mu);
}
static inline int nvn_late_take(nvn_lates *t, nvn_late *e, uint64_t lo, uint64_t *at, uint64_t *size) {   // the replay's: 1 the first time only, so one wait a pool
    uint64_t hi = atomic_load_explicit(&e->hi, memory_order_relaxed);
    if (atomic_load_explicit(&e->missed, memory_order_relaxed) || atomic_exchange(&e->missed, 1)) return 0;
    atomic_fetch_add(&t->missed, 1);
    // No lock is held: the pool may have gone since lo was read, and another may have its place (or the same address and another size). The mark is then not that one's
    if (atomic_load(&e->lo) != lo || atomic_load(&e->hi) != hi) { if (atomic_exchange(&e->missed, 0)) atomic_fetch_sub(&t->missed, 1); return 0; }
    *at = lo; *size = hi - lo; return 1;
}
// The replay found no placed memory at a, or too little: 1 = it is in such a pool, [*at, *at + *size), to place now. The entry stays: the next nvn_late_use finds the pool placed,
// or places it. Takes no lock (a pool let go meanwhile is at worst placed for nothing)
static inline int nvn_late_missed(nvn_lates *t, uint64_t a, uint64_t *at, uint64_t *size) {
    if (!atomic_load_explicit(&t->n, memory_order_relaxed)) return 0;
    for (int i = 0; i < NVN_NLATE; i++) {
        uint64_t lo = atomic_load_explicit(&t->e[i].lo, memory_order_acquire);
        if (!lo || a < lo || a >= atomic_load_explicit(&t->e[i].hi, memory_order_relaxed)) continue;
        return nvn_late_take(t, &t->e[i], lo, at, size);
    }
    return 0;
}
static inline int nvn_late_next(nvn_lates *t, uint64_t *at, uint64_t *size) {   // the replay, before raw global memory: 1 = a pool whose address the game took, to place now
    if (!atomic_load_explicit(&t->n, memory_order_relaxed)) return 0;
    for (int i = 0; i < NVN_NLATE; i++) {
        uint64_t lo = atomic_load_explicit(&t->e[i].lo, memory_order_acquire);
        if (lo && atomic_load(&t->e[i].asked) && nvn_late_take(t, &t->e[i], lo, at, size)) return 1;
    }
    return 0;
}
