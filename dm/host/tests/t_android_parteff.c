// t_android_parteff: the effects a part of a submission takes with it, the parts' queue, and which GPU writes count as landed (dm/gfx/vk_android/vka_parteff.h,
// DM_VK_PART_EFFECTS). The selection keeps the game's order: it stops at the first effect that has to wait for the whole submission. The queue: a replay thread hands out
// 100,000 parts, some with a submission end that waits for them, while the parts' thread runs them; each runs once, in order, and before the end that waits for it. Then whole
// submissions as completion_main runs them, one fence a step and many: no effect before those of an earlier submission, none before its fence, and no thread asleep for ever
// (the alarm fails the test). After igawa6/peanuts-native pull requests 3758 and 4101 (GPL-3.0-or-later)
#include "../../gfx/vk_android/vka_parteff.h"
#include <assert.h>
#include <sched.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

typedef struct { int kind; uint32_t mode, v, type; uint64_t addr, q0, q1; } op;   // laid out as vka_exec.c's pop
static int take(const int *k, int n, int ev) {
    op o[16] = {{0}}; assert(n <= 16);
    for (int i = 0; i < n; i++) o[i].kind = k[i];
    return vka_parteff_take(&o[0].kind, sizeof o[0], n, ev);
}
// What is left of a list after a part, and what the part took (0: nothing), as vka_exec.c pe_part does it. A letter an effect: T timestamp, C another counter's report
static const char *part(const char *in, char *took, int ev) {
    static char left[64]; static const char K[] = "?ETSMRQA"; op o[32] = {{0}}; int n = (int)strlen(in); assert(n < 32);
    for (int i = 0; i < n; i++) { o[i].kind = in[i] == 'C' ? 2 : (int)(strchr(K, in[i]) - K); o[i].type = in[i] == 'T' ? 7 + (uint32_t)(i & 1) : 3; o[i].addr = (uint64_t)i; }
    int s = vka_parteff_skip(&o[0].kind, &o[0].type, sizeof o[0], n, 7, 8), k = s < n ? vka_parteff_take(&o[s].kind, sizeof o[0], n - s, ev) : 0;
    for (int i = 0; i < k; i++) { took[i] = in[s + i]; assert(o[s + i].addr == (uint64_t)(s + i)); }
    took[k] = 0;
    if (k) { op m = {.kind = 7, .addr = 99}; n = vka_parteff_splice(o, sizeof o[0], n, s, k, &m); assert(o[s].addr == 99); }
    uint64_t last = 0; for (int i = 0; i < n; i++) { left[i] = o[i].kind == 2 && o[i].type == 3 ? 'C' : K[o[i].kind]; if (o[i].addr != 99) { assert(!i || o[i].addr >= last); last = o[i].addr; } }
    left[n] = 0; return left;
}
#define PARTX(ev, in, took_, left_) do { char t_[32]; const char *l_ = part(in, t_, ev); assert(!strcmp(t_, took_) && !strcmp(l_, left_)); } while (0)
#define PART(in, took_, left_) PARTX(VKA_PE_EV_REPORT, in, took_, left_)
#define TAKEX(ev, ...) take((const int[]){__VA_ARGS__}, (int)(sizeof((const int[]){__VA_ARGS__}) / sizeof(int)), ev)
#define TAKE(...) TAKEX(VKA_PE_EV_REPORT, __VA_ARGS__)

static vka_parteff_ring Q = VKA_PE_RING_INIT;
enum { N = 100000 };
static uint64_t ran;   // the parts' thread's; read by the main thread only after vka_parteff_wait
static uint64_t all_done(void) { return UINT64_MAX; }
static void *parts(void *arg) {
    (void)arg;
    for (;;) {
        vka_parteff_rec e = vka_parteff_next(&Q);
        assert(e.seq == ran + 1 && e.n == (int)(e.seq % 1000) && e.after == e.seq / 3);   // in order, none lost, none twice, its own record
        vka_parteff_behind(&Q, &e, all_done); assert(Q.gpu == e.seq);
        ran = e.seq; vka_parteff_finish(&Q, e.seq);
        if (e.seq == N) return NULL;
        if (e.seq % 11 == 0) for (volatile int k = 0; k < 500; k++) {}
    }
}

