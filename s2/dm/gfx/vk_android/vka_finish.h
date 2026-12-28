// 3DECKER-NX: DM_VK_FINISH's six numbers and what the shader gets for them, pure C (dm/host/tests/t_android_finish.c checks it). "<sharpening 0..100>,<vibrance -100..100>,
// <gamma 50..200, 100 = as it is>,<colour blindness 0..3>,<smooth colour bands 0/1>,<smooth edges 0/1>"; missing numbers are the neutral ones. All neutral = the pass is off
#pragma once
#include <stdio.h>
#include <string.h>

typedef struct { int sharp, vib, gamma, cvd, band, edge; } vkfin;
typedef struct { int rect[4]; float a[4]; int b[4]; } vkfin_pc;   // finish.frag's push constants

static inline int vkfin_in(int v, int lo, int hi) { return v < lo ? lo : v > hi ? hi : v; }
// 1 = something to do
static inline int vkfin_parse(const char *s, vkfin *f) {
    *f = (vkfin){0, 0, 100, 0, 0, 0};
    if (!s || !*s) return 0;
    sscanf(s, "%d,%d,%d,%d,%d,%d", &f->sharp, &f->vib, &f->gamma, &f->cvd, &f->band, &f->edge);
    f->sharp = vkfin_in(f->sharp, 0, 100); f->vib = vkfin_in(f->vib, -100, 100); f->gamma = f->gamma <= 0 ? 100 : vkfin_in(f->gamma, 50, 200);
    if (f->cvd < 0 || f->cvd > 3) f->cvd = 0;
    f->band = f->band > 0; f->edge = f->edge > 0;
    return f->sharp || f->vib || f->gamma != 100 || f->cvd || f->band || f->edge;
}
// The letterbox [dx, dx + dw) x [dy, dy + dh) as the user sees it, in the pixels of a w x h swapchain image turned clockwise by quarters (0..3): first and last pixel
static inline void vkfin_rect(int quarters, int w, int h, int dx, int dy, int dw, int dh, int r[4]) {
    int x = dx, y = dy, rw = dw, rh = dh;
    if (quarters == 1) { x = w - dy - dh; y = dx; rw = dh; rh = dw; }
    else if (quarters == 2) { x = w - dx - dw; y = h - dy - dh; }
    else if (quarters == 3) { x = dy; y = h - dx - dw; rw = dh; rh = dw; }
    r[0] = vkfin_in(x, 0, w - 1); r[1] = vkfin_in(y, 0, h - 1); r[2] = vkfin_in(x + rw - 1, r[0], w - 1); r[3] = vkfin_in(y + rh - 1, r[1], h - 1);
}
// scale: screen pixels to one pixel of the game's picture
static inline void vkfin_fill(const vkfin *f, const int r[4], float scale, vkfin_pc *p) {
    memcpy(p->rect, r, sizeof p->rect);
    p->a[0] = f->sharp / 100.0f; p->a[1] = f->vib / 100.0f; p->a[2] = 100.0f / f->gamma;
    p->a[3] = !f->edge ? 0 : scale < 1 ? 1 : scale > 3 ? 3 : scale;
    p->b[0] = f->cvd; p->b[1] = f->band; p->b[2] = f->band || f->vib || f->gamma != 100 || f->cvd; p->b[3] = 0;
}
