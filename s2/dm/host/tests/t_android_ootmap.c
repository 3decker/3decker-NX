// SPDX-License-Identifier: GPL-3.0-or-later
// oot_map.h, byml_read.h and fs_zdict.h: an area's measures and things out of BYML files, what the player has out of tables laid out as the game keeps them, where the player is, and damaged
// files and tables, which give an answer and no read outside them (the sanitizers of the Makefile's rule). Every file and table is made here; names and numbers are invented
#include "../android/oot_map.h"
#include "../fs_zdict.h"
#include "zdict_fixture.h"
#include <assert.h>
unsigned ZSTD_getDictID_fromFrame(const void *src, size_t n);
void *ZSTD_createDCtx(void);
size_t ZSTD_freeDCtx(void *x);
size_t ZSTD_decompress_usingDict(void *x, void *dst, size_t dn, const void *src, size_t n, const void *dict, size_t kn);

const char *__asan_default_options(void) { return "detect_leaks=0"; }   // (the made files' nodes live to the end)

// ---- The game's memory: one block at BASE ----
enum { BASE = 0x100000, MEM = 0x8000 };
static uint8_t g_mem[MEM];
static int rd(uint64_t a, void *o, size_t n) { if (a < BASE || a - BASE > MEM || n > MEM - (a - BASE)) return -1; memcpy(o, g_mem + (a - BASE), n); return 0; }
static void m32(uint32_t at, uint32_t v) { memcpy(g_mem + at, &v, 4); }
static void m64(uint32_t at, uint64_t v) { memcpy(g_mem + at, &v, 8); }
static void mf(uint32_t at, float v) { memcpy(g_mem + at, &v, 4); }
static void put(uint32_t tab, uint32_t n, uint32_t key, uint32_t val) { uint32_t i = key % n, k; while (memcpy(&k, g_mem + tab + 8 * i, 4), k) i = (i + 1) % n; m32(tab + 8 * i, key); m32(tab + 8 * i + 4, val); }

