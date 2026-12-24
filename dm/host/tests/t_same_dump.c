// 3DECKER-NX: DM_SAME_DUMP's decision (same_dump.h): a black start at 7 draws a frame is dumped twice, a game that moves on, loads without presents or is paused is not
#include "../same_dump.h"
#include <stdio.h>
static int fails;
#define CHECK(c, m) do { if (!(c)) { fails++; printf("FAIL %d: %s\n", __LINE__, m); } } while (0)
typedef struct { same_dump s; uint64_t t, f, d; int dumps; uint64_t at[8]; } sim;
// ms of game at 30 fps with the draws a frame draw(f) gives, looked at every 250 ms as the watchdog does
static void run(sim *m, int ms, int fps, int draws, int wobble) {
    double per; uint64_t dur;
    for (int t = 0; t < ms; t += 250) {
        for (int k = 0; k < fps / 4; k++) { m->f++; m->d += (uint64_t)(draws + (wobble ? (int)(m->f * 7 % (unsigned)wobble) : 0)); }
        m->t += 250000000ull;
        if (same_dump_step(&m->s, m->t, m->f, m->d, 4000000000ull, &per, &dur) && m->dumps < 8) m->at[m->dumps++] = m->t;
    }
}
int main(void) {
    { sim m = {.t = 1}; run(&m, 30000, 32, 7, 0); CHECK(m.dumps == 2, "the black start: two dumps");
      CHECK(m.at[0] >= 4000000000ull && m.at[0] <= 5500000000ull, "the first after 4 s"); CHECK(m.at[1] - m.at[0] >= 5000000000ull && m.at[1] - m.at[0] <= 6000000000ull, "the second 5 s later"); }
    { sim m = {.t = 1}; for (int i = 0; i < 20; i++) run(&m, 2000, 32, 100 + 5 * i, 0); CHECK(!m.dumps, "a picture that changes every 2 s"); }
    { sim m = {.t = 1}; run(&m, 20000, 0, 0, 0); CHECK(!m.dumps, "no presents: DM_STALL_DUMP's case"); }
    { sim m = {.t = 1}; run(&m, 20000, 32, 0, 0); CHECK(!m.dumps, "nothing drawn yet"); }
    { sim m = {.t = 1}; run(&m, 3000, 32, 7, 0); run(&m, 3000, 0, 0, 0); run(&m, 3000, 32, 7, 0); CHECK(!m.dumps, "a break in the presents starts the count again"); }
    { sim m = {.t = 1}; for (int i = 0; i < 9; i++) { run(&m, 12000, 32, 7 + i, 0); } CHECK(m.dumps == SD_MAX, "at most SD_MAX dumps"); }
    { sim m = {.t = 1}; run(&m, 3000, 32, 7, 0); m.f = 0; m.d = 0; run(&m, 3000, 32, 7, 0); CHECK(!m.dumps, "counters that start over"); }
    printf(fails ? "t_same_dump: %d FAILED\n" : "t_same_dump: OK\n", fails);
    return fails != 0;
}
