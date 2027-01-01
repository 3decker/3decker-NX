// 3DECKER-NX: how often a controller's sticks report and what they cost the thread that takes them (input_android.c nxhost_input_axes), for the log. Two games stutter for one player while the
// sticks move and not with the on-screen controls (3decker-NX-reports #7475, #7473), and no line said how many events came or what they took. Pure logic (t_android_input.c)
#ifndef STICK_RATE_H
#define STICK_RATE_H
#include <stdint.h>

enum { STICK_RATE_IDLE_MS = 100, STICK_RATE_MIN = 32 };   // a longer pause between two events is the sticks at rest, not a late event; fewer events than this say nothing
#define STICK_RATE_WINDOW_NS 10000000000ull
// Times in ns. busy_ns: the sum of the spaces between events while the sticks move; cpu_ns: the calling thread's own CPU time over those spaces (the whole event, the launcher's half too)
typedef struct { uint64_t t0, last, cpu_last, busy_ns, cpu_ns, gap_ns, in_ns, in_max; uint32_t n; int said; } stick_rate;
typedef struct { double hz, gap_ms, cpu_us, cpu_pct, in_us, in_max_us; uint32_t n; } stick_rate_line;

// One event: now and the thread's CPU time as it came, in: how long the host took for it. → 1 when a line is due (*o), the first five windows and then one in six
static inline int stick_rate_add(stick_rate *r, uint64_t now, uint64_t cpu, uint64_t in, stick_rate_line *o) {
    uint64_t gap = r->last && now > r->last ? now - r->last : 0;
    if (!r->t0) r->t0 = now;
    if (gap && gap < STICK_RATE_IDLE_MS * 1000000ull) {
        r->busy_ns += gap; r->n++; r->in_ns += in; if (in > r->in_max) r->in_max = in;
        if (cpu > r->cpu_last) r->cpu_ns += cpu - r->cpu_last;
        if (gap > r->gap_ns) r->gap_ns = gap;
    }
    r->last = now; r->cpu_last = cpu;
    if (now - r->t0 < STICK_RATE_WINDOW_NS) return 0;
    int due = r->n >= STICK_RATE_MIN && (r->said++ < 5 || r->said % 6 == 0);
    if (due) *o = (stick_rate_line){r->n * 1e9 / (double)r->busy_ns, r->gap_ns / 1e6, r->cpu_ns / 1e3 / r->n, 100.0 * (double)r->cpu_ns / (double)r->busy_ns, r->in_ns / 1e3 / r->n, r->in_max / 1e3, r->n};
    *r = (stick_rate){.last = now, .cpu_last = cpu, .t0 = now, .said = r->said};
    return due;
}
#endif
