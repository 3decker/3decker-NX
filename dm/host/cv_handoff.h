// 3DECKER-NX: DM_CV_HANDOFF=<main offset>[,<us>]: an experiment for a game whose worker pool counts on a woken worker reaching its job at once, as on the Switch (Ys VIII: a worker
// takes a job from an empty list, main+0x3ecb68). After a signal on the condition key at that offset of main and the unlock that follows it, the signaller stands until the
// thread it woke has blocked again, at most <us> (2000). Free of the host, so the unit test (tests/t_cv_handoff.c) runs the same code
#pragma once
#include <stdint.h>
#include <stdlib.h>

#define CVH_US 2000
#define CVH_US_MAX 20000
typedef struct { uint64_t off, cap_ns; } cv_handoff;

// 1: the switch asks for it. A text that is not <offset>[,<us>] leaves it off: an offset of 0 or one that is not a 4-byte word, or anything after it
static inline int cv_handoff_parse(const char *s, cv_handoff *c) {
    c->off = c->cap_ns = 0;
    if (!s || !*s || *s == '-') return 0;
    char *e; uint64_t off = strtoull(s, &e, 0); long us = CVH_US;
    if (e == s || !off || (off & 3)) return 0;
    if (*e == ',') { const char *u = e + 1; us = strtol(u, &e, 10); if (e == u || us <= 0) return 0; if (us > CVH_US_MAX) us = CVH_US_MAX; }
    if (*e) return 0;
    c->off = off; c->cap_ns = (uint64_t)us * 1000;
    return 1;
}
// Whether the signaller goes on standing: the woken thread still runs (or has not been scheduled yet) and the time is not up
static inline int cv_handoff_hold(const cv_handoff *c, int woken_runs, uint64_t waited_ns) { return woken_runs && waited_ns < c->cap_ns; }