// ---- A BYML file (version 7, little-endian), from a small tree ----
typedef struct node { uint8_t type; uint32_t raw; uint64_t wide; const char *s; int n; const char *key[8]; struct node *kid[8]; } node;
static node *mk(uint8_t type) { node *o = calloc(1, sizeof *o); o->type = type; return o; }
static node *S(const char *s) { node *o = mk(0xA0); o->s = s; return o; }
static node *F(float f) { node *o = mk(0xD2); memcpy(&o->raw, &f, 4); return o; }
static node *I(int v) { node *o = mk(0xD1); o->raw = (uint32_t)v; return o; }
static node *U(uint64_t v) { node *o = mk(0xD5); o->wide = v; return o; }
static node *D(void) { return mk(0xC1); }
static node *A(void) { return mk(0xC0); }
static node *add(node *o, const char *key, node *v) { assert(o->n < 8); int i = o->n++; if (o->type == 0xC1) for (; i && strcmp(o->key[i - 1], key) > 0; i--) { o->key[i] = o->key[i - 1]; o->kid[i] = o->kid[i - 1]; } o->key[i] = key; o->kid[i] = v; return o; }
static node *V(float x, float y, float z) { return add(add(add(A(), 0, F(x)), 0, F(y)), 0, F(z)); }
typedef struct { const char *s[64]; int n; } names;
static int cmp(const void *a, const void *b) { return strcmp(*(const char *const *)a, *(const char *const *)b); }
static void name(names *t, const char *s) { for (int i = 0; i < t->n; i++) if (!strcmp(t->s[i], s)) return; t->s[t->n++] = s; }
static void gather(const node *o, names *k, names *s) { if (o->s) name(s, o->s); for (int i = 0; i < o->n; i++) { if (o->key[i]) name(k, o->key[i]); gather(o->kid[i], k, s); } }
static uint32_t idx(const names *t, const char *s) { for (int i = 0; i < t->n; i++) if (!strcmp(t->s[i], s)) return (uint32_t)i; abort(); }
static uint8_t g_f[8192]; static uint32_t g_at;
static void p32(uint32_t at, uint32_t v) { memcpy(g_f + at, &v, 4); }
static uint32_t table(names *t) {
    qsort(t->s, (size_t)t->n, sizeof t->s[0], cmp); uint32_t at = g_at, s = at + 4 + 4 * (uint32_t)(t->n + 1); p32(at, 0xC2u | (uint32_t)t->n << 8);
    for (int i = 0; i < t->n; i++) { p32(at + 4 + 4 * (uint32_t)i, s - at); strcpy((char *)g_f + s, t->s[i]); s += (uint32_t)strlen(t->s[i]) + 1; }
    p32(at + 4 + 4 * (uint32_t)t->n, s - at); g_at = (s + 3) & ~3u; return at;
}
static uint32_t lay(const node *o, const names *k, const names *s) {
    uint32_t at = g_at, n = (uint32_t)o->n, v;
    if (o->type == 0xD5) { memcpy(g_f + at, &o->wide, 8); g_at += 8; return at; }
    if (o->type != 0xC0 && o->type != 0xC1) return o->s ? idx(s, o->s) : o->raw;
    p32(at, o->type | n << 8); uint32_t vals = at + 4 + ((n + 3) & ~3u); g_at = o->type == 0xC1 ? at + 4 + 8 * n : vals + 4 * n;
    for (uint32_t i = 0; i < n; i++) { v = lay(o->kid[i], k, s); if (o->type == 0xC1) { p32(at + 4 + 8 * i, idx(k, o->key[i]) | (uint32_t)o->kid[i]->type << 24); p32(at + 8 + 8 * i, v); } else { g_f[at + 4 + i] = o->kid[i]->type; p32(vals + 4 * i, v); } }
    return at;
}
static uint8_t *file(const node *root, size_t *n) {
    names k = {0}, s = {0}; gather(root, &k, &s); memset(g_f, 0, sizeof g_f); g_f[0] = 'Y'; g_f[1] = 'B'; g_f[2] = 7; g_at = 16; p32(4, table(&k)); p32(8, table(&s)); uint32_t r = lay(root, &k, &s); p32(12, r);
    *n = g_at; uint8_t *o = malloc(*n); memcpy(o, g_f, *n); return o;
}

static uint8_t *menu(size_t *n) {
    node *l = A(); add(l, 0, add(add(D(), "BancName", add(add(A(), 0, S("Meadow_Adult")), 0, S("Meadow_Child"))), "ChangeBancInfo", add(A(), 0, add(D(), "BancName", S("Castle"))))); add(l, 0, add(D(), "BancName", add(A(), 0, S("Cave"))));
    return file(add(D(), "MapMenuParamArray", l), n);
}
static uint8_t *capture(size_t *n) {
    node *l = A(); add(l, 0, add(add(D(), "CameraPos", add(add(D(), "X", F(10)), "Z", F(-20))), "Height", F(200))); add(l, 0, add(add(D(), "CameraPos", add(add(D(), "X", F(0)), "Z", F(0))), "Height", F(50)));
    return file(add(D(), "MapCaptureParamArray", l), n);
}
#define SPIDER 0x1234567890abcdefull
#define LYING 0x1111111122222222ull
#define BOXED 0x3333333344444444ull
#define CHEST 9876543210ull
static uint8_t *param(size_t *n) {
    node *m = D();
    add(m, "CollectSign", add(A(), 0, add(add(D(), "Trans", V(1, 2, 3)), "InstanceID", U(SPIDER))));
    add(m, "CollectHeart", add(add(add(A(), 0, add(add(add(D(), "Trans", V(4, 5, 6)), "ActorHash", U(LYING)), "Type", I(0))), 0, add(add(add(D(), "Trans", V(7, 8, 9)), "ActorHash", U(BOXED)), "Type", I(1))), 0, add(add(add(D(), "Trans", V(1, 1, 1)), "GameDataHashName", S("Given.Heart")), "Type", I(2))));
    add(m, "Facility", add(add(A(), 0, add(add(D(), "Trans", V(0, 0, 0)), "IconType", I(11))), 0, add(add(D(), "Trans", V(0, 0, 0)), "IconType", I(3))));   // (the second is a shop)
    add(m, "TBox", add(A(), 0, add(add(D(), "Trans", V(0, 0, 0)), "InstanceID", U(1))));   // (chests are listed in dungeons alone)
    node *fl = A();
    add(fl, 0, add(add(D(), "TransY", F(-10)), "TBox", add(A(), 0, add(add(D(), "Trans", V(2, -9, 2)), "InstanceID", U(CHEST)))));
    add(fl, 0, add(add(D(), "TransY", F(0)), "EntranceAnchor", add(A(), 0, V(0, 0, 0))));
    return file(add(add(D(), "Meadow_Child", m), "Cave", add(add(D(), "Floor", fl), "MinFloor", I(-1))), n);
}

