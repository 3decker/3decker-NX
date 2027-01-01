// SPDX-License-Identifier: GPL-3.0-or-later
// Ocarina of Time (Switch 2, main v131072): where the player is, and what an area holds that the player can still find, for the map page of the second screen (OcarinaMapView.java). Free of
// the host for its unit test (dm/host/tests/t_android_ootmap.c). From Alpine 2.0.1021's oot_companion.c and oot_flags.h (MIT) and its map reader (android/NOTICE.md). Changed here: memory is
// read through a function the caller gives, an area is told by its own name alone, and only the four kinds of things the page shows are kept.
// The places and the maps' measures come from the player's own game files as the page opens; none is written in here.
#ifndef OOT_MAP_H
#define OOT_MAP_H
#include "byml_read.h"
#include <math.h>
#include <stdio.h>

#define OOT_MAP_BUILD "e0f3ccfaf50065ae4ea01eb5aeb13b1a"
#define OOT_MAP_MGR 0x4e842a8ull        // main: where the address of gmd::GameDataMgr is kept (the cheats of this game go through it too)
typedef int (*oot_rd)(uint64_t a, void *out, size_t n);   // 0 when all of it was read

// ---- What the game remembers ----
// BY_NAME: a flag under the hash of its name, 0x18 bytes each at +0x18 (buckets +0x20), value +0x16. BY_ID: under the 64-bit id of the thing, 16 bytes each at +0xc60, sorted, value +0xc.
// IN_CHESTS: a named list (0x20 bytes each at +0xc18) from the hash of the id in decimal to the name of the flag. All hashes are MurmurHash3, seed 0
enum { OOT_UNKNOWN, OOT_BY_NAME, OOT_BY_ID, OOT_IN_CHESTS };
#define OOT_CHESTS 0xce0c4dfeu
typedef struct { uint8_t how; uint32_t name; uint64_t id; int32_t at; } oot_flag;   // at: its place in the game's table + 1; 0: not looked up yet; -1: the game has none

static inline uint32_t oot_hash(const char *s, size_t len) {
    const uint8_t *d = (const uint8_t *)s; uint32_t h = 0, k; size_t i;
    for (i = 0; i + 4 <= len; i += 4) {
        k = (uint32_t)d[i] | (uint32_t)d[i + 1] << 8 | (uint32_t)d[i + 2] << 16 | (uint32_t)d[i + 3] << 24;
        k *= 0xcc9e2d51u; k = k << 15 | k >> 17; h ^= k * 0x1b873593u; h = h << 13 | h >> 19; h = h * 5u + 0xe6546b64u;
    }
    if (len & 3) { k = 0; for (size_t j = 0; j < (len & 3); j++) k |= (uint32_t)d[i + j] << (8 * j); k *= 0xcc9e2d51u; k = k << 15 | k >> 17; h ^= k * 0x1b873593u; }
    h ^= (uint32_t)len; h ^= h >> 16; h *= 0x85ebca6bu; h ^= h >> 13; h *= 0xc2b2ae35u; return h ^ h >> 16;
}
static inline int oot_get(oot_rd rd, uint64_t a, void *o, size_t n) { return a >= 0x10000 && !(a >> 48) && !rd(a, o, n); }
static inline int oot_bucket(oot_rd rd, uint64_t tab, uint32_t n, uint32_t key, uint32_t *val) {   // (key, value) pairs; the next one while the key differs, an empty one ends it
    if (!tab || !n || n > 1u << 20 || !key) return 0;
    for (uint32_t i = key % n, k = 0; k < n && k < 4096; k++, i = i + 1 == n ? 0 : i + 1) {
        uint32_t e[2]; if (!oot_get(rd, tab + 8ull * i, e, sizeof e)) return 0;
        if (e[0] == key) { *val = e[1]; return 1; }
        if (!e[0]) return 0;
    }
    return 0;
}
static inline int32_t oot_named(oot_rd rd, uint64_t mgr, uint64_t off, uint32_t key) {   // the place of a name in the table at mgr + off, or -1
    uint32_t cnt = 0, n = 0, v = 0; uint64_t tab = 0;
    return oot_get(rd, mgr + off, &cnt, 4) && oot_get(rd, mgr + off + 0x10, &tab, 8) && oot_get(rd, mgr + off + 0x1c, &n, 4) && oot_bucket(rd, tab, n, key, &v) && v < cnt && v < 1u << 20 ? (int32_t)v : -1;
}
static inline int32_t oot_by_id(oot_rd rd, uint64_t mgr, uint64_t id) {
    uint32_t cnt = 0; uint64_t tab = 0; if (!oot_get(rd, mgr + 0xc58, &cnt, 4) || !oot_get(rd, mgr + 0xc60, &tab, 8) || cnt > 1u << 20) return -1;
    for (uint32_t lo = 0, hi = cnt; lo < hi;) { uint32_t m = lo + (hi - lo) / 2; uint64_t k = 0; if (!oot_get(rd, tab + 16ull * m, &k, 8)) return -1; if (k == id) return (int32_t)m; if (k < id) lo = m + 1; else hi = m; }
    return -1;
}
/** 1: the player has it, 0: not yet, -1: not known */
static inline int oot_has(oot_rd rd, uint64_t mgr, oot_flag *f) {
    if (!f->how) return -1;
    if (!f->at) {
        uint32_t name = f->how == OOT_BY_NAME ? f->name : 0; int32_t at;
        if (f->how == OOT_IN_CHESTS) {
            int32_t l = oot_named(rd, mgr, 0xc10, OOT_CHESTS); uint64_t ents = 0, tab = 0; uint32_t n = 0; char id[24]; int len = snprintf(id, sizeof id, "%llu", (unsigned long long)f->id);
            if (l < 0 || !oot_get(rd, mgr + 0xc18, &ents, 8) || !oot_get(rd, ents + 0x20ull * (uint32_t)l + 8, &tab, 8) || !oot_get(rd, ents + 0x20ull * (uint32_t)l + 0x14, &n, 4)
                || !oot_bucket(rd, tab, n, oot_hash(id, (size_t)len), &name)) name = 0;
        }
        at = f->how == OOT_BY_ID ? oot_by_id(rd, mgr, f->id) : name ? oot_named(rd, mgr, 0x10, name) : -1;
        f->at = at < 0 ? -1 : at + 1;
    }
    if (f->at < 0) return -1;
    uint64_t ents = 0, k = (uint64_t)(f->at - 1); uint8_t v = 0; int id = f->how == OOT_BY_ID;
    return oot_get(rd, mgr + (id ? 0xc60 : 0x18), &ents, 8) && oot_get(rd, ents + k * (id ? 16 : 0x18) + (id ? 0xc : 0x16), &v, 1) ? v & 1 : -1;
}

