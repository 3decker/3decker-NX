// 3DECKER-NX: the copy mode's list of copied ranges (vka_ivlist.h): the invalidation by binary search leaves the very list the whole walk leaves, over random adds and
// cuts, with the list small enough to fill; and no byte of a range cut away is still answered as copied
#include <stdio.h>
#include <stdlib.h>
#define VKIV_MAX 24
#include "../../gfx/vk_android_mali/vka_ivlist.h"

static uint64_t g_s = 0x243f6a8885a308d3ull;
static uint32_t rnd(uint32_t n) { g_s ^= g_s << 13; g_s ^= g_s >> 7; g_s ^= g_s << 17; return (uint32_t)(g_s >> 32) % n; }
#define CK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); exit(1); } } while (0)
static int same(const vkiv_list *a, const vkiv_list *b) {
    if (a->n != b->n || a->vp != b->vp || a->vp0 != b->vp0) return 0;
    for (int i = 0; i < a->n; i++) {
        const vkiv_t *x = &a->v[i], *y = &b->v[i];
        if (x->lo != y->lo || x->hi != y->hi || x->stamp != y->stamp || x->vgen != y->vgen || x->span != y->span || x->is_vpool != y->is_vpool) return 0;
    }
    return 1;
}
static void sane(const vkiv_list *t) {
    int vp = 0, vp0 = 0;
    CK(t->n >= 0 && t->n <= VKIV_MAX);
    for (int i = 0; i < t->n; i++) {
        CK(t->v[i].lo < t->v[i].hi); if (i) CK(t->v[i - 1].hi <= t->v[i].lo);
        if (t->v[i].is_vpool) { vp++; if (!t->v[i].stamp) vp0++; }
    }
    CK(vp == t->vp && vp0 == t->vp0);
}
int main(void) {
    static vkiv_list a, b; static int sp[3];
    long fast = 0, full = 0, atcap = 0;
    for (int round = 0; round < 3000; round++) {
        memset(&a, 0, sizeof a); b = a;
        int vpmode = round % 4, keep = round / 4 % 2; uint32_t space = round % 3 ? 400 : 4000;
        for (int k = 0; k < 400; k++) {
            uint64_t lo = 1 + rnd(space), hi = lo + 1 + rnd(round % 5 ? 12 : 60);
            if (rnd(3)) {
                uint8_t vp = vpmode && !rnd(vpmode == 1 ? 4 : 12); uint64_t st = vpmode == 3 && vp ? 1 + rnd(50) : rnd(4) ? 1 + rnd(50) : 0;
                const void *s = &sp[rnd(3)]; uint64_t g = rnd(9);
                int f = vkiv_add(&a, lo, hi, st, g, s, vp, round & 1); CK(f == vkiv_add(&b, lo, hi, st, g, s, vp, round & 1)); full += f;
            } else {
                fast += !(a.vp0 || (!keep && a.vp)); atcap += a.n == VKIV_MAX;
                vkiv_cut(&a, lo, hi, keep); vkiv_cut_all(&b, lo, hi, keep);
                for (int i = 0; i < a.n; i++) CK(a.v[i].hi <= lo || a.v[i].lo >= hi);
            }
            CK(same(&a, &b)); sane(&a);
        }
    }
    CK(fast > 100000 && full > 100 && atcap > 100);   // the paths meant were reached
    printf("t_android_mali_ivlist: ok (%ld fast cuts, %ld full lists, %ld cuts of a full list)\n", fast, full, atcap);
    return 0;
}
