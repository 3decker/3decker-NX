// DM_SVC_FAST (svc_park.h, 3DECKER-NX): the guest threads' lock and sleeps, through the actual SVCs, with many threads. Argument "off": the mutex and the condition variables, which must pass
// the same. Android only for the new way (elsewhere the switch does nothing and the old way is tested twice).
// Each part checks its own sum: a lost wake-up is a hang (the alarm ends the run), a lock two threads hold a wrong sum. The mutex, queue and jobs parts follow Alpine 2.0.1021's t_svc_park.c
// (GPL-3.0-or-later).
#include "../hle_thread.c"
#include <assert.h>
pthread_key_t g_key18, g_keytls, g_keytlr, g_keygate;
_Alignas(4096) uint64_t dm_gate_top[1024];
const uint8_t dm_gate_stubs[16 * 1024];
void dm_thread_enter(uint64_t entry, uint64_t arg, uint64_t sp) { (void)sp; ((void (*)(uint64_t))entry)(arg); uint64_t r[31] = {0}; svc_thread(0x0A, r); abort(); }
static uint32_t svc(int num, uint64_t x0, uint64_t x1, uint64_t x2, uint64_t x3, uint64_t x4, uint64_t x5, uint64_t *out) {
    uint64_t r[100] = {x0, x1, x2, x3, x4, x5}; thr_svc_enter(r, 0); assert(svc_thread(num, r)); thr_svc_leave(); if (out) *out = r[1]; return (uint32_t)r[0];
}
#define SVC4(n, a, b, c, d) svc(n, (uint64_t)(a), (uint64_t)(b), (uint64_t)(c), (uint64_t)(d), 0, 0, NULL)
enum { NT = 12, TIMED = 0xea01, STOPPED = 0xec01 };
typedef _Atomic uint32_t word;
static int N = 4000;
static uint32_t g_hd[NT]; static __thread uint32_t t_h;
static void work(int n) { for (volatile int i = 0; i < n; i++) { } }

// the SDK's mutex and condition variable
static void m_lock(word *m) {
    for (;;) {
        uint32_t v = 0; if (atomic_compare_exchange_strong(m, &v, t_h) || (v & ~WAITERS_BIT) == t_h) return;
        if (!(v & WAITERS_BIT) && !atomic_compare_exchange_strong(m, &v, v | WAITERS_BIT)) continue;
        SVC4(0x1A, v & ~WAITERS_BIT, m, t_h, 0);
        if ((atomic_load(m) & ~WAITERS_BIT) == t_h) return;
    }
}
static void m_unlock(word *m) { uint32_t v = t_h; if (!atomic_compare_exchange_strong(m, &v, 0)) SVC4(0x1B, m, 0, 0, 0); }
static uint32_t cv_wait(word *key, word *m, int64_t ns) { uint32_t r = SVC4(0x1C, m, key, t_h, ns); if (r) m_lock(m); return r; }
static void cv_signal(word *key, int n) { if (atomic_load(key)) SVC4(0x1D, key, (uint32_t)n, 0, 0); }

static word g_m; static uint64_t g_count; static int g_in;
static void part_mutex(int id) { (void)id; for (int i = 0; i < N; i++) { m_lock(&g_m); assert(!g_in++); g_count++; work(20); g_in--; m_unlock(&g_m); work(60); } }

static word g_qm, g_notempty, g_notfull; static uint64_t g_qput, g_qgot; static int g_q[8], g_qn, g_done; static _Atomic int g_timeouts;
static void part_queue(int id) {
    if (id & 1) {
        for (int i = 1; i <= N / 2; i++) { m_lock(&g_qm); while (g_qn == 8) cv_wait(&g_notfull, &g_qm, -1); g_q[g_qn++] = i; g_qput += (uint64_t)i; cv_signal(&g_notempty, 1); m_unlock(&g_qm); }
        m_lock(&g_qm); g_done++; cv_signal(&g_notempty, -1); m_unlock(&g_qm); return;
    }
    for (;;) {
        m_lock(&g_qm);
        while (!g_qn && g_done < NT / 2) if (cv_wait(&g_notempty, &g_qm, id == 2 ? 50000 : -1)) atomic_fetch_add(&g_timeouts, 1);
        if (!g_qn) { m_unlock(&g_qm); return; }
        g_qgot += (uint64_t)g_q[--g_qn]; cv_signal(&g_notfull, 1); m_unlock(&g_qm);
    }
}