enum { MGR = 0, NAMED = 0x2000, NBUCK = 0x2400, IDS = 0x2800, LISTS = 0x2c00, LBUCK = 0x2d00, LIST = 0x2e00, STR = 0x3000, VEC = 0x5800 };
static void names_put(int at, uint32_t key, int value) { put(NBUCK, 31, key, (uint32_t)at); g_mem[NAMED + 0x18 * at + 0x15] = 1; g_mem[NAMED + 0x18 * at + 0x16] = (uint8_t)value; }   // (+0x15: the first value, which is not to be taken for it)
static void game(void) {
    memset(g_mem, 0, sizeof g_mem);
    m32(MGR + 0x10, 8); m64(MGR + 0x18, BASE + NAMED); m64(MGR + 0x20, BASE + NBUCK); m32(MGR + 0x2c, 31);
    names_put(2, oot_hash("Given.Heart", 11), 1); names_put(3, 0xabc, 1); names_put(4, 0xdef, 0);
    uint64_t ids[] = {LYING, SPIDER, SPIDER ^ 2}; if (ids[1] > ids[2]) { uint64_t t = ids[1]; ids[1] = ids[2]; ids[2] = t; }
    if (ids[0] > ids[1]) { uint64_t t = ids[0]; ids[0] = ids[1]; ids[1] = t; }
    m32(MGR + 0xc58, 3); m64(MGR + 0xc60, BASE + IDS); for (int i = 0; i < 3; i++) { m64(IDS + 16 * (uint32_t)i, ids[i]); g_mem[IDS + 16 * i + 0xc] = ids[i] == (SPIDER ^ 2); }
    m32(MGR + 0xc10, 1); m64(MGR + 0xc18, BASE + LISTS); m64(MGR + 0xc20, BASE + LBUCK); m32(MGR + 0xc2c, 7); put(LBUCK, 7, OOT_CHESTS, 0); m64(LISTS + 8, BASE + LIST); m32(LISTS + 0x14, 11);
    char s[24]; snprintf(s, sizeof s, "%llu", (unsigned long long)CHEST); put(LIST, 11, oot_hash(s, strlen(s)), 0xabc); snprintf(s, sizeof s, "%llu", (unsigned long long)BOXED); put(LIST, 11, oot_hash(s, strlen(s)), 0xdef);
    m64(MGR + 0x618, BASE + STR); m64(MGR + 0x3d8, BASE + VEC);
}

