// 3DECKER-NX: unit test of a mutex lent by an owner that only polls (DM_LOCK_LEND, hle_thread.c lock_wait_lend).
// The stop of Crysis 3 Remastered (#4701, #5738) in small: "main" holds an nn::os::Mutex and yields until "render" is done; "render" needs the mutex first. The mutex here is the SDK's,
// written out (MutexType, its lock word and its two calls into the kernel). Cases: a the stop itself; b a third thread that also waits gets it only after the owner's own unlock;
// c an owner that does something else than yield lends nothing; d the owner unlocks while it is lent; e the owner locks it once more while it is lent; f a bare lock word lends nothing.
// --off: the switch off, case a has to stay stopped (what the change is for).
#include "../dm.h"
#include <signal.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include "../hle_thread.c"

void dm_thread_enter(uint64_t entry, uint64_t arg, uint64_t sp) {
    (void)sp;
    ((void (*)(uint64_t))(uintptr_t)entry)(arg);
    uint64_t r[32] = {0}; svc_thread(0x0A, r);
    abort();
}
#define P(x) ((uint64_t)(uintptr_t)(x))
typedef struct { uint8_t state, recursive; uint16_t pad; int32_t level; int32_t nest; uint32_t pad2; uint64_t owner; _Atomic uint32_t word; } mutex_t;   // +0x18: the lock word
static __thread uint32_t tl_tag;
static void go(void (*fn)(uint64_t)) {
    uint64_t r[32] = {0}; r[1] = P(fn); r[4] = 44; r[5] = 0;
    svc_thread(0x08, r);
    uint64_t s[32] = {r[1]}; svc_thread(0x09, s);
}
static void begin(void) { tl_tag = cur()->handle; }
static void yield1(void) { uint64_t r[32] = {0}; svc_thread(0x0B, r); }
static void lock(mutex_t *m) {
    if (m->owner != tl_tag) for (;;) {   // the critical section: recursion is the mutex's own count
        uint32_t z = 0;
        if (atomic_compare_exchange_strong(&m->word, &z, tl_tag)) break;
        uint32_t v = atomic_load(&m->word);
        if (!v) continue;
        if (!(v & WAITERS_BIT) && !atomic_compare_exchange_strong(&m->word, &v, v | WAITERS_BIT)) continue;
        uint64_t r[32] = {v & ~WAITERS_BIT, P(&m->word), tl_tag};
        svc_thread(0x1A, r);
        if ((atomic_load(&m->word) & ~WAITERS_BIT) == tl_tag) break;
    }
    m->owner = tl_tag; m->nest++;
}
static void unlock(mutex_t *m) {
    if (--m->nest) return;
    m->owner = 0;
    uint32_t t = tl_tag;
    if (!atomic_compare_exchange_strong(&m->word, &t, 0)) { uint64_t r[32] = {P(&m->word)}; svc_thread(0x1B, r); }
}

static mutex_t g_m;
static _Atomic int g_held, g_flushed, g_third_got, g_third_early, g_render_in, g_leave, g_over, g_main_ok, g_done;
enum { PLAIN, THIRD, BUSY, EARLY, AGAIN } g_how;

