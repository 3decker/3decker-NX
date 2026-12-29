// The game's barriers between compute dispatches (dm/gfx/vk_android/vka_gbar.h): a barrier between dispatches becomes a compute-to-compute barrier at the next dispatch,
// with indirect reads when asked for or when that dispatch is indirect; other work after it, or after the narrow barrier in the same stretch, gets compute-to-everything
// before it; a barrier after other work stays full; barriers with nothing between them merge; DM_VK_BAR_NARROW=0 keeps every one full. Then every sequence of up to 8
// commands is replayed through it and checked against NVN's rule: two commands with a barrier between them in the game's stream (or a host full barrier) have, between
// them in the recorded stream, barriers whose source covers the first's stages and whose destination covers each stage the second needs.
// Then the barrier after a draw pass, full, scoped (DM_VK_BAR_SCOPED) and to fragment work alone with the rest owed (DM_VK_BAR_PASS_DST), in every sequence of up to 6 commands
#include <stdio.h>
#include <string.h>
#include "../../gfx/vk_android/vka_gbar.h"

static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

static vkgb g; static vkgb_stats s;
static int cmd(int kind, int *ind) { return vkgb_cmd(&g, kind, ind, &s); }
static void fresh(void) { vkgb_reset(&g); memset(&s, 0, sizeof s); int i; cmd(VKGB_C_FULL, &i); }   // a submission's first full barrier

// ---------- The exhaustive check ----------
enum { ST_C = 1, ST_I = 2, ST_X = 4, ST_ALL = 7 };   // compute, indirect-command read, anything else
enum { E_STATE, E_DISP, E_DISP_IND, E_WORK, E_FULL, E_GAME, E_GAME_IND, E_N };
typedef struct { int bar; int src, dst; int kind; int nvn; } item;   // a recorded barrier (src, dst) or command (kind); nvn: NVN orders across this point (a game or host barrier)
static item rec_[64]; static int nrec;
static void put_bar(int src, int dst) { rec_[nrec++] = (item){1, src, dst, 0, 0}; }
static void put_cmd(int kind) { rec_[nrec++] = (item){0, 0, 0, kind, 0}; }
static void put_mark(void) { rec_[nrec++] = (item){2, 0, 0, 0, 1}; }
static void put_vk(int b, int ind) {
    if (b == VKGB_B_NARROW) put_bar(ST_C, ST_C | (ind ? ST_I : 0));
    else if (b == VKGB_B_INDIRECT) put_bar(ST_C, ST_I);
    else if (b == VKGB_B_SETTLE) put_bar(ST_C, ST_ALL);
}
static int src_of(int k) { return k == E_WORK ? ST_ALL : ST_C; }
static int need_of(int k) { return k == E_WORK ? ST_ALL : k == E_DISP_IND ? ST_C | ST_I : ST_C; }
static int check_seq(const int *seq, int n, int on, char *why, size_t wn) {
    vkgb_reset(&g); memset(&s, 0, sizeof s); nrec = 0;
    put_cmd(E_WORK);   // whatever came before the command buffer (vkgb_reset: not known)
    for (int k = 0; k < n; k++) {
        int e = seq[k], ind, b;
        switch (e) {
        case E_STATE: cmd(VKGB_C_STATE, &ind); break;
        case E_DISP: case E_DISP_IND: case E_WORK:
            b = cmd(e == E_DISP ? VKGB_C_DISPATCH : e == E_DISP_IND ? VKGB_C_DISPATCH_IND : VKGB_C_WORK, &ind); put_vk(b, ind); put_cmd(e); break;
        case E_FULL: cmd(VKGB_C_FULL, &ind); put_bar(ST_ALL, ST_ALL); put_mark(); break;
        default:
            put_mark();
            if (!vkgb_game(&g, e == E_GAME_IND ? VKGB_NVN_ORDER_INDIRECT_DATA : 0, on, &s)) { cmd(VKGB_C_FULL, &ind); put_bar(ST_ALL, ST_ALL); }
            break;
        }
    }
    for (int i = 0; i < nrec; i++) {
        if (rec_[i].bar) continue;
        int marked = 0;
        for (int j = i + 1; j < nrec; j++) {
            if (rec_[j].bar == 2) { marked = 1; continue; }
            if (rec_[j].bar || !marked) continue;
            int need = need_of(rec_[j].kind), got = 0;
            for (int m = i + 1; m < j; m++) if (rec_[m].bar == 1 && (rec_[m].src & src_of(rec_[i].kind)) == src_of(rec_[i].kind)) got |= rec_[m].dst;
            if ((got & need) != need) { snprintf(why, wn, "command %d (kind %d) before command %d (kind %d): stages %#x of %#x covered", i, rec_[i].kind, j, rec_[j].kind, got & need, need); return 0; }
        }
    }
    return 1;
}

