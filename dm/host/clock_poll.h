// 3DECKER-NX: which guest threads only read the clock (hle.c gate_dispatch, DM_CLOCK_POLLS). A log line, nothing else: no thread waits or sleeps for it.
// A thread that waits for a time to come by reading the system counter in a loop, with no SVC and no sleep, fills its own core on the Switch; here it holds a whole host core at
// full clock. The spin wait search (patch_nso.py "Spin waits") leaves such loops alone, because the counter can end them. The line names them, so that reports show which games
// need the sleep of igawa6/peanuts-native #3975 (montotech, GPL-3.0: tick_poll, for XCOM 2) or nx2android #866. What counts as such a loop is #3975's rule: reads from one
// gate, each at most 2 us after the last, for 500 us or more; here an SVC between two reads ends it too.
// Plain C, in counter ticks; each thread has its own record. Test: dm/host/tests/t_clock_poll.c
#ifndef DM_CLOCK_POLL_H
#define DM_CLOCK_POLL_H
#include <stdint.h>

typedef struct { uint64_t gate, start, last, win, polled; uint64_t pgate, porig, plr; unsigned reads, wins; } ckpoll;   // pgate..plr: the last read that was in a loop
enum { CKP_GAP_US = 2, CKP_AFTER_US = 500 };
#ifndef CKP_WIN_S
#define CKP_WIN_S 30   // seconds (the test takes 1)
#endif

// One read at time t (hz ticks a second). 1 = a window of CKP_WIN_S ended: *pct is the share of it spent in such loops, *secs how long it was
static inline int ckp_read(ckpoll *c, uint64_t gate, uint64_t t, uint64_t hz, int *pct, double *secs) {
    uint64_t d = t - c->last;   // (a clock that went back, as a loaded save state's: a huge gap)
    c->reads++; c->last = t;
    if (gate == c->gate && d <= hz * CKP_GAP_US / 1000000) {
        uint64_t run = t - c->start, after = hz * CKP_AFTER_US / 1000000;
        if (run >= after) { c->polled += run - d < after ? run : d; c->pgate = gate; }   // (the run becomes a loop: all of it counts)
    } else { c->gate = gate; c->start = t; }
    if (!c->win) { c->win = t ? t : 1; return 0; }
    uint64_t w = t - c->win; if (w < hz * CKP_WIN_S) return 0;
    *pct = (int)((double)c->polled * 100 / (double)w + 0.5); *secs = (double)w / (double)hz;
    c->win = t ? t : 1; c->polled = 0; return 1;
}
static inline void ckp_break(ckpoll *c) { c->gate = 0; }   // the thread made an SVC: its next read begins a new run
// Whether to print a thread's window that reached the share: its first four, then every tenth
static inline int ckp_print(ckpoll *c) { unsigned k = c->wins++; return k < 4 || !(k % 10); }
#endif
