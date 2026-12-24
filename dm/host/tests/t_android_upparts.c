// The replay's parallel deswizzle (dm/gfx/vk_android/vka_upparts.h, DM_VK_UPLOAD_MT and DM_VK_BANDS_MT): a run of block rows done in parts gives the bytes the serial call gives
// and writes nothing outside the run; when the call returns no helper still reads the storage or writes the scratch memory (both are freed at once here, with batches of very
// different sizes one after another, so a late helper is a fault under the address sanitizer and a wrong byte without it); a second thread's call meanwhile is refused, not mixed in
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static int g_mt = 3;
#define VKA_ENV(n, d) (!strcmp(n, "DM_VK_UPLOAD_MT") ? g_mt : (d))
static inline uint64_t vka_fp_host(const char *w) { (void)w; return 0; }
#ifndef UPPARTS_H
#define UPPARTS_H "../../gfx/vk_android/vka_upparts.h"
#endif
#include UPPARTS_H

static _Atomic int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

static uint32_t rnd(uint32_t *s) { *s = *s * 1664525u + 1013904223u; return *s >> 8; }
static int run(uint32_t *seed, int want) {   // one random run of bands of a random texture, as upload_bands_tracked makes them; 1 = it went in parallel
    static const struct { int fmt, bw, bpb; } F[] = {{0x25, 1, 4}, {0x42, 4, 8}, {0x4d, 4, 16}};   // RGBA8, BC1, BC7
    int k = (int)(rnd(seed) % 3);
    nvn_texdesc d = {.target = 1, .format = F[k].fmt, .width = 64 + (int)(rnd(seed) % 1500), .height = 64 + (int)(rnd(seed) % 1500), .depth = 1, .levels = 1};
    nvn_texlayout L; nvn_tex_layout(&d, &L);
    uint32_t bx = (uint32_t)(d.width + F[k].bw - 1) / (uint32_t)F[k].bw, by = (uint32_t)(d.height + F[k].bw - 1) / (uint32_t)F[k].bw, br; uint64_t bb;
    size_t pitch = (size_t)bx * (size_t)F[k].bpb;
    if (nvn_deswizzle_block_rows(&d, 0) != (int)by || nvn_deswizzle_bands(&d, 0, &br, &bb)) { CHECK(0, "format %#x not laid out", d.format); return 0; }
    uint32_t nb = (by + br - 1) / br, k0 = rnd(seed) % nb, k1 = k0 + 1 + rnd(seed) % (nb - k0), y0 = k0 * br, y1 = k1 * br < by ? k1 * br : by;
    size_t sz = (size_t)(y1 - y0) * pitch;
    uint8_t *src = malloc(L.size), *a = malloc(sz + 64), *b = malloc(sz + 64);
    for (size_t i = 0; i < L.size; i++) src[i] = (uint8_t)(i * 2654435761u >> 23);
    memset(a, 0xA5, sz + 64); memset(b, 0xA5, sz + 64);
    int bad = 0, took = up_rows_parallel(&d, 0, 0, src, (uint8_t *)((uintptr_t)a + 32 - (size_t)y0 * pitch), pitch, y0, y1, &bad);
    if (took) {
        CHECK(!bad, "a part failed");
        CHECK(!nvn_deswizzle_rows(&d, 0, 0, src, (uint8_t *)((uintptr_t)b + 32 - (size_t)y0 * pitch), pitch, y0, y1), "the serial call failed");
        CHECK(!memcmp(a, b, sz + 64), "%dx%d format %#x rows %u-%u: not the serial call's bytes", d.width, d.height, d.format, y0, y1);
    } else CHECK(!want || sz <= 65536 + 8 * pitch, "%zu bytes were not taken", sz);
    memset(src, 0, L.size);   // (a helper still at it would leave its bytes, or fault below)
    free(src); free(a); free(b);
    return took;
}
static void *other(void *a) { uint32_t s = 77; int n = 0; (void)a; for (int i = 0; i < 300; i++) n += run(&s, 0); return (void *)(intptr_t)n; }

int main(void) {
    uint32_t s = 5; int n = 0;
    for (int i = 0; i < 1500; i++) { if (i % 100 == 0) g_mt = 1 + (i / 100) % 6; n += run(&s, 1); }
    CHECK(n > 500, "only %d runs in parallel", n);
    pthread_t t; pthread_create(&t, NULL, other, NULL); for (int i = 0; i < 300; i++) run(&s, 0); pthread_join(t, NULL);
    g_mt = 0; CHECK(!run(&s, 0), "DM_VK_UPLOAD_MT=0 keeps it on the calling thread");
    // a texture the deswizzler refuses: every part says so, the call ends and reports it
    g_mt = 3; nvn_texdesc d = {.target = 1, .format = 0x25, .width = 1024, .height = 1024, .depth = 1, .levels = 1}; int bad = 0; static uint8_t x[64];
    if (up_rows_parallel(&d, 9, 0, x, x, 4096, 0, 1024, &bad)) CHECK(bad, "a refused level reported no failure");
    if (fails) { printf("t_android_upparts: %d failed\n", (int)fails); return 1; }
    printf("t_android_upparts: ok (%d runs in parallel)\n", n); return 0;
}
