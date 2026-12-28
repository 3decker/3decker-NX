"""Mali: blocks the GPU wrote into a block-compressed texture's storage, decoded on the CPU (vk_android_mali: vka_bc_dec.cpp, vka_tex.c mali_bc_alias_sync_locked).
Reports 2955 and 2569 (Biomutant): a 5712x5712 atlas read back and decoded whole took about 10 s. Here: the decoder, which now works on copies of the block rows, gives the
bytes the blocks decode to one by one, for every format and for sizes that are not whole blocks; and the sync decodes only the written rectangles, in the right place."""
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
MALI = ROOT / 'dm/gfx/vk_android_mali'
BCN = ROOT / 'dm/peanuts/third_party/bc_decoder'

DECODER = r'''
#include <cstddef>
#include <cstdint>
using std::size_t;
#include "vka_bc_dec.h"
#include <cassert>
#include <cstdio>
#include <cstring>
#include <vector>
int main() {
    const int sizes[][2] = {{4, 4}, {13, 7}, {1, 1}, {136, 136}, {5, 1030}, {4100, 21}};
    unsigned seed = 1;
    for (int f = 0x41; f <= 0x50; f++) for (auto &s : sizes) {
        const unsigned w = s[0], h = s[1], gw = (w + 3) / 4, gh = (h + 3) / 4, bpp = vka_bc_dst_bpp(f);
        const unsigned bpb = f == 0x41 || f == 0x42 || f == 0x45 || f == 0x46 || f == 0x49 || f == 0x4A ? 8 : 16;
        std::vector<uint8_t> src(size_t(gw) * gh * bpb), out(size_t(w) * h * bpp + 16, 0xA5), want(size_t(w) * h * bpp);
        for (auto &b : src) { seed = seed * 1103515245 + 12345; b = uint8_t(seed >> 16); }
        assert(!vka_bc_decode(f, src.data(), out.data(), w, h));
        for (unsigned by = 0; by < gh; by++) for (unsigned bx = 0; bx < gw; bx++) {   // one block at a time
            uint8_t px[4 * 4 * 8]; const unsigned cw = w - bx * 4 < 4 ? w - bx * 4 : 4, ch = h - by * 4 < 4 ? h - by * 4 : 4;
            assert(!vka_bc_decode(f, &src[(size_t(by) * gw + bx) * bpb], px, cw, ch));
            for (unsigned y = 0; y < ch; y++) memcpy(&want[((size_t(by) * 4 + y) * w + bx * 4) * bpp], px + y * cw * bpp, cw * bpp);
        }
        assert(!memcmp(out.data(), want.data(), want.size()));
        for (int i = 0; i < 16; i++) assert(out[want.size() + i] == 0xA5);
    }
    puts("decoder ok");
}
'''