// ---- Where the player is ----
typedef struct { char area[64]; int pos, dir; float at[3], yaw; } oot_live;   // area "": no save is loaded. pos, dir: at, yaw hold something. yaw: 0 looks down the map (+Z), a quarter turn right (+X)
static inline int oot_area_name(const char *s, size_t max) {
    size_t n = 0; for (; n < max && s[n]; n++) { char c = s[n]; if (!((c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '_' || c == '/' || c == '-')) return 0; }
    return n >= 3 && n < max;
}
static inline void oot_look(oot_rd rd, uint64_t mgr, oot_live *o) {
    memset(o, 0, sizeof *o); uint64_t vec = 0, str = 0; float d[3];
    if (!oot_get(rd, mgr + 0x618, &str, 8) || !oot_get(rd, str + 0x206c, o->area, sizeof o->area - 1) || !oot_area_name(o->area, sizeof o->area - 1)) { o->area[0] = 0; return; }
    if (!oot_get(rd, mgr + 0x3d8, &vec, 8)) return;
    o->pos = oot_get(rd, vec + 0x38, o->at, sizeof o->at) && isfinite(o->at[0]) && isfinite(o->at[1]) && isfinite(o->at[2]) && fabsf(o->at[0]) < 1e6f && fabsf(o->at[1]) < 1e6f && fabsf(o->at[2]) < 1e6f;
    if (oot_get(rd, vec + 0x664, d, sizeof d) && isfinite(d[0]) && isfinite(d[2])) { float l = hypotf(d[0], d[2]); if (l > 0.1f && l < 1.5f) { o->dir = 1; o->yaw = atan2f(d[0], d[2]); } }
}

// ---- The areas, from the game's files ----
enum { OOT_AREAS = 96, OOT_PINS = 1536, OOT_FLOORS = 8 };
typedef struct { char name[48]; float cx, cz, wide; int8_t first, in, floors; float y[OOT_FLOORS]; } oot_area;   // wide: the world across the picture, 0: no map. first: the index of 1F (below it: basements). in: the floor with the way in
typedef struct { uint8_t area; int8_t floor; char kind; float x, y, z; oot_flag f; } oot_pin;   // kind: S Gold Skulltula, H Piece of Heart, F Great Fairy, T chest
typedef struct { int nareas, npins; oot_area a[OOT_AREAS]; oot_pin p[OOT_PINS]; } oot_maps;

static inline int oot_area_at(oot_maps *m, const char *name, int add) {
    for (int i = 0; i < m->nareas; i++) if (!strcmp(m->a[i].name, name)) return i;
    if (!add || m->nareas >= OOT_AREAS || !name[0] || strlen(name) >= sizeof m->a[0].name) return -1;
    memset(&m->a[m->nareas], 0, sizeof m->a[0]); strcpy(m->a[m->nareas].name, name); return m->nareas++;
}
static inline float oot_num(const byml_doc *b, uint32_t at, const char *key) { byml_val v; float f = byml_dict_get(b, at, key, &v) ? byml_as_f32(b, v, 0) : 0; return isfinite(f) ? f : 0; }
static inline int oot_list(const byml_doc *b, uint32_t at, const char *key, byml_val *v) { return byml_dict_get(b, at, key, v) && v->type == 0xC0 ? byml_arr_len(b, v->raw) : 0; }
static inline int oot_item(const byml_doc *b, byml_val list, int i, byml_val *it) { return byml_arr_get(b, list.raw, i, it) && it->type == 0xC1; }
static inline void oot_measure(oot_maps *m, const byml_doc *c, uint32_t shot, const char *name) {
    byml_val p; float w = oot_num(c, shot, "Height"); int i; if (!name || w <= 1 || (i = oot_area_at(m, name, 1)) < 0) return;
    m->a[i].wide = w; if (byml_dict_get(c, shot, "CameraPos", &p) && p.type == 0xC1) { m->a[i].cx = oot_num(c, p.raw, "X"); m->a[i].cz = oot_num(c, p.raw, "Z"); }
}
/** The maps' measures: MapMenuInfo's list names the areas, MapCaptureInfo's list (the same order) says what each picture was taken of */
static inline void oot_measures(oot_maps *m, const uint8_t *menu, size_t nmenu, const uint8_t *cap, size_t ncap) {
    byml_doc a, c; byml_val la, lc, e, s, v, names; if (!byml_init(&a, menu, nmenu) || !byml_init(&c, cap, ncap)) return;
    int n = oot_list(&a, a.root_off, "MapMenuParamArray", &la), k = oot_list(&c, c.root_off, "MapCaptureParamArray", &lc);
    for (int i = 0; i < n && i < k; i++) {
        if (!oot_item(&a, la, i, &e) || !oot_item(&c, lc, i, &s)) continue;
        int t = oot_list(&a, e.raw, "BancName", &names); for (int j = 0; j < t; j++) if (byml_arr_get(&a, names.raw, j, &v)) oot_measure(m, &c, s.raw, byml_str(&a, v));
        t = oot_list(&a, e.raw, "ChangeBancInfo", &names); for (int j = 0; j < t; j++) { byml_val o; if (oot_item(&a, names, j, &o) && byml_dict_get(&a, o.raw, "BancName", &v)) oot_measure(m, &c, s.raw, byml_str(&a, v)); }
    }
    if (k > 31 && oot_item(&c, lc, 31, &s)) oot_measure(m, &c, s.raw, "GerudoTrainingGround");   // (the two that the menu's list has no line for)
    if (k > 32 && oot_item(&c, lc, 32, &s)) oot_measure(m, &c, s.raw, "InsideGanonCastle");
}
/** A Great Fairy's own flag only says that her place is on the map now; what she gives is kept under another name */
static inline uint32_t oot_fairy(uint32_t place) {
    static const uint32_t k[][2] = {{0x6d0523e3, 0xfa04e611}, {0x8fa2608e, 0xb1309073}, {0xca320c10, 0xffabf058}, {0xe36744cf, 0x87ca4826}, {0x75b6f007, 0x00b44241}, {0x1330a253, 0x944b78be}};
    for (size_t i = 0; i < sizeof k / sizeof *k; i++) if (k[i][0] == place) return k[i][1];
    return 0;
}
static inline void oot_scope(oot_maps *m, const byml_doc *b, uint32_t at, int area, int floor, int dungeon) {
    static const struct { const char *key; char kind; } L[] = {{"CollectSign", 'S'}, {"CollectHeart", 'H'}, {"Facility", 'F'}, {"TBox", 'T'}};
    for (int l = 0; l < (dungeon ? 4 : 3); l++) {
        byml_val list, it, v, t, c; int n = oot_list(b, at, L[l].key, &list);
        for (int i = 0; i < n && m->npins < OOT_PINS; i++) {
            float w[3]; if (!oot_item(b, list, i, &it) || oot_list(b, it.raw, "Trans", &t) < 3) continue;
            for (int k = 0; k < 3; k++) { w[k] = byml_arr_get(b, t.raw, k, &c) ? byml_as_f32(b, c, 0) : 0; if (!isfinite(w[k])) w[k] = 0; }
            oot_flag f = {0}; const char *nm = byml_dict_get(b, it.raw, "GameDataHashName", &v) ? byml_str(b, v) : NULL; uint32_t h = nm && *nm ? oot_hash(nm, strlen(nm)) : 0;
            uint64_t id = byml_dict_get(b, it.raw, L[l].kind == 'H' ? "ActorHash" : "InstanceID", &v) ? byml_as_u64(b, v) : 0;
            switch (L[l].kind) {
                case 'S': if (id) { f.how = OOT_BY_ID; f.id = id ^ 2; } break;   // (beaten is one flag, its token taken is the other)
                case 'H': {
                    int type = byml_dict_get(b, it.raw, "Type", &v) ? byml_as_i32(v, 0) : 0;   // 0 lies there, 1 is in a chest, 2 is given
                    if (id) { f.how = type == 1 ? OOT_IN_CHESTS : OOT_BY_ID; f.id = id; } else if (h) { f.how = OOT_BY_NAME; f.name = h; } else continue;
                    break; }
                case 'F': if (!byml_dict_get(b, it.raw, "IconType", &v) || byml_as_i32(v, -1) != 11) continue; if (oot_fairy(h)) { f.how = OOT_BY_NAME; f.name = oot_fairy(h); } break;
                default: if (id) { f.how = OOT_IN_CHESTS; f.id = id; } break;
            }
            m->p[m->npins++] = (oot_pin){(uint8_t)area, (int8_t)floor, L[l].kind, w[0], w[1], w[2], f};
        }
    }
}
/** The things of each area and a dungeon's floors: MapParam */
static inline void oot_places(oot_maps *m, const uint8_t *d, size_t n) {
    byml_doc b; if (!byml_init(&b, d, n)) return;
    int k = byml_dict_len(&b, b.root_off);
    for (int i = 0; i < k; i++) {
        const char *name; byml_val a, fl, f, v; int at; if (!byml_dict_entry(&b, b.root_off, i, &name, &a) || a.type != 0xC1 || (at = oot_area_at(m, name, 1)) < 0) continue;
        int nf = oot_list(&b, a.raw, "Floor", &fl); oot_area *o = &m->a[at];
        if (!nf) { oot_scope(m, &b, a.raw, at, -1, 0); continue; }
        if (nf > OOT_FLOORS) nf = OOT_FLOORS;
        o->floors = (int8_t)nf; int low = byml_dict_get(&b, a.raw, "MinFloor", &v) ? byml_as_i32(v, 1) : 1, in = 0, found = 0;   // the lowest floor's number: 0 is 1F, -1 is B1
        for (int j = 0; j < nf; j++) {
            if (!oot_item(&b, fl, j, &f)) continue;
            o->y[j] = oot_num(&b, f.raw, "TransY"); if (!found && oot_list(&b, f.raw, "EntranceAnchor", &v) > 0) { found = 1; in = j; }
            oot_scope(m, &b, f.raw, at, j, 1);
        }
        o->in = (int8_t)in; o->first = (int8_t)(low <= 0 && low >= -OOT_FLOORS ? -low : in);
    }
}
/** The area of a name the game gives ("Graveyard_Adult", "Graveyard/Graveyard_Adult", "HyruleCastle_Child" for HyruleCastle): its index, or -1 */
static inline int oot_find(oot_maps *m, const char *s) {
    const char *l = strrchr(s, '/'); char n[64]; int i; snprintf(n, sizeof n, "%s", l ? l + 1 : s);
    if ((i = oot_area_at(m, n, 0)) >= 0) return i;
    size_t k = strlen(n); if (k > 6 && (!strcmp(n + k - 6, "_Adult") || !strcmp(n + k - 6, "_Child"))) { n[k - 6] = 0; return oot_area_at(m, n, 0); }
    return -1;
}
/** An area for the page, in lines: "MAP <name> <middle x> <middle z> <world across> <index of 1F> <floor with the way in> <floors>", "FL <its height>" a floor, "P <kind> <x> <y> <z> <floor>
 *  <1 has it, 0 not yet, -1 not known>" a thing. mgr 0: nothing is known of what the player has. The length */
static inline int oot_text(oot_maps *m, int area, oot_rd rd, uint64_t mgr, char *out, int max) {
    int o = 0; if (max < 1) return 0;
    out[0] = 0; if (area < 0 || area >= m->nareas) return 0;
    const oot_area *a = &m->a[area]; char l[160];
    #define PUT(...) do { int w_ = snprintf(l, sizeof l, __VA_ARGS__); if (w_ < 0 || w_ >= (int)sizeof l || o + w_ >= max) return o; memcpy(out + o, l, (size_t)w_ + 1); o += w_; } while (0)
    PUT("MAP %s %.3f %.3f %.3f %d %d %d\n", a->name, a->cx, a->cz, a->wide, a->first, a->in, a->floors);
    for (int i = 0; i < a->floors; i++) PUT("FL %.2f\n", a->y[i]);
    for (int i = 0; i < m->npins; i++) { oot_pin *p = &m->p[i]; if (p->area == area) PUT("P %c %.3f %.3f %.3f %d %d\n", p->kind, p->x, p->y, p->z, p->floor, mgr ? oot_has(rd, mgr, &p->f) : -1); }
    #undef PUT
    return o;
}
#endif
