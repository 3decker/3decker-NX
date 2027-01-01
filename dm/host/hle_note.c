// 3DECKER-NX: the calls a game made to services the host answers "not available", and its own last log lines, written once when the player stops it (hle_note.h).
#ifndef LOG   // the unit test (t_hle_note.c) brings its own
#include "dm.h"
#endif
#include "hle_note.h"
#include <pthread.h>
#include <stdio.h>
#include <string.h>
uint64_t now_ns(void);
static _Atomic(hle_note_t *) g_notes;
void hle_note_hit(hle_note_t *e) {
    atomic_fetch_add_explicit(&e->n, 1, memory_order_relaxed);
    atomic_store_explicit(&e->last_ns, now_ns(), memory_order_relaxed);
    if (atomic_load_explicit(&e->listed, memory_order_relaxed) || atomic_exchange(&e->listed, 1)) return;   // the first call puts it in the list; nothing leaves it
    e->next = atomic_load(&g_notes);
    while (!atomic_compare_exchange_weak(&g_notes, &e->next, e)) {}
}
// The game's own lines: the middle of a long log is not sent with a report, and what the game said before it began to wait is there
#define LINES 24
#define LINE_MAX_ 200
static char g_line[LINES][LINE_MAX_]; static uint64_t g_line_ns[LINES]; static unsigned g_nline;
static pthread_mutex_t g_line_mu = PTHREAD_MUTEX_INITIALIZER;
static char g_said[4][600]; static unsigned g_nsaid;   // the newest ones again, longer: no line of a report, only what hle_note_last gives the check of the game's files
void hle_note_game_line(const char *s, size_t n) {
    size_t m = n < sizeof g_said[0] ? n : sizeof g_said[0] - 1;
    if (n >= LINE_MAX_) { n = LINE_MAX_ - 1; while (n && ((unsigned char)s[n] & 0xc0) == 0x80) n--; }   // never half a character
    uint64_t t = now_ns();
    pthread_mutex_lock(&g_line_mu);
    char *w = g_said[g_nsaid++ % 4]; memcpy(w, s, m); w[m] = 0;
    unsigned k = g_nline++ % LINES;
    memcpy(g_line[k], s, n); g_line[k][n] = 0; g_line_ns[k] = t;
    for (char *c = g_line[k]; *c; c++) if (*c == '\n' || *c == '\r') *c = ' ';
    pthread_mutex_unlock(&g_line_mu);
}
void hle_note_last(char *out, size_t n) {   // the last four, the newest first. No wait: another thread may have the lock as the game stops
    if (!n) return;
    *out = 0; if (pthread_mutex_trylock(&g_line_mu)) return;
    size_t w = 0;
    for (unsigned i = 0; i < 4 && i < g_nsaid && w < n; i++) { int k = snprintf(out + w, n - w, "%s\n", g_said[(g_nsaid - 1 - i) % 4]); if (k < 0) break; w += (size_t)k; }
    pthread_mutex_unlock(&g_line_mu);
}
void hle_note_report(void) {
    static _Atomic int done;
    if (atomic_exchange(&done, 1)) return;
    uint64_t now = now_ns();
    const hle_note_t *v[96]; int n = 0;
    for (const hle_note_t *e = atomic_load(&g_notes); e && n < 96; e = e->next) {   // the most recent call first
        int i = n++;
        for (; i && atomic_load(&v[i - 1]->last_ns) < atomic_load(&e->last_ns); i--) v[i] = v[i - 1];
        v[i] = e;
    }
    char b[420]; size_t w = 0;   // a report cuts a line at 500 characters
    for (int i = 0; i < n; i++) {
        uint64_t t = atomic_load(&v[i]->last_ns); char one[120];
        int k = snprintf(one, sizeof one, "%s %llu (%.1f s ago)", v[i]->name, (unsigned long long)atomic_load(&v[i]->n), now > t ? (double)(now - t) / 1e9 : 0.0);
        if (k < 0) continue;
        if (k >= (int)sizeof one) k = (int)sizeof one - 1;
        if (w && w + (size_t)k + 3 > sizeof b) { LOG("[asked] %s", b); w = 0; }
        w += (size_t)snprintf(b + w, sizeof b - w, "%s%s", w ? "; " : "", one);
    }
    if (w) LOG("[asked] %s", b);
    else LOG("[asked] no call to a service the host does not have");
    pthread_mutex_lock(&g_line_mu);
    for (unsigned i = g_nline > LINES ? g_nline - LINES : 0; i < g_nline; i++) {
        uint64_t t = g_line_ns[i % LINES];
        LOG("[asked] the game's line, %.1f s ago: %s", now > t ? (double)(now - t) / 1e9 : 0.0, g_line[i % LINES]);
    }
    pthread_mutex_unlock(&g_line_mu);
}
