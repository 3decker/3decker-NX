// SPDX-License-Identifier: GPL-3.0-or-later
// mkw_pic.h: one texture of a BNTX, alone and in an archive, brought into rows as the companion's decoder reads it; and files that are cut or lie about their offsets, which give an
// error and no read outside the file (the sanitizers of the Makefile's rule). The files are made here
#include "../android/mkw_pic.h"
#include <assert.h>
static void w16(uint8_t *p, unsigned v) { p[0] = (uint8_t)v; p[1] = (uint8_t)(v >> 8); }
static void w32(uint8_t *p, uint32_t v) { memcpy(p, &v, 4); }
static void w64(uint8_t *p, uint64_t v) { memcpy(p, &v, 8); }
enum { W = 96, H = 40, TH = 1, DATA = 0x400, ROW = W * 4, SIZE = DATA + 2 * 6 * 1024 * 2 };
static uint32_t pixel(uint32_t x, uint32_t y) { return x | y << 8 | (x ^ y) << 16 | 0xff000000u; }
static void texture(uint8_t *d, uint32_t rec, const char *name, uint32_t nm, uint32_t mip, uint32_t data) {
    memcpy(d + rec, "BRTI", 4); w32(d + rec + 0x1c, 0x0b01); w32(d + rec + 0x24, W); w32(d + rec + 0x28, H); w32(d + rec + 0x34, TH); w64(d + rec + 0x60, nm); w64(d + rec + 0x70, mip); w64(d + mip, data);
    w16(d + nm, (unsigned)strlen(name)); memcpy(d + nm + 2, name, strlen(name) + 1);
}
static uint8_t *bntx(void) {   // two textures; the second holds the pixels in block-linear order, written from the order's own description: GOBs of 64 x 8 bytes, 2 high to a block
    uint8_t *d = calloc(1, SIZE); memcpy(d, "BNTX", 4); w32(d + 0x24, 2); w64(d + 0x28, 0x40); w64(d + 0x40, 0x50); w64(d + 0x48, 0x100);
    texture(d, 0x50, "First", 0x200, 0x240, DATA); texture(d, 0x100, "Coin_00^w", 0x220, 0x248, DATA);
    static const int X[4] = {0, 64, 256, 320}, Y[8] = {0, 16, 32, 48, 128, 144, 160, 176};
    for (uint32_t y = 0; y < H; y++) for (uint32_t x = 0; x < W; x++) {
        uint32_t b = x * 4, gob = (y / 16 * (ROW / 64) + b / 64) * 1024 + y % 16 / 8 * 512; uint32_t v = pixel(x, y); memcpy(d + DATA + gob + Y[y % 8] + X[b % 64 / 16] + b % 16, &v, 4);
    }
    return d;
}
static int check(const char *path) {
    FILE *f = fopen(path, "rb"); assert(f); uint32_t h[6]; assert(fread(h, 4, 6, f) == 6 && h[0] == KART_PIC && h[1] == W && h[2] == H && h[3] == 0x0b01 && h[4] == 1 && h[5] == 1);
    for (uint32_t y = 0; y < H; y++) for (uint32_t x = 0; x < W; x++) { uint32_t v; assert(fread(&v, 4, 1, f) == 1 && v == pixel(x, y)); }
    assert(fgetc(f) == EOF); fclose(f); remove(path); return 1;
}
int main(void) {
    const char *out = "t_android_mkwpic.out"; uint8_t *d = bntx();
    assert(kart_pic_write(d, SIZE, NULL, "Coin_00", out) == 0 && check(out)); assert(kart_pic_write(d, SIZE, NULL, NULL, out) == 0 && check(out));
    assert(kart_pic_write(d, SIZE, NULL, "Coin_0", out) == -15 && kart_pic_write(d, SIZE, "x", NULL, out) == -14);
    // in an archive of two files
    size_t an = 0x200 + SIZE; uint8_t *a = calloc(1, an); memcpy(a, "SARC", 4); w16(a + 4, 0x14); w32(a + 0xc, 0x200); memcpy(a + 0x14, "SFAT", 4); w16(a + 0x14 + 6, 2);
    uint8_t *e = a + 0x20; w32(e + 4, 0x01000000); w32(e + 8, 0); w32(e + 12, 4); w32(e + 16 + 4, 0x01000001); w32(e + 16 + 8, 0); w32(e + 16 + 12, SIZE);
    memcpy(a + 0x20 + 32 + 8, "abc", 4); memcpy(a + 0x20 + 32 + 8 + 4, "timg/__Combined.bntx", 21); memcpy(a + 0x200, d, SIZE);
    assert(kart_pic_write(a, an, "timg/__Combined.bntx", "Coin_00", out) == 0 && check(out)); assert(kart_pic_write(a, an, "timg/other", "Coin_00", out) == -14);
    // cut anywhere, and every word of the heads as a wild number: an answer, never a read past the end (each copy is exactly as long as the file)
    for (size_t n = 0; n < an; n += n < 0x640 ? 1 : 997) { uint8_t *c = malloc(n + 1), *t = realloc(c, n ? n : 1); memcpy(t, a, n); kart_pic_write(t, n, "timg/__Combined.bntx", "Coin_00", out); free(t); }
    static const uint64_t bad[] = {UINT64_MAX, UINT64_MAX - 8, 1ull << 63, SIZE - 1, SIZE, 0xffffffffu, 0x7fffffff};
    for (size_t at = 4; at < 0x260; at += 4) for (size_t k = 0; k < sizeof bad / sizeof *bad; k++) for (int wide = 0; wide < 2; wide++) {
        uint8_t *c = malloc(SIZE); memcpy(c, d, SIZE); memcpy(c + at, &bad[k], wide ? 8 : 4); kart_pic_write(c, SIZE, NULL, "Coin_00", out); free(c);
    }
    remove(out); free(a); free(d); puts("mkw pic: order, archive, damaged files passed"); return 0;
}