static word g_job, g_left; static int g_rounds;
static void part_jobs(int id) {   // thread 0 hands out rounds, all do a share, the last one done wakes it
    if (!id) { for (int i = 0; i < N; i++) {
        assert(!atomic_load(&g_left)); atomic_store(&g_left, NT); atomic_fetch_add(&g_job, 1); SVC4(0x35, &g_job, 0, 0, (uint32_t)-1);
        work(100); atomic_fetch_sub(&g_left, 1);
        for (uint32_t l; (l = atomic_load(&g_left));) SVC4(0x34, &g_left, 2, l, -1);
        g_rounds++; }
        return; }
    for (uint32_t seen = 0; seen < (uint32_t)N;) {
        if (atomic_load(&g_job) == seen) { SVC4(0x34, &g_job, 2, seen, -1); continue; }
        seen++; work(100); if (atomic_fetch_sub(&g_left, 1) == 1) SVC4(0x35, &g_left, 0, 0, 1);
    }
}

// Kernel events in pairs: the even thread signals its pair's event and waits for the other one; some of its waits have short deadlines, and two threads cancel everybody's waits all the time
static uint32_t g_ev[NT][2]; static _Atomic int g_ended, g_cancelled, g_late; static int g_turns[NT];
static void part_events(int id) {
    if (id >= NT - 2) {
        unsigned k = (unsigned)id; while (atomic_load(&g_ended) < NT - 2) { SVC4(0x19, g_hd[k++ % (NT - 2)], 0, 0, 0); work(3000); }
        return;
    }
    int mine = id, other = id ^ 1;
    for (int i = 0; i < N; i++) {
        if (!(id & 1)) assert(!SVC4(0x11, g_ev[other][0], 0, 0, 0));
        for (;;) {
            uint32_t hs[2] = {g_ev[NT - 1][1], g_ev[mine][1]}; uint64_t which = 9;
            uint32_t r = svc(0x18, 0, (uint64_t)hs, 2, i % 3 ? UINT64_MAX : 20000, 0, 0, &which);
            if (!r) { assert(which == 1); assert(!SVC4(0x17, g_ev[mine][1], 0, 0, 0)); break; }   // ResetSignal: refused if it was not signalled
            if (r == TIMED) atomic_fetch_add(&g_late, 1); else { assert(r == STOPPED); atomic_fetch_add(&g_cancelled, 1); }
        }
        g_turns[id]++;
        if (id & 1) assert(!SVC4(0x11, g_ev[other][0], 0, 0, 0));
    }
    atomic_fetch_add(&g_ended, 1);
}

// Threads stopped and let go by others (SetThreadActivity) while they wait for each other
static _Atomic int g_pended, g_paused;
static void part_pause(int id) {
    if (id == NT - 1) {
        for (unsigned k = 0; atomic_load(&g_pended) < NT - 1; k++) {
            uint32_t h = g_hd[k % (NT - 1)]; if (!SVC4(0x32, h, 1, 0, 0)) { atomic_fetch_add(&g_paused, 1); work(500); assert(!SVC4(0x32, h, 0, 0, 0)); }
            work(2000);
        }
        return;
    }
    for (int i = 0; i < N / 2; i++) { m_lock(&g_m); g_count++; m_unlock(&g_m); if (!(i & 15)) SVC4(0x34, &g_left, 2, atomic_load(&g_left), 30000); }
    atomic_fetch_add(&g_pended, 1);
}
static void (*const PART[])(int) = {part_mutex, part_queue, part_jobs, part_events, part_pause};
static const char *const NAME[] = {"mutex", "queue", "jobs", "events", "pause"};
enum { PARTS = sizeof PART / sizeof *PART };
static _Atomic int g_part = -1, g_out, g_ready;
static void guest(uint64_t id) {
    while (!atomic_load(&g_ready)) SVC4(0x0B, 100000, 0, 0, 0);
    t_h = g_hd[id];
    for (int p = 0; p < PARTS; p++) {
        while (atomic_load(&g_part) < p) SVC4(0x0B, 100000, 0, 0, 0);
        PART[p]((int)id); atomic_fetch_add(&g_out, 1);
    }
    while (atomic_load(&g_out) < NT) SVC4(0x0B, 100000, 0, 0, 0);   // none ends while another may be pausing it
}

