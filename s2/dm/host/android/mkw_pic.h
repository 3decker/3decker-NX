// SPDX-License-Identifier: GPL-3.0-or-later
// One picture out of a texture file (BNTX) of Mario Kart World, alone or in a layout's archive (SARC), its Switch 2 block-linear order undone: for the race companion, which decodes it
// (KartPictures.java). From Alpine 2.0.840's oot_companion.c (nxhost_oot_extract_map, sarc_file) and bntx_pics.h (android/NOTICE.md), with every offset of the file checked.
// Free of the host for its unit test (dm/host/tests/t_android_mkwpic.c). The files are the player's own; none is in this repository or in the app.
#ifndef MKW_PIC_H
#define MKW_PIC_H
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static inline uint16_t kp16(const uint8_t *p) { uint16_t v; memcpy(&v, p, 2); return v; }
static inline uint32_t kp32(const uint8_t *p) { uint32_t v; memcpy(&v, p, 4); return v; }
static inline uint64_t kp64(const uint8_t *p) { uint64_t v; memcpy(&v, p, 8); return v; }
static inline int kp_has(uint64_t off, uint64_t n, size_t sz) { return off <= sz && n <= sz - off; }

// The file named part in an archive: its bytes in d, or NULL
static inline const uint8_t *kp_sarc(const uint8_t *d, size_t sz, const char *part, size_t *n) {
    if (sz < 0x40 || memcmp(d, "SARC", 4)) return NULL;
    uint64_t at = kp16(d + 4), data = kp32(d + 0xc); if (!kp_has(at, 0xc, sz)) return NULL;
    uint64_t cnt = kp16(d + at + 6), names = at + 0xc + 16 * cnt + 8, l = strlen(part) + 1; if (names >= sz || data >= sz) return NULL;
    for (uint64_t i = 0; i < cnt; i++) {
        const uint8_t *e = d + at + 0xc + 16 * i; uint64_t nm = names + 4ull * (kp32(e + 4) & 0xffffff), s = kp32(e + 8), z = kp32(e + 12);
        if (!kp_has(nm, l, sz) || memcmp(d + nm, part, l)) continue;
        if (z < s || !kp_has(data + s, z - s, sz)) return NULL;
        *n = (size_t)(z - s); return d + data + s;
    }
    return NULL;
}

// A format's block: its width and height in pixels, its bytes. 0: not one of these
static inline int kp_block(uint32_t fmt, uint32_t *bw, uint32_t *bh, uint32_t *bytes) {
    static const uint8_t astc[][2] = {{4, 4}, {5, 4}, {5, 5}, {6, 5}, {6, 6}, {8, 5}, {8, 6}, {8, 8}, {10, 5}, {10, 6}, {10, 8}, {10, 10}, {12, 10}, {12, 12}};
    uint32_t code = fmt >> 8;
    if (code == 0x0b) { *bw = *bh = 1; *bytes = 4; return 1; }   // R8G8B8A8
    if (code >= 0x2d && code <= 0x3a) { *bw = astc[code - 0x2d][0]; *bh = astc[code - 0x2d][1]; *bytes = 16; return 1; }
    return 0;
}

// The picture's blocks in rows, malloc'd. th: log2 of a block's height in GOBs; tile 1: they are in rows already. What lies past the end of the file stays 0
static inline uint8_t *kp_rows(const uint8_t *src, size_t avail, uint32_t row, uint32_t rows, uint32_t th, int tile) {
    uint8_t *lin = calloc(rows, row); if (!lin) return NULL;
    if (tile == 1) { size_t all = (size_t)row * rows; memcpy(lin, src, all < avail ? all : avail); return lin; }
    static const uint16_t X[4] = {0, 64, 256, 320}, Y[8] = {0, 16, 32, 48, 128, 144, 160, 176};   // Switch 2 (NVN2) order in a GOB of 64 x 8 bytes (dm/gfx/nvn nvn_deswizzle.c)
    if (th > 5) th = 5;
    uint64_t tall = 8ull << th, block = 512ull << th, across = (row + 63) / 64;
    for (uint32_t y = 0; y < rows; y++) for (uint32_t x = 0; x < row; x += 16) {
        uint64_t off = y / tall * across * block + x / 64 * block + y % tall / 8 * 512 + Y[y % 8] + X[x % 64 / 16]; size_t n = row - x < 16 ? row - x : 16;
        if (kp_has(off, 16, avail)) memcpy(lin + (size_t)y * row + x, src + off, n);
    }
    return lin;
}

#define KART_PIC 0x5049434bu   // "KCIP" as a little-endian word: the header is six words, this, the width, height, format, block width, block height; then the blocks in rows
// Texture tex (its name without the "^" and what follows; NULL: the first) of the BNTX in d, or of the file part of the archive in d. 0 when it is at out_path, whole
static inline int kart_pic_write(const uint8_t *d, size_t sz, const char *part, const char *tex, const char *out_path) {
    if (part && !(d = kp_sarc(d, sz, part, &sz))) return -14;
    if (sz < 0x38 || memcmp(d, "BNTX", 4)) return -4;
    uint32_t cnt = kp32(d + 0x24); uint64_t list = kp64(d + 0x28), rec = 0; int found = 0; size_t l = tex ? strlen(tex) : 0;
    if (!cnt || cnt > 65536 || !kp_has(list, 8ull * cnt, sz)) return -5;
    for (uint32_t i = 0; i < cnt && !found; i++) {
        rec = kp64(d + list + 8ull * i); if (!kp_has(rec, 0x78, sz) || memcmp(d + rec, "BRTI", 4)) return -6;
        if (!tex) { found = 1; break; }
        uint64_t nm = kp64(d + rec + 0x60);
        found = kp_has(nm, 3 + (uint64_t)l, sz) && !memcmp(d + nm + 2, tex, l) && (!d[nm + 2 + l] || d[nm + 2 + l] == '^');
    }
    if (!found) return -15;
    const uint8_t *b = d + rec; int tile = kp16(b + 0x12); uint32_t fmt = kp32(b + 0x1c), w = kp32(b + 0x24), h = kp32(b + 0x28), th = kp32(b + 0x34), bw, bh, bytes; uint64_t mip = kp64(b + 0x70);
    if (!kp_has(mip, 8, sz)) return -7;
    uint64_t at = kp64(d + mip); if (at >= sz || !w || !h || w > 4096 || h > 4096) return -8;
    if (!kp_block(fmt, &bw, &bh, &bytes)) return -9;
    uint32_t row = (w + bw - 1) / bw * bytes, rows = (h + bh - 1) / bh; uint8_t *lin = kp_rows(d + at, sz - (size_t)at, row, rows, th, tile); if (!lin) return -10;
    char tmp[1024]; int n = snprintf(tmp, sizeof tmp, "%s.tmp", out_path); FILE *f = n > 0 && n < (int)sizeof tmp ? fopen(tmp, "wb") : NULL; if (!f) { free(lin); return -11; }
    uint32_t head[6] = {KART_PIC, w, h, fmt, bw, bh};
    int ok = fwrite(head, 1, sizeof head, f) == sizeof head && fwrite(lin, row, rows, f) == rows; if (fclose(f)) ok = 0;
    free(lin); if (!ok || rename(tmp, out_path)) { remove(tmp); return -12; }
    return 0;
}
#endif
