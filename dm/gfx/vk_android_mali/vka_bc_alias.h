// Pure-C block/pixel geometry helpers for Mali BCn alias synchronization.
#ifndef VKA_BC_ALIAS_H
#define VKA_BC_ALIAS_H

#include <stdint.h>

typedef struct {
    uint32_t x, y, w, h;
} vka_bc_rect;

static inline uint32_t vka_bc_alias_mip_dim(uint32_t n, uint32_t level) {
    if (!n) return 1;
    return level < 32 && (n >> level) ? (n >> level) : 1;
}

// One texel of the raw source image holds one compressed BCn block (bw x bh pixels in dst).
// Clips block bounds against the source mip dimensions and clips destination pixel extents to (dw, dh).
// Returns 0 on mismatched mip grids or empty/out-of-bounds rectangles.
static inline int vka_bc_alias_clip(uint32_t sw, uint32_t sh, uint32_t dw, uint32_t dh,
                                    uint32_t bw, uint32_t bh,
                                    vka_bc_rect *blocks, vka_bc_rect *pixels) {
    if (!dw || !dh || !bw || !bh || !blocks || !pixels) return 0;
    if (sw != (dw - 1) / bw + 1 || sh != (dh - 1) / bh + 1) return 0;
    if (blocks->x >= sw || blocks->y >= sh || !blocks->w || !blocks->h) return 0;
    if (blocks->w > sw - blocks->x) blocks->w = sw - blocks->x;
    if (blocks->h > sh - blocks->y) blocks->h = sh - blocks->y;
    pixels->x = blocks->x * bw;
    pixels->y = blocks->y * bh;
    if (pixels->x >= dw || pixels->y >= dh) return 0;
    uint32_t right = dw - pixels->x, bottom = dh - pixels->y;
    pixels->w = (uint64_t)blocks->w * bw > right ? right : blocks->w * bw;
    pixels->h = (uint64_t)blocks->h * bh > bottom ? bottom : blocks->h * bh;
    return pixels->w > 0 && pixels->h > 0;
}

#endif