static void main_fn(uint64_t a) {   // holds the mutex and polls for the render thread's answer
    (void)a; begin();
    lock(&g_m); if (g_how == PLAIN) lock(&g_m);   // twice: the count comes back too
    atomic_store(&g_held, 1);
    if (g_how == EARLY || g_how == AGAIN) {
        while (!atomic_load(&g_render_in)) yield1();
        if (g_how == EARLY) { unlock(&g_m); atomic_store(&g_leave, 1); while (!atomic_load(&g_flushed)) yield1(); atomic_store(&g_main_ok, 1); atomic_fetch_add(&g_done, 1); return; }
        atomic_store(&g_leave, 1); lock(&g_m);
        atomic_store(&g_main_ok, g_m.nest == 2 && g_m.owner == tl_tag); unlock(&g_m); unlock(&g_m);
        atomic_fetch_add(&g_done, 1); return;
    }
    static _Atomic uint32_t key;
    while (!atomic_load(&g_flushed) && !atomic_load(&g_over)) {
        if (g_how == BUSY) { uint64_t r[32] = {P(&key), 1}; svc_thread(0x1D, r); }   // signals something each time round: not only a poll
        yield1();
    }
    atomic_store(&g_main_ok, g_m.nest == (g_how == PLAIN ? 2 : 1) && g_m.owner == tl_tag && (atomic_load(&g_m.word) & ~WAITERS_BIT) == tl_tag);
    if (atomic_load(&g_third_got)) atomic_store(&g_third_early, 1);
    unlock(&g_m); if (g_how == PLAIN) unlock(&g_m);
    atomic_fetch_add(&g_done, 1);
}
static void render_fn(uint64_t a) {
    (void)a; begin();
    while (!atomic_load(&g_held)) usleep(100);
    lock(&g_m);
    atomic_store(&g_render_in, 1);
    if (g_how == EARLY || g_how == AGAIN) { while (!atomic_load(&g_leave)) usleep(100); usleep(20000); }
    if (g_how == THIRD) usleep(1500000);   // the third thread's own look comes while it is lent
    unlock(&g_m);
    atomic_store(&g_flushed, 1);
    atomic_fetch_add(&g_done, 1);
}
static void third_fn(uint64_t a) {
    (void)a; begin();
    while (!atomic_load(&g_held)) usleep(100);
    usleep(50000);
    lock(&g_m); atomic_store(&g_third_got, 1); unlock(&g_m);
    atomic_fetch_add(&g_done, 1);
}
static int g_fail;
static void run(const char *what, int how, int state, int threads, int want_end) {
    memset(&g_m, 0, sizeof g_m); g_m.state = (uint8_t)state; g_how = how;
    atomic_store(&g_held, 0); atomic_store(&g_flushed, 0); atomic_store(&g_third_got, 0); atomic_store(&g_third_early, 0); atomic_store(&g_render_in, 0);
    atomic_store(&g_leave, 0); atomic_store(&g_over, 0); atomic_store(&g_main_ok, 0); atomic_store(&g_done, 0);
    go(main_fn); go(render_fn); if (threads > 2) go(third_fn);
    int ms = 0; while (atomic_load(&g_done) < threads && ms < (want_end ? 20000 : 2500)) { usleep(10000); ms += 10; }
    int ended = atomic_load(&g_done) == threads;
    atomic_store(&g_over, 1);   // a case that has to stay stopped is let go
    for (int i = 0; i < 2000 && atomic_load(&g_done) < threads; i++) usleep(10000);
    int clean = atomic_load(&g_done) == threads && !atomic_load(&g_m.word) && !g_m.nest && !g_m.owner;
    int ok = ended == want_end && atomic_load(&g_main_ok) && !atomic_load(&g_third_early) && clean;
    printf("%s %s -- %s after %d ms, owner's state %s, the third thread %s, mutex at the end word %#x nest %d\n", ok ? "PASS" : "FAIL", what, ended ? "went on" : "stopped", ms,
        atomic_load(&g_main_ok) ? "as it was" : "WRONG", atomic_load(&g_third_early) ? "TOO EARLY" : "in turn", (unsigned)atomic_load(&g_m.word), g_m.nest);
    g_fail |= !ok;
}
static void late(int s) { (void)s; static const char m[] = "FAIL watchdog\n"; if (write(1, m, sizeof m - 1) < 0) { } _exit(1); }
int main(int argc, char **argv) {
    int off = argc > 1 && !strcmp(argv[1], "--off");
    setvbuf(stdout, NULL, _IONBF, 0); signal(SIGALRM, late); alarm(100);
    setenv("DM_CORE_PREEMPT", "0", 1); if (!off) setenv("DM_LOCK_LEND", "1", 1);
    svc_thread_main_init();
    if (off) { run("off: the two wait for each other for good", PLAIN, 1, 2, 0); return g_fail; }
    run("a: the owner polls, the waiter goes on", PLAIN, 1, 2, 1);
    run("b: a third waiter", THIRD, 1, 3, 1);
    run("c: an owner that signals too", BUSY, 1, 2, 0);
    run("d: the owner unlocks while it is lent", EARLY, 1, 2, 1);
    run("e: the owner locks again while it is lent", AGAIN, 1, 2, 1);
    run("f: a word that is no nn::os::Mutex", PLAIN, 0, 2, 0);
    return g_fail;
}
