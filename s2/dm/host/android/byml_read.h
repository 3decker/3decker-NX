// SPDX-License-Identifier: GPL-3.0-or-later
// Reads of a game's BYML files (versions 2 to 7, either byte order) for a map page: from Alpine 2.0.1021's byml_read.h (android/NOTICE.md), without its archive reader, and with the
// offsets of the head checked as 64-bit numbers. Everything is checked against the file's size. Free of the host for its unit test (dm/host/tests/t_android_ootmap.c)
#ifndef BYML_READ_H
#define BYML_READ_H
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

static inline uint16_t rd_le16(const uint8_t *p) { uint16_t v; memcpy(&v, p, 2); return v; }
static inline uint32_t rd_le32(const uint8_t *p) { uint32_t v; memcpy(&v, p, 4); return v; }
static inline uint64_t rd_le64(const uint8_t *p) { uint64_t v; memcpy(&v, p, 8); return v; }

typedef struct {
    const uint8_t *d;
    size_t sz;
    int be;
    uint32_t hash_off, str_off, root_off;
    uint32_t nkeys, nstrs;
} byml_doc;

typedef struct { uint8_t type; uint32_t raw; } byml_val;

static inline uint32_t byml_u24(const byml_doc *b, const uint8_t *p) {
    return b->be ? (((uint32_t)p[0] << 16) | ((uint32_t)p[1] << 8) | p[2])
                 : ((uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16));
}
static inline uint32_t byml_u32(const byml_doc *b, const uint8_t *p) {
    return b->be ? (((uint32_t)p[0] << 24) | ((uint32_t)p[1] << 16) | ((uint32_t)p[2] << 8) | p[3])
                 : rd_le32(p);
}
static inline uint64_t byml_u64(const byml_doc *b, const uint8_t *p) {
    if (!b->be) return rd_le64(p);
    return ((uint64_t)byml_u32(b, p) << 32) | (uint64_t)byml_u32(b, p + 4);
}

static inline int byml_init(byml_doc *b, const uint8_t *d, size_t sz) {
    memset(b, 0, sizeof *b);
    if (!d || sz < 16) return 0;
    if (d[0] == 'Y' && d[1] == 'B') b->be = 0;
    else if (d[0] == 'B' && d[1] == 'Y') b->be = 1;
    else return 0;
    b->d = d; b->sz = sz;
    b->hash_off = byml_u32(b, d + 4);
    b->str_off  = byml_u32(b, d + 8);
    b->root_off = byml_u32(b, d + 12);
    if (b->hash_off && (size_t)b->hash_off + 4 <= sz && d[b->hash_off] == 0xC2)
        b->nkeys = byml_u24(b, d + b->hash_off + 1);
    if (b->str_off && (size_t)b->str_off + 4 <= sz && d[b->str_off] == 0xC2)
        b->nstrs = byml_u24(b, d + b->str_off + 1);
    return b->root_off > 0 && (size_t)b->root_off + 4 <= sz;
}

static inline const char *byml_table_str(const byml_doc *b, uint32_t toff, uint32_t n, uint32_t idx) {
    if (!toff || idx >= n) return NULL;
    size_t pos = (size_t)toff + 4 + (size_t)idx * 4;
    if (pos + 4 > b->sz) return NULL;
    uint32_t rel = byml_u32(b, b->d + pos);
    size_t so = (size_t)toff + rel;
    if (so >= b->sz) return NULL;
    const void *nul = memchr(b->d + so, 0, b->sz - so);
    return nul ? (const char *)(b->d + so) : NULL;
}

static inline const char *byml_key(const byml_doc *b, uint32_t ki) { return byml_table_str(b, b->hash_off, b->nkeys, ki); }
static inline const char *byml_str(const byml_doc *b, byml_val v)  { return v.type == 0xA0 ? byml_table_str(b, b->str_off, b->nstrs, v.raw) : NULL; }

static inline int byml_dict_len(const byml_doc *b, uint32_t off) {
    if (!off || (size_t)off + 4 > b->sz || b->d[off] != 0xC1) return 0;
    uint32_t cnt = byml_u24(b, b->d + off + 1);
    if ((size_t)off + 4 + (size_t)cnt * 8 > b->sz) return 0;
    return (int)cnt;
}

static inline int byml_dict_entry(const byml_doc *b, uint32_t off, int idx, const char **out_key, byml_val *out_val) {
    int cnt = byml_dict_len(b, off);
    if (idx < 0 || idx >= cnt) return 0;
    size_t p = (size_t)off + 4 + (size_t)idx * 8;
    uint32_t ki = byml_u24(b, b->d + p);
    const char *k = byml_key(b, ki);
    if (!k) return 0;
    if (out_key) *out_key = k;
    if (out_val) { out_val->type = b->d[p + 3]; out_val->raw = byml_u32(b, b->d + p + 4); }
    return 1;
}

static inline int byml_dict_get(const byml_doc *b, uint32_t off, const char *key, byml_val *out) {
    int cnt = byml_dict_len(b, off);
    int lo = 0, hi = cnt - 1;
    while (lo <= hi) {
        int mid = (lo + hi) >> 1;
        const char *mk = NULL;
        byml_val mv;
        if (!byml_dict_entry(b, off, mid, &mk, &mv)) return 0;
        int cmp = strcmp(mk, key);
        if (cmp == 0) { *out = mv; return 1; }
        if (cmp < 0) lo = mid + 1; else hi = mid - 1;
    }
    return 0;
}

static inline int byml_arr_len(const byml_doc *b, uint32_t off) {
    if (!off || (size_t)off + 4 > b->sz || b->d[off] != 0xC0) return 0;
    uint32_t cnt = byml_u24(b, b->d + off + 1);
    size_t voff = ((size_t)off + 4 + cnt + 3) & ~(size_t)3;
    if (voff + (size_t)cnt * 4 > b->sz) return 0;
    return (int)cnt;
}

static inline int byml_arr_get(const byml_doc *b, uint32_t off, int idx, byml_val *out) {
    int cnt = byml_arr_len(b, off);
    if (idx < 0 || idx >= cnt) return 0;
    size_t voff = ((size_t)off + 4 + (size_t)cnt + 3) & ~(size_t)3;
    out->type = b->d[off + 4 + idx];
    out->raw = byml_u32(b, b->d + voff + (size_t)idx * 4);
    return 1;
}

static inline float byml_as_f32(const byml_doc *b, byml_val v, float def) {
    if (v.type == 0xD2) { float f; memcpy(&f, &v.raw, 4); return f; }
    if (v.type == 0xD1) return (float)(int32_t)v.raw;
    if (v.type == 0xD3) return (float)v.raw;
    if (v.type == 0xD6 && (size_t)v.raw + 8 <= b->sz) {
        uint64_t u = byml_u64(b, b->d + v.raw);
        double d; memcpy(&d, &u, 8); return (float)d;
    }
    return def;
}

static inline uint64_t byml_as_u64(const byml_doc *b, byml_val v) {
    if (v.type == 0xD5 || v.type == 0xD4) return ((size_t)v.raw + 8 <= b->sz) ? byml_u64(b, b->d + v.raw) : 0;
    if (v.type == 0xD3 || v.type == 0xD1) return (uint64_t)v.raw;
    return 0;
}

static inline int32_t byml_as_i32(byml_val v, int32_t def) {
    if (v.type == 0xD1 || v.type == 0xD3) return (int32_t)v.raw;
    if (v.type == 0xD0) return v.raw ? 1 : 0;
    return def;
}
#endif
