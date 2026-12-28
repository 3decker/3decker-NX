// 3DECKER-NX: BC1 to BC5 blocks to plain texels, for OpenGL games on a phone whose OpenGL ES has no BC formats (Adreno's has none; the console's driver had them). Free of GL's
// headers so the host test (dm/host/tests/t_android_glsl_fix.c) can check it. The idea, decoding on the CPU at upload, is nx2android's (shirai91, its nxnative/ folder, MIT)
#ifndef VKA_GLBC_H
#define VKA_GLBC_H
#include <stdint.h>
#include <stddef.h>
#include <string.h>

typedef struct { int kind, block, bpp; uint32_t ifmt, fmt, type; } vkgb_fmt;   // kind: BC number (1 without alpha: 0); block, bpp: bytes; the plain format it becomes
static inline int vkgb_of(uint32_t f, vkgb_fmt *o) {
    enum { RGBA = 0x1908, RG = 0x8227, RED = 0x1903, UB = 0x1401, SB = 0x1400 };
    int srgb = f >= 0x8C4C && f <= 0x8C4F; uint32_t k = srgb ? f - 0x8C4C : f - 0x83F0;
    if (k < 4) { *o = (vkgb_fmt){(int)k, k < 2 ? 8 : 16, 4, srgb ? 0x8C43u : 0x8058u, RGBA, UB}; return 1; }   // DXT1 RGB, DXT1 RGBA, DXT3, DXT5: SRGB8_ALPHA8 or RGBA8
    switch (f) {
        case 0x8DBB: *o = (vkgb_fmt){4, 8, 1, 0x8229, RED, UB}; return 1;    // RED_RGTC1: R8
        case 0x8DBC: *o = (vkgb_fmt){5, 8, 1, 0x8F94, RED, SB}; return 1;    // signed: R8_SNORM
        case 0x8DBD: *o = (vkgb_fmt){6, 16, 2, 0x822B, RG, UB}; return 1;    // RG_RGTC2: RG8
        case 0x8DBE: *o = (vkgb_fmt){7, 16, 2, 0x8F95, RG, SB}; return 1;    // RG8_SNORM
    }
    return 0;
}
static inline void vkgb_color(const uint8_t *b, uint8_t o[16][4], int four) {   // four: always the four-colour mode (BC2, BC3)
    uint32_t c0 = b[0] | b[1] << 8, c1 = b[2] | b[3] << 8, c[4][4], bits = b[4] | b[5] << 8 | b[6] << 16 | (uint32_t)b[7] << 24;
    for (int k = 0; k < 2; k++) {
        uint32_t v = k ? c1 : c0, r = v >> 11, g = v >> 5 & 63, bl = v & 31;
        c[k][0] = r << 3 | r >> 2; c[k][1] = g << 2 | g >> 4; c[k][2] = bl << 3 | bl >> 2; c[k][3] = 255;
    }
    for (int i = 0; i < 3; i++) {
        if (four || c0 > c1) { c[2][i] = (2 * c[0][i] + c[1][i] + 1) / 3; c[3][i] = (c[0][i] + 2 * c[1][i] + 1) / 3; }
        else { c[2][i] = (c[0][i] + c[1][i]) / 2; c[3][i] = 0; }
    }
    c[2][3] = 255; c[3][3] = four || c0 > c1 ? 255 : 0;
    for (int i = 0; i < 16; i++) for (int j = 0; j < 4; j++) o[i][j] = (uint8_t)c[bits >> 2 * i & 3][j];
}
static inline void vkgb_ramp(const uint8_t *b, uint8_t *o, int stride, int sign) {   // one BC4 channel
    int a[8]; a[0] = sign ? (int8_t)b[0] : b[0]; a[1] = sign ? (int8_t)b[1] : b[1];
    if (sign) for (int i = 0; i < 2; i++) if (a[i] < -127) a[i] = -127;
    if (a[0] > a[1]) for (int i = 1; i < 7; i++) a[i + 1] = ((7 - i) * a[0] + i * a[1]) / 7;
    else { for (int i = 1; i < 5; i++) a[i + 1] = ((5 - i) * a[0] + i * a[1]) / 5; a[6] = sign ? -127 : 0; a[7] = sign ? 127 : 255; }
    uint64_t bits = 0; for (int i = 0; i < 6; i++) bits |= (uint64_t)b[2 + i] << 8 * i;
    for (int i = 0; i < 16; i++) o[i * stride] = (uint8_t)a[bits >> 3 * i & 7];
}
static inline size_t vkgb_size(const vkgb_fmt *f, uint32_t w, uint32_t h) { return (size_t)((w + 3) / 4) * ((h + 3) / 4) * f->block; }
// w x h texels, tightly packed (w * bpp bytes a row)
static inline void vkgb_decode(const vkgb_fmt *f, const uint8_t *s, uint32_t w, uint32_t h, uint8_t *d) {
    for (uint32_t y = 0; y < h; y += 4) for (uint32_t x = 0; x < w; x += 4, s += f->block) {
        uint8_t t[16][4]; memset(t, 0, sizeof t);
        if (f->kind < 4) {
            vkgb_color(f->kind < 2 ? s : s + 8, t, f->kind >= 2);
            if (f->kind == 0) for (int i = 0; i < 16; i++) t[i][3] = 255;
            if (f->kind == 2) for (int i = 0; i < 16; i++) t[i][3] = (uint8_t)((s[i / 2] >> (i & 1) * 4 & 15) * 17);
            if (f->kind == 3) vkgb_ramp(s, &t[0][3], 4, 0);
        } else {
            vkgb_ramp(s, &t[0][0], 4, f->kind & 1);
            if (f->kind >= 6) vkgb_ramp(s + 8, &t[0][1], 4, f->kind & 1);
        }
        for (uint32_t r = 0; r < 4 && y + r < h; r++) for (uint32_t c = 0; c < 4 && x + c < w; c++) memcpy(d + ((size_t)(y + r) * w + x + c) * f->bpp, t[r * 4 + c], (size_t)f->bpp);
    }
}
#endif
