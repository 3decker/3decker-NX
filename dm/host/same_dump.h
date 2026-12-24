// 3DECKER-NX: DM_SAME_DUMP=<s>: when to dump the threads of a game that goes on presenting but no longer gets anywhere (Pikmin 3 Deluxe's black start: 30 fps, 7 draws a frame,
// a load that never ends). No present is missing, so DM_STALL_DUMP never fires. Free of the host, so the unit test (tests/t_same_dump.c) runs the same code.
// Fed with the totals of frames and draws; it closes a window at least SD_WIN_NS long and takes its draws a frame. Windows in a row that differ by at most a quarter of a
// draw count as the same picture; after s seconds of them it asks for a dump, and for a second one SD_AGAIN_NS later in the same run, so the two can be compared.
// SD_MAX dumps in all. A menu that stands still meets this too: the switch is a diagnosis for a known case, not a detector
#pragma once
#include <stdint.h>

#define SD_WIN_NS 1000000000ull
#define SD_AGAIN_NS 5000000000ull
enum { SD_MAX = 4 };
typedef struct { uint64_t t0, f0, d0, since; double last; int open, have, stage, n; } same_dump;

// 1: dump now; *per = the draws a frame, *for_ns = how long they have been the same
static inline int same_dump_step(same_dump *s, uint64_t now, uint64_t frames, uint64_t draws, uint64_t need_ns, double *per, uint64_t *for_ns) {
    if (!s->open || frames < s->f0 || draws < s->d0) { s->open = 1; s->have = 0; s->stage = 0; s->t0 = now; s->f0 = frames; s->d0 = draws; return 0; }
    if (now - s->t0 < SD_WIN_NS) return 0;
    uint64_t df = frames - s->f0, dd = draws - s->d0, began = s->t0;
    s->t0 = now; s->f0 = frames; s->d0 = draws;
    if (!df || !dd) { s->have = 0; s->stage = 0; return 0; }   // no presents (DM_STALL_DUMP's case) or nothing drawn yet
    double p = (double)dd / (double)df, e = p - s->last;
    if (!s->have || e > 0.25 || e < -0.25) { s->have = 1; s->stage = 0; s->since = began; s->last = p; }   // (last is the run's first window: a slow drift ends the run)
    uint64_t dur = now - s->since;
    if (s->n >= SD_MAX || s->stage > 1 || dur < need_ns + (s->stage ? SD_AGAIN_NS : 0)) return 0;
    s->stage++; s->n++; *per = p; *for_ns = dur;
    return 1;
}
