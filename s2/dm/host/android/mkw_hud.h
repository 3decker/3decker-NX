// SPDX-License-Identifier: MIT
// Mario Kart World's race HUD as its 2D layer draws it, for the companion screen, free of the host for its unit test (dm/host/tests/t_android_mkwhud.c): what an nn::ui2d pane
// shows, by its own name, the pane it is under and its size as the game's layout files have them (Lap_00, Coin_00, RankNumber_00, IconItem_00, Timer_00: each part is a layout of
// its own whose tree ends at its own RootPane, so the part panes RaceInfo_1 names, L_Lap_00 and the others, are never above them), a text box's own text, and the name of the
// texture a picture shows. Nothing is read off the picture and nothing is written. From Alpine 2.0.840 (android/NOTICE.md); changed here: guarded reads for every pane (mkw_map.h
// mkm_get), and a clock's digit is kept with its text (Alpine read its pane's name again later, from the companion's thread, when the pane could be gone).
// Fields of nn::ui2d as main 1.9.0 has them. A text box's draw passes none of sead_wide.c's gates (its glyphs are drawn by nn::font), so the numbers are read from the panes beside the
// plate that is drawn under them
#ifndef MKW_HUD_H
#define MKW_HUD_H
#include "mkw_map.h"
#include <stdio.h>
#include <stdlib.h>
enum { MKH_NONE, MKH_RANK, MKH_LAP, MKH_LAPS, MKH_COIN, MKH_ITEM, MKH_TIME, MKH_FACE, MKH_OTHER, MKH_KINDS };
enum { MKH_N = 64, MKH_HOLD_MS = 350, MKH_TEXT = 16, MKH_NAME = 48 };
// One pane that was drawn: a text box's text, or the name of a picture's texture. digit: which of a clock's eight boxes
typedef struct { uint64_t pane, at; int kind, digit; float x, y, w; char text[MKH_TEXT], name[MKH_NAME]; } mkh_ent;
typedef struct { mkh_ent e[MKH_N]; } mkh_state;
static inline int mkh_near(float a, float b) { return fabsf(a - b) <= 6; }

// What a pane is; up: the pane it is under, NULL when that is not known. A number's size tells the lap (75) from the coins (100) and the balloons (120): all three are T_Num_00 under N_All_00
static inline int mkh_kind(const mkm_node *p, const mkm_node *up) {
    const char *n = p->name;
    if (n[0] == 'P') {
        if (mkm_is(p, "P_PictureIcon_00")) return MKH_ITEM;
        if (mkm_is(p, "P_Rank24_00") || mkm_is(p, "P_Top3_00") || mkm_is(p, "P_Top3_01")) return MKH_RANK;
        return MKH_NONE;
    }
    if (n[0] != 'T') return MKH_NONE;
    if (mkm_is(p, "T_Denominator_00")) return MKH_LAPS;
    if (strncmp(n, "T_Num_0", 7)) return MKH_NONE;
    float w = p->size[0];
    if (up && mkm_is(p, "T_Num_00") && mkm_is(up, "N_All_00")) return mkh_near(w, 75) ? MKH_LAP : mkh_near(w, 100) ? MKH_COIN : MKH_OTHER;
    if (up && mkm_is(p, "T_Num_00") && mkm_is(up, "N_Number_00")) return MKH_COIN;   // (a coin battle's)
    if (up && mkm_is(up, "N_Num_00") && mkh_near(w, 70)) return MKH_TIME;
    return MKH_OTHER;
}

