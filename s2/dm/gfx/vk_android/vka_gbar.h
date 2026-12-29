// The game's barriers between compute dispatches (vka_gbar.c), the choice of barrier as pure logic, free of Vulkan so the Mac's unit test
// (dm/host/tests/t_android_gbar.c) can check it.
// NVN orders the work before a barrier (nvnCommandBufferBarrier) against the work after it; the replay recorded each as a full barrier (ALL_COMMANDS to ALL_COMMANDS, every
// write to every read), which on a tiler waits for the whole GPU to drain and flushes its caches: about 8 us of Adreno GPU time for a barrier between two 1-group dispatches.
// A game barrier taken outside a draw pass is left pending (vkgb_game) when every command recorded into the command buffer since the last full barrier is a dispatch or a
// state command (since: VKGB_COMPUTE). The command recorded next decides it (vkgb_cmd):
// - a dispatch: a compute-to-compute barrier (VKGB_B_NARROW: shader writes to shader reads and writes and uniform reads; with indirect-command reads as well when the
//   barrier asked for indirect data or the dispatch is indirect). It covers every dispatch before it: all of them came after the last full barrier;
// - any other GPU work (draws, a pass's begin or end, clears, copies, fills, updates, blits, a barrier other than the full one): compute writes to every later command
//   (VKGB_B_SETTLE: COMPUTE_SHADER to ALL_COMMANDS), before that work. Work before the last full barrier is already ordered against everything after it, so a source scope
//   of compute alone is complete;
// - a full barrier: covers it (nothing more recorded).
// After a narrow barrier the compute work before it is still owed to the later non-compute work in the same stretch (NVN's barrier orders it against everything after it):
// the first such command gets the settle barrier too, and an indirect dispatch the narrow barrier did not cover indirect reads for gets VKGB_B_INDIRECT (compute writes to
// indirect-command reads). A game barrier with nothing recorded since the last barrier (none pending, or one pending already) adds nothing and is merged.
// Invariant: pending or owed only while every command since the last full barrier is a dispatch or a state command.
// The barrier after a draw pass (DM_VK_BAR_SCOPED, DM_VK_BAR_PASS_DST; both 0: a full one). The pass's commands are graphics alone, so a source of its attachment writes (and its
// shader writes, when it made any) is complete for the pass; what came before the pass keeps the state it had when the pass began (after), so a dispatch from before it that no
// barrier has ordered yet is still ordered by the next game barrier.
// - VKGB_P_SCOPED: attachment writes to every later command;
// - VKGB_P_DST: attachment writes to later fragment shaders and attachments only. The rest of that barrier is a debt (the attachment kinds written since): the first command
//   that is not a pass's begin or state (a dispatch, copy, clear, fill, another barrier, the command buffer's end) gets it, to every later command, before it (vkgb_debt), and so
//   does a pass with a draw that reads an indebted image before the fragment stage, or writes memory there (vka_draw.c pass_debt_need: before the pass begins).
#ifndef VKA_GBAR_H
#define VKA_GBAR_H
#include <stdint.h>

enum { VKGB_NONE, VKGB_COMPUTE, VKGB_OTHER };                                    // vkgb.since: what was recorded since the last barrier
enum { VKGB_C_STATE, VKGB_C_DISPATCH, VKGB_C_DISPATCH_IND, VKGB_C_WORK, VKGB_C_FULL, VKGB_C_PASS };   // a command's kind (vkgb_cmd); PASS: a draw pass begins whose end is vkgb_pass_end or a full barrier
enum { VKGB_P_SCOPED, VKGB_P_DST };                                              // the barrier after a pass (vkgb_pass_end)
enum { VKGB_W_COLOR = 1, VKGB_W_DEPTH = 2 };                                     // vkgb.debt: the attachment writes owed to every later command
enum { VKGB_B_NONE, VKGB_B_NARROW, VKGB_B_INDIRECT, VKGB_B_SETTLE };            // the barrier to record before it
enum { VKGB_OWED = 1, VKGB_OWED_IND = 2 };                                       // vkgb.cov
#define VKGB_NVN_ORDER_INDIRECT_DATA 0x8u                                        // NVN_BARRIER_ORDER_INDIRECT_DATA_BIT

