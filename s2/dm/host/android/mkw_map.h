// SPDX-License-Identifier: MIT
// Mario Kart World's map as its 2D layer draws it, free of the host for its unit test (dm/host/tests/t_android_mkwmap.c): which nn::ui2d panes are the map and the racers' icons,
// and where the icons are on it. From Alpine 2.0.840 (android/NOTICE.md); changed here: every pane but the one being drawn is read through a guarded read (mkm_get), never by its
// address, so a pane that went away meanwhile ends the look instead of the game.
// Pane layout (nn::ui2d::Pane, main 1.8.0 and 1.9.0; adriadam10's mkw-recomp, MIT, runtime/core/boot/patches.c): next pane beside it +0x10 (the address of that pane's +8), parent
// +0x18, first child +0x28, size +0x50 (2 floats), shown +0x58 (bit 0), global matrix +0x70 (3x4, row-major, canvas units from the centre, y up), name +0xb0 (24 bytes).
// A racer's icon is a layout of its own (MapIcon_00) under the map: the pane below its RootPane carries it to the map in a race; in free roam that pane stays at 0,0 and a pane below
// it does. One such layout can be drawn once for every racer, moved in between (24 faces a frame, one RootPane), so an icon is told by its turn in the frame, not by its panes, and is
// known again in the next frame by its face and its place. The race's map is MiniMap_01's P_Map_00, free roam's round one SubMonitor's P_SubMonitor_00.
#ifndef MKW_MAP_H
#define MKW_MAP_H
#include <math.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>
enum { MKM_NONE, MKM_RACE, MKM_ROAM };
enum { MKM_BIG = 450 };   // half of the largest map (the courses' own pictures are at most 560 x 798 canvas units)
enum { MKM_NEAR = 160 };  // an icon's picture lies this near to the map at most: anything else is passed over before its parents are looked at
enum { MKM_HEAD = 10 };   // the numbers before the icons'
enum { MKM_ICONS = 48, MKM_HOLD_MS = 250 };   // an icon not drawn for that long is gone (a frame takes 17 to 67 ms)
enum { MKM_RACER, MKM_ITEM, MKM_YOU };   // an icon's kind; MKM_YOU: a racer with the arrow that shows the way it looks (P_Bearing_00), the player's

typedef int (*mkm_rd)(uint64_t a, void *out, size_t n);   // 0 when all of it was read
// What is looked at of one pane, copied out
typedef struct { uint64_t at, next, parent, kids; float size[2], g[12]; int shown; char name[25]; } mkm_node;
enum { MKM_FROM = 0x10, MKM_TO = 0xc8 };   // the part of a pane that mkm_node comes from
static inline int mkm_addr(uint64_t a, unsigned align) { return a >= 0x10000 && !(a >> 48) && !(a & (align - 1)); }
static inline void mkm_take(mkm_node *o, uint64_t p, const unsigned char *b) {   // b: the pane's bytes MKM_FROM to MKM_TO
    #define AT(off) (b + (off) - MKM_FROM)
    o->at = p; memcpy(&o->next, AT(0x10), 8); memcpy(&o->parent, AT(0x18), 8); memcpy(&o->kids, AT(0x28), 8);
    memcpy(o->size, AT(0x50), 8); o->shown = *AT(0x58) & 1; memcpy(o->g, AT(0x70), 48); memcpy(o->name, AT(0xb0), 24); o->name[24] = 0;
    #undef AT
}
static inline int mkm_get(uint64_t p, mkm_rd rd, mkm_node *o) {
    unsigned char b[MKM_TO - MKM_FROM];
    if (!mkm_addr(p, 8) || rd(p + MKM_FROM, b, sizeof b)) return 0;
    mkm_take(o, p, b); return 1;
}
static inline int mkm_is(const mkm_node *p, const char *n) { return !strcmp(p->name, n); }

