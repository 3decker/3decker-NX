// Recorded routes for the smoke test (peanuts-docs/development/android/ROUTES.md): DM_PAD_ROUTE=<file> names a short list of controller steps that hle_hid.c plays into
// player 1's pad through dm_pad_hook. This header is the route itself, plain C with no host state: pad_route_parse reads the file's text, pad_route_at says what the route
// holds at a time; hle_hid.c supplies the time (seconds since the game's first controller read) and the file. dm/host/tests/t_pad_route.c tests it.
//
// One step a line; '#' starts a comment; blank lines are skipped. A line may begin with a time in seconds (the step's start); without one the step starts where the
// previous step (or wait) ended:
//   [<seconds>] press <name>              the button (or stick direction) for PAD_ROUTE_PRESS seconds
//   [<seconds>] hold <name> <seconds>     the button or stick direction for that long
//   [<seconds>] wait <seconds>            nothing; the next untimed step starts that much later
// Names: A B X Y L R ZL ZR PLUS MINUS (buttons, ORed with whatever else player 1 holds) and up down left right (the left stick at full tilt, replacing the left stick
// while the step lasts); case does not matter
#pragma once
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#define PAD_ROUTE_STEPS 256
#define PAD_ROUTE_PRESS 0.1
typedef struct { double at, len; uint64_t btn; int32_t lx, ly; int stick; } pad_route_step;
typedef struct { pad_route_step s[PAD_ROUTE_STEPS]; int n; int bad, first_bad; } pad_route;   // bad: lines not understood (first_bad: the first one's number, from 1)

static int pad_route_ieq(const char *a, size_t n, const char *b) {   // the n characters at a are b, ignoring ASCII case
    if (strlen(b) != n) return 0;
    for (size_t i = 0; i < n; i++) { char x = a[i], y = b[i]; if (x >= 'a' && x <= 'z') x = (char)(x - 32); if (y >= 'a' && y <= 'z') y = (char)(y - 32); if (x != y) return 0; }
    return 1;
}
// A name into the step's buttons or stick; 0 for an unknown name
static int pad_route_name(const char *w, size_t n, pad_route_step *st) {
    static const struct { const char *name; uint64_t bit; } btns[] = {
        {"A", 1u << 0}, {"B", 1u << 1}, {"X", 1u << 2}, {"Y", 1u << 3}, {"L", 1u << 6}, {"R", 1u << 7},
        {"ZL", 1u << 8}, {"ZR", 1u << 9}, {"PLUS", 1u << 10}, {"MINUS", 1u << 11},
    };
    for (size_t i = 0; i < sizeof btns / sizeof *btns; i++) if (pad_route_ieq(w, n, btns[i].name)) { st->btn = btns[i].bit; return 1; }
    static const struct { const char *name; int32_t x, y; } dirs[] = { {"up", 0, 32767}, {"down", 0, -32767}, {"left", -32767, 0}, {"right", 32767, 0} };   // y up, as the game's sticks
    for (size_t i = 0; i < sizeof dirs / sizeof *dirs; i++) if (pad_route_ieq(w, n, dirs[i].name)) { st->stick = 1; st->lx = dirs[i].x; st->ly = dirs[i].y; return 1; }
    return 0;
}
static const char *pad_route_word(const char *p, const char *end, size_t *n) {   // the next word in [p, end): its start, its length in *n (0: none)
    while (p < end && (*p == ' ' || *p == '\t' || *p == '\r')) p++;
    const char *w = p; while (p < end && *p != ' ' && *p != '\t' && *p != '\r') p++;
    *n = (size_t)(p - w); return w;
}
static int pad_route_num(const char *w, size_t n, double *v) {   // a non-negative number of seconds
    char buf[32]; if (!n || n >= sizeof buf) return 0;
    memcpy(buf, w, n); buf[n] = 0; char *e; double d = strtod(buf, &e);
    if (*e || !(d >= 0) || d > 1e7) return 0;
    *v = d; return 1;
}
// The route in text into r; returns the number of steps. Lines it cannot read are counted in r->bad and skipped
static int pad_route_parse(const char *text, pad_route *r) {
    memset(r, 0, sizeof *r);
    double cursor = 0; int line = 0;
    for (const char *p = text; p && *p; ) {
        const char *eol = strchr(p, '\n'), *end = eol ? eol : p + strlen(p); line++;
        const char *hash = memchr(p, '#', (size_t)(end - p)); if (hash) end = hash;
        size_t n; const char *w = pad_route_word(p, end, &n);
        int ok = 1;
        if (n) {
            double at = cursor, v;
            if (pad_route_num(w, n, &v)) { at = v; w = pad_route_word(w + n, end, &n); }
            pad_route_step st = {0}; st.at = at;
            size_t an, bn, xn; const char *a = pad_route_word(w + n, end, &an), *b = pad_route_word(a + an, end, &bn);
            pad_route_word(b + bn, end, &xn);   // a third word: too many for any step
            if (pad_route_ieq(w, n, "press") && an && !bn) { ok = pad_route_name(a, an, &st); st.len = PAD_ROUTE_PRESS; }
            else if (pad_route_ieq(w, n, "hold") && an && bn && !xn) ok = pad_route_name(a, an, &st) && pad_route_num(b, bn, &st.len) && st.len > 0;
            else if (pad_route_ieq(w, n, "wait") && an && !bn) { ok = pad_route_num(a, an, &v); if (ok) cursor = at + v; }
            else ok = 0;
            if (ok && !pad_route_ieq(w, n, "wait")) {
                if (r->n < PAD_ROUTE_STEPS) { r->s[r->n++] = st; cursor = st.at + st.len; } else ok = 0;
            }
            if (!ok && !r->bad++) r->first_bad = line;
        }
        p = eol ? eol + 1 : NULL;
    }
    return r->n;
}
// What the route holds t seconds in: its buttons (ORed over every active step), and the left stick when a stick step is active (the step listed last wins); returns
// whether any step is active. A step is active from its start up to, not including, its end
static int pad_route_at(const pad_route *r, double t, uint64_t *btn, int *stick, int32_t *lx, int32_t *ly) {
    int any = 0; *btn = 0; *stick = 0;
    for (int i = 0; i < r->n; i++) {
        const pad_route_step *s = &r->s[i];
        if (t < s->at || t >= s->at + s->len) continue;
        any = 1; *btn |= s->btn;
        if (s->stick) { *stick = 1; *lx = s->lx; *ly = s->ly; }
    }
    return any;
}
// The route's end: the time its last step lets go
static double pad_route_end(const pad_route *r) { double e = 0; for (int i = 0; i < r->n; i++) if (r->s[i].at + r->s[i].len > e) e = r->s[i].at + r->s[i].len; return e; }
