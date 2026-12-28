// 3DECKER-NX: vka_bindmemo.h: what is bound is the same with the stamp guard and without, and with it the stamp moves exactly when the bytes change; the two slot forms
#include <stdio.h>
#include <stdlib.h>
#include "../../gfx/vk_android_mali/vka_bindmemo.h"
#define CK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); exit(1); } } while (0)
static uint64_t g_s = 0x853c49e6748fea9bull;
static uint32_t rnd(uint32_t n) { g_s ^= g_s << 13; g_s ^= g_s >> 7; g_s ^= g_s << 17; return (uint32_t)(g_s >> 32) % n; }
int main(void) {
    uint64_t a[32] = {0}, b[32] = {0}, old[32], h[8]; long kept = 0;
    for (int i = 0; i < 200000; i++) {
        uint32_t f = rnd(25), n = rnd(9);
        for (uint32_t k = 0; k < n; k++) h[k] = rnd(3) ? b[f + k] : rnd(3);
        memcpy(old, b, sizeof b);
        CK(vkbm_put(a + f, h, 8 * n, 0) == 1);
        int moved = vkbm_put(b + f, h, 8 * n, 1);
        CK(!memcmp(a, b, sizeof a) && moved == !!memcmp(old, b, sizeof b)); kept += !moved;
    }
    CK(kept > 1000);
    // vertex attributes and streams (DM_VK_MALI_VIN_STAMP_GUARD): the plain clear and copy's array and count, and "changed" exactly when they are others
    uint32_t p[16] = {0}, q[16] = {0}, o[16], r[16]; int np = 0, nq = 0; long same = 0;
    for (int i = 0; i < 200000; i++) {
        int f = rnd(4) ? 0 : (int)rnd(17), n = (int)rnd(17u - (uint32_t)f), clear = !(i / 1000 & 1), on = nq;
        for (int k = 0; k < n; k++) r[k] = rnd(8) ? q[f + k] : rnd(3);
        memcpy(o, q, sizeof q);
        if (clear) { memset(p, 0, sizeof p); np = 0; }
        memcpy(p + f, r, 4 * (size_t)n); if (f + n > np) np = f + n;
        int moved = vkbm_put_run(q, 4, 16, &nq, r, f, n, clear);
        CK(!memcmp(p, q, sizeof p) && np == nq && moved == (memcmp(o, q, sizeof q) || on != nq)); same += !moved;
    }
    CK(same > 1000);
    uint8_t s0[VKBM_SLOTS] = {0}, s1[VKBM_SLOTS] = {0}; int n0 = 0, n1 = 0;
    for (uint64_t i = 0; i < 256; i++) {   // 256 uniform buffers of one size, 256 bytes apart
        uint32_t x = vkbm_slot(0x4080000000ull + i * 256, 256, 0, 0), y = vkbm_slot(0x4080000000ull + i * 256, 256, 0, 1);
        CK(x < VKBM_SLOTS && y < VKBM_SLOTS);
        CK(x == ((((0x4080000000ull + i * 256) * 0x9e3779b97f4a7c15ull) ^ 256) & 255));   // off: the slot as it was
        n0 += !s0[x]; s0[x] = 1; n1 += !s1[y]; s1[y] = 1;
    }
    CK(n0 == 1 && n1 > 128);
    printf("t_android_mali_bindmemo: ok (%ld binds of the same bytes; 256 buffers over %d slot(s), %d with the other form)\n", kept, n0, n1);
    return 0;
}
