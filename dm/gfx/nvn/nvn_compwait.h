// 3DECKER-NX: the time the replay thread waits for a shader to be compiled is not the game's (nvnSyncWait). A game gives its fence wait a limit of seconds (Kirby Air Riders: 4 s) and
// takes its end as a failed GPU: it goes on and reuses memory the replay still reads. The console has its shaders compiled already, so what the replay waits for the driver's compiler
// while the game waits is added to a limit of a second or more. A shorter one is a poll and keeps its limit. After Eglantine's 3760276429 by snowstormxd (GPL-3.0-or-later), written anew.
// Plain C, tested by dm/host/tests/t_nvn_compwait.c
#ifndef NVN_COMPWAIT_H
#define NVN_COMPWAIT_H
#include <pthread.h>
#include <stdint.h>
#define NCW_OFF UINT64_MAX              // the clock's answer with the switch off: no limit grows
#define NCW_LIMIT_NS 1000000000ull      // a limit from here on is a hang check, not a poll
#define NCW_FOREVER_NS 3600000000000ull // and from here on it never ends by itself
#define NCW_STEP_NS 1000000ull          // the shortest further wait: a compile that has just begun is not asked about in a tight loop
// The compile time so far. Waits nest (a build inside a wait for another thread's) and count once. A lock, not atomics: one is taken only where the driver compiles
typedef struct { pthread_mutex_t mu; int depth; uint64_t since, total; } ncw_clock;
#define NCW_CLOCK_INIT {PTHREAD_MUTEX_INITIALIZER, 0, 0, 0}
static inline void ncw_enter(ncw_clock *c, uint64_t now) { pthread_mutex_lock(&c->mu); if (!c->depth++) c->since = now; pthread_mutex_unlock(&c->mu); }
static inline void ncw_leave(ncw_clock *c, uint64_t now) { pthread_mutex_lock(&c->mu); if (c->depth && !--c->depth && now > c->since) c->total += now - c->since; pthread_mutex_unlock(&c->mu); }
static inline uint64_t ncw_elapsed(ncw_clock *c, uint64_t now) {   // with the compile that is going on
    pthread_mutex_lock(&c->mu); uint64_t t = c->total + (c->depth && now > c->since ? now - c->since : 0); pthread_mutex_unlock(&c->mu); return t;
}
// wait(fence, timeout), 1 = done, and on while the replay compiled during it. compiled: the clock's answer now. *added: by how much the limit grew
static inline int ncw_wait(int (*wait)(uint64_t, uint64_t), uint64_t fence, uint64_t timeout, uint64_t (*compiled)(void), uint64_t *added) {
    uint64_t seen = timeout >= NCW_LIMIT_NS && timeout < NCW_FOREVER_NS ? compiled() : NCW_OFF; *added = 0;
    int ok = wait(fence, timeout);
    while (!ok && seen != NCW_OFF) {
        uint64_t now = compiled(); if (now == NCW_OFF || now <= seen) break;
        uint64_t more = now - seen < NCW_STEP_NS ? NCW_STEP_NS : now - seen; seen = now; *added += more;
        ok = wait(fence, more);
    }
    return ok;
}
#endif