typedef struct {
    uint8_t since;   // VKGB_NONE: nothing since the last full or narrow barrier; VKGB_COMPUTE: dispatches only; VKGB_OTHER: other work, or not known
    uint8_t pend;    // a game barrier is pending
    uint8_t cov;     // VKGB_OWED: a narrow barrier was recorded and the non-compute work after it still needs one; VKGB_OWED_IND: it covered indirect reads
    uint32_t bits;   // the pending barriers' NVN bits, or-ed
    uint8_t inpass;  // a draw pass is open (VKGB_C_PASS)
    uint8_t after;   // since once that pass has ended with a barrier of its own scope: what it was at the pass's begin
    uint8_t debt;    // VKGB_W_*: passes ended with VKGB_P_DST wrote these, and the commands after them that are not fragment or attachment work still need the barrier
} vkgb;
typedef struct { uint64_t full, narrow, merged, settled, owed, indirect; } vkgb_stats;   // game barriers recorded full (old path), narrow, merged; settle barriers (pending, owed); indirect ones

// A new command buffer: what came before it is not known (the first full barrier makes it known)
static inline void vkgb_reset(vkgb *g) { g->since = VKGB_OTHER; g->pend = 0; g->cov = 0; g->bits = 0; g->inpass = 0; g->after = VKGB_OTHER; g->debt = 0; }
// A game barrier outside a draw pass. on: the narrow path (DM_VK_BAR_NARROW). 1: taken (nothing to record now); 0: the caller records a full barrier now (vkgb_cmd's
// VKGB_C_FULL follows from it)
static inline int vkgb_game(vkgb *g, uint32_t bits, int on, vkgb_stats *s) {
    if (!on || g->since == VKGB_OTHER) { s->full++; return 0; }
    if (g->pend || g->since == VKGB_NONE) { s->merged++; if (g->pend) g->bits |= bits; return 1; }   // nothing recorded since the barrier before it
    g->pend = 1; g->bits = bits;
    return 1;
}
// A command about to be recorded: the barrier to record before it (VKGB_B_*). *ind: the narrow barrier also covers indirect-command reads
static inline int vkgb_cmd(vkgb *g, int kind, int *ind, vkgb_stats *s) {
    *ind = 0;
    switch (kind) {
    case VKGB_C_STATE: return VKGB_B_NONE;
    case VKGB_C_FULL: g->since = VKGB_NONE; g->pend = 0; g->cov = 0; g->bits = 0; g->inpass = 0; g->debt = 0; return VKGB_B_NONE;
    case VKGB_C_DISPATCH: case VKGB_C_DISPATCH_IND: {
        int r = VKGB_B_NONE, di = kind == VKGB_C_DISPATCH_IND;
        if (g->pend) {
            *ind = di || (g->bits & VKGB_NVN_ORDER_INDIRECT_DATA);
            g->pend = 0; g->bits = 0; g->cov = VKGB_OWED | (*ind ? VKGB_OWED_IND : 0); g->since = VKGB_NONE;
            s->narrow++; r = VKGB_B_NARROW;
        } else if (di && (g->cov & VKGB_OWED) && !(g->cov & VKGB_OWED_IND)) {
            *ind = 1; g->cov |= VKGB_OWED_IND; s->indirect++; r = VKGB_B_INDIRECT;
        }
        if (g->since == VKGB_NONE) g->since = VKGB_COMPUTE;
        return r;
    }
    default: {
        int r = VKGB_B_NONE, was = g->since;
        if (g->pend || g->cov) { r = VKGB_B_SETTLE; if (g->pend) s->settled++; else s->owed++; g->pend = 0; g->cov = 0; g->bits = 0; }
        g->since = VKGB_OTHER;
        g->inpass = kind == VKGB_C_PASS;
        g->after = !g->inpass || was == VKGB_OTHER ? VKGB_OTHER : r ? VKGB_NONE : was;   // (the settle barrier covers every dispatch before it)
        return r;
    }
    }
}
// Before the command vkgb_cmd is asked about: the attachment writes (VKGB_W_*) a barrier to every later command must cover first, 0 for none
static inline int vkgb_debt(vkgb *g, int kind) {
    if (kind == VKGB_C_STATE || kind == VKGB_C_PASS) return 0;
    int d = kind == VKGB_C_FULL ? 0 : g->debt;
    g->debt = 0;
    return d;
}
// The pass ended with a barrier of kind how (VKGB_P_*) from its attachment writes w: the writes that barrier's source must cover (a scoped one pays the debt before it too)
static inline int vkgb_pass_end(vkgb *g, int how, int w) {
    g->since = g->inpass ? g->after : VKGB_OTHER; g->inpass = 0;
    if (how == VKGB_P_DST) { g->debt |= (uint8_t)w; return w; }
    w |= g->debt; g->debt = 0;
    return w;
}
#endif
