// Draws after a game barrier taken inside a draw pass (dm/gfx/vk_android/vka_passbar.h, DM_VK_BAR_UNWRITTEN): a draw that samples a target of the pass ends the pass only when
// the pass had written that target. Every sequence of up to 5 steps over two targets (a barrier, a draw that writes and samples any of them) is run through the
// rule and through the one before it (any sampled target ends the pass): each sample must be sure of at least the writes it was sure of there, and never ends more passes
#include <stdio.h>
#include <string.h>
#include "../../gfx/vk_android/vka_passbar.h"

static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)
enum { NT = 2, STEPS = 1 + 16 };   // step 0 a barrier; 1 + write mask + 4 * sample mask a draw

typedef struct { int written[NT], sure[NT], pend, splits; unsigned wrote; } run;   // writes made to each target, and how many of them a sample now is sure to see
static void split(run *r) { memcpy(r->sure, r->written, sizeof r->sure); r->pend = 0; r->splits++; r->wrote = 0; }
static void draw(run *r, int wr, int smp, int unwritten, int seen[NT]) {
    if (r->pend && smp && (!unwritten || vkpb_ends(r->wrote, (unsigned)smp))) split(r);
    for (int t = 0; t < NT; t++) seen[t] = smp >> t & 1 ? r->sure[t] : -1;
    r->wrote |= (unsigned)wr;
    for (int t = 0; t < NT; t++) r->written[t] += wr >> t & 1;
}

int main(void) {
    CHECK(!vkpb_ends(1, VKPB_DEPTH) && !vkpb_ends(0, 1), "a target the pass has not written ended it");
    CHECK(vkpb_ends(1, 1) && vkpb_ends(1, 1 | VKPB_DEPTH) && vkpb_ends(VKPB_DEPTH, VKPB_DEPTH), "a written target did not");
    CHECK(vkpb_ends(0, 0), "a target of the pass at no known slot did not");

    int seq[5]; long total = 0, saved = 0;
    for (int n = 1; n <= 5 && fails < 5; n++) {
        long count = 1; for (int k = 0; k < n; k++) count *= STEPS;
        for (long c = 0; c < count && fails < 5; c++) {
            long x = c; for (int k = 0; k < n; k++) { seq[k] = (int)(x % STEPS); x /= STEPS; }
            run a = {0}, b = {0}; total++;
            for (int k = 0; k < n; k++) {
                if (!seq[k]) { a.pend = b.pend = 1; continue; }
                int wr = (seq[k] - 1) & 3, smp = (seq[k] - 1) >> 2, sa[NT], sb[NT];
                draw(&a, wr, smp, 0, sa); draw(&b, wr, smp, 1, sb);
                for (int t = 0; t < NT; t++) if (sb[t] < sa[t]) { fails++; printf("FAIL: steps"); for (int q = 0; q < n; q++) printf(" %d", seq[q]); printf(": step %d is sure of %d writes of target %d, not %d\n", k, sb[t], t, sa[t]); }
            }
            if (b.splits > a.splits) { fails++; printf("FAIL: steps"); for (int q = 0; q < n; q++) printf(" %d", seq[q]); printf(": %d splits, not %d\n", b.splits, a.splits); }
            saved += a.splits - b.splits;
        }
    }
    CHECK(saved > 0, "no split was saved");
    printf("%s: t_android_passbar (%ld sequences, %ld splits saved)\n", fails ? "FAILED" : "ok", total, saved);
    return fails != 0;
}