// A deadline is neither early nor lost, and a wake-up that comes first ends the wait at once
static void deadlines(void) {
    word w = 0;
    for (int ms = 1; ms <= 30; ms += 7) {
        uint64_t t = now_ns(); assert(SVC4(0x34, &w, 2, 0, ms * 1000000) == TIMED); t = now_ns() - t;
        assert(t >= (uint64_t)ms * 1000000 && t < (uint64_t)ms * 1000000 + 500000000);
    }
    assert(SVC4(0x34, &w, 2, 0, 0) == TIMED);
}
// Threads asleep on the lock itself with nobody else to come by: each one that gets it has to wake the next
static _Atomic int g_crowd;
static void *crowd(void *a) { (void)a; G_lock(); g_crowd++; G_unlock(); return NULL; }
static void lock_sleepers(void) {
    for (int k = 0; k < 10; k++) {
        pthread_t t[8]; atomic_store(&g_crowd, 0); G_lock();
        for (int i = 0; i < 8; i++) assert(!pthread_create(&t[i], NULL, crowd, NULL));
        usleep(20000); assert(!atomic_load(&g_crowd)); G_unlock();
        for (int i = 0; i < 8; i++) pthread_join(t[i], NULL);
        assert(atomic_load(&g_crowd) == 8);
    }
}
int main(int argc, char **argv) {
    int off = argc > 1 && !strcmp(argv[1], "off"); if (getenv("PARK_N")) N = atoi(getenv("PARK_N"));
    alarm(100); setenv("DM_SVC_FAST", off ? "0" : "1", 1);
    G_lock(); G_unlock();   // a host thread took it before the game's first thread
    plat_slots_init(); guest_thread_init(); t_h = svc_thread_main_init();
#ifdef __ANDROID__
    assert(fast_on() == !off);
    G_lock(); assert(G_trylock()); G_unlock(); assert(!G_trylock()); G_unlock();
#endif
    deadlines(); lock_sleepers();
    for (int i = 0; i < NT; i++) { uint64_t wr = 0; uint64_t r[31] = {0}; assert(svc_thread(0x45, r) && !r[0]); wr = r[1]; g_ev[i][0] = (uint32_t)wr; g_ev[i][1] = (uint32_t)r[2]; }
    for (int i = 0; i < NT; i++) {
        uint64_t h = 0; char *st = malloc(65536); assert(st);
        assert(!svc(0x08, 0, (uint64_t)guest, (uint64_t)i, (uint64_t)(st + 65536), 40 + (uint64_t)(i % 5), (uint64_t)(i % 3), &h)); g_hd[i] = (uint32_t)h;
        assert(!SVC4(0x09, h, 0, 0, 0));
    }
    atomic_store(&g_ready, 1);
    for (int p = 0; p < PARTS; p++) {
        uint64_t t = now_ns(); atomic_store(&g_out, 0); atomic_store(&g_part, p);
        while (atomic_load(&g_out) < NT) usleep(100);
        printf("%s %.0f ms; ", NAME[p], (now_ns() - t) / 1e6); fflush(stdout);
    }
    assert(g_count == (uint64_t)NT * N + (uint64_t)(NT - 1) * (N / 2) && !atomic_load(&g_m));
    assert(g_qput == g_qgot && !g_qn && !atomic_load(&g_qm) && g_rounds == N);
    for (int i = 0; i < NT - 2; i++) assert(g_turns[i] == N);
    uint32_t hs[NT]; for (int i = 0; i < NT; i++) { hs[0] = g_hd[i]; assert(!svc(0x18, 0, (uint64_t)hs, 1, UINT64_MAX, 0, 0, NULL)); assert(!SVC4(0x16, hs[0], 0, 0, 0)); }   // each ends, and is freed
    G_lock(); assert(!g_wait); G_unlock();
    uint64_t v[5]; svc_park_stats(v);
    printf("\n%s: %d timed out, %d cancelled, %d paused; waits %llu, looked %llu, found %llu; wake calls %llu, not needed %llu: ok\n", off ? "off" : "on", atomic_load(&g_timeouts) + atomic_load(&g_late), atomic_load(&g_cancelled), atomic_load(&g_paused),
        (unsigned long long)v[0], (unsigned long long)v[1], (unsigned long long)v[2], (unsigned long long)v[3], (unsigned long long)v[4]);
    fflush(stdout); _exit(0);
}
