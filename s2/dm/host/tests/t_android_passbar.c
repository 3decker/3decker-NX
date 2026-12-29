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

// DM_VK_RT_UNWRITTEN: the same targets set again, then a draw that samples the depth. Two targets (colour 0, depth), memory the draws write, barriers, clears: draw_body's order of
// checks, with the switch off and on. On, every draw is sure of at least the writes it was sure of off, every write stays out of the pass of each earlier sample of its target
// it was kept out of, and no sequence ends more passes
enum { C = 1, D = VKPB_DEPTH, XSTEPS = 2 + 2 + 16 + 4, XN = 9 };   // 0 a barrier, 1 SET_RT, 2-3 a clear of each target, 4-19 a draw (writes + 4 * samples), 20-23 one that writes memory too and samples
typedef struct { int on, cont, dread, pend, mem, owed, splits, pass, nw[3], sure[3]; unsigned wrote, swrote, smp, held; vkpb_as as; } xrun;   // nw, sure: writes made and visible, of colour, depth, memory
static void xend(xrun *r) { memcpy(r->sure, r->nw, sizeof r->sure); r->on = r->cont = r->dread = r->pend = r->mem = r->owed = 0; r->wrote = r->swrote = r->smp = r->held = 0; r->splits++; r->pass++; }
static void xowed(xrun *r) { vkpb_as as = {1, r->dread, r->cont, r->pend, 0, r->swrote}; xend(r); r->as = as; }
static void xstep(xrun *r, int s, int sw, int un, int seen[3], int at[2]) {   // un: DM_VK_BAR_UNWRITTEN; seen: the writes the draw is sure of (-1: not sampled); at: the pass of its sample of each target
    seen[0] = seen[1] = at[0] = at[1] = -1; seen[2] = r->sure[2];
    if (!s) { if (!r->on) { if (r->as.on) r->as.pend = 1; memcpy(r->sure, r->nw, sizeof r->sure); } else if (r->mem) xend(r); else r->pend = 1; return; }
    if (s == 1) { if (r->on) r->cont = 1; else if (r->as.on) r->as.cont = 1; return; }
    if (s < 4) {
        unsigned t = s == 2 ? C : D; if (r->on && (r->held & t)) xowed(r);
        r->nw[s - 2]++; if (r->on) { r->wrote |= t; r->swrote |= t; } else { r->sure[s - 2] = r->nw[s - 2]; r->as.wrote |= t; }
        return;
    }
    int mem = s >= 20, k = mem ? (s - 20) << 2 : s - 4; unsigned wr = (k & 1 ? C : 0) | (k & 2 ? D : 0), smp = (k & 4 ? C : 0) | (k & 8 ? D : 0);
    #define WHY(w) (mem ? 1 : !smp ? 0 : vkpb_ends(w, smp) ? 3 : 4)   /* bar_hazard */
    if (r->on && r->pend && WHY(r->swrote) && !(un && WHY(r->swrote) == 4)) xend(r);
    if (r->on) {
        int ds = (r->cont || !r->dread) && (smp & D);
        if ((wr & D) && r->dread) xend(r);
        else if (ds && r->cont) {
            if (sw && vkpb_rt_keeps(WHY(r->wrote), r->mem, 0, r->smp, wr)) { r->owed = 1; r->held |= r->smp; r->dread = 1; r->cont = r->pend = 0; r->swrote = 0; }
            else xend(r);
        } else if (ds) r->dread = 1;
    }
    if (r->on && r->owed && vkpb_owed(WHY(r->wrote), r->held, wr)) xowed(r);
    if (!r->on && r->as.on) { r->dread = r->as.dread; r->cont = r->as.cont; r->pend = r->as.pend; r->swrote = r->as.wrote; }
    r->as.on = 0; r->on = 1; if (smp & D) r->dread = 1;
    for (int t = 0; t < 2; t++) if (smp & (t ? D : C)) { seen[t] = r->sure[t]; at[t] = r->pass; }
    seen[2] = r->sure[2]; r->smp |= smp; r->wrote |= wr; r->swrote |= wr; r->mem |= mem;
    r->nw[0] += !!(wr & C); r->nw[1] += !!(wr & D); r->nw[2] += mem;
}
static long xsaved;
static void xsequence(const int *q, int n, int un) {
    xrun a = {0}, b = {0}; int pa[XN][2], pb[XN][2]; const char *bad = NULL;
    for (int k = 0; k < n && !bad; k++) {
        int sa[3], sb[3]; xstep(&a, q[k], 0, un, sa, pa[k]); xstep(&b, q[k], 1, un, sb, pb[k]);
        if (q[k] >= 4) for (int t = 0; t < 3; t++) if (sb[t] < sa[t]) bad = "a draw is sure of fewer writes";
        int wr = q[k] < 2 || q[k] >= 20 ? 0 : q[k] < 4 ? q[k] - 1 : (q[k] - 4) & 3;
        for (int t = 0; t < 2; t++) if (wr >> t & 1) for (int j = 0; j < k; j++)   // (a clear with no pass open is outside every pass)
            if (pa[j][t] >= 0 && (pa[j][t] != a.pass || (q[k] < 4 && !a.on)) && pb[j][t] == b.pass && !(q[k] < 4 && !b.on)) bad = "a write joined the pass of an earlier sample";
    }
    if (!bad && b.splits > a.splits) bad = "more passes ended";
    if (bad && fails++ < 5) { printf("FAIL set again%s: %s: steps", un ? " (DM_VK_BAR_UNWRITTEN)" : "", bad); for (int k = 0; k < n; k++) printf(" %d", q[k]); printf("\n"); }
    xsaved += a.splits - b.splits;
}
static int xpasses(const int *q, int n, int sw) { xrun r = {0}; int s[3], at[2]; for (int k = 0; k < n; k++) xstep(&r, q[k], sw, 0, s, at); return r.splits; }
#define PASSES(sw, ...) xpasses((const int[]){__VA_ARGS__}, (int)(sizeof((int[]){__VA_ARGS__}) / sizeof(int)), sw)
static void set_again(void) {
    enum { COL = 4 + 1, DEP = 4 + 2, SMP = 4 + 1 + 8, BOTH = 4 + 1 + 12, MEM = 20 };   // draws: colour; depth; colour, sampling the depth; sampling both; writing memory
    CHECK(PASSES(0, COL, 1, SMP) == 1 && PASSES(1, COL, 1, SMP) == 0, "depth not written: the pass was to stay open");
    CHECK(PASSES(0, COL, 1, SMP, 1, SMP, 1, SMP) == 3 && PASSES(1, COL, 1, SMP, 1, SMP, 1, SMP) == 0, "nor each time after");
    CHECK(PASSES(1, DEP, 1, SMP) == 1, "depth drawn in the pass, sampled after: it must end");
    CHECK(PASSES(1, COL, 3, 1, SMP) == 1, "depth cleared in the pass, sampled after: it must end");
    CHECK(PASSES(1, COL, 1, BOTH) == 1, "colour drawn in the pass, sampled with the depth: it must end");
    CHECK(PASSES(1, MEM, 1, SMP) == 1, "memory written in the pass: it must end");
    CHECK(PASSES(1, COL, 1, SMP, DEP) == 1, "depth written after it was sampled: it must end");
    CHECK(PASSES(1, COL, 1, SMP, MEM) == 1, "memory written after the end left out: it must end");
    int q[XN]; long total = 0;
    for (int n = 1; n <= 4; n++) { long count = 1; for (int k = 0; k < n; k++) count *= XSTEPS;
        for (long c = 0; c < count; c++, total++) { long x = c; for (int k = 0; k < n; k++) { q[k] = (int)(x % XSTEPS); x /= XSTEPS; } xsequence(q, n, 0); xsequence(q, n, 1); } }
    unsigned long long g = 88172645463325252ull;
    for (int c = 0; c < 2000000; c++, total++) { int n = 5 + c % (XN - 4); for (int k = 0; k < n; k++) { g ^= g << 13; g ^= g >> 7; g ^= g << 17; q[k] = g >> 40 & 1 ? (int)(g >> 20 & 1) : (int)(g >> 24 & 0xffff) % XSTEPS; } xsequence(q, n, 0); xsequence(q, n, 1); }
    CHECK(xsaved > 0, "no pass end was saved");
    printf("%ld sequences with the targets set again, %ld pass ends saved\n", total, xsaved);
}

int main(void) {
    set_again();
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