// ---------- Draw passes ----------
// Stages and writes as the barriers' scopes see them: a pass writes its colour attachments (W_C), its depth attachment (W_D) or memory from its shaders (W_S)
enum { P_C = 1, P_I = 2, P_X = 4, P_F = 8, P_V = 16, P_DST = 31, W_C = 32, W_D = 64, W_S = 128, P_SRC = P_C | P_X | W_C | W_D | W_S };
enum { S_STATE, S_DISP, S_DISP_IND, S_WORK, S_FULL, S_GAME, S_PASS_C, S_PASS_D, S_PASS_V, S_PASS_W, S_N };   // passes: colour; depth alone read by fragments; one whose vertex shader samples an earlier target; one whose shaders write memory
enum { END_FULL, END_SCOPED, END_DST };
typedef struct { int what, src, dst, kind; } pitem;   // what: 0 a command, 1 a barrier, 2 NVN orders everything across this point
static pitem pr[128]; static int npr;
static void pbar(int src, int dst) { pr[npr++] = (pitem){1, src, dst, 0}; }
static void pmark(void) { pr[npr++] = (pitem){2, 0, 0, 0}; }
static int is_pass(int k) { return k >= S_PASS_C; }
static int wbits(int w) { return (w & VKGB_W_COLOR ? W_C : 0) | (w & VKGB_W_DEPTH ? W_D : 0); }
static void pcmd(int kind, int as) {   // what vka_gbar.c's pre records before a command, then the command
    int ind, w = vkgb_debt(&g, as), b;
    if (w) pbar(wbits(w), P_DST);
    b = cmd(as, &ind);
    if (b == VKGB_B_NARROW) pbar(P_C, P_C | (ind ? P_I : 0)); else if (b == VKGB_B_INDIRECT) pbar(P_C, P_I); else if (b == VKGB_B_SETTLE) pbar(P_C, P_DST);
    if (kind >= 0) pr[npr++] = (pitem){0, 0, 0, kind};
}
static void pfull(void) { pcmd(-1, VKGB_C_FULL); pbar(P_SRC, P_DST); pmark(); }
static int psrc(int k) { return k == S_PASS_C || k == S_PASS_V ? W_C : k == S_PASS_D ? W_D : k == S_PASS_W ? W_C | W_S : k == S_WORK ? P_X : P_C; }
static int pneed(int i, int j) {   // the stages of j that may touch what i touched
    if (j == S_WORK) return P_X;
    if (j == S_DISP) return P_C;
    if (j == S_DISP_IND) return P_C | P_I;
    if (is_pass(i) && i != S_PASS_W && j != S_PASS_V) return P_F;   // only a texture of the other pass, in its fragment shaders, or the same attachments
    return P_F | P_V | (is_pass(i) && i != S_PASS_W ? 0 : P_I);     // buffers too: vertex input, uniforms, indirect commands
}
static uint64_t n_dst, n_paid;
static int check_passes(const int *seq, int n, int end, char *why, size_t wn) {
    vkgb_reset(&g); memset(&s, 0, sizeof s); npr = 0;
    pcmd(S_WORK, VKGB_C_WORK);
    for (int k = 0; k < n; k++) switch (seq[k]) {
    case S_STATE: pcmd(-1, VKGB_C_STATE); break;
    case S_DISP: pcmd(S_DISP, VKGB_C_DISPATCH); break;
    case S_DISP_IND: pcmd(S_DISP_IND, VKGB_C_DISPATCH_IND); break;
    case S_WORK: pcmd(S_WORK, VKGB_C_WORK); break;
    case S_FULL: pfull(); break;
    case S_GAME: pmark(); if (!vkgb_game(&g, 0, 1, &s)) { pcmd(-1, VKGB_C_FULL); pbar(P_SRC, P_DST); } break;
    default: {
        int depth = seq[k] == S_PASS_D, w = depth ? VKGB_W_DEPTH : VKGB_W_COLOR;
        if (seq[k] == S_PASS_V || seq[k] == S_PASS_W) { int o = vkgb_debt(&g, VKGB_C_WORK); if (o) { pbar(wbits(o), P_DST); n_paid++; } }   // (vka_draw.c pass_debt_need, vka_gbar_pay)
        pcmd(seq[k], VKGB_C_PASS);
        if (end == END_FULL) { pfull(); break; }
        int how = end == END_DST && seq[k] != S_PASS_W ? VKGB_P_DST : VKGB_P_SCOPED, src = wbits(vkgb_pass_end(&g, how, w)) | (seq[k] == S_PASS_W ? W_S : 0);
        pbar(src, how == VKGB_P_DST ? P_F : P_DST); n_dst += how == VKGB_P_DST;
        break; }
    }
    for (int i = 0; i < npr; i++) {
        if (pr[i].what) continue;
        int marked = is_pass(pr[i].kind), src = psrc(pr[i].kind);   // the end of a pass orders it against everything after it
        for (int j = i + 1; j < npr; j++) {
            if (pr[j].what == 2) { marked = 1; continue; }
            if (pr[j].what || !marked) continue;
            int need = pneed(pr[i].kind, pr[j].kind), got = 0;
            for (int m = i + 1; m < j; m++) if (pr[m].what == 1 && (pr[m].src & src) == src) got |= pr[m].dst;
            if ((got & need) != need) { snprintf(why, wn, "command %d (kind %d) before command %d (kind %d): stages %#x of %#x covered", i, pr[i].kind, j, pr[j].kind, got & need, need); return 0; }
        }
    }
    return 1;
}
static void test_passes(void) {
    int ind, seq[6], total = 0;
    // A scoped pass end leaves what an earlier full barrier left known: the next game barriers between dispatches stay compute-to-compute
    fresh(); cmd(VKGB_C_PASS, &ind); CHECK(vkgb_pass_end(&g, VKGB_P_SCOPED, VKGB_W_COLOR) == VKGB_W_COLOR, "the scoped barrier's writes");
    cmd(VKGB_C_DISPATCH, &ind); CHECK(vkgb_game(&g, 0, 1, &s) == 1 && s.full == 0, "after a scoped pass end a game barrier between dispatches was full");
    CHECK(cmd(VKGB_C_DISPATCH, &ind) == VKGB_B_NARROW, "and its dispatch got no compute-to-compute barrier");
    // A dispatch before the pass that nothing ordered is still ordered by a game barrier after it
    fresh(); cmd(VKGB_C_DISPATCH, &ind); cmd(VKGB_C_PASS, &ind); vkgb_pass_end(&g, VKGB_P_SCOPED, VKGB_W_COLOR); vkgb_game(&g, 0, 1, &s);
    CHECK(cmd(VKGB_C_DISPATCH, &ind) == VKGB_B_NARROW, "a dispatch before the pass was taken as ordered by the pass's barrier");
    // The owed barrier: once, before the first command that is not a pass; its source holds every pass since; a full barrier covers it; state and passes leave it
    fresh(); cmd(VKGB_C_PASS, &ind); vkgb_pass_end(&g, VKGB_P_DST, VKGB_W_DEPTH); CHECK(vkgb_debt(&g, VKGB_C_PASS) == 0 && vkgb_debt(&g, VKGB_C_STATE) == 0, "a pass paid the debt");
    cmd(VKGB_C_PASS, &ind); vkgb_pass_end(&g, VKGB_P_DST, VKGB_W_COLOR);
    CHECK(vkgb_debt(&g, VKGB_C_DISPATCH) == (VKGB_W_COLOR | VKGB_W_DEPTH) && vkgb_debt(&g, VKGB_C_DISPATCH) == 0, "the debt before a dispatch");
    cmd(VKGB_C_PASS, &ind); vkgb_pass_end(&g, VKGB_P_DST, VKGB_W_DEPTH); cmd(VKGB_C_PASS, &ind);
    CHECK(vkgb_pass_end(&g, VKGB_P_SCOPED, VKGB_W_COLOR) == (VKGB_W_COLOR | VKGB_W_DEPTH) && !g.debt, "a scoped end covers the debt before it");
    cmd(VKGB_C_PASS, &ind); vkgb_pass_end(&g, VKGB_P_DST, VKGB_W_DEPTH); CHECK(vkgb_debt(&g, VKGB_C_FULL) == 0 && !g.debt, "a full barrier covers the debt");
    // A pass begun by other code (work) has no scoped end known: the game barrier after it stays full
    fresh(); cmd(VKGB_C_WORK, &ind); vkgb_pass_end(&g, VKGB_P_SCOPED, VKGB_W_COLOR); CHECK(vkgb_game(&g, 0, 1, &s) == 0, "a pass that was not begun as one left the state known");
    for (int n = 1; n <= 6 && fails < 5; n++) {
        long count = 1; for (int k = 0; k < n; k++) count *= S_N;
        for (long c = 0; c < count && fails < 5; c++) {
            long x = c; for (int k = 0; k < n; k++) { seq[k] = (int)(x % S_N); x /= S_N; }
            for (int end = END_FULL; end <= END_DST; end++) { char why[200]; total++;
                if (!check_passes(seq, n, end, why, sizeof why)) { fails++; printf("FAIL: passes"); for (int k = 0; k < n; k++) printf(" %d", seq[k]); printf(" (end %d): %s\n", end, why); } }
        }
    }
    CHECK(n_dst > 1000 && n_paid > 1000, "the narrow form was hardly used: %llu passes, %llu paid", (unsigned long long)n_dst, (unsigned long long)n_paid);
    printf("draw passes: %d sequences\n", total);
}