// A text box: its characters' address +0xd8, how many +0x112 (u16), and whether they are 4 bytes each instead of 2 +0x117
enum { MKH_TB_STR = 0xd8, MKH_TB_LEN = 0x112, MKH_TB_WIDE = 0x117, MKH_RAW = 24 };
// The game's own text box (TextBoxExt) leaves those characters at 0 and keeps its glyphs: their array +0x1e0, its room +0x1d8, how many +0x20c, 16 bytes each, the character from bit 11
// of the word at +8 (main 1.9.0: main+0x326b88 draws them); the text they were made from, where it is a plain one, at +0x200 (2 bytes each), its length +0x208
enum { MKH_TX_ROOM = 0x1d8, MKH_TX_GLYPHS = 0x1e0, MKH_TX_SRC = 0x200, MKH_TX_COUNT = 0x20c };
// To ASCII: digits, letters and signs. The game's own glyphs (U+E000 on: the coin) and tags (U+000E group, type, size in bytes, that many bytes; U+000F group, type) are left out
static inline int mkh_ascii(const uint32_t *raw, int n, int unit, char *out) {
    int o = 0;
    for (int i = 0; i < n && raw[i]; i++) {
        uint32_t c = raw[i];
        if (c == 0xe) { i += 3; if (i < n) { uint32_t k = raw[i] / (uint32_t)unit; if (k >= (uint32_t)n) break; i += (int)k; } continue; }
        if (c == 0xf) { i += 2; continue; }
        if (c >= 0xff01 && c <= 0xff5e) c -= 0xfee0;   // full width
        if (c > 0x20 && c <= 0x7e && o < MKH_TEXT - 1) out[o++] = (char)c;
    }
    out[o] = 0; return o;
}
static inline int mkh_chars(uint64_t a, int n, int unit, mkm_rd rd, uint32_t *raw) {
    unsigned char b[MKH_RAW * 4]; if (n > MKH_RAW) n = MKH_RAW;
    if (n < 1 || !mkm_addr(a, (unsigned)unit) || rd(a, b, (size_t)n * (size_t)unit)) return 0;
    for (int i = 0; i < n; i++) { uint16_t h; if (unit == 4) memcpy(&raw[i], b + 4 * i, 4); else { memcpy(&h, b + 2 * i, 2); raw[i] = h; } }
    return n;
}
// The text of the text box at p; its characters as they are go to raw (MKH_RAW of them), for the log. Returns how many (0: none, or not to be read)
static inline int mkh_text(uint64_t p, mkm_rd rd, char *out, uint32_t *raw) {
    uint8_t wide; uint16_t len; uint32_t c[2]; uint64_t a; out[0] = 0;
    if (rd(p + MKH_TB_WIDE, &wide, 1) || rd(p + MKH_TB_LEN, &len, 2) || rd(p + MKH_TB_STR, &a, 8)) return 0;
    int unit = wide ? 4 : 2, n = mkh_chars(a, len, unit, rd, raw);
    if (n && mkh_ascii(raw, n, unit, out)) return n;
    if (!rd(p + MKH_TX_GLYPHS, &a, 8) && mkm_addr(a, 8) && !rd(p + MKH_TX_ROOM, &c[0], 4) && !rd(p + MKH_TX_COUNT, &c[1], 4) && c[1] >= 1 && c[1] <= 256 && c[0] >= c[1] && c[0] <= 4096) {
        uint32_t g[MKH_RAW * 4]; int k = c[1] > MKH_RAW ? MKH_RAW : (int)c[1];
        if (!rd(a, g, (size_t)k * 16)) { for (int i = 0; i < k; i++) raw[i] = g[4 * i + 2] >> 11; if (mkh_ascii(raw, k, 2, out)) return k; n = k; }
    }
    uint32_t own[MKH_RAW]; int m = 0;
    if (!rd(p + MKH_TX_SRC, &a, 8) && !rd(p + MKH_TX_SRC + 8, &c[0], 4) && c[0] >= 1 && c[0] <= 256) m = mkh_chars(a, (int)c[0], 2, rd, own);
    if (m && mkh_ascii(own, m, 2, out)) { memcpy(raw, own, (size_t)m * 4); return m; }
    return n;
}