// Submissions of up to three parts with effects. `land` is what the game would see: every effect's place in the game's order. The completion thread's step covers `batch` fences
// (1: a fence at a time; more: after a hang, DM_VK_DONE_LAST), published only at its end as completion_main does (vka_dev.c)
enum { SUBS = 2000 };
static vka_parteff_ring Q2; static uint64_t f_done, land, expect_part[SUBS * 3 + 8]; static uint64_t f_doneget(void) { return __atomic_load_n(&f_done, __ATOMIC_ACQUIRE); }
static pthread_mutex_t f_mu = PTHREAD_MUTEX_INITIALIZER; static uint64_t f_after;   // the fence the parts' thread asked to be woken for (vka_after)
static void effect(uint64_t place) { assert(__atomic_load_n(&land, __ATOMIC_ACQUIRE) == place); __atomic_store_n(&land, place + 1, __ATOMIC_RELEASE); }
static void after(const vka_parteff_rec *e) { pthread_mutex_lock(&f_mu); int now = f_doneget() >= e->after; if (!now) f_after = e->after; pthread_mutex_unlock(&f_mu); if (now) vka_parteff_kick(&Q2); }
static void publish(uint64_t f) {
    pthread_mutex_lock(&f_mu); __atomic_store_n(&f_done, f, __ATOMIC_RELEASE);
    int run = f_after && f_after <= f; if (run) f_after = 0;
    pthread_mutex_unlock(&f_mu); if (run) vka_parteff_kick(&Q2);
}
static void *parts2(void *arg) {
    uint64_t total = *(uint64_t *)arg;
    for (;;) {
        vka_parteff_rec e = vka_parteff_next(&Q2);
        if (f_doneget() < e.after) after(&e);
        vka_parteff_behind(&Q2, &e, f_doneget);
        effect(expect_part[e.seq]);
        vka_parteff_finish(&Q2, e.seq);
        if (e.seq == total) return NULL;
    }
}
static void steps(uint64_t batch) {
    static uint64_t own[SUBS + 1], last[SUBS + 1], np[SUBS + 1]; uint64_t total = 0, place = 0;
    memset(&Q2, 0, sizeof Q2); pthread_mutex_init(&Q2.mu, NULL); pthread_cond_init(&Q2.cv, NULL); f_done = 0; land = 0; f_after = 0;
    for (uint64_t f = 1; f <= SUBS; f++) { np[f] = (f * 7 + batch) % 4; for (uint64_t k = 0; k < np[f]; k++) expect_part[++total] = place++; last[f] = np[f] ? total : 0; own[f] = place++; }
    pthread_t t; assert(!pthread_create(&t, NULL, parts2, &total));
    uint64_t sent = 0;
    for (uint64_t done = 0; done < SUBS;) {
        uint64_t v = done + batch < SUBS ? done + batch : SUBS;
        for (; sent < v; sent++) for (uint64_t k = 0; k < np[sent + 1]; k++) {   // the replay is ahead of the GPU by the whole step
            uint64_t s = vka_parteff_number(&Q2); assert(s); vka_parteff_push(&Q2, (vka_parteff_rec){s, sent, NULL, NULL, 0}); }
        for (uint64_t f = done + 1; f <= v; f++) { if (last[f]) vka_parteff_wait(&Q2, last[f]); effect(own[f]); }
        publish(v); done = v;
    }
    pthread_join(t, NULL); assert(land == place && f_done == SUBS);
}
static void too_long(int sig) { (void)sig; static const char m[] = "t_android_parteff: a thread did not wake up\n"; (void)!write(2, m, sizeof m - 1); _exit(1); }