SYNC = r'''
#include <assert.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <vulkan/vulkan_core.h>
#include "vka_bc_alias.h"
#include "vka_bc_dec.h"
typedef struct { uint8_t kind, bpb; VkFormat vk; } vka_fmt;
typedef struct { uint64_t serial; const uint8_t *mem; struct { int format; } d; vka_fmt f; uint32_t w, h, levels, layers; VkImageAspectFlags aspect; VkImage img; int gpu_owned; uint8_t *px[3]; } vka_img;
typedef struct { uint8_t *p; VkBuffer b; } vcap_hbuf;
typedef struct { VkBuffer buf; VkDeviceSize off; uint8_t *ptr; } vka_span;
typedef struct { uint32_t lv, l0, nl, x, y, w, h; } bc_rect;
@ENT@
enum { VKA_BC_SITE_ALIAS };
static int g_rects = 1, g_rb_fail; static uint64_t g_decoded; static uint8_t *g_h; static uint8_t *g_s[64]; static int g_ns;
#define VKA_ENV(k, d) (g_rects)
#define VLOG(...) ((void)0)
static uint64_t now_ns(void) { return 0; }
static int nvn_fmt_bpb(int f, int *bw, int *bh) { (void)f; *bw = *bh = 4; return 16; }
static int bc1a_on(void) { return 0; }
static int bc1a_fmt(int f, int on) { (void)on; return f; }
static int vcap_hbuf_make(vcap_hbuf *h, VkDeviceSize n) { g_h = h->p = calloc(1, n); return 1; }
static void vcap_hbuf_free(vcap_hbuf *h) { free(h->p); g_h = NULL; }
static VkResult vka_rp_bc_alias_readback(VkCommandBuffer cb) { (void)cb; return g_rb_fail ? VK_ERROR_INITIALIZATION_FAILED : VK_SUCCESS; }
static VkCommandBuffer vcap_cb_begin(void) { return (VkCommandBuffer)(uintptr_t)2; }
static int vcap_cb_run(VkCommandBuffer cb) { (void)cb; return 1; }
static int vka_scratch(VkDeviceSize n, VkDeviceSize a, vka_span *s) { (void)a; assert(g_ns < 64); s->ptr = g_s[g_ns] = malloc(n); s->off = 0; s->buf = (VkBuffer)(uintptr_t)++g_ns; g_decoded += n; return 1; }
static void vka_bc_prof_note(int a, uint64_t b, int c, uint32_t d, uint32_t e, uint64_t f, uint64_t g, uint64_t h, uint64_t i) { (void)a; (void)b; (void)c; (void)d; (void)e; (void)f; (void)g; (void)h; (void)i; }
static uint32_t mip(uint32_t n, uint32_t l) { return n >> l ? n >> l : 1; }
static VKAPI_ATTR void VKAPI_CALL i2b(VkCommandBuffer cb, VkImage im, VkImageLayout l, VkBuffer b, uint32_t n, const VkBufferImageCopy *c) {
    (void)cb; (void)l; (void)b; vka_img *s = (vka_img *)(uintptr_t)im;
    for (uint32_t i = 0; i < n; i++, c++) for (uint32_t z = 0; z < c->imageSubresource.layerCount; z++) for (uint32_t y = 0; y < c->imageExtent.height; y++) {
        const uint32_t lv = c->imageSubresource.mipLevel, w = mip(s->w, lv), h = mip(s->h, lv);
        assert(c->imageOffset.x + c->imageExtent.width <= w && c->imageOffset.y + c->imageExtent.height <= h);
        memcpy(g_h + c->bufferOffset + ((size_t)z * c->imageExtent.height + y) * c->imageExtent.width * 16,
               s->px[lv] + (((size_t)c->imageSubresource.baseArrayLayer + z) * h * w + ((size_t)c->imageOffset.y + y) * w + c->imageOffset.x) * 16, (size_t)c->imageExtent.width * 16);
    }
}
static VKAPI_ATTR void VKAPI_CALL b2i(VkCommandBuffer cb, VkBuffer b, VkImage im, VkImageLayout l, uint32_t n, const VkBufferImageCopy *c) {
    (void)cb; (void)l; (void)n; vka_img *d = (vka_img *)(uintptr_t)im; const uint32_t lv = c->imageSubresource.mipLevel, w = mip(d->w, lv), h = mip(d->h, lv);
    assert(c->imageOffset.x + c->imageExtent.width <= w && c->imageOffset.y + c->imageExtent.height <= h);
    for (uint32_t y = 0; y < c->imageExtent.height; y++)
        memcpy(d->px[lv] + ((size_t)c->imageSubresource.baseArrayLayer * h * w + ((size_t)c->imageOffset.y + y) * w + c->imageOffset.x) * 4, g_s[(uintptr_t)b - 1] + (size_t)y * c->imageExtent.width * 4, (size_t)c->imageExtent.width * 4);
}
static struct { PFN_vkCmdCopyImageToBuffer vkCmdCopyImageToBuffer; PFN_vkCmdCopyBufferToImage vkCmdCopyBufferToImage; } vk = {i2b, b2i};
@SYNC@
static void run(const bc_ent *e, vka_img *d) { g_decoded = 0; mali_bc_alias_sync_locked((VkCommandBuffer)(uintptr_t)1, e, d); while (g_ns) free(g_s[--g_ns]); }
int main(void) {
    enum { W = 339, H = 270, BW = 85, BH = 68, LV = 3, LY = 2 };   // sides that are not whole blocks
    vka_img src = {.w = BW, .h = BH, .levels = LV, .layers = LY, .f = {2, 16, VK_FORMAT_R32G32B32A32_UINT}, .aspect = 1}, dst = {.w = W, .h = H, .levels = LV, .layers = LY, .d = {0x48}, .aspect = 1}, ref;
    src.img = (VkImage)(uintptr_t)&src; dst.img = (VkImage)(uintptr_t)&dst;
    unsigned seed = 7; size_t dn[LV];
    for (int l = 0; l < LV; l++) {
        size_t n = (size_t)mip(BW, l) * mip(BH, l) * LY * 16; src.px[l] = malloc(n); for (size_t i = 0; i < n; i++) { seed = seed * 1103515245 + 12345; src.px[l][i] = (uint8_t)(seed >> 16); }
        dn[l] = (size_t)mip(W, l) * mip(H, l) * LY * 4; dst.px[l] = calloc(1, dn[l]);
    }
    bc_ent all = {.im = &src, .full = 1};
    run(&all, &dst);
    // the levels whose block grid is the source's level are decoded: 339x270 -> 85x68, 169x135 -> 43x34 blocks against 42x34: level 1 does not match and ends the walk, as before
    ref = dst; for (int l = 0; l < LV; l++) { ref.px[l] = malloc(dn[l]); memcpy(ref.px[l], dst.px[l], dn[l]); }
    uint64_t whole = g_decoded; assert(whole == dn[0]); assert(dst.gpu_owned);
    for (int fail = 0; fail < 2; fail++) {   // the replay's command buffer, and the fallback's own
        g_rb_fail = fail;
        // new blocks in two rectangles of layer 1 (one at the texture's edge), the others also changed in src but not told: they stay as they were
        for (size_t i = 0; i < (size_t)BW * BH * LY * 16; i++) src.px[0][i] ^= 0x5A;
        bc_ent e = {.im = &src, .nrect = 2, .r = {{0, 1, 1, 3, 5, 34, 34}, {0, 1, 1, 80, 60, 34, 34}}};
        run(&e, &dst);
        assert(g_decoded == 4ull * (136 * 136 + (W - 320) * (H - 240)));
        uint8_t *now = malloc(dn[0]); vka_img full = dst; full.px[0] = now; full.img = (VkImage)(uintptr_t)&full; run(&all, &full);
        for (uint32_t z = 0; z < LY; z++) for (uint32_t y = 0; y < H; y++) for (uint32_t x = 0; x < W; x++) {
            int in = z == 1 && ((x >= 12 && x < 148 && y >= 20 && y < 156) || (x >= 320 && y >= 240));
            size_t o = ((size_t)z * H * W + (size_t)y * W + x) * 4;
            assert(!memcmp(dst.px[0] + o, (in ? now : ref.px[0]) + o, 4));
        }
        memcpy(ref.px[0], dst.px[0], dn[0]); free(now);
    }
    // the option's way back: the whole texture for the same entry
    g_rects = 0; bc_ent one = {.im = &src, .nrect = 1, .r = {{0, 0, 1, 0, 0, 1, 1}}}; run(&one, &dst); assert(g_decoded == whole);
    puts("sync ok");
    return 0;
}
'''