int main(void) {
    assert(oot_hash("", 0) == 0 && oot_hash("hello", 5) == 0x248bfa47u && oot_hash("hello, world", 12) == 0x149bbb7fu);   // (MurmurHash3's own known answers)
    size_t a, b, c; uint8_t *mn = menu(&a), *cp = capture(&b), *pr = param(&c); static oot_maps m; static char t[4096]; game();
    oot_measures(&m, mn, a, cp, b); oot_places(&m, pr, c);
    assert(m.nareas == 4 && m.npins == 6);
    int i = oot_find(&m, "Meadow/Meadow_Child"); assert(i >= 0 && m.a[i].cx == 10 && m.a[i].cz == -20 && m.a[i].wide == 200 && oot_find(&m, "Castle_Child") >= 0 && oot_find(&m, "Meadow") < 0 && oot_find(&m, "Nowhere_Adult") < 0);
    // the token is taken, a heart lies there, one is in a chest that is shut, one was given, and of a fairy without a known name nothing is said
    int n = oot_text(&m, i, rd, BASE, t, sizeof t); assert(n == (int)strlen(t) && !strcmp(t, "MAP Meadow_Child 10.000 -20.000 200.000 0 0 0\nP S 1.000 2.000 3.000 -1 1\nP H 4.000 5.000 6.000 -1 0\nP H 7.000 8.000 9.000 -1 0\nP H 1.000 1.000 1.000 -1 1\nP F 0.000 0.000 0.000 -1 -1\n"));
    oot_text(&m, i, rd, 0, t, sizeof t); assert(strstr(t, "P S 1.000 2.000 3.000 -1 -1\n"));   // no save: nothing is said
    int k = oot_find(&m, "Cave"); oot_text(&m, k, rd, BASE, t, sizeof t); assert(!strcmp(t, "MAP Cave 0.000 0.000 50.000 1 1 2\nFL -10.00\nFL 0.00\nP T 2.000 -9.000 2.000 0 1\n"));
    for (int max = 0; max < n; max++) { char *s = malloc((size_t)max + 1); s[max] = '#'; int w = oot_text(&m, i, rd, BASE, s, max); assert(s[max] == '#' && (max == 0 || (w < max && !s[w]))); free(s); }
    assert(oot_fairy(0x6d0523e3) == 0xfa04e611 && !oot_fairy(1));

    // where the player is
    oot_live v; oot_look(rd, BASE, &v); assert(!v.area[0] && !v.pos);
    strcpy((char *)g_mem + STR + 0x206c, "Meadow_Child"); mf(VEC + 0x38, 5); mf(VEC + 0x3c, 6); mf(VEC + 0x40, 7); mf(VEC + 0x664, 1); oot_look(rd, BASE, &v);
    assert(!strcmp(v.area, "Meadow_Child") && v.pos && v.at[0] == 5 && v.at[1] == 6 && v.at[2] == 7 && v.dir && fabsf(v.yaw - 1.5708f) < .001f);
    mf(VEC + 0x38, NAN); mf(VEC + 0x664, 0); oot_look(rd, BASE, &v); assert(v.area[0] && !v.pos && !v.dir);
    strcpy((char *)g_mem + STR + 0x206c, "No area!"); oot_look(rd, BASE, &v); assert(!v.area[0]);
    memset(g_mem + STR + 0x206c, 'A', 80); oot_look(rd, BASE, &v); assert(!v.area[0]);   // (no end)
    oot_look(rd, 0x10, &v); oot_look(rd, UINT64_MAX - 4, &v); assert(!v.area[0]);

    // tables that lie: every word of them as a wild number
    static const uint64_t bad[] = {UINT64_MAX, 1ull << 47, 0xffffffffu, 0x7fffffff, BASE + MEM - 2, 1};
    for (uint32_t at = 0; at < 0xc70; at += 4) for (size_t j = 0; j < sizeof bad / sizeof *bad; j++) { game(); m64(at, bad[j]); for (int q = 0; q < m.npins; q++) m.p[q].f.at = 0; oot_text(&m, i, rd, BASE, t, sizeof t); oot_text(&m, k, rd, BASE, t, sizeof t); oot_look(rd, BASE, &v); }
    // files that are cut or lie: each copy is exactly as long as the file
    uint8_t *f[3] = {mn, cp, pr}; size_t z[3] = {a, b, c}; static oot_maps w;
    for (int q = 0; q < 3; q++) {
        for (size_t l = 0; l <= z[q]; l++) { uint8_t *s = malloc(l ? l : 1); memcpy(s, f[q], l); memset(&w, 0, sizeof w); if (q == 0) oot_measures(&w, s, l, cp, b); if (q == 1) oot_measures(&w, mn, a, s, l); if (q == 2) oot_places(&w, s, l); free(s); }
        for (size_t at = 4; at + 4 <= z[q]; at++) for (size_t j = 0; j < sizeof bad / sizeof *bad; j++) { uint8_t *s = malloc(z[q]); memcpy(s, f[q], z[q]); memcpy(s + at, &bad[j], 4); memset(&w, 0, sizeof w); if (q == 0) oot_measures(&w, s, a, cp, b); if (q == 1) oot_measures(&w, mn, a, s, b); if (q == 2) oot_places(&w, s, c); free(s); }
    }

    // the dictionaries' archive: the one with the number asked for
    static uint8_t ar[0x80]; memcpy(ar, "SARC", 4); ar[4] = 0x14; ar[0xc] = 0x50; memcpy(ar + 0x14, "SFAT", 4); ar[0x14 + 6] = 2; ar[0x20 + 12] = 12; ar[0x30 + 8] = 16; ar[0x30 + 12] = 28;
    static const uint8_t zd[4] = {0x37, 0xa4, 0x30, 0xec}; memcpy(ar + 0x50, zd, 4); ar[0x54] = 7; memcpy(ar + 0x60, zd, 4); ar[0x64] = 9; size_t dn = 0;
    assert(fs_zdict(ar, sizeof ar, 9, &dn) == ar + 0x60 && dn == 12 && fs_zdict(ar, sizeof ar, 7, &dn) == ar + 0x50 && !fs_zdict(ar, sizeof ar, 8, &dn) && !fs_zdict(ar, sizeof ar, 0, &dn));
    for (size_t l = 0; l < sizeof ar; l++) { uint8_t *s = malloc(l ? l : 1); memcpy(s, ar, l); fs_zdict(s, l, 9, &dn); free(s); }
    for (size_t at = 4; at + 4 <= 0x50; at++) for (size_t j = 0; j < sizeof bad / sizeof *bad; j++) { uint8_t *s = malloc(sizeof ar); memcpy(s, ar, sizeof ar); memcpy(s + at, &bad[j], 4); const uint8_t *g = fs_zdict(s, sizeof ar, 9, &dn); assert(!g || (g >= s && g + dn <= s + sizeof ar)); free(s); }
    // and a real one: a line packed with it comes out as it was, by the same calls as hle_fs.c's own_unpack_dict
    static uint8_t re[0x40 + sizeof zdict_bytes]; memcpy(re, "SARC", 4); re[4] = 0x14; re[0xc] = 0x40; memcpy(re + 0x14, "SFAT", 4); re[0x14 + 6] = 1; uint32_t end = sizeof zdict_bytes; memcpy(re + 0x20 + 12, &end, 4); memcpy(re + 0x40, zdict_bytes, end);
    const uint8_t *dict = fs_zdict(re, sizeof re, ZSTD_getDictID_fromFrame(zdict_frame, sizeof zdict_frame), &dn); char line[sizeof zdict_line - 1]; assert(dict == re + 0x40 && dn == end);
    void *x = ZSTD_createDCtx(); assert(ZSTD_decompress_usingDict(x, line, sizeof line, zdict_frame, sizeof zdict_frame, dict, dn) == sizeof line && !memcmp(line, zdict_line, sizeof line)); ZSTD_freeDCtx(x);
    free(mn); free(cp); free(pr); puts("oot map: measures, places, flags, position, dictionaries, damaged files passed"); return 0;
}