int main(void) {
    int ind, b;

    // Between two dispatches: compute to compute at the second, nothing at the barrier
    fresh(); cmd(VKGB_C_DISPATCH, &ind);
    CHECK(vkgb_game(&g, 0, 1, &s) == 1, "a barrier between dispatches was not taken");
    CHECK(cmd(VKGB_C_STATE, &ind) == VKGB_B_NONE, "a state command recorded a barrier");
    b = cmd(VKGB_C_DISPATCH, &ind);
    CHECK(b == VKGB_B_NARROW && !ind, "the next dispatch got %d (ind %d), not a compute-to-compute barrier", b, ind);
    CHECK(s.narrow == 1 && s.full == 0, "counts: narrow %llu full %llu", (unsigned long long)s.narrow, (unsigned long long)s.full);

    // NVN's indirect-data bit, or an indirect dispatch: the narrow barrier covers indirect reads
    fresh(); cmd(VKGB_C_DISPATCH, &ind); vkgb_game(&g, VKGB_NVN_ORDER_INDIRECT_DATA, 1, &s);
    b = cmd(VKGB_C_DISPATCH, &ind); CHECK(b == VKGB_B_NARROW && ind, "ORDER_INDIRECT_DATA: %d ind %d", b, ind);
    fresh(); cmd(VKGB_C_DISPATCH, &ind); vkgb_game(&g, 0, 1, &s);
    b = cmd(VKGB_C_DISPATCH_IND, &ind); CHECK(b == VKGB_B_NARROW && ind, "an indirect dispatch: %d ind %d", b, ind);
    // ... and an indirect dispatch after a narrow barrier without them: compute writes to indirect reads, once
    fresh(); cmd(VKGB_C_DISPATCH, &ind); vkgb_game(&g, 0, 1, &s); cmd(VKGB_C_DISPATCH, &ind);
    b = cmd(VKGB_C_DISPATCH_IND, &ind); CHECK(b == VKGB_B_INDIRECT, "an indirect dispatch after the narrow barrier got %d", b);
    b = cmd(VKGB_C_DISPATCH_IND, &ind); CHECK(b == VKGB_B_NONE, "a second indirect dispatch got %d", b);

    // Other work after the pending barrier: compute to everything before it
    fresh(); cmd(VKGB_C_DISPATCH, &ind); vkgb_game(&g, 0, 1, &s);
    b = cmd(VKGB_C_WORK, &ind); CHECK(b == VKGB_B_SETTLE && s.settled == 1, "a copy after the pending barrier got %d", b);
    // ... or after the narrow barrier, in the same stretch: the same, once
    fresh(); cmd(VKGB_C_DISPATCH, &ind); vkgb_game(&g, 0, 1, &s); cmd(VKGB_C_DISPATCH, &ind);
    b = cmd(VKGB_C_WORK, &ind); CHECK(b == VKGB_B_SETTLE && s.owed == 1, "a draw after the narrow barrier got %d", b);
    b = cmd(VKGB_C_WORK, &ind); CHECK(b == VKGB_B_NONE, "the work after it got %d", b);
    // ... and a game barrier after other work is full
    CHECK(vkgb_game(&g, 0, 1, &s) == 0 && s.full == 1, "a barrier after other work was taken");

    // A full barrier covers what is pending or owed
    fresh(); cmd(VKGB_C_DISPATCH, &ind); vkgb_game(&g, 0, 1, &s); cmd(VKGB_C_FULL, &ind);
    CHECK(cmd(VKGB_C_WORK, &ind) == VKGB_B_NONE, "work after a full barrier got a settle");
    fresh(); cmd(VKGB_C_DISPATCH, &ind); vkgb_game(&g, 0, 1, &s); cmd(VKGB_C_DISPATCH, &ind); cmd(VKGB_C_FULL, &ind);
    CHECK(cmd(VKGB_C_WORK, &ind) == VKGB_B_NONE, "work after a full barrier got the owed settle");

    // Merged: a barrier right after another, or right after a full barrier
    fresh(); cmd(VKGB_C_DISPATCH, &ind); vkgb_game(&g, 0, 1, &s); vkgb_game(&g, VKGB_NVN_ORDER_INDIRECT_DATA, 1, &s);
    b = cmd(VKGB_C_DISPATCH, &ind); CHECK(s.merged == 1 && b == VKGB_B_NARROW && ind, "two barriers: merged %llu, %d ind %d", (unsigned long long)s.merged, b, ind);
    fresh(); CHECK(vkgb_game(&g, 0, 1, &s) == 1 && s.merged == 1, "a barrier after a full barrier was not merged");
    CHECK(cmd(VKGB_C_DISPATCH, &ind) == VKGB_B_NONE, "a dispatch after a merged barrier got a barrier");

    // A run of emitters: dispatch, barrier, dispatch, barrier, ...: one narrow barrier each, no full one
    fresh(); for (int k = 0; k < 100; k++) { cmd(VKGB_C_DISPATCH, &ind); vkgb_game(&g, 0, 1, &s); }
    CHECK(s.narrow == 99 && s.full == 0 && s.merged == 0, "a run of 100: narrow %llu full %llu", (unsigned long long)s.narrow, (unsigned long long)s.full);
    CHECK(cmd(VKGB_C_WORK, &ind) == VKGB_B_SETTLE, "the work after the run got no settle");

    // Not known what came before (a new command buffer), or the switch off: full
    vkgb_reset(&g); memset(&s, 0, sizeof s); CHECK(vkgb_game(&g, 0, 1, &s) == 0, "a barrier in a new command buffer before its first full barrier was taken");
    fresh(); cmd(VKGB_C_DISPATCH, &ind); CHECK(vkgb_game(&g, 0, 0, &s) == 0 && s.full == 1, "DM_VK_BAR_NARROW=0 took a barrier");

    // Every sequence of up to 8 commands, with the switch on and off
    int seq[8], total = 0;
    for (int n = 1; n <= 8 && fails < 5; n++) {
        long count = 1; for (int k = 0; k < n; k++) count *= E_N;
        for (long c = 0; c < count && fails < 5; c++) {
            long x = c; for (int k = 0; k < n; k++) { seq[k] = (int)(x % E_N); x /= E_N; }
            for (int on = 0; on < 2; on++) { char why[200]; total++;
                if (!check_seq(seq, n, on, why, sizeof why)) { fails++; printf("FAIL: sequence"); for (int k = 0; k < n; k++) printf(" %d", seq[k]); printf(" (on %d): %s\n", on, why); } }
        }
    }
    test_passes();
    printf("%s: t_android_gbar (%d sequences)\n", fails ? "FAILED" : "ok", total);
    return fails != 0;
}