typedef struct { uint64_t root; int kind; float x, y, w; uint64_t order, at; char face[48]; } mkm_icon;   // at in ns
// cur: the icons of the frame being drawn, seen: the panes of its last one so far. ic: the icons as last drawn, each in the place it keeps
typedef struct { int mode; float x0, y0, x1, y1, m[4]; uint64_t at; mkm_icon ic[MKM_ICONS], cur[MKM_ICONS]; int ncur, nseen, most; uint64_t seen[12], order; } mkm_state;
static inline int mkm_in(const mkm_state *s, float x, float y, float m) { return x >= s->x0 - m && x <= s->x1 + m && y >= s->y0 - m && y <= s->y1 + m; }

// The frame's icons are all there: each goes on in the place of the one it was, by its face first (the nearest of several), else by where it is
static inline void mkm_frame(mkm_state *s, uint64_t now) {
    char used[MKM_ICONS] = {0}, done[MKM_ICONS] = {0}; float side = s->x1 - s->x0 > s->y1 - s->y0 ? s->x1 - s->x0 : s->y1 - s->y0;
    for (int pass = 0; pass < 3; pass++) for (int c = 0; c < s->ncur; c++) if (!done[c]) {
        mkm_icon *q = &s->cur[c]; int best = -1; float bd = pass == 0 ? 1e9f : side * .08f; uint64_t old = UINT64_MAX;
        for (int i = 0; i < MKM_ICONS; i++) if (!used[i]) {
            const mkm_icon *e = &s->ic[i]; int live = e->at && now - e->at < 1000000000ull;
            if (pass == 2) { uint64_t a = live ? e->at : 0; if (a < old) { old = a; best = i; } continue; }
            if (!live || (e->kind == MKM_ITEM) != (q->kind == MKM_ITEM) || (pass == 0 && (!q->face[0] || strcmp(q->face, e->face)))) continue;
            float d = hypotf(e->x - q->x, e->y - q->y); if (d < bd) { bd = d; best = i; }
        }
        if (best >= 0) { s->ic[best] = *q; used[best] = done[c] = 1; }
    }
    if (s->ncur > s->most) s->most = s->ncur;
    s->ncur = s->nseen = 0;
}
static inline mkm_icon *mkm_last(mkm_state *s) { return s->ncur ? &s->cur[s->ncur - 1] : NULL; }