// A texture's name is part of a file's name later (mkw_pic.h): letters, digits and _ . ^ - only
static inline int mkh_plain(const char *b, int n) {
    for (int i = 0; i < n; i++) { char c = b[i]; if (!((c >= '0' && c <= '9') || (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || c == '_' || c == '.' || c == '^' || c == '-')) return 0; }
    return n > 0;
}
// The name in the texture record at a ("BRTI", its name's address at +0x60: a length of 2 bytes, then the characters); 0 when a is none
static inline int mkh_brti(uint64_t a, mkm_rd rd, char *out) {
    uint32_t m; uint64_t s; uint16_t n; char b[MKH_NAME + 1];
    if (!mkm_addr(a, 8) || rd(a, &m, 4) || m != 0x49545242 || rd(a + 0x60, &s, 8) || !mkm_addr(s, 2) || rd(s, &n, 2) || !n || n >= MKH_NAME || rd(s + 2, b, n) || !mkh_plain(b, n)) return 0;
    memcpy(out, b, n); out[n] = 0; return 1;
}
// The place in a texture's name: Rank_USen_05_00 is 5; 0: none
static inline int mkh_place(const char *n) {
    int v; if (strncmp(n, "Rank", 4)) return 0;
    const char *q = strchr(n, '_'); q = q ? strchr(q + 1, '_') : NULL;
    return q && sscanf(q + 1, "%d", &v) == 1 && v >= 1 && v <= 24 ? v : 0;
}
static inline int mkh_fits(int kind, const char *n) { return kind == MKH_ITEM ? !strncmp(n, "Icon", 4) : kind == MKH_RANK ? mkh_place(n) > 0 : kind == MKH_FACE && !strncmp(n, "MapIcon_", 8); }
// The name of a picture pane's texture; 0 when it cannot be told. The picture's material is at +0xd8, the material's textures at its +0x18 (16 bytes each, the nn::ui2d::TextureInfo at +8,
// their number in the low 2 bits of +0x14). A texture of the layout's own file is a ResourceTextureInfo, its record at +0x10. One the game loads by name while it runs (a place's digits, a
// racer's face) is a PlacementTextureInfo, which knows no name: it lies at +0x48 of the entry of the game's own texture cache, and the entry begins with its name's address
static inline int mkh_tex(uint64_t p, int kind, mkm_rd rd, char *out) {
    uint64_t mat, t, v[8]; uint32_t cnt; char b[MKH_NAME];
    out[0] = 0;
    if (rd(p + 0xd8, &mat, 8) || !mkm_addr(mat, 8) || rd(mat + 0x14, &cnt, 4) || !(cnt &= 3) || rd(mat + 0x18, &t, 8) || !mkm_addr(t, 8) || rd(t, v, cnt * 16)) return 0;
    for (uint32_t i = 0; i < cnt; i++) {
        uint64_t ti = v[2 * i + 1], rec, s;
        if (!mkm_addr(ti, 8)) continue;
        if (!rd(ti + 0x10, &rec, 8) && mkh_brti(rec, rd, out)) { if (mkh_fits(kind, out)) return 1; continue; }
        if (rd(ti - 0x48, &s, 8) || !mkm_addr(s, 1)) continue;
        int n = 0, end = 0;   // (8 at a time: the name may end just before a page that is not there)
        while (!end && n < MKH_NAME && !rd(s + (uint64_t)n, b + n, 8)) for (int k = 0; k < 8 && !end; k++) { if (b[n]) n++; else end = 1; }
        if (!end || !mkh_plain(b, n)) continue;
        memcpy(out, b, (size_t)n); out[n] = 0; if (mkh_fits(kind, out)) return 1;
    }
    return 0;
}

// The plate drawn under a number of the race: the lap's, the coins', the clock's
static inline int mkh_plate(const mkm_node *p) { return !strncmp(p->name, "P_Base_0", 8) || !strncmp(p->name, "W_Base_0", 8); }
// The number boxes beside a plate (the panes under up, the pane it is under, and those of an N_Num_00 there), the visible ones, into out. The list of a pane's children ends at the pane's own
// +0x20. what: the kind of each
static inline int mkh_boxes(const mkm_node *up, mkm_rd rd, mkm_node *out, int *what, int max, int deep) {
    uint64_t end = up->at + 0x20, a = up->kids; int n = 0;
    for (int i = 0; i < 24 && a != end && mkm_addr(a, 8) && n < max; i++) {
        mkm_node q; if (!mkm_get(a - 8, rd, &q) || q.parent != up->at) break;
        a = q.next;
        if (!q.shown) continue;
        int k = mkh_kind(&q, up); if (k == MKH_LAP || k == MKH_LAPS || k == MKH_COIN || k == MKH_TIME) { what[n] = k; out[n++] = q; }
        else if (!deep && mkm_is(&q, "N_Num_00")) n += mkh_boxes(&q, rd, out + n, what + n, max - n, 1);
    }
    return n;
}
static inline mkh_ent *mkh_put(mkh_state *h, const mkm_node *p, int kind, uint64_t now) {
    mkh_ent *e = NULL, *old = &h->e[0];
    for (int i = 0; i < MKH_N; i++) { if (h->e[i].pane == p->at) { e = &h->e[i]; break; } if (h->e[i].at < old->at) old = &h->e[i]; }
    if (!e) { e = old; memset(e, 0, sizeof *e); }
    const float *g = p->g, *sz = p->size;
    e->pane = p->at; e->kind = kind; e->at = now; e->x = g[3]; e->y = g[7]; e->w = fabsf(g[0]) * sz[0] + fabsf(g[1]) * sz[1];
    e->digit = kind == MKH_TIME ? p->name[7] - '0' : -1;
    return e;
}
static inline int mkh_live(const mkh_ent *e, uint64_t now) { return e->at && now - e->at <= MKH_HOLD_MS * 1000000ull; }
static inline int mkh_rank(const mkh_state *h, uint64_t now) {
    int r = 0; uint64_t at = 0;
    for (int i = 0; i < MKH_N; i++) { const mkh_ent *e = &h->e[i]; if (e->kind != MKH_RANK || !mkh_live(e, now)) continue; int k = mkh_place(e->name); if (k && e->at >= at) { r = k; at = e->at; } }
    return r;
}
// The digits of the newest text of a kind as a number; -1: none
static inline int mkh_number(const mkh_state *h, int kind, uint64_t now) {
    int r = -1; uint64_t at = 0;
    for (int i = 0; i < MKH_N; i++) {
        const mkh_ent *e = &h->e[i]; if (e->kind != kind || !mkh_live(e, now) || e->at < at) continue;
        int v = 0, d = 0; for (const char *c = e->text; *c; c++) if (*c >= '0' && *c <= '9' && d < 6) { v = v * 10 + *c - '0'; d++; }
        if (d) { r = v; at = e->at; }
    }
    return r;
}
// The items held, the larger slot (the one that is used next) first, and with warn the one coming from behind (its icon stands at the foot of the picture). Names of textures
static inline int mkh_items(const mkh_state *h, uint64_t now, int warn, const char **out, int max) {
    const mkh_ent *v[4]; int n = 0;
    for (int i = 0; i < MKH_N; i++) {
        const mkh_ent *e = &h->e[i]; if (e->kind != MKH_ITEM || !mkh_live(e, now) || !e->name[0] || (e->y < -100) != !!warn || n >= 4) continue;
        int k = n++; for (; k > 0 && v[k - 1]->w < e->w; k--) v[k] = v[k - 1];
        v[k] = e;
    }
    if (n > max) n = max;
    for (int i = 0; i < n; i++) out[i] = v[i]->name;
    return n;
}
// A time trial's clock, "1:02.345", from its eight boxes: T_Num_07 the minutes down to T_Num_00, 06 and 03 the signs between. 0: not all of it is there
static inline int mkh_time(const mkh_state *h, uint64_t now, char *out) {
    char d[8] = {0};
    for (int i = 0; i < MKH_N; i++) { const mkh_ent *e = &h->e[i]; if (e->kind == MKH_TIME && mkh_live(e, now) && e->digit >= 0 && e->digit < 8 && e->text[0] >= '0' && e->text[0] <= '9') d[e->digit] = e->text[0]; }
    if (!d[7] || !d[5] || !d[4] || !d[2] || !d[1] || !d[0]) return 0;
    return snprintf(out, 12, "%c:%c%c.%c%c%c", d[7], d[5], d[4], d[2], d[1], d[0]);
}
#endif
