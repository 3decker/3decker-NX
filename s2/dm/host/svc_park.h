// The lock of the guest threads' kernel (hle_thread.c's G) and the sleep of a thread that waits under it. Included by hle_thread.c alone.
// 3DECKER-NX: the idea is TheRealBeaw's DM_SVC_FAST (duo-branch, 2013a47; GPL-3.0-or-later), also in Alpine 2.0.1021 (dm/host/svc_park.h, GPL-3.0-or-later); written again for this engine.
//
// With a mutex and a condition variable a thread, every wake-up is made while G is held: the waker stands in the kernel for some microseconds, every other guest thread's SVC meets the
// held lock and sleeps on it, and the woken thread often finds it held too and sleeps again. With DM_SVC_FAST=1 (Android, read at the start; default 0 = as before, nothing of this runs):
//   - G is a futex lock that looks for SVC_LOCK_SPIN_US before it sleeps;
//   - a wake-up changes the sleeper's number under G; the kernel's wake call is made after G is released, and left out when the sleeper has not gone to sleep yet;
//   - a thread looks for its wake-up for DM_SVC_SPIN_US (default 6, at most 50) before it sleeps, while such looks pay off for it.
// Who is woken, in which order and with what result is decided by the same code either way. Not brought over: changing it while the game runs, and DM_SVC_BARGE, which leaves a released
// mutex free instead of handing it to the waiter Horizon would choose: that changes the order the game sees.
#pragma once
#include <errno.h>
#include <limits.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdlib.h>

static pthread_mutex_t G = PTHREAD_MUTEX_INITIALIZER;
// What a sleep needs beside its condition variable. seq: bumped by each wake-up; parked: threads in the kernel's wait or about to enter it; miss: looks in a row that found nothing
typedef struct { _Atomic uint32_t seq, parked; uint32_t miss, turn; } park_t;

#ifdef __ANDROID__
#include <linux/futex.h>
#include <sys/syscall.h>
#include <unistd.h>
#define SVC_LOCK_SPIN_US 3
#define SVC_MISS_MAX 8      // after so many vain looks a thread looks only every 16th time
static _Atomic int g_fast __attribute__((aligned(64)));   // set once, holding the mutex (svc_park_init)
static uint64_t g_park_spin, g_lock_spin;                 // in counter ticks
static _Atomic uint32_t g_gw __attribute__((aligned(64)));   // 0 free, 1 held, 2 held and a thread may sleep on it
static _Atomic uint32_t *g_pend[48]; static int g_npend;     // wake calls its holder makes once it has let go
static uint64_t g_pk_wakes, g_pk_saved, g_pk_waits, g_pk_looks, g_pk_hits;   // holding G (svc_park_stats)

static inline uint64_t park_ticks(void) { uint64_t v; __asm__ volatile("isb\n\tmrs %0, cntvct_el0" : "=r"(v)); return v; }   // (the isb also holds the core back a little between two looks)
static uint64_t park_us(uint64_t us) { uint64_t f; __asm__ volatile("mrs %0, cntfrq_el0" : "=r"(f)); return (f ? f : 19200000) * us / 1000000; }
static long park_sleep(_Atomic uint32_t *a, uint32_t v, const struct timespec *abs) {   // abs: CLOCK_MONOTONIC (WAIT_CLOCK), NULL = for ever
    return syscall(SYS_futex, (uint32_t *)a, FUTEX_WAIT_BITSET | FUTEX_PRIVATE_FLAG, v, abs, NULL, FUTEX_BITSET_MATCH_ANY);
}
static void park_call(_Atomic uint32_t *a, int n) { syscall(SYS_futex, (uint32_t *)a, FUTEX_WAKE | FUTEX_PRIVATE_FLAG, n, NULL, NULL, 0); }

static int gw_try(void) { uint32_t e = 0; return atomic_compare_exchange_strong_explicit(&g_gw, &e, 1, memory_order_acquire, memory_order_relaxed); }
static void gw_lock(void) {
    if (gw_try()) return;
    for (uint64_t t0 = park_ticks(); park_ticks() - t0 < g_lock_spin;)
        if (!atomic_load_explicit(&g_gw, memory_order_relaxed) && gw_try()) return;
    while (atomic_exchange_explicit(&g_gw, 2, memory_order_acquire)) park_sleep(&g_gw, 2, NULL);   // (taken as 2: others may still sleep on it)
}
static void gw_unlock(void) {
    // The list is the next holder's as soon as the lock is free, so it is copied first. A thread object may be freed before its wake call: the kernel then wakes nobody, or a futex wait
    // of whoever has the memory now, which looks at its own word again as every such wait must
    _Atomic uint32_t *w[sizeof g_pend / sizeof g_pend[0]]; int n = g_npend;
    for (int i = 0; i < n; i++) w[i] = g_pend[i];
    g_npend = 0;
    if (atomic_exchange_explicit(&g_gw, 0, memory_order_release) == 2) park_call(&g_gw, 1);
    for (int i = 0; i < n; i++) park_call(w[i], INT_MAX);
}
static int fast_on(void) { return atomic_load_explicit(&g_fast, memory_order_relaxed); }
static void G_lock(void) {
    if (fast_on()) { gw_lock(); return; }
    pthread_mutex_lock(&G);
    if (fast_on()) { pthread_mutex_unlock(&G); gw_lock(); }   // it stood at the mutex while svc_park_init changed the way
}
static int G_trylock(void) {   // 0: taken
    if (fast_on()) return !gw_try();
    if (pthread_mutex_trylock(&G)) return 1;
    if (!fast_on()) return 0;
    pthread_mutex_unlock(&G); return !gw_try();
}
static void G_unlock(void) { if (fast_on()) gw_unlock(); else pthread_mutex_unlock(&G); }   // (cannot change while the caller holds G)

