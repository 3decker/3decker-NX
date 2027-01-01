// DM_MAIN_HANDOFF_NOTIFY (hle_thread.c handoff_wait, 3DECKER-NX): a thread that woke a higher-priority thread of its core goes on as soon as that one blocks, sleeps, is paused or ends. The
// look every 50 us is stretched to 0.9 s here, so an end that is not told, or a notice lost between the look and the wait, shows as a wait of that length. "off" as argument: the 50 us
// sleeps of before, which must end the same handoffs; "look": the notice on with the shipped interval, for what is never told (host work).
static long look_ns = 900000000;
#define HANDOFF_LOOK_NS look_ns
#include "../hle_thread.c"
#include <assert.h>
pthread_key_t g_key18, g_keytls, g_keytlr, g_keygate;
_Alignas(4096) uint64_t dm_gate_top[1024];
const uint8_t dm_gate_stubs[16 * 1024];
void dm_thread_enter(uint64_t entry, uint64_t arg, uint64_t sp) { (void)sp; ((void (*)(uint64_t))entry)(arg); uint64_t r[31] = {0}; svc_thread(0x0A, r); abort(); }
static uint32_t svc(int num, uint64_t x0, uint64_t x1, uint64_t x2, uint64_t x3, uint64_t x4, uint64_t x5, uint64_t *out) {
    uint64_t r[100] = {x0, x1, x2, x3, x4, x5}; thr_svc_enter(r, 0); assert(svc_thread(num, r)); thr_svc_leave(); if (out) *out = r[1]; return (uint32_t)r[0];
}
static uint32_t start(void (*fn)(uint64_t), uint64_t arg, int prio, int core) {
    static uint8_t st[16][4096] __attribute__((aligned(16))); static _Atomic int n; uint64_t h = 0;
    assert(!svc(0x08, 0, (uint64_t)fn, arg, (uint64_t)(st[atomic_fetch_add(&n, 1) & 15] + 4096), (uint64_t)(int64_t)prio, (uint64_t)core, &h)); assert(!svc(0x09, h, 0, 0, 0, 0, 0, NULL)); return (uint32_t)h;
}
static void busy(int ms) { uint64_t end = now_ns() + (uint64_t)ms * 1000000; while (now_ns() < end) __asm__ volatile("" ::: "memory"); }

// ---- each way a peer leaves its core: it works for 30 ms first, which the thread that woke it must wait for ----
enum { BLOCKS, SLEEPS, ENDS, PAUSED, NATIVE, HOST, WAYS };
static const char *const NAME[WAYS] = {"blocks", "sleeps", "ends", "is paused", "waits in a host call", "does host work"};
static _Atomic int go, quit, done_work; static int32_t never;
static void peer(uint64_t way) {
    while (!atomic_load(&go)) svc(0x34, (uint64_t)&go, 2, 0, UINT64_MAX, 0, 0, NULL);
    busy(30); atomic_store(&done_work, 1);
    switch (way) {
    case BLOCKS: svc(0x34, (uint64_t)&never, 2, 0, 1500000000, 0, 0, NULL); break;
    case SLEEPS: svc(0x0B, 1500000000, 0, 0, 0, 0, 0, NULL); break;
    case ENDS: break;
    case NATIVE: dm_thread_native_wait(1); usleep(1500000); dm_thread_native_wait(0); break;
    case HOST: atomic_store(&dm_host_work, 1); usleep(1500000); atomic_store(&dm_host_work, 0); break;
    case PAUSED: while (!atomic_load(&quit)) { uint64_t r[100] = {0}; thr_svc_enter(r, 0); busy(1); thr_svc_leave(); } break;   // never blocks by itself
    }
}
static void pauser(uint64_t h) { while (!atomic_load(&done_work)) usleep(200); usleep(5000); assert(!svc(0x32, h, 1, 0, 0, 0, 0, NULL)); }
static int ways(int limit_ms) {
    int bad = 0;
    for (int w = 0; w < WAYS; w++) {
        if (w == HOST && look_ns > 50000 && g_handoff_notify) continue;   // not told: the look finds it
        atomic_store(&go, 0); atomic_store(&quit, 0); atomic_store(&done_work, 0);
        uint32_t h = start(peer, (uint64_t)w, 30, 1); usleep(60000);      // it waits now
        if (w == PAUSED) start(pauser, h, 50, 0);
        atomic_store(&go, 1); uint64_t t0 = now_ns();
        assert(!svc(0x35, (uint64_t)&go, 0, 0, 1, 0, 0, NULL));
        int ms = (int)((now_ns() - t0) / 1000000), early = !atomic_load(&done_work);
        if (early || ms > limit_ms) { bad = 1; printf("✗ a peer that %s: the waker went on after %d ms%s\n", NAME[w], ms, early ? ", before the peer was done" : ""); }
        atomic_store(&quit, 1); if (w == PAUSED) assert(!svc(0x32, h, 0, 0, 0, 0, 0, NULL));
    }
    return bad;
}
// ---- four pairs on three cores hand work over and back, all at once: none may miss the notice ----
enum { PAIRS = 4, ROUNDS = 400 };
static struct { _Atomic int32_t req, ack; } P[PAIRS]; static _Atomic int left; static _Atomic uint64_t longest;
static void worker(uint64_t i) {
    for (int32_t n = 0; n < ROUNDS; n++) { while (atomic_load(&P[i].req) == n) svc(0x34, (uint64_t)&P[i].req, 2, (uint64_t)n, UINT64_MAX, 0, 0, NULL); atomic_store(&P[i].ack, n + 1); }
}
static void asker(uint64_t i) {
    for (int32_t n = 0; n < ROUNDS; n++) {
        uint64_t t0 = now_ns(); atomic_store(&P[i].req, n + 1); svc(0x35, (uint64_t)&P[i].req, 0, 0, 1, 0, 0, NULL);
        while (atomic_load(&P[i].ack) != n + 1) usleep(50);   // (the worker may have been about to wait: then nobody was woken)
        uint64_t d = now_ns() - t0, m = atomic_load(&longest); while (d > m && !atomic_compare_exchange_weak(&longest, &m, d)) {}
    }
    atomic_fetch_sub(&left, 1);
}
int main(int argc, char **argv) {
    alarm(100); const char *mode = argc > 1 ? argv[1] : "";
    setenv("DM_NPDM_CORES", "0x7", 1); setenv("DM_NPDM_PRIO", "0xffffffff0000000", 1); setenv("DM_NPDM_MAIN", "45,1", 1); setenv("DM_MAIN_HANDOFF_NOTIFY", strcmp(mode, "off") ? "1" : "0", 1);
    if (*mode) look_ns = 50000;
    plat_slots_init(); guest_thread_init(); svc_thread_main_init();
    assert(g_handoff_notify == !!strcmp(mode, "off"));
    int bad = ways(450);
    atomic_store(&left, PAIRS);
    for (uint64_t i = 0; i < PAIRS; i++) { start(worker, i, 30, (int)(i % 3)); start(asker, i, 44, (int)(i % 3)); }
    while (atomic_load(&left)) usleep(1000);
    int ms = (int)(atomic_load(&longest) / 1000000); if (ms > 450) { bad = 1; printf("✗ a round of the pairs took %d ms\n", ms); }
    if (atomic_load(&g_handoff_waiters_a) || g_handoff_waiters) { bad = 1; puts("✗ a waiter left behind"); }
    printf("handoff wait%s%s: %d handoffs, longest round %d ms: %s\n", *mode ? " " : "", mode, (int)g_preempt_n, ms, bad ? "FAIL" : "ok");
    fflush(stdout); _exit(bad);
}
