// The [longframe] line (hle_nvn.c): which frame a stall belongs to, and the line's text. Header only: dm/host/tests/t_longframe.c tests it.
// A frame's numbers (submit and present time, uploads, waits, CPU, page faults, the replay's own) are what was added since they were last read, and they are read at the end of
// the game's present call. The frame's length used to run from one present's start to the next one's: a present that blocked was in the length of the frame AFTER it, whose
// numbers said nothing had happened ("whole frame 388.9 ms, submit+present 0.1 ms", every wait 0: Metroid Prime Remastered at its doors), and the frame that held the wait
// looked short and was not printed. nvn_lf_span takes the length between the same two moments as the numbers.
// The order is the order of use: the app's reports cut a log line at 500 characters, so what a stall waited for comes first. dm/tools/longframes.py reads the fields by name;
// dm/tools/log_digest.py and log_rules.tsv read the start, and "GPU", "new pipelines", "texture uploads" and "guest waits" in this order
#ifndef NVN_LONGFRAME_H
#define NVN_LONGFRAME_H
#include <stdint.h>
#include <stdio.h>

static inline double nvn_lf_span(uint64_t *last, uint64_t now) {   // ms since the last reading, which this one becomes; -1 for the first
    double r = *last ? (now - *last) / 1e6 : -1;
    *last = now; return r;
}
typedef struct {
    uint64_t f; double fr, nv, t_s, make_ms, up_mb, up_ms; unsigned pso, lib, up, rup, hy;   // hy: draws with a hybrid (pulling) pipeline
    char hd[280];    // what the present waited for and the replay's texture prepare (mtl_frame_head), "" or " (...)"
    char ex[1100];   // where the rest of the frame's time went (lf_attr)
} nvn_lf_rec;
// g: the frame's GPU ms; gx: the GPU's own remarks; th: the busiest threads, "" or "; busiest threads ..."
static inline void nvn_lf_line(char *b, size_t n, const nvn_lf_rec *r, double g, const char *gx, const char *th) {
    snprintf(b, n, "frame %llu (%.2f s) whole frame %.1f ms, submit+present %.1f ms%s, GPU %.1f ms%s; new pipelines %u + shader libraries %u, %.1f ms in all; texture uploads %u first + %u re-uploads, %.1f MB / %.1f ms%s; draws with a hybrid pipeline %u%s",
             (unsigned long long)r->f, r->t_s, r->fr, r->nv, r->hd, g, gx, r->pso, r->lib, r->make_ms, r->up, r->rup, r->up_mb, r->up_ms, th, r->hy, r->ex);
}
#endif
