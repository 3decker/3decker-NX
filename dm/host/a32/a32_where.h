/* 3DECKER-NX: DM_A32_WHERE: what the main thread of a 32-bit game spends its time on. About 100 times a second its place is noted (the game's translated code, a host function
   or svc, or not running at all), and every so often one line gives the shares. It tells whether faster translated code would help a slow game, or whether the time goes
   elsewhere. No host or guest calls here: tests/t_a32_where.c runs the same code on a PC */
#pragma once
#include <stdint.h>
#include <stdio.h>
#include <string.h>

enum { WHERE_TOP = 24 };
typedef struct { const char *what; uint32_t num, n; } where_top;
typedef struct { uint32_t n, game, host, wait, lost; where_top top[WHERE_TOP]; } where_count;

/* the text of /proc/self/task/<tid>/stat: 1 the thread runs or could (R), 0 it waits (for a lock, a sleep, a page from storage), -1 not understood.
   The name before the state is in brackets and may hold any character, brackets too */
static inline int where_running(const char *stat) {
    const char *p = strrchr(stat, ')');
    if (!p || p[1] != ' ' || !p[2]) return -1;
    return p[2] == 'R';
}

/* one look: in_host as where_enter and where_leave have it, what and num the function or svc it is in */
static inline void where_look(where_count *w, int in_host, const char *what, uint32_t num, int running) {
    if (running < 0) { w->lost++; return; }
    w->n++;
    if (!running) { w->wait++; return; }
    if (!in_host) { w->game++; return; }
    w->host++;
    for (int i = 0; what && i < WHERE_TOP; i++) {
        where_top *t = &w->top[i];
        if (!t->what) { t->what = what; t->num = num; }
        if (t->num == num && !strcmp(t->what, what)) { t->n++; return; }
    }
}

/* the line, without its prefix; cpu_ms: the thread's processor time in the same ms. The three shares add up to 100 but for rounding. 0: there was nothing to count */
static inline int where_line(char *out, size_t size, const where_count *w, double ms, double cpu_ms) {
    if (!w->n || ms <= 0) return 0;
    const where_top *t = &w->top[0];
    for (int i = 1; i < WHERE_TOP; i++) if (w->top[i].n > t->n) t = &w->top[i];
    char most[96] = "";
    if (t->n) {
        if (!strcmp(t->what, "svc")) snprintf(most, sizeof most, " (most: svc %#x, %.0f %%)", t->num, 100.0 * t->n / w->n);
        else snprintf(most, sizeof most, " (most: %.60s, %.0f %%)", t->what, 100.0 * t->n / w->n);
    }
    snprintf(out, size, "main thread, last %.0f s: the game's translated code %.0f %%, host functions %.0f %%%s, waiting %.0f %%; its CPU time %.0f %%; %u looks",
             ms / 1000, 100.0 * w->game / w->n, 100.0 * w->host / w->n, most, 100.0 * w->wait / w->n, 100 * cpu_ms / ms, w->n);
    return 1;
}
