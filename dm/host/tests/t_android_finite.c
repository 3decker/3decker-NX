// 3DECKER-NX: vka_finite.h: NaN and infinity in float texels become 0, every finite value and every other format stays as it is
#include <stdio.h>
#include "../../gfx/nvn/include/nvn.h"
#ifdef MALI
#include "../../gfx/vk_android_mali/vka_finite.h"
#else
#include "../../gfx/vk_android/vka_finite.h"
#endif
static int fails;
#define CHECK(c, m) do { if (!(c)) { printf("FAILED line %d: %s\n", __LINE__, m); fails++; } } while (0)
static uint32_t one32(uint32_t fmt, uint32_t v, uint64_t *k) { *k = finite_fix(fmt, (uint8_t *)&v, 4); return v; }
int main(void) {
    uint64_t k;
    const uint32_t R = 0x7c0, G = 0x7c0u << 11, B = 0x3e0u << 22, ok = 0x3c0u | 0x3c1u << 11 | 0x1e1u << 22;   // exponent all ones; 1.0 and a little
    CHECK(one32(NVN_FORMAT_R11G11B10F, ok, &k) == ok && !k, "a finite R11G11B10F texel changed");
    CHECK(one32(NVN_FORMAT_R11G11B10F, (ok & ~0x7ffu) | R | 1, &k) == (ok & ~0x7ffu) && k == 1, "a NaN red was not zeroed alone");
    CHECK(one32(NVN_FORMAT_R11G11B10F, (ok & ~(0x7ffu << 11)) | G, &k) == (ok & ~(0x7ffu << 11)) && k == 1, "an infinite green was not zeroed alone");
    CHECK(one32(NVN_FORMAT_R11G11B10F, (ok & ~(0x3ffu << 22)) | B, &k) == (ok & ~(0x3ffu << 22)) && k == 1, "an infinite blue was not zeroed alone");
    CHECK(one32(NVN_FORMAT_R11G11B10F, ~0u, &k) == 0 && k == 1, "an all-ones texel was not zeroed");
    CHECK(one32(NVN_FORMAT_R11G11B10F, 0x7bfu | 0x7bfu << 11 | 0x3dfu << 22, &k) == (0x7bfu | 0x7bfu << 11 | 0x3dfu << 22) && !k, "the largest finite texel changed");
    uint64_t bad = 0;   // every half-float value
    for (uint32_t v = 0; v < 65536; v++) { uint16_t h = (uint16_t)v; uint64_t n = finite_fix(NVN_FORMAT_RGBA16F, (uint8_t *)&h, 2); int nonf = (v >> 10 & 31) == 31; if (h != (nonf ? 0 : v) || n != (uint64_t)nonf) bad++; }
    CHECK(!bad, "a half-float value came out wrong");
    static const uint32_t f32[][2] = {{0x3f800000, 0x3f800000}, {0x7f7fffff, 0x7f7fffff}, {0x80000000, 0x80000000}, {0x7f800000, 0}, {0xff800000, 0}, {0x7fc00000, 0}, {0xffffffff, 0}};
    for (unsigned i = 0; i < sizeof f32 / sizeof *f32; i++) CHECK(one32(NVN_FORMAT_RGBA32F, f32[i][0], &k) == f32[i][1] && k == (f32[i][0] != f32[i][1]), "a 32-bit float came out wrong");
    CHECK(one32(NVN_FORMAT_RGBA8, ~0u, &k) == ~0u && !k && !finite_fmt(NVN_FORMAT_RGBA8), "a format without floats changed");
    uint8_t odd[7]; memset(odd, 0xff, sizeof odd); CHECK(finite_fix(NVN_FORMAT_R32F, odd, 7) == 1 && odd[4] == 0xff && odd[6] == 0xff, "bytes after the last whole texel changed");
    CHECK(finite_fmt(NVN_FORMAT_R11G11B10F) && finite_fmt(NVN_FORMAT_R16F) && finite_fmt(NVN_FORMAT_RG32F), "a float format is not looked at");
    printf("%s: %s\n", __FILE__, fails ? "FAILED" : "ok");
    return fails != 0;
}
