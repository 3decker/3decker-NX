// SPDX-License-Identifier: MIT
// (from Alpine 2.0.840, for mkw_hud.h with guarded reads)
// mkw_hud.h: the race HUD's place, lap, coins, items and clock from its panes (names, parents and sizes as in the game's layout files), text boxes and texture records
#include "../android/mkw_hud.h"
#include <assert.h>
typedef struct { _Alignas(16) unsigned char b[0x400]; } pane;
static uint64_t A(const void *p) { return (uint64_t)(uintptr_t)p; }
static uint64_t mk(pane *p, const char *n, pane *up, float x, float y, float w, float h, float k) {
    memset(p, 0, sizeof *p); uint64_t u = A(up); memcpy(p->b + 0x18, &u, 8);
    float g[12] = {k, 0, 0, x, 0, k, 0, y, 0, 0, 1, 0}, s[2] = {w, h}; memcpy(p->b + 0x50, s, 8); memcpy(p->b + 0x70, g, 48); strncpy((char *)p->b + 0xb0, n, 24); return A(p);
}
static int rd(uint64_t a, void *o, size_t n) { if (a < 0x100000 || (a >= 0x7f00000000ull - 64 && a < 0x7f00001000ull)) return 1; memcpy(o, (void *)(uintptr_t)a, n); return 0; }
static void put(void *o, int off, const void *to) { uint64_t a = A(to); memcpy((unsigned char *)o + off, &a, 8); }
typedef struct { _Alignas(16) unsigned char b[0x100]; } obj;
typedef struct { _Alignas(8) uint16_t n; char s[94]; } str;
static void brti(obj *o, str *s, const char *name) { memset(o, 0, sizeof *o); memset(s, 0, sizeof *s); memcpy(o->b, "BRTI", 4); s->n = (uint16_t)strlen(name); memcpy(s->s, name, s->n); put(o->b, 0x60, s); }
static void kids(pane *up, pane **k, int n) {   // the children's list: links at +8 (previous, next) of each pane and at +0x20 of the parent
    unsigned char *l = up->b + 0x20; for (int i = 0; i < n; i++) { k[i]->b[0x58] = 1; put(l, 8, k[i]->b + 8); put(k[i]->b + 8, 0, l); l = k[i]->b + 8; } put(l, 8, up->b + 0x20);
}
static void says(pane *p, const void *t, int n, int wide) { uint16_t c = (uint16_t)n; put(p, 0xd8, t); memcpy(p->b + 0x112, &c, 2); p->b[0x117] = (unsigned char)wide; }
static mkm_node N(uint64_t p) { mkm_node n; assert(mkm_get(p, rd, &n)); return n; }
static int kind(uint64_t p) { mkm_node n = N(p), up; int k = mkm_get(n.parent, rd, &up); return mkh_kind(&n, k ? &up : NULL); }
static int plate_(uint64_t p) { mkm_node n = N(p); return mkh_plate(&n); }
static int boxes(uint64_t up, uint64_t *q, int max) { mkm_node n = N(up), o[12]; int what[12], k = mkh_boxes(&n, rd, o, what, max, 0); for (int i = 0; i < k; i++) { q[i] = o[i].at; assert(what[i] == kind(q[i])); } return k; }
static mkh_ent *put_(mkh_state *h, uint64_t p, int kind, uint64_t t) { mkm_node n = N(p); return mkh_put(h, &n, kind, t); }
int main(void) {
    static mkh_state h; const uint64_t MS = 1000000; uint64_t t = 1000 * MS, q[12]; char o[MKH_NAME]; uint32_t raw[MKH_RAW]; const char *it[4];
    static uint16_t two[8] = {'2', '9'}, coin[8] = {0xe0cb, '1', '2'}, tag[16] = {0xe, 1, 2, 4, 7, 9, '1', 0xf, 1, 2, '3'}, big[8] = {0xff13}; static uint32_t three[4] = {'3'};
    static pane root, all, a, b, pl, vrs, ca, k, kb, ba, pr, p1, p2, pb, no, w0, tm[8], ta;
    mk(&root, "RootPane", NULL, 0, 0, 1920, 1080, 1); mk(&all, "N_All_00", &root, 0, 0, 30, 40, 1); mk(&ca, "N_All_00", &root, 0, 0, 30, 40, 1); mk(&vrs, "N_VRS_00", &all, 0, 0, 240, 100, 1);
    uint64_t pa = mk(&a, "T_Num_00", &all, -626, -452, 75, 109, 1), pd = mk(&b, "T_Denominator_00", &all, -551, -458, 75, 110, 1), pk = mk(&k, "T_Num_00", &ca, -815, -453, 100, 100, 1), pn = mk(&ba, "T_Num_00", &all, -830, -452, 120, 100, 1);
    uint64_t plate = mk(&pl, "P_Base_01", &all, 0, 0, 257, 111, 1); mk(&kb, "P_Base_00", &ca, 0, 0, 232, 110, 1);
    assert(kind(pa) == MKH_LAP && kind(pd) == MKH_LAPS && kind(pk) == MKH_COIN && kind(pn) == MKH_OTHER && kind(A(&root)) == MKH_NONE && kind(plate) == MKH_NONE && plate_(plate) && !plate_(pa));
    // the numbers beside a plate
    pane *l1[] = {&vrs, &pl, &a, &b}, *l2[] = {&kb, &k}; kids(&all, l1, 4); kids(&ca, l2, 2);
    assert(boxes(A(&all), q, 12) == 2 && q[0] == pa && q[1] == pd && boxes(A(&ca), q, 12) == 1 && q[0] == pk);
    a.b[0x58] = 0; assert(boxes(A(&all), q, 12) == 1 && q[0] == pd); a.b[0x58] = 1; assert(boxes(A(&all), q, 1) == 1); kids(&no, NULL, 0); assert(!boxes(A(&no), q, 12)); memset(&no, 0, sizeof no); assert(!boxes(A(&no), q, 12));
    // their text: as many characters as the box says, 2 or 4 bytes each, without the game's glyphs and tags
    says(&a, two, 1, 0); says(&b, three, 1, 1); says(&k, coin, 3, 0); uint64_t tx[] = {pa, pd, pk};
    for (int i = 0; i < 3; i++) { mkh_ent *e = put_(&h, tx[i], kind(tx[i]), t); assert(mkh_text(tx[i], rd, e->text, raw)); }
    assert(raw[0] == 0xe0cb && mkh_number(&h, MKH_LAP, t + MS) == 2 && mkh_number(&h, MKH_LAPS, t) == 3 && mkh_number(&h, MKH_COIN, t) == 12 && mkh_number(&h, MKH_LAP, t + 400 * MS) == -1 && mkh_number(&h, MKH_OTHER, t) == -1);
    says(&a, tag, 11, 0); assert(mkh_text(pa, rd, o, raw) == 11 && !strcmp(o, "13")); says(&a, big, 1, 0); assert(mkh_text(pa, rd, o, raw) && !strcmp(o, "3")); says(&a, two, 0, 0); assert(!mkh_text(pa, rd, o, raw) && !o[0]);
    says(&a, coin, 1, 0); assert(mkh_text(pa, rd, o, raw) == 1 && !o[0]); uint64_t bad = 7; memcpy(a.b + 0xd8, &bad, 8); assert(!mkh_text(pa, rd, o, raw));
    // the game's own text box: its characters stay 0, its glyphs hold them (the character from bit 11 of a glyph's word)
    static uint16_t nil[4]; static struct { uint32_t w[12]; } g3 = {{1, 2, 0xe0cbu << 11 | 15, 9, 1, 2, '1' << 11 | 15, 9, 1, 2, '7' << 11 | 8, 9}}; uint32_t room = 8, many = 3;
    says(&k, nil, 2, 0); assert(mkh_text(pk, rd, o, raw) == 2 && !o[0]); put(&k, MKH_TX_GLYPHS, &g3); memcpy(k.b + MKH_TX_ROOM, &room, 4); memcpy(k.b + MKH_TX_COUNT, &many, 4);
    assert(mkh_text(pk, rd, o, raw) == 3 && !strcmp(o, "17") && raw[0] == 0xe0cb); many = 9; memcpy(k.b + MKH_TX_COUNT, &many, 4); assert(mkh_text(pk, rd, o, raw) == 2 && !o[0]);
    static uint16_t own[2] = {'4', '2'}; many = 2; put(&k, MKH_TX_SRC, own); memcpy(k.b + MKH_TX_SRC + 8, &many, 4); assert(mkh_text(pk, rd, o, raw) == 2 && !strcmp(o, "42"));
    // a picture of the layout's own file: its texture's record
    static obj mat, texs, i1, r1, mat2, texs2, i2, r2; static str s1, s2; uint32_t one = 1, tw = 2; brti(&r1, &s1, "IconItem.005^w"); brti(&r2, &s2, "ItemSlot_00^s");
    uint64_t q1 = mk(&p1, "P_PictureIcon_00", &all, -690, 330, 174, 174, 1), q2 = mk(&p2, "P_PictureIcon_00", &all, -860, 370, 174, 174, .6f), qb = mk(&pb, "P_PictureIcon_00", &all, 0, -411, 174, 174, 1);
    put(&p1, 0xd8, &mat); memcpy(mat.b + 0x14, &one, 4); put(&mat, 0x18, &texs); put(&texs, 8, &i1); put(&i1, 0x10, &r1); assert(kind(q1) == MKH_ITEM && mkh_tex(q1, MKH_ITEM, rd, o) && !strcmp(o, "IconItem.005^w"));
    put(&p2, 0xd8, &mat2); memcpy(mat2.b + 0x14, &one, 4); put(&mat2, 0x18, &texs2); put(&texs2, 8, &i2); put(&i2, 0x10, &r2); assert(!mkh_tex(q2, MKH_ITEM, rd, o) && !mkh_tex(qb, MKH_ITEM, rd, o));   // another picture; no material
    strcpy(put_(&h, q2, MKH_ITEM, t)->name, "IconItem.001^w"); strcpy(put_(&h, q1, MKH_ITEM, t)->name, "IconItem.005^w"); strcpy(put_(&h, qb, MKH_ITEM, t)->name, "IconItem.002^w");
    assert(mkh_items(&h, t, 0, it, 2) == 2 && !strcmp(it[0], "IconItem.005^w") && !strcmp(it[1], "IconItem.001^w") && mkh_items(&h, t, 1, it, 1) == 1 && !strcmp(it[0], "IconItem.002^w") && !mkh_items(&h, t + 400 * MS, 0, it, 2));
    // one the game loads by name while it runs: the entry of its cache around the TextureInfo; the material's first texture may be another
    static obj m3, t3, ent; static char nm[MKH_NAME] = "Rank_USen_05_00"; uint64_t qr = mk(&pr, "P_Rank24_00", &all, 760, -400, 241, 138, 1), size = 300ull << 32 | 524;
    put(&pr, 0xd8, &m3); memcpy(m3.b + 0x14, &tw, 4); put(&m3, 0x18, &t3); put(&t3, 8, &i2); put(&t3, 0x18, ent.b + 0x48); put(&ent, 0, nm); memcpy(ent.b + 0x58, &size, 8);
    assert(kind(qr) == MKH_RANK && mkh_tex(qr, MKH_RANK, rd, o) && !strcmp(o, "Rank_USen_05_00")); assert(!mkh_tex(qr, MKH_FACE, rd, o)); strcpy(nm, "MapIcon_Driver_X_00"); assert(mkh_tex(qr, MKH_FACE, rd, o)); memset(nm, 'x', sizeof nm); assert(!mkh_tex(qr, MKH_RANK, rd, o));
    mkh_ent *e = put_(&h, qr, MKH_RANK, t); assert(mkh_rank(&h, t) == 0); strcpy(e->name, "Rank_USen_05_00"); assert(mkh_rank(&h, t) == 5);
    assert(mkh_place("Rank_USen_24_00") == 24 && !mkh_place("Rank_USen_25_00") && !mkh_place("RankComp_00^w") && !mkh_place("Other"));
    // a time trial's clock: the boxes of N_Num_00, beside the window under them
    static uint16_t dg[8][4]; const char *cl = "543.21.9"; pane *l3[8], *l4[2] = {&w0, &no}; mk(&w0, "W_Base_00", &ca, 0, 0, 528, 128, 1); mk(&no, "N_Num_00", &ca, 0, 0, 30, 40, 1); kids(&ca, l4, 2);
    for (int i = 0; i < 8; i++) { char n[16]; snprintf(n, sizeof n, "T_Num_0%d", i); mk(&tm[i], n, &no, (float)(800 - 40 * i), 460, 70, 80, 1); dg[i][0] = (uint16_t)cl[i]; says(&tm[i], dg[i], 1, 0); l3[i] = &tm[i]; } kids(&no, l3, 8);
    assert(plate_(A(&w0)) && boxes(A(&ca), q, 12) == 8); for (int i = 0; i < 8; i++) { assert(!mkh_time(&h, t, o)); mkh_text(q[i], rd, put_(&h, q[i], kind(q[i]), t)->text, raw); }
    assert(mkh_time(&h, t, o) && !strcmp(o, "9:12.345")); assert(kind(mk(&ta, "T_Num_00", &no, 0, 0, 200, 100, 1)) == MKH_OTHER);
    for (int i = 0; i < 8; i++) memset(&tm[i], 0xee, sizeof tm[i]);   // the boxes went away after they were drawn: the clock is what was read then
    assert(mkh_time(&h, t, o) && !strcmp(o, "9:12.345"));
    // a list of children that leads nowhere, or round
    uint64_t wild = 0x7f00000000ull; memcpy(ca.b + 0x28, &wild, 8); assert(!boxes(A(&ca), q, 12)); put(&all, 0x28, a.b + 8); put(&a, 0x10, a.b + 8); assert(boxes(A(&all), q, 12) == 12);
    puts("mkw hud: parts, text, pictures' names, place, items, clock passed"); return 0;
}
