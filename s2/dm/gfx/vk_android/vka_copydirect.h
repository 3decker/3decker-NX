// 3DECKER-NX: which bytes of a block-compressed texture's storage a texture copy reads, and where they go (DM_VK_COPY_DIRECT, vka_tex.c "Copies straight from a texture's
// storage"). After TheRealBeaw's DM_VK_COPY_DIRECT (3c47a74, 30ff1e0; GPL-3.0-or-later). No Vulkan, so that it can be tested alone (dm/host/tests/t_android_copydirect.c)
#ifndef VKA_COPYDIRECT_H
#define VKA_COPYDIRECT_H
#include "../tex/nvn_deswizzle.h"
enum { CD_MIN = 1 << 20, CD_PIECE = 4 << 20, CD_SEEN = 256 };
typedef struct { uint32_t x, y, w, h; } cd_rect;   // texels
// g0, g1: the columns of 64 bytes read, y0, y1: the block rows; pitch: a row in staging; xoff: where the first block is in its first column; ew, eh: the texels written;
// per: block rows a piece; bytes: of staging; exact: of the blocks copied, all layers; whole: all of the level
typedef struct { uint32_t g0, g1, y0, y1, xoff, ew, eh, per, band_rows; uint64_t band_bytes, block, base; size_t pitch; uint64_t bytes, exact; int whole; } cd_plan;
typedef struct { uint32_t y0, y1, row_length, x, y, w, h; } cd_piece;   // block rows [y0, y1) and the copy region for them: bufferRowLength and the destination's texels

// Region s of level lv, layers [ly, ly + nz) of d, into (dx, dy) of a level of dw x dh texels of blocks as large. 0: not one this path takes
static inline int cd_make(const nvn_texdesc *d, uint32_t layers, uint32_t bw, uint32_t bh, uint32_t bpb, uint32_t lv, uint32_t ly, uint32_t nz, cd_rect s, uint32_t dx, uint32_t dy, uint32_t dw, uint32_t dh, cd_plan *p) {
    uint32_t row_bytes, rows, slices, b; unsigned th, td;
    if (!nz || !s.w || !s.h || !bpb || 64 % bpb || (uint64_t)ly + nz > layers || lv >= (d->levels ? d->levels : 1)) return 0;
    uint32_t sw = d->width >> lv ? d->width >> lv : 1, sh = d->height >> lv ? d->height >> lv : 1;
    if (s.x % bw || s.y % bh || dx % bw || dy % bh || (uint64_t)s.x + s.w > ((uint64_t)sw + bw - 1) / bw * bw || (uint64_t)s.y + s.h > ((uint64_t)sh + bh - 1) / bh * bh || (uint64_t)dx + s.w > dw || (uint64_t)dy + s.h > dh) return 0;
    if (nvn_deswizzle_geom(d, lv, ly, &row_bytes, &rows, &slices, &p->base, &th, &td, &b) || slices != 1 || td || b != bpb || nvn_deswizzle_bands(d, lv, &p->band_rows, &p->band_bytes) || !p->band_rows) return 0;
    uint32_t cols = (s.w + bw - 1) / bw, nrows = (s.h + bh - 1) / bh, xb = s.x / bw * bpb;
    p->ew = cols * bw > dw - dx ? dw - dx : cols * bw; p->eh = nrows * bh > dh - dy ? dh - dy : nrows * bh;   // (a part of a block copies the block)
    p->g0 = xb >> 6; p->g1 = (xb + cols * bpb + 63) >> 6; p->y0 = s.y / bh; p->y1 = p->y0 + nrows; p->xoff = xb & 63;
    p->block = 512ull << th; p->pitch = (size_t)(p->g1 - p->g0) * 64;
    if (p->y1 > rows || p->g1 > p->band_bytes / p->block) return 0;
    p->per = (uint32_t)(CD_PIECE / p->pitch) / p->band_rows * p->band_rows; if (!p->per) p->per = p->band_rows;
    p->bytes = (uint64_t)p->pitch * nrows * nz; p->exact = (uint64_t)cols * bpb * nrows * nz; p->whole = !s.x && !s.y && s.w >= sw && s.h >= sh;
    return 1;
}
// The piece that starts at block row y (the first: p->y0), whole bands of the storage; the next one starts at its y1
static inline cd_piece cd_next(const cd_plan *p, uint32_t y, uint32_t bw, uint32_t bh, uint32_t bpb, uint32_t dx, uint32_t dy) {
    uint32_t e = y / p->band_rows * p->band_rows + p->per; if (e > p->y1) e = p->y1;
    uint32_t t0 = (y - p->y0) * bh, t1 = (e - p->y0) * bh; if (t1 > p->eh) t1 = p->eh;
    return (cd_piece){y, e, (uint32_t)(p->pitch / bpb) * bw, dx, dy + t0, p->ew, t1 - t0};
}
// The storage read for one layer: from the texture's start
static inline void cd_range(const cd_plan *p, uint64_t *off, uint64_t *end) { *off = p->base + p->y0 / p->band_rows * p->band_bytes; *end = p->base + (p->y1 + p->band_rows - 1) / p->band_rows * p->band_bytes; }

// A texture copied from again and again is no sheet passing through: it gets its image once a level would be copied whole a second time, or more than twice its storage in all
typedef struct { uint64_t serial, bytes; uint32_t whole; } cd_seen;
static inline cd_seen *cd_slot(cd_seen *t, uint64_t serial) { return &t[(serial * 0x9E3779B97F4A7C15ull) >> 56]; }
static inline int cd_again(cd_seen *t, uint64_t serial, uint64_t size, uint32_t lv, const cd_plan *p) {
    const cd_seen *s = cd_slot(t, serial); if (s->serial != serial) return 0;
    return s->bytes + p->exact > 2 * size || (s->whole >> (lv & 31) & 1);
}
static inline int cd_note(cd_seen *t, uint64_t serial, uint32_t lv, const cd_plan *p) {   // 1: the first copy out of it
    cd_seen *s = cd_slot(t, serial); int first = s->serial != serial;
    if (first) *s = (cd_seen){serial, 0, 0};
    s->bytes += p->exact; s->whole |= (uint32_t)(p->whole != 0) << (lv & 31);
    return first;
}
#endif
