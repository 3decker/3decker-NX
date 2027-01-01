// 3DECKER-NX: the lines about a picture that stopped (hle_thread.c stopped_report): what they must say of the four stops the reports show and the earlier lines left open. hle_thread.c is
// compiled for arm64 (dm/tools/tests/test_stopped_picture.py runs it, with qemu elsewhere); the threads are records of the test's own, the module "main" is a range of addresses, and a thread's registers are the test's.
#define _GNU_SOURCE
#include "../dm.h"
#include <assert.h>
#include <sched.h>
#include <signal.h>
#include <stdatomic.h>
#include <stdio.h>
#include <string.h>
#include <time.h>
#include <ucontext.h>
#include <unistd.h>
#undef dm_slot_get
#define dm_slot_get(s) ((void *)0)

static uint64_t clk = 1000000000ull;   // the test's clock (ns)
static int g_locked_sleeps; static void (*g_in_sleep)(void); static int test_free_lock(void);   // sleeps with the thread lock held
static int test_usleep(unsigned us) { g_locked_sleeps += !test_free_lock(); if (g_in_sleep && us < 1000000) g_in_sleep(); clk += (uint64_t)us * 1000; return 0; }
static uint64_t test_now_ns(void) { return clk; }
#define now_ns test_now_ns
#define usleep test_usleep
#include "../hle_thread.c"
#undef now_ns
#undef usleep
static int test_free_lock(void) { if (pthread_mutex_trylock(&G)) return 0; pthread_mutex_unlock(&G); return 1; }

// ---- the host services hle_thread.c takes from other files ----
struct dm_flags g_flag;
uint64_t g_t0_ns;
void crash_thread_init(void) {}
void guest_thread_init(void) {}
void guest_thread_set_id(uint64_t id) { (void)id; }
void guest_gate_stack(int own_stack) { (void)own_stack; }
void gate_obs_set(int id, void (*fn)(uint64_t *regs, int param)) { (void)id; (void)fn; }   // hle.c's: hle_thread.c's OBS_GUEST_LOCK attaches with it at load (no observation gate runs here)
void *guest_sym(const char *name) { (void)name; return NULL; }
uint64_t guest_ns(void) { return clk; }
int dm_detclock_enabled(void) { return 0; }
void dm_thread_enter(uint64_t entry, uint64_t arg, uint64_t sp) { (void)entry; (void)arg; (void)sp; abort(); }
__thread _Atomic int dm_host_work;
pthread_key_t g_key18;
int plat_mem_read(uint64_t addr, void *out, size_t len) { if (addr < 4096) return -1; memcpy(out, (void *)(uintptr_t)addr, len); return 0; }
plat_thread_t plat_thread_of(pthread_t t) { (void)t; return 0; }
plat_thread_t plat_thread_self(void) { return 0; }
void plat_thread_set_name(const char *name) { (void)name; }
static int g_stopped, g_no_stop; static plat_regs_t g_regs;
int plat_thread_suspend(plat_thread_t t) { (void)t; if (g_no_stop) return -1; g_stopped++; return 0; }
int plat_thread_get_regs(plat_thread_t t, plat_regs_t *r) { (void)t; assert(g_stopped == 1); *r = g_regs; return 0; }
void plat_thread_resume(plat_thread_t t) { (void)t; g_stopped--; }
int plat_thread_run_state(plat_thread_t t) { (void)t; return -1; }
static int64_t g_load[16], g_before[16];   // us a second of the threads 1..15, and what each had used before
int64_t plat_thread_cpu_us(plat_thread_t t) { return (int64_t)(clk / 1000000000ull) * g_load[(int)t & 15] + g_before[(int)t & 15]; }
int plat_threads(plat_thread_t **list, unsigned *n) { (void)list; (void)n; return -1; }
void plat_threads_release(plat_thread_t *list, unsigned n) { (void)list; (void)n; }
int plat_qos_set_self(plat_qos_t q) { (void)q; return 0; }
plat_qos_t plat_qos_of(pthread_t t) { (void)t; return PLAT_QOS_USER_INITIATED; }
void *plat_qos_override_start(pthread_t t, plat_qos_t q) { (void)t; (void)q; return NULL; }
void plat_qos_override_end(void *o) { (void)o; }
size_t plat_page_size(void) { return 4096; }
static module_t g_main = {.name = "main", .base = (void *)0x7000000000ull, .text_end = 0x1000000};
module_t *module_of(const void *p) { uint64_t a = (uint64_t)(uintptr_t)p, b = (uint64_t)(uintptr_t)g_main.base; return a >= b && a < b + 0x2000000 ? &g_main : NULL; }


