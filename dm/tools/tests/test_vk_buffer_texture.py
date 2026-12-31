"""Buffer <-> texture copies (copy_bt, dm/gfx/vk_android/vka_exec.c): a compressed region rounded up to whole blocks past a mip is cut to the mip, and a copy of more than
64 layers copies all of them. copy_bt itself is taken from the source and run over stand-ins with a C compiler (skipped without one). The Mali tree's copy_bt is checked
by what its source says. From BananaNative 7e66696f and c608ec26 (MIT)."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]

STUBS = r'''
#include <assert.h>
#include <stdatomic.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include "bt_region.h"
typedef int VkImage, VkBuffer, VkCommandBuffer, VkImageAspectFlags, VkImageLayout; typedef uint64_t VkDeviceSize;
enum { VK_IMAGE_ASPECT_COLOR_BIT = 1, VK_IMAGE_LAYOUT_GENERAL = 1, NVN_TEXTURE_TARGET_3D = 5, RS_WHY_B2T, RS_WHY_T2B };
typedef struct { uint32_t aspectMask, mipLevel, baseArrayLayer, layerCount; } Sub; typedef struct { int32_t x, y, z; } Off; typedef struct { uint32_t width, height, depth; } Ext;
typedef struct { VkDeviceSize bufferOffset; uint32_t bufferRowLength, bufferImageHeight; Sub imageSubresource; Off imageOffset; Ext imageExtent; } VkBufferImageCopy;
typedef struct { VkDeviceSize srcOffset, dstOffset, size; } VkBufferCopy;
typedef struct { uint8_t bpb, bw, bh; } vka_fmt;
typedef struct { uint32_t w, h, depth, samples, levels; int rsc; VkImage img; uint64_t serial; vka_fmt f; } vka_img;
typedef struct { struct { int target; } d; } tex_t;
typedef struct { int xoffset, yoffset, zoffset, width, height, depth; } region;
typedef struct { tex_t *tex; int has_view; struct { int set_levels, set_layers; unsigned base_level, min_layer; } view; uint64_t src; region r; } p_copy_b2t;
typedef struct { VkBuffer buf; VkDeviceSize off; } vka_span;
static vka_img image; static struct { int copy_stride, copy_img_stride; } S; static struct { int skip; } vka_rs_st; static VkCommandBuffer g_cb; static int g_stat_ops;
static int calls, regions; static uint32_t top_layer, last_w, last_h;
static void note(uint32_t n, const VkBufferImageCopy *r) {
    assert(n >= 1 && n <= BT_BATCH); calls++; regions += (int)n;
    for (uint32_t i = 0; i < n; i++) {
        uint32_t mw = image.w >> r[i].imageSubresource.mipLevel, mh = image.h >> r[i].imageSubresource.mipLevel;
        last_w = r[i].imageExtent.width; last_h = r[i].imageExtent.height;
        assert((uint32_t)r[i].imageOffset.x + last_w <= (mw ? mw : 1) && (uint32_t)r[i].imageOffset.y + last_h <= (mh ? mh : 1));
        assert(r[i].imageSubresource.baseArrayLayer == top_layer);   /* every layer once, in order */
        assert(r[i].bufferOffset == 64 + (VkDeviceSize)top_layer * 8);
        top_layer++;
    }
}
static void b2i(VkCommandBuffer c, VkBuffer b, VkImage i, int l, uint32_t n, const VkBufferImageCopy *r) { (void)c; (void)b; (void)i; (void)l; note(n, r); }
static void i2b(VkCommandBuffer c, VkImage i, int l, VkBuffer b, uint32_t n, const VkBufferImageCopy *r) { (void)c; (void)b; (void)i; (void)l; note(n, r); }
static void b2b(VkCommandBuffer c, VkBuffer a, VkBuffer b, uint32_t n, const VkBufferCopy *r) { (void)c; (void)a; (void)b; (void)n; (void)r; }
static struct { void (*vkCmdCopyBufferToImage)(VkCommandBuffer, VkBuffer, VkImage, int, uint32_t, const VkBufferImageCopy *); void (*vkCmdCopyImageToBuffer)(VkCommandBuffer, VkImage, int, VkBuffer, uint32_t, const VkBufferImageCopy *);
                void (*vkCmdCopyBuffer)(VkCommandBuffer, VkBuffer, VkBuffer, uint32_t, const VkBufferCopy *); } vk = {b2i, i2b, b2b};
#define vka_tex_get(t, cb) (&image)
#define vka_tex_get_src(t, cb) (&image)
#define vka_tex_own(i, cb) ((void)0)
#define vka_tex_rs_down(i, cb, why) 1
#define copy_aspect(i, what) VK_IMAGE_ASPECT_COLOR_BIT
#define vka_tex_soft_copy(i, lv, cb) ((void)0)
#define vka_img_lv(i, lv) 1
#define vka_gpu_addr(a, n, b, o) (*(b) = 0, *(o) = (a), 1)
#define vka_scratch(n, al, s) 0
#define vka_barrier(cb) ((void)0)
#define vka_img_written(i) ((void)0)
#define vka_tex_b2t_mirror(...) 0
#define vka_tex_gw_opaque(a, n) ((void)0)
#define VRED_ONCE(...) ((void)0)
#define VRED(...) ((void)0)
'''

MAIN = r'''
int main(void) {
    tex_t tex = {{0}}; p_copy_b2t c = {0}; c.tex = &tex; c.src = 64; c.r = (region){0, 0, 0, 4, 4, 1};
    for (int to_tex = 0; to_tex < 2; to_tex++) {
        for (unsigned size = 1; size <= 3; size++) {   /* a 4x4 block on a 1x1, 2x2 or 3x3 mip */
            image = (vka_img){.w = size, .h = size, .depth = 1, .samples = 1, .f = {8, 4, 4}};
            calls = regions = 0; top_layer = 0; copy_bt(&c, to_tex);
            assert(calls == 1 && last_w == size && last_h == size);
        }
        image = (vka_img){.w = 4, .h = 4, .depth = 1, .samples = 1, .f = {8, 4, 4}};
        const int layers[] = {1, 64, 65, 129, 200};
        for (int i = 0; i < 5; i++) {
            c.r.depth = layers[i]; calls = regions = 0; top_layer = 0; copy_bt(&c, to_tex);
            assert(regions == layers[i] && calls == (layers[i] + 63) / 64);
        }
        c.r.depth = 1;
    }
    assert(bt_extent(0, 4, 16, 4) == 4 && bt_extent(0, 8, 2, 4) == 8 && bt_extent(4, 4, 2, 4) == 4 && bt_extent(0, 4, 2, 1) == 4);
    puts("ok");
    return 0;
}
'''


class BufferTexture(unittest.TestCase):
    @unittest.skipUnless(shutil.which('gcc') or shutil.which('cc'), 'a C compiler required')
    def test_copy_bt(self):
        s = (ROOT / 'dm/gfx/vk_android/vka_exec.c').read_text(encoding='utf-8')
        i = s.index('static void copy_bt(const p_copy_b2t *c, int to_tex) {')
        body = s[i:s.index('\n}\n', i) + 3]
        with tempfile.TemporaryDirectory() as td:
            (Path(td) / 't.c').write_text(STUBS + body + MAIN, encoding='utf-8')
            exe = Path(td) / 't.exe'
            r = subprocess.run([shutil.which('gcc') or shutil.which('cc'), '-I', str(ROOT / 'dm/host'), str(Path(td) / 't.c'), '-o', str(exe)], capture_output=True, text=True, timeout=120)
            self.assertEqual(r.returncode, 0, r.stderr)
            r = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60)
            self.assertEqual(r.stdout.strip(), 'ok', r.stderr)

    def test_mali_tree(self):
        s = (ROOT / 'dm/gfx/vk_android_mali/vka_exec.c').read_text(encoding='utf-8')
        i = s.index('static void copy_bt(const p_copy_b2t *c, int to_tex) {')
        body = s[i:s.index('static void copy_b2t(', i)]
        self.assertNotIn('n < 64', body)
        self.assertEqual(body.count('bt_extent('), 2)
        self.assertEqual(body.count('z0 += BT_BATCH'), 3)


if __name__ == '__main__':
    unittest.main()
