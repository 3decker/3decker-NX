// 3DECKER-NX: DM_A32_LOCKS' table (a32/a32_locks.h): a lock that is never given back is named with its first caller, threads hammering a few mutexes keep the counts
// exact, and the first instructions the hooks do for the game's code are done as the processor does them
#include "../a32/a32_locks.h"
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
static int fails;
#define CHECK(c) do { if (!(c)) { fails++; printf("FAIL %d: %s\n", __LINE__, #c); } } while (0)
static uint32_t mem[256];
static uint32_t rd(uint32_t a) { return mem[a / 4]; }
static void wr(uint32_t a, uint32_t v) { mem[a / 4] = v; }
static lk_mutex *tab;
static void ev(uint32_t mu, uint32_t thr, char k, uint32_t lr) { lk_ev e = {.thr = thr, .kind = k, .stk = {lr}}; lk_note(lk_find(tab, mu, 1), &e); }
enum { THREADS = 6, MUS = 40 };
static pthread_mutex_t real[MUS]; static uint32_t count[THREADS][MUS]; static volatile int stop;
static void *storm(void *p) {
    uint32_t id = (uint32_t)(uintptr_t)p, r = id * 7919 + 1;
    while (!stop) for (int k = 0; k < 1000; k++) {
        r = r * 1103515245u + 12345; uint32_t i = (r >> 16) % MUS, at = 0x1000 + i * 0x20;
        pthread_mutex_lock(&real[i]); ev(at, id, 'L', id); if (r & 0x100) { ev(at, id, 'T', 9); ev(at, id, 'U', 9); count[id - 1][i]++; }
        ev(at, id, 'U', id); count[id - 1][i]++; pthread_mutex_unlock(&real[i]);
    }
    return 0;
}
int main(int argc, char **argv) {
    int secs = argc > 1 ? atoi(argv[1]) : 1;
    tab = calloc(LK_SLOTS, sizeof *tab);
    for (int i = 0; i < 30; i++) { ev(0x500, 0x1001, 'L', 0xA0 + (uint32_t)i); ev(0x500, 0x1001, 'U', 1); }
    ev(0x500, 0x1001, 'L', 0xBAD); for (int i = 0; i < 40; i++) { ev(0x500, 0x1001, 'L', 2); ev(0x500, 0x1001, 'U', 2); }
    ev(0x500, 0x1005, 'A', 3); ev(0x500, 0x1005, 't', 3);
    lk_mutex *m = lk_find(tab, 0x500, 0);
    CHECK(m && m->th[0].thr == 0x1001 && m->th[0].held == 1 && m->th[0].outer.stk[0] == 0xBAD && m->th[0].locks == 71 && m->th[0].unlocks == 70 && !m->th[1].thr);
    for (uint32_t t = 1; t < 20; t++) { ev(0x500, t, 'L', t); ev(0x500, t, 'U', t); }
    CHECK(m->th[0].thr == 0x1001 && m->th[0].outer.stk[0] == 0xBAD && m->lost_thr == 14);   // the holder is kept
    CHECK(!lk_find(tab, 0x504, 0)); int full = 0; for (uint32_t a = 0x100000; a < 0x100000 + 0x20 * 4000; a += 0x20) full += !lk_find(tab, a, 1); CHECK(full > 0);
    memset(tab, 0, LK_SLOTS * sizeof *tab);
    for (int i = 0; i < MUS; i++) pthread_mutex_init(&real[i], 0);
    pthread_t th[THREADS]; for (uintptr_t i = 0; i < THREADS; i++) pthread_create(&th[i], 0, storm, (void *)(i + 1));
    struct timespec ts = {secs, 0}; nanosleep(&ts, 0); stop = 1; for (int i = 0; i < THREADS; i++) pthread_join(th[i], 0);
    uint64_t all = 0;
    for (int i = 0; i < MUS; i++) { m = lk_find(tab, 0x1000 + (uint32_t)i * 0x20, 0); if (!m) { CHECK(m); continue; }
        for (int k = 0; k < LK_THR; k++) if (m->th[k].thr) { CHECK(!m->th[k].held && m->th[k].locks == m->th[k].unlocks && m->th[k].locks == count[m->th[k].thr - 1][i]); all += m->th[k].locks; } }
    uint32_t r[15]; for (int i = 0; i < 15; i++) r[i] = 0x100u + (uint32_t)i;
    r[13] = 0x80; CHECK(lk_first(0xE92D4070, r, rd, wr) && r[13] == 0x70 && rd(0x70) == 0x104 && rd(0x74) == 0x105 && rd(0x78) == 0x106 && rd(0x7C) == 0x10E);   // push {r4-r6, lr}
    CHECK(lk_first(0xE52DE008, r, rd, wr) && r[13] == 0x68 && rd(0x68) == 0x10E);   // str lr, [sp, #-8]!
    r[0] = 0x68; CHECK(lk_first(0xE5901008, r, rd, wr) && r[1] == 0x104);   // ldr r1, [r0, #8]
    CHECK(lk_first(0xE1A04000, r, rd, wr) && r[4] == 0x68); CHECK(lk_first(0xE3A02005, r, rd, wr) && r[2] == 5);
    static const uint32_t w[] = {0xE92D4070, 0xE52DE008, 0xE5901008, 0xE1A04000, 0xE3A02005, 0xE92DA000, 0xE59F0010, 0xE5B01008, 0xE1A0F00E, 0x01A04000, 0xE12FFF1E, 0xEB000000};
    for (unsigned i = 0; i < sizeof w / 4; i++) { uint32_t q[15]; for (int k = 0; k < 15; k++) q[k] = 0x80; CHECK(lk_first(w[i], q, rd, wr) == lk_first_known(w[i]) && lk_first_known(w[i]) == (i < 5)); }
    printf("t_a32_locks: %s (%d failed, %llu locks in the storm)\n", fails ? "FAILED" : "OK", fails, (unsigned long long)all);
    return fails != 0;
}