def cut(text, start, end):
    i = text.index(start)
    return text[i:text.index(end, i)]


class MaliBcAlias(unittest.TestCase):
    def setUp(self):
        self.cc, self.cxx = shutil.which('clang') or shutil.which('gcc'), shutil.which('clang++') or shutil.which('g++')
        if not self.cc or not self.cxx:
            self.skipTest('no C and C++ compiler')

    def run_it(self, cmd, exe):
        p = subprocess.run(cmd, capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr[-4000:])
        p = subprocess.run([exe], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        return p.stdout

    def flags(self):
        return ['-O1', '-I', str(MALI), '-I', str(BCN), '-I', str(ROOT / 'dm/third_party/vulkan-headers/include')]

    def test_decoder_gives_the_same_pixels(self):
        with tempfile.TemporaryDirectory() as d:
            c, exe = Path(d) / 't.cpp', str(Path(d) / 't.exe')
            c.write_text(DECODER, encoding='utf-8')
            out = self.run_it([self.cxx, '-std=c++17', '-w', *self.flags(), str(c), str(MALI / 'vka_bc_dec.cpp'), str(BCN / 'bc_decoder.cpp'), '-static', '-o', exe], exe)
            self.assertIn('decoder ok', out)

    def test_only_the_written_rectangles(self):
        tex = (MALI / 'vka_tex.c').read_text(encoding='utf-8')
        ent = re.search(r'enum \{ BC_RECTS = \d+ \};.*\n(typedef struct \{ vka_img \*im;.*\} bc_ent;)', tex).group(0)
        sync = cut(tex, 'static void mali_bc_alias_sync_locked(VkCommandBuffer cb, const bc_ent *ent, vka_img *dst) {', '\ntypedef struct { uint64_t serial, bytes;')
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / 't.c').write_text(SYNC.replace('@ENT@', ent).replace('@SYNC@', sync), encoding='utf-8')
            self.run_it([self.cc, '-std=gnu11', '-Wall', '-Werror', '-Wno-unused-function', *self.flags(), '-c', str(d / 't.c'), '-o', str(d / 't.o')], 'true')
            exe = str(d / 't.exe')
            out = self.run_it([self.cxx, '-std=c++17', '-w', *self.flags(), str(d / 't.o'), str(MALI / 'vka_bc_dec.cpp'), str(BCN / 'bc_decoder.cpp'), '-static', '-o', exe], exe)
            self.assertIn('sync ok', out)


if __name__ == '__main__':
    unittest.main()