// All of these are called holding G
static void park_wake(park_t *p) {
    atomic_fetch_add(&p->seq, 1);
    // The number, then the flag; the sleeper raises the flag, then the kernel compares the number. So with the flag down the sleeper is still going to see the new number
    if (!atomic_load(&p->parked)) { g_pk_saved++; return; }
    g_pk_wakes++;
    if (g_npend < (int)(sizeof g_pend / sizeof g_pend[0])) g_pend[g_npend++] = &p->seq; else park_call(&p->seq, INT_MAX);
}
static void G_signal(pthread_cond_t *c, park_t *p) { if (fast_on()) park_wake(p); else pthread_cond_signal(c); }
static void G_broadcast(pthread_cond_t *c, park_t *p) { if (fast_on()) park_wake(p); else pthread_cond_broadcast(c); }
// abs NULL: no deadline. look: whether a look before the sleep may pay. 0 or ETIMEDOUT; may return without a wake-up, as a condition variable may: every caller tests its own condition again
static int G_wait(pthread_cond_t *c, park_t *p, const struct timespec *abs, int look) {
    if (!fast_on()) return abs ? pthread_cond_timedwait(c, &G, abs) : pthread_cond_wait(c, &G);
    uint32_t s = atomic_load(&p->seq); int rc = 0;
    g_pk_waits++;
    look = look && g_park_spin && (p->miss < SVC_MISS_MAX || !(++p->turn & 15));
    gw_unlock();
    if (look) {
        int hit = 0;
        for (uint64_t t0 = park_ticks(); !(hit = atomic_load_explicit(&p->seq, memory_order_acquire) != s) && park_ticks() - t0 < g_park_spin;) { }
        if (hit) { gw_lock(); g_pk_looks++; g_pk_hits++; p->miss = 0; return 0; }
    }
    atomic_fetch_add(&p->parked, 1); atomic_thread_fence(memory_order_seq_cst);
    if (park_sleep(&p->seq, s, abs) && errno == ETIMEDOUT) rc = ETIMEDOUT;
    atomic_fetch_sub(&p->parked, 1);
    gw_lock();
    if (look) { g_pk_looks++; if (p->miss < SVC_MISS_MAX) p->miss++; }
    return rc;
}
static int svc_park_init(void) {   // before the first guest thread; host threads may already take G. The microseconds it looks, -1 = off
    const char *e = getenv("DM_SVC_FAST"); if (!e || !atoi(e) || fast_on()) return -1;
    const char *s = getenv("DM_SVC_SPIN_US"); int us = s && *s ? atoi(s) : 6; if (us < 0) us = 0; if (us > 50) us = 50;
    pthread_mutex_lock(&G);
    g_park_spin = park_us((uint64_t)us); g_lock_spin = park_us(SVC_LOCK_SPIN_US);
    atomic_store(&g_fast, 1);
    pthread_mutex_unlock(&G);
    return us;
}
static void svc_park_stats(uint64_t v[5]) { v[0] = g_pk_waits; v[1] = g_pk_looks; v[2] = g_pk_hits; v[3] = g_pk_wakes; v[4] = g_pk_saved; }   // read without G: for a log line
#else   // the other hosts: the mutex and the condition variables
#define G_lock() pthread_mutex_lock(&G)
#define G_trylock() pthread_mutex_trylock(&G)
#define G_unlock() pthread_mutex_unlock(&G)
#define G_signal(c, p) pthread_cond_signal(c)
#define G_broadcast(c, p) pthread_cond_broadcast(c)
static int G_wait(pthread_cond_t *c, park_t *p, const struct timespec *abs, int look) { (void)p; (void)look; return abs ? pthread_cond_timedwait(c, &G, abs) : pthread_cond_wait(c, &G); }
static int svc_park_init(void) { return -1; }
static void svc_park_stats(uint64_t v[5]) { v[0] = v[1] = v[2] = v[3] = v[4] = 0; }
#endif