void *guest_thread_own_tls(void) { return NULL; }
plat_slots_t *plat_slots_own(void) { static plat_slots_t s; return &s; }
void dm_gate_finish(uint64_t *f) { (void)f; abort(); }
dm_game_profile_t g_profile;
__thread int guest_tls_want; int guest_tls_slot_of(const void *p) { (void)p; return -1; }

// ---- the test ----
#define MAIN(o) (0x7000000000ull + (o))
static thr_t *thread(uint32_t h, int cpu, int64_t load) {
    thr_t *t = calloc(1, sizeof *t); t->started = t->entered = 1; t->handle = h; t->id = h + 0x5000; t->mport = (plat_thread_t)cpu; g_load[cpu] = load; g_h[h - 0x1000].type = O_THREAD; g_h[h - 0x1000].obj = t; g_h[h - 0x1000].number = h;
    pthread_mutex_lock(&G); t->all = g_all; g_all = t; pthread_mutex_unlock(&G); return t;
}
static char b[STOPPED_THREADS][STOPPED_LINE]; static int n;
static const char *line(const char *thread) { for (int i = 0; i < n; i++) if (!strncmp(b[i], thread, strlen(thread))) return b[i]; return ""; }
#define HAS(th, what) do { if (!strstr(line(th), what)) { printf("FAIL %d: '%s' not in '%s'\n", __LINE__, what, line(th)); bad = 1; } } while (0)
static thr_t *g_leaver;
static void leave(void) {   // the thread looked at ends and its handle is closed, between two looks (thread_exit's own steps)
    if (!g_leaver) return;
    pthread_mutex_lock(&G); thr_t *t = g_leaver; g_leaver = NULL; t->exited = t->closed = 1; if (!t->pins) thr_free(t); pthread_mutex_unlock(&G);
}
static thr_t *g_waiter;
static void begin_wait(void) { if (g_waiter) { g_waiter->wkind = 2; g_waiter->w_t0 = clk + 1000; g_waiter = NULL; } }
int main(void) {
    int bad = 0; alarm(20);
    static uint64_t frame[160], frame2[160], regs[104], regs2[104]; static uint32_t mutex;
    frame[1] = MAIN(0x14329cc); frame[1] -= 0x1000000; frame[4] = 5; frame[9] = MAIN(0x354fe0); regs[99] = (uint64_t)(uintptr_t)frame;
    frame2[3] = MAIN(0x2690dc); regs2[99] = (uint64_t)(uintptr_t)frame2;
    thr_t *m = thread(0x1001, 1, 145000), *r = thread(0x1011, 2, 0), *w = thread(0x1012, 3, 9000), *idle = thread(0x1013, 4, 0);
    clk = 100000000000ull;

    // Crysis: the main thread yields for ever, and the render thread waits for a mutex the main thread holds
    m->last_svc = 0x0b; atomic_store(&m->svc_regs, regs);
    mutex = 0x1001 | WAITERS_BIT; r->wkind = 1; r->waddr = (uint64_t)(uintptr_t)&mutex; r->w_t0 = clk - 33000000000ull; r->w_ns = -1; atomic_store(&r->svc_regs, regs2);
    idle->wkind = 3; idle->w_t0 = 1;
    n = stopped_report(b, STOPPED_THREADS);
    for (int i = 0; i < n; i++) puts(b[i]);
    HAS("0x1001", "in svc 0xb"); HAS("0x1001", "stack: main+0x4329cc main+0x354fe0");
    HAS("0x1011", "in a mutex for 34.0 s, held by 0x1001 '"); HAS("0x1011", "stack: main+0x2690dc");
    HAS("0x1012", "runs at");
    if (n != 3) { printf("FAIL: %d lines, a thread that does nothing is not one of them\n", n); bad = 1; }

    // its holder is not the main thread: it has a line too; and a word that names nobody says so
    mutex = 0x1013 | WAITERS_BIT; n = stopped_report(b, STOPPED_THREADS); HAS("0x1011", "held by 0x1013 '"); HAS("0x1013", "in an address for ");
    mutex = 0x1777 | WAITERS_BIT; n = stopped_report(b, STOPPED_THREADS); HAS("0x1011", "its word 0x40001777 names no live thread");
    r->wkind = 0; g_load[2] = 0;

    // Dying Light: the main thread runs with no system call, at one address; and a write that faults for ever looks the same
    atomic_store(&m->svc_regs, NULL); g_load[1] = 995000; g_regs.pc = MAIN(0x91188); g_regs.lr = MAIN(0x260d24); g_regs.sp = (uint64_t)(uintptr_t)frame;
    n = stopped_report(b, STOPPED_THREADS);
    for (int i = 0; i < n; i++) puts(b[i]);
    HAS("0x1001", "runs at main+0x91188 (from main+0x260d24), main+0x91188, main+0x91188; stack: main+0x4329cc main+0x354fe0");
    g_no_stop = 1; n = stopped_report(b, STOPPED_THREADS); HAS("0x1001", "not read"); g_no_stop = 0;
    if (g_stopped) { puts("FAIL: a thread left stopped"); bad = 1; }

    // Wolfenstein II: the main thread waits for the game's first thread to end, and that one and its workers wait too; only the sound goes on
    memset(g_load, 0, sizeof g_load); g_load[3] = 40000; atomic_store(&m->svc_regs, regs); m->wkind = 4; m->w_t0 = 1; m->w_ns = -1;
    thr_t *game = thread(0x1002, 5, 0), *job = thread(0x1004, 6, 0); g_before[5] = 55500000; g_before[6] = 33600000; g_before[4] = 10000;
    game->wkind = job->wkind = 2; game->w_t0 = job->w_t0 = clk - 20000000000ull; game->w_ns = job->w_ns = -1; atomic_store(&game->svc_regs, regs2); atomic_store(&job->svc_regs, regs);
    n = stopped_report(b, STOPPED_THREADS);
    for (int i = 0; i < n; i++) puts(b[i]);
    HAS("0x1002", "in a condition variable for 21.0 s; stack: main+0x2690dc"); HAS("0x1004", "in a condition variable for 21.0 s"); HAS("0x1012", "runs at"); HAS("0x1001", "in a sync object");
    if (n != 4) { printf("FAIL: %d lines\n", n); bad = 1; }

    // A thread that ends while it is looked at: no lock is held in the sleeps, its record is not freed under the report, and is gone after it
    atomic_store(&game->svc_regs, NULL); game->wkind = 0; g_leaver = game; g_in_sleep = leave;
    n = stopped_report(b, STOPPED_THREADS); g_in_sleep = NULL; puts(line("0x1002")); HAS("0x1002", ", ended");
    for (thr_t *t = g_all; t; t = t->all) if (t == game) { puts("FAIL: not freed"); bad = 1; }
    g_h[2].type = O_FREE; g_h[2].obj = NULL;
    // and one that starts to wait meanwhile has waited no time (not 2^64 ns)
    g_waiter = job; job->wkind = 0; atomic_store(&job->svc_regs, NULL); g_load[1] = 0; m->wkind = 0; atomic_store(&m->svc_regs, NULL); g_in_sleep = begin_wait;
    n = stopped_report(b, STOPPED_THREADS); g_in_sleep = NULL; puts(line("0x1004")); HAS("0x1004", "in a condition variable for 0.0 s");
    if (g_locked_sleeps) { printf("FAIL: %d sleeps with the thread lock held\n", g_locked_sleeps); bad = 1; }

    // Long names and a deep stack stay in the line
    for (int i = 0; i < 160; i++) frame[i] = MAIN(0xabcdef);
    n = stopped_report(b, STOPPED_THREADS); if (strlen(line("0x1001")) >= STOPPED_LINE) bad = 1;

    // When: 20 s into a stop, once more 30 s later, over again after a picture, four times a run
    int stage = 0, said = 0, at[8], k = 0;
    for (int stop = 0; stop < 3; stop++) for (int s = 0; s < 200; s += 2) if (stopped_due((uint64_t)s * 1000000000ull, &stage, &said)) at[k++] = s;
    if (k != 4 || at[0] != 20 || at[1] != 50 || at[2] != 20 || at[3] != 50) { printf("FAIL: %d reports, %d %d\n", k, at[0], at[1]); bad = 1; }
    puts(bad ? "t_stopped: FAILED" : "t_stopped: all passed"); (void)w; return bad;
}
