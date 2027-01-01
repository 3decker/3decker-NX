// 3DECKER-NX: vka_mali_save.h: a uniform buffer found again is the one a new copy would give, whatever moved in between; a set found again holds the same writes; the uploads' one buffer
#include <stdio.h>
#include "../../gfx/vk_android_mali/vka_mali_save.h"
#define CK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); exit(1); } } while (0)
static uint64_t g_s = 0x853c49e6748fea9bull;
static uint32_t rnd(uint32_t n) { g_s ^= g_s << 13; g_s ^= g_s >> 7; g_s ^= g_s << 17; return (uint32_t)(g_s >> 32) % n; }
static vkul_tab T; static vkdr M;
static long ubos(int two) {   // the model: what a bind gives is a function of the range and of the five numbers; the table must never give another
    memset(&T, 0, sizeof T); uint64_t sub = 1, gw = 1; uint32_t iv = 1, seg = 1, ub = 1;
    for (int i = 0; i < 400000; i++) {
        switch (rnd(4000)) { case 0: sub++; break; case 1: gw++; break; case 2: iv++; break; case 3: seg++; break; case 4: ub++; break; }
        vkul_key k = {0x4080000000ull + rnd(700) * 256ull, rnd(3) ? 256 : 1024, sub, gw, iv, seg, ub};
        uint64_t want = k.addr ^ k.size << 40 ^ sub * 3 ^ gw * 1000003 ^ iv * 7919ull ^ seg * 104729ull ^ ub * 1299709ull;
        const uint64_t *v = vkul_find(&T, &k, two);
        if (v) CK(v[0] == want && v[1] == k.addr && v[2] == k.size); else vkul_put(&T, &k, two, want, k.addr, k.size);
        if (!v) { v = vkul_find(&T, &k, two); CK(v && v[0] == want); T.looks--; T.hits--; }   // just put: found
    }
    CK(T.looks == 400000 && T.hits <= T.looks && (two || !T.hits2));
    return (long)T.hits;
}
int main(void) {
    long one = ubos(0), two = ubos(1); CK(one > 50000 && two > one);
    // two ranges of one slot, bound in turn: one place finds none, two find all but the first of each
    uint64_t a = 0x4080000000ull, b = a; do b += 256; while (vkul_slot(b, 256) != vkul_slot(a, 256));
    for (int w = 0; w < 2; w++) {
        memset(&T, 0, sizeof T);
        for (int i = 0; i < 100; i++) { vkul_key k = {i & 1 ? b : a, 256, 1, 1, 1, 1, 1}; if (!vkul_find(&T, &k, w)) vkul_put(&T, &k, w, k.addr, 0, 0); }
        CK(T.hits == (w ? 98 : 0));
    }
    // one address, two sizes, one slot: never one for the other
    uint64_t z = 256; do z += 16; while (vkul_slot(a, z) != vkul_slot(a, 256));
    for (int w = 0; w < 2; w++) { vkul_key x = {a, 256, 9, 1, 1, 1, 1}, y = x; y.size = z; vkul_put(&T, &x, w, 1, 0, 0); CK(!vkul_find(&T, &y, w)); }
    // sets: found only when every write is the same as the last set's, never past a submission's start
    vkdr_w w[VKDR_MAX], last[VKDR_MAX]; uint64_t next = 1, lset = 0, llay = 0; uint32_t ln = 0; long f = 0;
    memset(w, 0, sizeof w); vkdr_begin(&M, 1);
    for (int i = 0; i < 300000; i++) {
        if (!rnd(50)) { vkdr_begin(&M, 1); lset = 0; }
        CK(M.on);
        uint32_t n = 1 + rnd(3) * 4; uint64_t lay = 1 + !rnd(8);
        if (!rnd(4)) w[rnd(n)].w[rnd(5)] ^= 1ull << rnd(64);
        uint64_t s = vkdr_find(&M, lay, n, w); int same = lset && llay == lay && ln == n && !memcmp(last, w, n * sizeof *w);
        CK(s == (same ? lset : 0)); f += same;
        if (!s) { vkdr_put(&M, lay, n, w, next); lset = next++; llay = lay; ln = n; memcpy(last, w, sizeof w); }
    }
    CK(f > 10000);
    // nothing found: it stops looking for VKDR_PAUSE submissions, then looks again
    memset(&M, 0, sizeof M); vkdr_begin(&M, 1);
    for (uint64_t i = 0; i < VKDR_LOOK; i++) { w[0].w[2] = i + 1; CK(!vkdr_find(&M, 1, 1, w)); vkdr_put(&M, 1, 1, w, 5); }
    int off = 0; vkdr_begin(&M, 1); while (!M.on) { off++; CK(off <= VKDR_PAUSE); vkdr_begin(&M, 1); }
    CK(off == VKDR_PAUSE && !M.set);
    vkdr_begin(&M, 0); CK(!M.on);
    // the uploads' buffer: levels from large to small keep it, a larger piece gets a larger one
    uint8_t *buf = NULL; size_t cap = 0; uint8_t *p = vkbr_take(&buf, &cap, 4096); CK(p && p == buf && cap == 4096);
    for (size_t n = 4096; n; n /= 2) { CK(vkbr_take(&buf, &cap, n) == p && cap == 4096); memset(p, 1, n); }
    p = vkbr_take(&buf, &cap, 9000); CK(p && cap == 9000); memset(p, 2, 9000); free(buf);
    CK(vkb4_fits(5, 5, 2, 2, 2, 64, 200, 200) && vkb4_fits(1, 1, 1, 1, 1, 8, 4, 8));
    CK(!vkb4_fits(5, 5, 2, 1, 2, 64, 200, 200) && !vkb4_fits(5, 5, 2, 2, 2, 63, 200, 200) && !vkb4_fits(5, 5, 2, 2, 2, 64, 199, 200) && !vkb4_fits(5, 5, 2, 2, 2, 64, 201, 200) && !vkb4_fits(0, 5, 1, 1, 2, 64, 200, 200));
    CK(!vkb4_fits(65535, 65535, 0xffffffffu, 65535, 65535, ~0ull >> 1, ~0ull >> 1, ~0ull));
    printf("t_android_mali_save: ok (uniform buffers found again: %ld with one place, %ld with two; %ld sets)\n", one, two, f);
    return 0;
}
