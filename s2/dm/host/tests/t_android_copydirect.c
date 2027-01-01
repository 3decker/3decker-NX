// DM_VK_COPY_DIRECT (3DECKER-NX; vka_copydirect.h, nvn_deswizzle_rect): what a copy straight from a sheet's storage puts into the destination is what the copy through an image of
// the whole sheet puts there, block for block, and nothing else is written or read. Usage: t_android_copydirect
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../../gfx/vk_android/vka_copydirect.h"
static int fails, done, refused;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)
static uint64_t rng = 0x9E3779B97F4A7C15ull;
static uint32_t rnd(uint32_t n) { rng ^= rng << 13; rng ^= rng >> 7; rng ^= rng << 17; return n ? (uint32_t)(rng >> 20) % n : 0; }
static uint32_t mip(uint32_t s, uint32_t l) { return s >> l ? s >> l : 1; }

static void one(const nvn_texdesc *d, const uint8_t *st, const nvn_texlayout *L, int whole) {
    int bw, bh; uint32_t bpb = (uint32_t)nvn_fmt_bpb(d->format, &bw, &bh), lv = rnd(d->levels), ly = rnd(L->layers), nz = 1 + rnd(L->layers - ly);
    uint32_t sw = mip(d->width, lv), sh = mip(d->height, lv), bx = (sw + bw - 1) / bw, by = (sh + bh - 1) / bh;
    cd_rect s = {whole ? 0 : rnd(bx) * bw, whole ? 0 : rnd(by) * bh, 0, 0};
    s.w = whole ? sw : 1 + rnd(bx * bw - s.x); s.h = whole ? sh : 1 + rnd(by * bh - s.y);
    // the destination's level: somewhat larger, the region at its edge or inside it
    uint32_t dx = rnd(3) * bw, dy = rnd(3) * bh, dw = dx + s.w + (rnd(2) ? rnd(40) : 0), dh = dy + s.h + (rnd(2) ? rnd(40) : 0), dbx = (dw + bw - 1) / bw, dby = (dh + bh - 1) / bh;
    cd_plan p;
    if (!cd_make(d, L->layers, bw, bh, bpb, lv, ly, nz, s, dx, dy, dw, dh, &p)) { refused++; return; }
    size_t img = (size_t)dbx * bpb * dby; uint8_t *got = malloc(img), *want = malloc(img), *lin = malloc((size_t)bx * bpb * by), *only = malloc(L->size);
    if (whole) CHECK(p.whole && p.exact == (uint64_t)bx * bpb * by * nz, "a whole level is told as one");
    for (uint32_t z = 0; z < nz; z++) {
        memset(got, 0xCD, img); memset(want, 0xCD, img);
        nvn_deswizzle(d, lv, ly + z, st, lin, (size_t)bx * bpb);
        uint32_t cw = (s.w + bw - 1) / bw, ch = (s.h + bh - 1) / bh;
        for (uint32_t y = 0; y < ch; y++) memcpy(want + ((size_t)(dy / bh + y) * dbx + dx / bw) * bpb, lin + ((size_t)(s.y / bh + y) * bx + s.x / bw) * bpb, (size_t)cw * bpb);
        uint64_t o, e; cd_range(&p, &o, &e); o += z * L->layer_size; e += z * L->layer_size; if (e > L->size) e = L->size;
        memset(only, 0xEE, L->size); memcpy(only + o, st + o, e - o);   // (the range the caller checks is mapped is all that is read)
        for (uint32_t y = p.y0; y < p.y1;) {
            cd_piece c = cd_next(&p, y, bw, bh, bpb, dx, dy); size_t n = (size_t)(c.y1 - y) * p.pitch; uint8_t *b = malloc(n + 64); memset(b + n, 0xAB, 64);
            CHECK(c.y1 > y && !nvn_deswizzle_rect(d, lv, ly + z, only, b - (size_t)y * p.pitch, p.pitch, p.g0, p.g1, y, c.y1), "a piece of rows %u-%u", y, c.y1);
            int over = 0; for (int i = 0; i < 64; i++) over |= b[n + i] != 0xAB;
            CHECK(!over, "staging written past its end");
            CHECK(!(c.w % bw && c.x + c.w != dw) && !(c.h % bh && c.y + c.h != dh) && c.x + c.w <= dw && c.y + c.h <= dh && !(c.row_length % bw), "a region Vulkan takes: %u,%u %ux%u in %ux%u", c.x, c.y, c.w, c.h, dw, dh);
            for (uint32_t r = 0; r < (c.h + bh - 1) / bh; r++)   // vkCmdCopyBufferToImage
                memcpy(got + ((size_t)(c.y / bh + r) * dbx + c.x / bw) * bpb, b + p.xoff + (size_t)r * (c.row_length / bw) * bpb, (size_t)((c.w + bw - 1) / bw) * bpb);
            free(b); y = c.y1;
        }
        CHECK(!memcmp(got, want, img), "format %#x %ux%u level %u layer %u: %u,%u %ux%u -> %u,%u of %ux%u differs", d->format, d->width, d->height, lv, ly + z, s.x, s.y, s.w, s.h, dx, dy, dw, dh);
    }
    free(got); free(want); free(lin); free(only); done++;
}
int main(void) {
    static const nvn_texdesc ds[] = {{1, 0x42, 0, 0, 2048, 2048, 1, 6, 0, 0}, {1, 0x44, 0, 0, 1000, 516, 1, 4, 0, 0}, {1, 0x50, 0, 0, 1024, 680, 1, 5, 0, 0}, {4, 0x50, 0, 0, 260, 516, 3, 3, 0, 0},
                                     {4, 0x42, 0, 0, 300, 200, 4, 3, 0, 0}, {1, 0x8E, 0, 0, 1024, 1016, 1, 4, 0, 0}, {1, 0x8B, 0, 0, 1024, 1024, 1, 8, 0, 4}};
    for (unsigned i = 0; i < 2 * sizeof ds / sizeof *ds; i++) {
        const nvn_texdesc *d = &ds[i / 2]; nvn_gob_switch2 = i & 1;
        nvn_texlayout L; nvn_tex_layout(d, &L); uint8_t *st = malloc(L.size); for (size_t b = 0; b < L.size; b++) st[b] = (uint8_t)rnd(0x100);
        for (int k = 0; k < 60; k++) one(d, st, &L, k % 8 == 0);
        free(st);
    }
    CHECK(done > 700, "%d copies compared, %d refused", done, refused);

    // What is not taken: outside a level, off the block grid, past the destination, a layer that is not there, a level that is not there, a 3D or linear texture
    const nvn_texdesc *d = &ds[0]; cd_plan p; cd_rect r = {0, 0, 64, 64};
    CHECK(cd_make(d, 1, 4, 4, 8, 0, 0, 1, r, 0, 0, 64, 64, &p) && !p.whole && p.exact == 16 * 16 * 8, "a tile");
    CHECK(!cd_make(d, 1, 4, 4, 8, 0, 0, 1, (cd_rect){2000, 0, 64, 64}, 0, 0, 64, 64, &p) && !cd_make(d, 1, 4, 4, 8, 0, 0, 1, (cd_rect){2, 0, 64, 64}, 0, 0, 64, 64, &p), "outside, off the grid");
    CHECK(!cd_make(d, 1, 4, 4, 8, 0, 0, 1, r, 4, 0, 64, 64, &p) && !cd_make(d, 1, 4, 4, 8, 0, 0, 2, r, 0, 0, 64, 64, &p) && !cd_make(d, 1, 4, 4, 8, 6, 0, 1, (cd_rect){0, 0, 4, 4}, 0, 0, 64, 64, &p), "past the destination, a layer, a level");
    nvn_texdesc v = *d; v.target = 2; v.depth = 4; CHECK(!cd_make(&v, 1, 4, 4, 8, 0, 0, 1, r, 0, 0, 64, 64, &p), "3D");
    v = *d; v.flags = 0x10; CHECK(!cd_make(&v, 1, 4, 4, 8, 0, 0, 1, r, 0, 0, 64, 64, &p), "linear");

    // When a texture gets its image: a level copied whole a second time, or more than twice its storage in all; another texture in its place starts afresh
    static cd_seen seen[CD_SEEN]; nvn_texlayout L; nvn_tex_layout(d, &L);
    cd_make(d, 1, 4, 4, 8, 0, 0, 1, (cd_rect){0, 0, 2048, 2048}, 0, 0, 2048, 2048, &p);
    CHECK(!cd_again(seen, 7, L.size, 0, &p) && cd_note(seen, 7, 0, &p) && cd_again(seen, 7, L.size, 0, &p) && !cd_again(seen, 7, L.size, 1, &p), "a level whole once");
    cd_plan q; cd_make(d, 1, 4, 4, 8, 0, 0, 1, (cd_rect){0, 0, 1024, 2048}, 0, 0, 2048, 2048, &q); int n = 0; while (!cd_again(seen, 8, L.size, 0, &q) && n < 99) n += 1 + 0 * cd_note(seen, 8, 0, &q);
    CHECK(n == 5, "half sheets: %d copies before its image", n);
    uint64_t other = 9; while (cd_slot(seen, other) != cd_slot(seen, 7)) other++;
    CHECK(!cd_again(seen, other, L.size, 0, &p) && cd_note(seen, other, 0, &p) && !cd_again(seen, 7, L.size, 0, &p), "another texture in its slot");
    if (!fails) printf("t_android_copydirect: ok (%d copies, %d refused)\n", done, refused);
    return fails != 0;
}
