// 3DECKER-NX: nvnCommandBufferDrawTexture's rectangle on Vulkan (vka_drawtex.inc), free of Vulkan and NVN types so dm/host/tests/t_android_drawtex.c can check it.
// The source rectangle s (texels) of a texture of tw x th goes to the destination rectangle d (pixels of the target as the game knows it), each {x0, y0, x1, y1}, either corner
// order (a swapped pair mirrors). The replay draws one triangle over the whole target and lets the scissor cut the rectangle out, so nothing here depends on a viewport's limits
#pragma once
#include <math.h>
#include <stdint.h>
// m, t: the present's rot.vert push constants: uv = (m[0] p.x + m[1] p.y, m[2] p.x + m[3] p.y) + t, p = 0..1 over the target; x, y, w, h: the scissor
typedef struct { float m[4], t[2]; int32_t x, y; uint32_t w, h; } vkdt_out;
// One axis: dst a..b and src p..q (game's units), n texels, N pixels of the target's image, k image pixels for one of the game's, clip lo..hi (image pixels)
static inline int vkdt_axis(float a, float b, float p, float q, float n, uint32_t N, float k, int64_t lo, int64_t hi, float *m, float *t, int32_t *at, uint32_t *len) {
    if (!isfinite(a) || !isfinite(b) || !isfinite(p) || !isfinite(q) || a == b || !(n > 0) || !N || !(k > 0)) return 0;
    double r = ((double)q - p) / ((double)b - a);   // texels for one of the game's pixels
    *m = (float)((double)N / k * r / n); *t = (float)((p - a * r) / n);
    // the pixels whose centres are inside the rectangle, in the clip and in the target
    double x0 = ceil((double)(a < b ? a : b) * k - 0.5), x1 = ceil((double)(a < b ? b : a) * k - 0.5);
    if (lo < 0) lo = 0;
    if (hi > (int64_t)N) hi = N;
    if (x0 < (double)lo) x0 = (double)lo;
    if (x1 > (double)hi) x1 = (double)hi;
    if (x1 <= x0) return 0;
    *at = (int32_t)x0; *len = (uint32_t)(x1 - x0); return 1;
}
// W x H: the target level's image size; k: 1, or 0.5 for a half-size image (vka_img.half); cx .. cy1: the scissor in image pixels. 0 = nothing to draw
static inline int vkdt_plan(const float d[4], const float s[4], float tw, float th, uint32_t W, uint32_t H, float k, int64_t cx0, int64_t cy0, int64_t cx1, int64_t cy1, vkdt_out *o) {
    o->m[1] = o->m[2] = 0;
    return vkdt_axis(d[0], d[2], s[0], s[2], tw, W, k, cx0, cx1, &o->m[0], &o->t[0], &o->x, &o->w) &&
           vkdt_axis(d[1], d[3], s[1], s[3], th, H, k, cy0, cy1, &o->m[3], &o->t[1], &o->y, &o->h);
}
