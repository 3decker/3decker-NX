// 3DECKER-NX: vka_subcost.h: a dear driver is found after a few submits and stays found when the submits get fewer; a cheap one with a stall now and then never is
#include <stdio.h>
#include <stdlib.h>
#include "../../gfx/vk_android_mali/vka_subcost.h"
#define CK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); exit(1); } } while (0)
enum { MS = 1000000 };
static int run(vksc_mean *m, uint64_t ns, int n, uint64_t lim, int was) { for (int i = 0; i < n; i++) { vksc_add(m, ns, lim); was = vksc_dear(m->mean_ns, m->n, lim, was); } return was; }
int main(void) {
    uint64_t L = 3 * MS;
    { vksc_mean m = {0}; CK(!run(&m, 34 * MS, VKSC_LOOK - 1, L, 0)); CK(run(&m, 34 * MS, 1, L, 0)); CK(run(&m, 34 * MS, 1000, L, 1)); }   // a Mali-G77's 34.5 ms a submit
    { vksc_mean m = {0}; CK(run(&m, 77 * MS / 10, 200, L, 0)); CK(!run(&m, MS / 2, 200, L, 1)); CK(m.mean_ns < (uint64_t)MS); }   // cheap again: in parts again
    { vksc_mean m = {0}; int d = 0; for (int i = 0; i < 100000; i++) { d = run(&m, i % 40 ? MS / 2 : 400 * MS, 1, L, d); CK(!d); } }   // one 400 ms stall in 40 submits
    { vksc_mean m = {0}; int d = run(&m, 4 * MS, 100, L, 0), turns = 0; CK(d);   // around the limit: no back and forth
      for (int i = 0; i < 10000; i++) { int e = run(&m, i & 1 ? 2 * MS : 4 * MS, 1, L, d); turns += e != d; d = e; } CK(!turns); }
    { vksc_mean m = {0}; CK(!run(&m, 34 * MS, 100, 0, 1)); }   // off
    { vksc_mean m = {0}; CK(run(&m, UINT64_MAX / 2, 100, L, 0) && m.mean_ns <= 4 * L); }
    printf("t_android_mali_subcost: ok\n");
    return 0;
}
