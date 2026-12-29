// 3DECKER-NX: the replay's time by kind of record, for the "pace cost" line's "other records" and the [longframe] line. "Draws" there is one timed draw in 16 times the
// draws, so "other records" (what is left of the recording) held a copy that waits for the GPU, a decode, a slow barrier and the draws the sample missed, all in one number
// (#3150, #3811: 668-1893 ms a frame with no name). The clock is read only around the records that can be slow: copies, clears, dispatches, barriers with the target
// changes; draws and state records are never timed, and are what is left. One writer (the thread that records); any reader. The same file in the three engines (Adreno,
// Mali, Switch 2; dm/tools/tests/test_longframes.py). Header only: dm/host/tests/t_rectime.c tests it. Include after nvn_obj.h (OP_*)
#ifndef VKA_RECTIME_H
#define VKA_RECTIME_H
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

enum { RCT_B2T, RCT_T2B, RCT_T2T, RCT_BUF, RCT_CLEAR, RCT_DISP, RCT_BAR, RCT_TOP, RCT_WAIT = RCT_TOP, RCT_DEC, RCT_UP, RCT_N };   // from RCT_TOP on (Mali): time inside the others, a draw or the prepare, never added to the sum
static const char *const rct_name[RCT_N] = {"buffer to texture copies", "texture to buffer copies", "texture copies", "buffer copies and fills", "clears", "dispatches", "barriers and target changes",
                                            "waits for the GPU's results", "texture decoding", "game memory copied for the GPU"};
typedef struct { _Atomic uint64_t ns[RCT_N], n[RCT_N]; } vka_rct;
typedef struct { uint64_t ns[RCT_N], n[RCT_N]; } vka_rct_sum;

static inline int rct_class(unsigned op) {   // -1: not timed
    switch (op) {
    case OP_COPY_B2T: return RCT_B2T;
    case OP_COPY_T2B: return RCT_T2B;
    case OP_COPY_T2T: return RCT_T2T;
    case OP_COPY_B2B: case OP_CLEAR_BUF: return RCT_BUF;
    case OP_CLEAR_COLOR: case OP_CLEAR_DS: case OP_CLEAR_TEX: return RCT_CLEAR;
    case OP_DISPATCH: return RCT_DISP;
    case OP_BARRIER: case OP_SET_RT: return RCT_BAR;
    default: return -1;
    }
}
static inline void rct_add(vka_rct *w, int c, uint64_t ns) {
    atomic_store_explicit(&w->ns[c], atomic_load_explicit(&w->ns[c], memory_order_relaxed) + ns, memory_order_relaxed);
    atomic_store_explicit(&w->n[c], atomic_load_explicit(&w->n[c], memory_order_relaxed) + 1, memory_order_relaxed);
}
static inline void rct_read(const vka_rct *w, vka_rct_sum *o) {
    for (int i = 0; i < RCT_N; i++) o->ns[i] = atomic_load_explicit(&w->ns[i], memory_order_relaxed), o->n[i] = atomic_load_explicit(&w->n[i], memory_order_relaxed);
}
static inline double rct_ms(const vka_rct_sum *a, const vka_rct_sum *was, int c) { return a->ns[c] > was->ns[c] ? (a->ns[c] - was->ns[c]) / 1e6 : 0; }
static inline double rct_top_ms(const vka_rct_sum *a, const vka_rct_sum *was) { double s = 0; for (int i = 0; i < RCT_TOP; i++) s += rct_ms(a, was, i); return s; }
static inline size_t rct_put(char *b, size_t n, size_t o, const char *sep, const vka_rct_sum *a, const vka_rct_sum *was, double frames, int c) {   // n: no room (whole names only)
    int w = snprintf(b + o, n - o, "%s%s %.1f ms (%.*f)", o ? sep : "", rct_name[c], rct_ms(a, was, c) / frames, frames == 1 ? 0 : 1, (double)(a->n[c] - was->n[c]) / frames);
    if (w < 0 || (size_t)w >= n - o) { b[o] = 0; return n; }
    return o + (size_t)w;
}
// The kinds between two readings, a frame, slowest first: at most `most`, each of at least min_ms (above 0), then those from RCT_TOP on by the same limit. "" when there is none
static inline void rct_text(char *b, size_t n, const vka_rct_sum *a, const vka_rct_sum *was, double frames, int most, double min_ms) {
    if (!n) return;
    b[0] = 0;
    if (!(frames > 0)) return;
    unsigned done = 0; size_t o = 0;
    for (int k = 0; k < most && o < n; k++) {
        int c = -1; double top = min_ms;
        for (int i = 0; i < RCT_TOP; i++) { double m = rct_ms(a, was, i) / frames; if (!(done >> i & 1) && m >= top) c = i, top = m; }
        if (c < 0) break;
        done |= 1u << c; o = rct_put(b, n, o, ", ", a, was, frames, c);
    }
    for (int c = RCT_TOP, in = 0; c < RCT_N && o < n; c++) if (rct_ms(a, was, c) / frames >= min_ms) o = rct_put(b, n, o, in++ ? ", " : "; of the recording, ", a, was, frames, c);
}
// Into the [longframe] line's first remark (vka_lfwait.h lfw_head: "" or " (...)"), at its end: what a report keeps of the line
static inline void rct_head(char *b, size_t n, const vka_rct_sum *a, const vka_rct_sum *was) {
    char s[200]; rct_text(s, sizeof s, a, was, 1, 2, 1.0);
    size_t o = strnlen(b, n), need = strlen(s) + 11;
    if (!s[0] || o + need >= n) return;
    if (o && b[o - 1] == ')') snprintf(b + o - 1, n - o + 1, "; replay: %s)", s);
    else if (!o) snprintf(b, n, " (replay: %s)", s);
}
#endif
