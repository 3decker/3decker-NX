// A window over an NVN virtual pool (vka_vwin.h): random maps of a virtual range onto a few memories, at 4 KiB and 64 KiB. Every byte the plan does not list as left out must be
// bound to the memory the page table names, binds never overlap, and going from one map to the next the unbinds and binds touch no byte twice and end in the new plan
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../../gfx/vk_android/vka_vwin.h"
static int fails;
#define CHECK(c, ...) do { if (!(c)) { if (fails++ < 20) { printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } } while (0)
enum { PAGES = 512, MEMS = 5, MEMP = 200 };
typedef struct { int m; uint32_t pg; } ent;   // page → memory m (0 none, -1 mapped without memory), its page
static ent T[PAGES], S[PAGES];   // T: the page table; S: what the sparse buffer holds
static int build(vkw_run *r) {
    int n = 0;
    for (int i = 0; i < PAGES; i++) if (T[i].m) {
        uint64_t id = T[i].m > 0 ? (uint64_t)T[i].m : 0;
        if (n && r[n - 1].id == id && r[n - 1].v + r[n - 1].n == (uint64_t)i * 4096 && (!id || r[n - 1].moff + r[n - 1].n == (uint64_t)T[i].pg * 4096) && rand() % 4) { r[n - 1].n += 4096; continue; }
        r[n++] = (vkw_run){(uint64_t)i * 4096, 4096, id, id, (uint64_t)T[i].pg * 4096, (uint64_t)MEMP * 4096};
    }
    return n;
}
int main(void) {
    static vkw_run r[PAGES]; static vkw_piece old[PAGES], nw[PAGES]; int no = 0; long shown = 0, left = 0;
    for (int round = 0; round < 20000; round++) {
        uint64_t g = round < 10000 ? 4096 : 65536; int gp = (int)(g / 4096);
        if (round == 10000) { memset(S, 0, sizeof S); memset(T, 0, sizeof T); no = 0; }
        for (int k = rand() % 6; k >= 0; k--) {   // a mapping request
            int n = 1 + rand() % 60, at = rand() % PAGES, m = rand() % (MEMS + 2) - 1, pg = rand() % MEMP;
            if (rand() % 2) { at &= ~15; pg &= ~15; n = (n + 15) & ~15; }
            for (int i = 0; i < n && at + i < PAGES; i++) T[at + i] = m > 0 && pg + i >= MEMP ? (ent){0, 0} : (ent){m, m > 0 ? (uint32_t)(pg + i) : 0};
        }
        vkw_bad bad; int nr = build(r), nn = vkw_plan(r, nr, g, nw, PAGES, &bad);
        for (int i = 0; i < nn; i++) {
            CHECK(!(nw[i].v % g) && !(nw[i].n % g) && !(nw[i].moff % g) && nw[i].n && nw[i].moff + nw[i].n <= (uint64_t)MEMP * 4096, "round %d piece %d not a legal bind", round, i);
            CHECK(!i || nw[i - 1].v + nw[i - 1].n <= nw[i].v, "round %d: binds %d and %d overlap", round, i - 1, i);
        }
        static uint8_t hit[PAGES]; memset(hit, 0, sizeof hit); int j = 0;
        for (int i = 0; i < no; i++) { uint64_t at = 0, lo, hi;
            while (vkw_gone(&old[i], nw, nn, &j, &at, &lo, &hi)) { CHECK(lo < hi && lo >= old[i].v && hi <= old[i].v + old[i].n, "round %d: unbind outside its piece", round);
                for (uint64_t p = lo / 4096; p < hi / 4096; p++) { CHECK(!hit[p]++, "round %d: page %d touched twice", round, (int)p); S[p] = (ent){0, 0}; } } }
        for (int i = 0; i < nn; i++) if (!vkw_has(old, no, &nw[i])) for (uint64_t p = 0; p < nw[i].n / 4096; p++) {
            CHECK(!hit[nw[i].v / 4096 + p]++, "round %d: page %d touched twice", round, (int)(nw[i].v / 4096 + p));
            S[nw[i].v / 4096 + p] = (ent){(int)nw[i].mem, (uint32_t)(nw[i].moff / 4096 + p)}; }
        for (int i = 0; i < PAGES; i++) if (T[i].m) {
            int b = vkw_bad_over(&bad, (uint64_t)i * 4096, (uint64_t)(i + 1) * 4096), same = T[i].m > 0 && S[i].m == T[i].m && S[i].pg == T[i].pg;
            CHECK(b || same, "round %d: page %d is memory %d page %u, bound to %d page %u", round, i, T[i].m, T[i].pg, S[i].m, S[i].pg);
            CHECK(b || bad.n < VKW_BAD || same, "round %d", round);
            CHECK(!(b && same && bad.n < VKW_BAD && gp == 1), "round %d: page %d shown but listed as left out", round, i);
            if (b) left++; else shown++;
        } else CHECK(gp > 1 || !S[i].m, "round %d: page %d is unmapped but bound", round, i);
        memcpy(old, nw, sizeof *nw * (size_t)nn); no = nn;
    }
    // PRAGMATA's shape: 4 MiB pools mapped one after another whose memory follows no order: everything shown at the 64 KiB granule
    { vkw_bad bad; vkw_run q[8]; for (int i = 0; i < 8; i++) q[i] = (vkw_run){(uint64_t)i << 22, 1 << 22, (uint64_t)(8 - i), (uint64_t)(8 - i), 0, 1 << 22};
      CHECK(vkw_plan(q, 8, 65536, nw, PAGES, &bad) == 8 && !bad.n, "eight 4 MiB pools"); }
    printf("%s: %ld pages shown, %ld left out, %d failures\n", fails ? "FAIL" : "ok", shown, left, fails);
    return fails != 0;
}
