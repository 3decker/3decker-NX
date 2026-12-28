// 3DECKER-NX: up_bc_bands (dm/gfx/vk_android_mali/vka_upparts.h, DM_VK_MALI_BC_BANDS): a big BCn slice decoded in bands by several threads gives the bytes of the decode in one
// call, for every BCn format and for sizes that are not whole blocks, with the real decoder; a small slice and DM_VK_UPLOAD_MT=0 stay with the caller; a failed band is reported
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static int g_mt = 3;
#define VKA_ENV(n, d) (!strcmp(n, "DM_VK_UPLOAD_MT") ? g_mt : (d))
static inline uint64_t vka_fp_host(const char *w) { (void)w; return 0; }
#include "../../gfx/vk_android_mali/vka_upparts.h"
#include "../../gfx/vk_android_mali/vka_bc_dec.h"
#define CK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); exit(1); } } while (0)
static int refuse(int f, const uint8_t *s, uint8_t *d, uint32_t w, uint32_t h) { (void)f; (void)s; (void)d; (void)w; return h < 64; }   // (the last band only)
int main(void) {
    static const uint32_t S[][2] = {{1024, 512}, {1024, 1024}, {1023, 1021}, {2048, 257}, {130, 4099}, {8192, 65}};
    int n = 0;
    for (int fmt = 0x41; fmt <= 0x50; fmt++) for (unsigned k = 0; k < sizeof S / sizeof *S; k++) {
        CK(vka_bc_is_bcn(fmt));
        uint32_t w = S[k][0], h = S[k][1], bpb = fmt == 0x41 || fmt == 0x42 || fmt == 0x45 || fmt == 0x46 || fmt == 0x49 || fmt == 0x4A ? 8 : 16, bpp = (uint32_t)vka_bc_dst_bpp(fmt);
        size_t sz = (size_t)((w + 3) / 4) * ((h + 3) / 4) * bpb, out = (size_t)w * h * bpp;
        uint8_t *src = malloc(sz), *a = malloc(out), *b = malloc(out + 64); CK(src && a && b);   // (src and a exactly their size: a read or write past them is the sanitizer's)
        uint32_t s = 77 + (uint32_t)fmt; for (size_t i = 0; i < sz; i++) { s = s * 1664525u + 1013904223u; src[i] = (uint8_t)(s >> 23); }
        memset(a, 0xA5, out); memset(b, 0xA5, out + 64);
        int fail = 0; CK(up_bc_bands(vka_bc_decode, fmt, bpb, bpp, src, b + 32, w, h, &fail) == 1 && !fail);
        CK(!vka_bc_decode(fmt, src, a, w, h) && !memcmp(a, b + 32, out)); n++;
        for (int i = 0; i < 32; i++) CK(b[i] == 0xA5 && b[32 + out + i] == 0xA5);
        free(src); free(a); free(b);
    }
    static uint8_t in[1024 * 1024], px[1024 * 1025 * 4]; int fail = 0;
    CK(!up_bc_bands(vka_bc_decode, 0x4D, 16, 4, in, px, 512, 512, &fail));   // small: the caller's own thread
    CK(!up_bc_bands(vka_bc_decode, 0x24, 16, 0, in, px, 1024, 1024, &fail));  // not a BCn format
    CK(up_bc_bands(refuse, 0x4D, 16, 4, in, px, 1024, 1025, &fail) == 1 && fail);
    g_mt = 0; CK(!up_bc_bands(vka_bc_decode, 0x4D, 16, 4, in, px, 1024, 1024, &fail));
    printf("t_android_mali_bcbands: ok (%d images)\n", n); return 0;
}
