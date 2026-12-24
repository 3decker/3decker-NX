// SPDX-License-Identifier: GPL-3.0-or-later
// The work queue of PRAGMATA's culling shaders (vka_spvpatch.c vka_spv_queue_exit, DM_VK_QUEUE_EXIT), as a model: warps that advance one memory operation at a time in an order a
// scheduler picks, fair or not, some starting late, on a ring that can be too small. Every entry must be worked on exactly once and the queue left empty, with the rule of the game
// (a warp waits for the last one that takes objects) and with a warp that leaves at its nth look in a row at an empty queue
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

enum { LANES = 4, MAXW = 48, MAXE = 4096 };
static uint32_t rng = 1; static uint32_t rnd(uint32_t n) { rng ^= rng << 13; rng ^= rng >> 17; rng ^= rng << 5; return rng % n; }
static struct { uint32_t slot[512]; int32_t W, A; uint32_t R, T, next; uint8_t done[MAXE]; } M;
static uint32_t g_ring, g_total, g_chain, g_exit;
typedef struct { int pc, idle, ended; uint32_t inst, own[LANES], at, k, looks, turns; int ok; } warp;
// One memory operation of a warp. An entry is object * (chain + 1) + what is left of its chain, + 1
static void step(warp *w) {
#define STEP(n) w->pc = n; return; case n:;
    switch (w->pc) { case 0:
        w->inst = M.next; M.next += LANES;
        if (w->inst < g_total) { STEP(1) M.A++; }
        for (;;) {
            STEP(2) w->turns++; memset(w->own, 0, sizeof w->own);
            if (w->inst < g_total) { for (int i = 0; i < LANES; i++) if (w->inst + (uint32_t)i < g_total) w->own[i] = (w->inst + (uint32_t)i) * (g_chain + 1) + g_chain + 1; }
            else {
                w->idle = 1;
                if (M.W != 0) w->looks = 0;
                else { STEP(3) int a = M.A > 0; w->looks++; if (!a || (g_exit && w->looks >= g_exit)) break; }
                if (!g_exit) { STEP(4) w->at = M.R++; }
                else {   // the pop that looks ahead
                    STEP(5) w->k = M.W > 0 ? 0 : 15;
                    STEP(6) if (w->k) w->at = M.R; else w->at = M.R++;
                    for (;; w->k++) { STEP(7) if (M.slot[(w->at + (w->k & 15)) % g_ring] || w->k >= 15) break; }
                    w->at += w->k & 15;
                }
                STEP(8) w->own[0] = M.slot[w->at % g_ring]; M.slot[w->at % g_ring] = 0;
                if (w->own[0]) { w->idle = 0; STEP(9) M.W--; }
            }
            while (w->own[0] | w->own[1] | w->own[2] | w->own[3]) {
                for (w->k = 0; w->k < LANES; w->k++) { STEP(10) uint32_t e = w->own[w->k]; if (e) { M.done[e - 1]++; w->own[w->k] = (e - 1) % (g_chain + 1) ? e - 1 : 0; } }
                int n = 0; for (int i = 0; i < LANES; i++) n += w->own[i] != 0;
                if (!n) break;
                STEP(11) { uint32_t m = 0; for (int i = 0; i < LANES; i++) m += w->own[i] != 0; w->at = M.T; M.T += m; w->ok = 0; }
                for (w->k = 0; w->k < LANES; w->k++) if (w->own[w->k]) { STEP(12) uint32_t *s = &M.slot[w->at++ % g_ring]; if (!*s) { *s = w->own[w->k]; w->own[w->k] = 0; w->ok++; } }
                if (w->ok) { STEP(13) M.W += w->ok; }
            }
            if (w->inst < g_total) { STEP(14) w->inst = M.next; M.next += LANES; if (w->inst >= g_total) { STEP(15) M.A--; } }
        }
        w->ended = 1;
    }
#undef STEP
}
// how: 0 any warp, 1 the idle ones 50 times as often, 2 the ones with work 50 times as often, 3 one warp for a long run at a time
static int run(int nw, int how, int late, uint32_t *turns) {
    static warp w[MAXW]; memset(w, 0, sizeof w); memset(&M, 0, sizeof M);
    int left = nw, cur = 0; uint32_t burst = 0; uint64_t t = 0;
    for (; left; t++) {
        if (t > 40000000) return 1;
        int i = (int)rnd((uint32_t)nw);
        if (how == 3) { if (!burst || w[cur].ended) { burst = 1 + rnd(2000); cur = i; } burst--; i = cur; }
        if (w[i].ended || (late && t < (uint64_t)i * 200)) continue;
        if (how == 1 && !w[i].idle && rnd(50)) continue;
        if (how == 2 && w[i].idle && rnd(50)) continue;
        step(&w[i]); if (w[i].ended) left--;
    }
    int bad = M.W != 0 || M.A != 0;
    for (uint32_t i = 0; i < g_ring; i++) bad += M.slot[i] != 0;
    for (uint32_t e = 0; e < g_total * (g_chain + 1); e++) bad += M.done[e] != 1;
    for (int i = 0; i < nw; i++) *turns = w[i].turns > *turns ? w[i].turns : *turns;
    return bad;
}
int main(void) {
    static const uint32_t rings[] = {512, 16, 1}, exits[] = {0, 1, 3, 64}; int bad = 0, runs = 0;
    for (int x = 0; x < 4; x++) for (int how = 0; how < 4; how++) {
        uint32_t most = 0; int fail = 0;
        for (int r = 0; r < 3; r++) for (int late = 0; late < 2; late++) for (int seed = 0; seed < 60; seed++) {
            rng = 1u + (uint32_t)(seed * 7919 + r * 31 + late * 17 + how * 101); g_exit = exits[x]; g_ring = rings[r]; g_total = 1 + rnd(60); g_chain = rnd(12);
            fail += run(2 + (int)rnd(MAXW - 2), how, late, &most) != 0; runs++;
        }
        printf("%s exit %2u, scheduling %d: %d bad runs, the longest warp %u turns\n", fail ? "FAIL" : "ok  ", exits[x], how, fail, most); bad += fail;
    }
    printf("queue exit: %d runs, %s\n", runs, bad ? "FAILED" : "passed"); return bad != 0;
}