// A pane is being drawn. Returns 1 the map, 2 an icon, 0 neither
static inline int mkm_pane(mkm_state *s, const mkm_node *p, mkm_rd rd, uint64_t now) {
    const float *g = p->g, *sz = p->size;
    float hw = (fabsf(g[0]) * sz[0] + fabsf(g[1]) * sz[1]) / 2, hh = (fabsf(g[4]) * sz[0] + fabsf(g[5]) * sz[1]) / 2;
    if (!isfinite(g[3]) || !isfinite(g[7]) || !isfinite(hw) || !isfinite(hh)) return 0;
    int race = mkm_is(p, "P_Map_00"), roam = mkm_is(p, "P_SubMonitor_00");
    if (race || roam) {
        if (hw < 8 || hh < 8 || hw > MKM_BIG || hh > MKM_BIG) return 0;   // (the menus' whole-screen course picture is a P_Map_00 too)
        mkm_frame(s, now);   // (the map is drawn below its icons: a new frame)
        s->mode = race ? MKM_RACE : MKM_ROAM; s->x0 = g[3] - hw; s->x1 = g[3] + hw; s->y0 = g[7] - hh; s->y1 = g[7] + hh; s->at = now;
        // How the picture lies in that rectangle: the pane may be turned (a race's map is turned so that it fits its corner), so a place u, v on the picture, from its middle, is
        // m[0] u + m[1] v, m[2] u + m[3] v on the rectangle, from its middle, both downwards
        s->m[0] = g[0] * sz[0] / (2 * hw); s->m[1] = -g[1] * sz[1] / (2 * hw); s->m[2] = -g[4] * sz[0] / (2 * hh); s->m[3] = g[5] * sz[1] / (2 * hh);
        return 1;
    }
    if (!s->mode || now - s->at > MKM_HOLD_MS * 1000000ull || hw > 120 || !mkm_in(s, g[3], g[7], MKM_NEAR)) return 0;
    mkm_node top = *p, up, big; uint64_t root = 0; int have = 0;   // the pane below the nearest RootPane, and that RootPane; big: the one that holds a racer's pictures
    for (int i = 0; i < 12; i++) {
        if (!mkm_get(top.parent, rd, &up)) return 0;
        if (mkm_is(&up, "RootPane")) { root = up.at; break; }
        if (mkm_is(&up, "N_BigSmall_00")) { big = up; have = 1; }
        top = up;
    }
    if (!root) return 0;
    int all = mkm_is(&top, "N_All_00"), item = mkm_is(&top, "N_Root_00");
    if (!all && !item) return 0;
    if (all && !have && p->parent == top.at && (mkm_is(p, "P_Icon_00") || mkm_is(p, "P_glow_00"))) item = 1;   // (something lying or flying about; a racer's are under N_BigSmall_00)
    if (!strncmp(p->name, "P_explosion", 11)) return 0;
    float x = top.g[3], y = top.g[7];
    if (s->mode == MKM_ROAM && x == 0 && y == 0) { if (hw > 60) return 0; const float *u = have ? big.g : g; x = u[3]; y = u[7]; }
    if (!isfinite(x) || !isfinite(y) || !mkm_in(s, x, y, 24)) return 0;
    mkm_icon *e = mkm_last(s); int again = e && e->root == root && e->x == x && e->y == y;   // another picture of the icon being drawn
    for (int i = 0; again && i < s->nseen; i++) again = s->seen[i] != p->at;
    if (!again) {
        if (s->ncur == MKM_ICONS) return 0;
        e = &s->cur[s->ncur++]; memset(e, 0, sizeof *e); s->nseen = 0; e->root = root; e->x = x; e->y = y; e->kind = item ? MKM_ITEM : MKM_RACER; e->order = ++s->order;
    }
    if (s->nseen < 12) s->seen[s->nseen++] = p->at;
    if (2 * hw > e->w) e->w = 2 * hw;
    if (!item && (mkm_is(p, "P_Bearing_00") || mkm_is(p, "P_Bearing_01"))) e->kind = MKM_YOU;
    e->at = now;
    return 2;
}

// The state as numbers: mode, the map's rectangle as shares of the 16:9 picture from its top left (x, y, w, h), the number of icons, how the picture lies in it (m), then id, kind, u, v
// (shares of the map from its top left), size (share of the map's height) and draw order (0 the first drawn) of each. Returns how many numbers
static inline int mkm_read(const mkm_state *s, uint64_t now, float *o, int max) {
    if (max < MKM_HEAD) return 0;
    memset(o, 0, MKM_HEAD * sizeof *o);
    if (!s->mode || now - s->at > MKM_HOLD_MS * 1000000ull) return MKM_HEAD;
    float mw = s->x1 - s->x0, mh = s->y1 - s->y0; int n = 0;
    o[0] = (float)s->mode; o[1] = (s->x0 + 960) / 1920; o[2] = (540 - s->y1) / 1080; o[3] = mw / 1920; o[4] = mh / 1080; memcpy(o + 6, s->m, sizeof s->m);
    for (int i = 0; i < MKM_ICONS && MKM_HEAD + (n + 1) * 6 <= max; i++) {
        const mkm_icon *e = &s->ic[i]; if (!e->at || now - e->at > MKM_HOLD_MS * 1000000ull) continue;
        int rank = 0; for (int k = 0; k < MKM_ICONS; k++) rank += s->ic[k].at && now - s->ic[k].at <= MKM_HOLD_MS * 1000000ull && s->ic[k].order < e->order;
        float *q = o + MKM_HEAD + n++ * 6; q[0] = (float)i; q[1] = (float)e->kind; q[2] = (e->x - s->x0) / mw; q[3] = (s->y1 - e->y) / mh; q[4] = e->w / mh; q[5] = (float)rank;
    }
    o[5] = (float)n; return MKM_HEAD + n * 6;
}
#endif
