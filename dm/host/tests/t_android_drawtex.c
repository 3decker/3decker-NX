// 3DECKER-NX: nvnCommandBufferDrawTexture's rectangle on Vulkan (dm/gfx/vk_android/vka_drawtex.h): which pixels are drawn and which texel each one's centre reads, checked by
// evaluating the triangle's texture coordinate as the vertex shader and the rasterizer do. Streets of Rage 4's case first: a 1920x1080 movie frame into a 1920x1080 target
#include <stdio.h>
#include "../../gfx/vk_android/vka_drawtex.h"

static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)
static float tu(const vkdt_out *o, int px, uint32_t W, float tw) { return (o->m[0] * ((px + 0.5f) / W) + o->t[0]) * tw; }   // the texel position pixel px's centre samples
static float tv(const vkdt_out *o, int py, uint32_t H, float th) { return (o->m[3] * ((py + 0.5f) / H) + o->t[1]) * th; }
static int near_(float a, float b) { return fabsf(a - b) < 0.02f; }
#define RECT(o, X, Y, W, H) ((o).x == (X) && (o).y == (Y) && (o).w == (W) && (o).h == (H))

int main(void) {
    vkdt_out o;
    const float full[4] = {0, 0, 1920, 1080};
    CHECK(vkdt_plan(full, full, 1920, 1080, 1920, 1080, 1, 0, 0, 1920, 1080, &o) && RECT(o, 0, 0, 1920, 1080), "whole frame");
    CHECK(near_(tu(&o, 0, 1920, 1920), 0.5f) && near_(tu(&o, 1919, 1920, 1920), 1919.5f) && near_(tv(&o, 0, 1080, 1080), 0.5f) && near_(tv(&o, 1079, 1080, 1080), 1079.5f), "texel for pixel, not mirrored");
    // the target's image at half scale (DM_RES_SCALE 0.5, the setting of the phone of issue #559): the whole frame still, two texels a pixel
    CHECK(vkdt_plan(full, full, 1920, 1080, 960, 540, 0.5f, 0, 0, 960, 540, &o) && RECT(o, 0, 0, 960, 540), "half scale: %d,%d %ux%u", o.x, o.y, o.w, o.h);
    CHECK(near_(tu(&o, 0, 960, 1920), 1) && near_(tu(&o, 959, 960, 1920), 1919) && near_(tv(&o, 539, 540, 1080), 1079), "half scale texels");
    // a part of a larger texture (a decoder's 1088 rows) into a part of the target, enlarged twice
    const float d2[4] = {100, 50, 740, 410}, s2[4] = {16, 8, 336, 188};
    CHECK(vkdt_plan(d2, s2, 1920, 1088, 1920, 1080, 1, 0, 0, 1920, 1080, &o) && RECT(o, 100, 50, 640, 360), "a part");
    CHECK(near_(tu(&o, 100, 1920, 1920), 16.25f) && near_(tu(&o, 739, 1920, 1920), 335.75f) && near_(tv(&o, 50, 1080, 1088), 8.25f) && near_(tv(&o, 409, 1080, 1088), 187.75f), "a part's texels");
    // the scissor and the target's edges cut pixels off without moving the picture
    CHECK(vkdt_plan(d2, s2, 1920, 1088, 1920, 1080, 1, 200, 0, 300, 100, &o) && RECT(o, 200, 50, 100, 50) && near_(tu(&o, 200, 1920, 1920), 66.25f), "scissor");
    const float off[4] = {-10, -20, 1910, 1060};
    CHECK(vkdt_plan(off, full, 1920, 1080, 1920, 1080, 1, 0, 0, 1920, 1080, &o) && RECT(o, 0, 0, 1910, 1060) && near_(tu(&o, 0, 1920, 1920), 10.5f) && near_(tv(&o, 0, 1080, 1080), 20.5f), "past the edge");
    // swapped corners mirror, on either rectangle; swapped on both, they do not
    const float fy[4] = {0, 1080, 1920, 0};
    CHECK(vkdt_plan(fy, full, 1920, 1080, 1920, 1080, 1, 0, 0, 1920, 1080, &o) && RECT(o, 0, 0, 1920, 1080) && near_(tv(&o, 0, 1080, 1080), 1079.5f) && near_(tu(&o, 0, 1920, 1920), 0.5f), "destination upside down");
    CHECK(vkdt_plan(full, fy, 1920, 1080, 1920, 1080, 1, 0, 0, 1920, 1080, &o) && near_(tv(&o, 1079, 1080, 1080), 0.5f), "source upside down");
    CHECK(vkdt_plan(fy, fy, 1920, 1080, 1920, 1080, 1, 0, 0, 1920, 1080, &o) && near_(tv(&o, 0, 1080, 1080), 0.5f), "both");
    // only pixels whose centre is inside
    const float half[4] = {0.5f, 0.6f, 2.5f, 2.4f}, one[4] = {0, 0, 1, 1};
    CHECK(vkdt_plan(half, one, 1, 1, 8, 8, 1, 0, 0, 8, 8, &o) && RECT(o, 0, 1, 2, 1), "centres: %d,%d %ux%u", o.x, o.y, o.w, o.h);
    // nothing to draw
    const float none[4] = {5, 5, 5, 9}, nan_[4] = {NAN, 0, 4, 4}, away[4] = {4000, 0, 5000, 100};
    CHECK(!vkdt_plan(none, one, 1, 1, 8, 8, 1, 0, 0, 8, 8, &o), "empty");
    CHECK(!vkdt_plan(nan_, one, 1, 1, 8, 8, 1, 0, 0, 8, 8, &o), "not a number");
    CHECK(!vkdt_plan(away, one, 1, 1, 1920, 1080, 1, 0, 0, 1920, 1080, &o), "outside the target");
    CHECK(!vkdt_plan(full, full, 1920, 1080, 1920, 1080, 1, 10, 10, 10, 20, &o), "empty scissor");
    printf(fails ? "%d failed\n" : "ok\n", fails); return fails != 0;
}