int main(void) {
    assert(vka_parteff_take(NULL, sizeof(op), 0, VKA_PE_EV_ALL) == 0);
    assert(TAKE(5, 5, 1, 5, 5, 1) == 6);      // Unreal Engine 3's queries: report, report, event
    assert(TAKE(5, 5, 1, 2, 5, 1) == 3);      // a timestamp report ends the run: what comes after it in the game's order stays after it
    assert(TAKE(1, 5, 1) == 0);               // an event on its own waits for the submission, and so does everything behind it
    assert(TAKE(5, 1, 1) == 3);               // two events after one report
    assert(TAKE(6, 1) == 1);                  // queries given back are no report
    assert(TAKE(3) == 0 && TAKE(4, 5) == 0 && TAKE(2) == 0);
    assert(TAKE(7) == 0 && TAKE(7, 1) == 0);  // an earlier part's marker alone is nothing to take
    assert(TAKE(7, 5, 1) == 3);               // and goes with the next effects
    assert(TAKE(5, 7, 1) == 2);
    PART("TRRERRE", "RRERRE", "TA");          // BioShock Infinite: the frame's timestamp first, then its queries
    PART("TARRE", "ARRE", "TA");              // the next part of the same submission: the first one's marker goes with it
    PART("TARRETSR", "ARRE", "TATSR");        // what stands behind them stays, in order
    PART("TTRE", "RE", "TTA");
    PART("RRE", "RRE", "A");
    PART("T", "", "T"); PART("TA", "", "TA"); PART("TS", "", "TS"); PART("", "", "");
    PART("TERRE", "", "TERRE");               // an event right behind the timestamp says that it is written: nothing passes them
    PART("CRRE", "", "CRRE");                 // only timestamps are passed
    PART("TATRRE", "", "TATRRE");
    // DM_VK_PART_EFFECTS=2: an event on its own goes with its part, and what follows it, in order, never past a timestamp in between
    assert(TAKEX(VKA_PE_EV_ALL, 1) == 1 && TAKEX(VKA_PE_EV_ALL, 1, 5, 5, 1) == 4 && TAKEX(VKA_PE_EV_ALL, 1, 2, 1, 5) == 1 && TAKEX(VKA_PE_EV_ALL, 5, 5, 1, 2, 1) == 3);
    assert(TAKEX(VKA_PE_EV_ALL, 7, 1, 3, 1) == 2 && TAKEX(VKA_PE_EV_ALL, 2, 1) == 0 && TAKEX(VKA_PE_EV_ALL, 3) == 0 && TAKEX(VKA_PE_EV_ALL, 7) == 0);
    PARTX(VKA_PE_EV_ALL, "TETEE", "E", "TATEE");   // XCOM 2: the frame's timestamp, then its event
    // A texture's copy into its storage waits for the submission's end: the reports go, no event does, and nothing behind it
    PARTX(VKA_PE_EV_NONE, "TRRERRE", "RR", "TAERRE");
    PARTX(VKA_PE_EV_NONE, "TAERRE", "", "TAERRE");
    PARTX(VKA_PE_EV_NONE, "ERR", "", "ERR");

    // Landed writes: by the submission's fence, or by the part that was done when the submission being recorded began
    assert(vka_parteff_landed(5, 5, 0, 9) && !vka_parteff_landed(6, 5, 0, 9));
    assert(!vka_parteff_landed(0, 5, 0, 9));   // recorded in the open part: no number matches it
    assert(vka_parteff_landed(6, 5, 9, 9) && vka_parteff_landed(0, 5, 3, 9));   // its submission still runs, its part is done: the game may have written the memory since
    assert(!vka_parteff_landed(6, 5, 10, 9) && !vka_parteff_landed(0, 5, 10, 9));

    signal(SIGALRM, too_long); alarm(120);
    pthread_t t; assert(!pthread_create(&t, NULL, parts, NULL));
    long full = 0, waits = 0;
    for (uint64_t i = 1; i <= N; i++) {
        uint64_t s;
        while (!(s = vka_parteff_number(&Q))) { full++; sched_yield(); }   // (the replay keeps the effects with the submission instead)
        assert(s == i);
        vka_parteff_push(&Q, (vka_parteff_rec){s, s / 3, NULL, NULL, (int)(s % 1000)});
        if (i % 7 == 0) { vka_parteff_wait(&Q, s); assert(ran >= s); waits++; }
    }
    vka_parteff_wait(&Q, N); pthread_join(t, NULL);
    assert(ran == N && Q.done == N);
    for (int k = 0; k < 20; k++) { steps(1); steps(2); steps(7); steps(80); }
    alarm(0);
    printf("t_android_parteff: the selection, the landed writes, %d parts in order (%ld waits, queue full %ld times) and %d submissions a run: all passed\n", N, waits, full, SUBS);
    return 0;
}
