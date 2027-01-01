"""DM_VK_COPY_DIRECT (3DECKER-NX): when a texture copy may read its source straight from the storage, and that a refusal records nothing (vka_tex.c).

The texels and regions themselves: dm/host/tests/t_android_copydirect.c."""
from pathlib import Path
import subprocess
import tempfile
import unittest

from dm.tools.tests import hostcc

DM = Path(__file__).resolve().parents[2]
VKA = DM / "gfx/vk_android"


class CopyDirect(unittest.TestCase):
    def test_source_rules(self):
        tex = (VKA / "vka_tex.c").read_text(encoding="utf-8")
        start = tex.index('#include "vka_copydirect.h"')
        part = tex[start:tex.index("void vka_tex_first_stats(", start)]
        code = r"""
#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <vulkan/vulkan_core.h>
#include "nvn_obj.h"
typedef struct { VkFormat vk, view; uint32_t bpb, bw, bh, kind; } vka_fmt;
typedef struct vka_img { VkImage img; const uint8_t *mem; nvn_texdesc d; vka_fmt f; uint64_t serial; uint32_t w, h, depth, layers, levels, samples; VkImageAspectFlags aspect; int half, is_video, gpu_owned, dead, same; } vka_img;
typedef struct { VkBuffer buf; uint8_t *ptr; VkDeviceSize off; } vka_span;
typedef struct { const nvn_texdesc *d; const uint8_t *src; uint8_t *dst; size_t pitch; uint32_t lv, ly, y0, y1; _Atomic int *bad; uint32_t g0, g1; } up_part;
enum { ST_ZERO, ST_TRACK, ST_FILL, ST_SPARSE };
static int on = 1, has_image, pool_ok = 1, sparse, pending, drawn, first = ST_TRACK, unmapped, spans = 99, recorded, locks; static unsigned pflags;
static vka_img *live;
static pthread_mutex_t g_tmu = PTHREAD_MUTEX_INITIALIZER; static int g_cpuw; static _Atomic uint64_t g_up_bytes;
#define VKA_ENV(k, d) (!strcmp(k, "DM_VK_COPY_DIRECT") ? on : (d))
#define VLOG(...) ((void)0)
#define vka_fmt_of(nf, f) (*(f) = (vka_fmt){1, 1, 8, 4, 4, 0}, 1)
#define compressed(f) ((f)->bw > 1)
#define vka_nan_on() 0
#define vka_grid_enabled 0
#define vka_atlas_on() 0
#define vka_frame() 1ull
#define now_ns() 1ull
#define map_get(s) has_image
#define vksm_get(t, s) ((void *)0)
#define nvn_pool_use(n) (locks += (n) ? 1 : -1)
#define dm_codec_is_video_mem(...) 0
#define live_first(m, k) ((void)(k), live && live->mem == (m) ? live : NULL)
#define live_next(...) NULL
#define img_pool_dead(o) ((o)->dead)
#define same_shape(o, t, f, l) ((o)->same)
#define gpu_drawn_over(...) drawn
#define gw_over(a, n) pending
#define first_mode(...) first
#define dm_guest_unmapped(a, n) ((uint64_t)unmapped)
#define up_parallel(...) 0
static uint64_t nvn_pool_live(const void *p, unsigned *f, int *sp) { *f = pflags; *sp = sparse; return pool_ok; }
static uint8_t stage[64 << 20] __attribute__((aligned(64))); static size_t used;
static int vka_scratch(VkDeviceSize n, VkDeviceSize a, vka_span *s) { if (spans-- <= 0) return 0; *s = (vka_span){(VkBuffer)1, stage + used, used}; used += (n + 63) & ~63ull; return used <= sizeof stage; }
static VkBufferImageCopy last;
static void copy(VkCommandBuffer cb, VkBuffer b, VkImage i, VkImageLayout l, uint32_t n, const VkBufferImageCopy *r) { recorded += n; last = *r; }
static struct { typeof(&copy) vkCmdCopyBufferToImage; } vk = {copy};
""" + part.replace("static int gw_over(uint64_t a, uint64_t n);", "") + r"""
static tex_t t; static vka_img d;
static int go(void) {
    memset(g_cd_seen, 0, sizeof g_cd_seen); recorded = 0; used = 0;
    int r = vka_tex_copy_direct(&t, 0, 0, 1, 1024, 512, 256, 256, &d, 0, 3, 64, 0, (VkCommandBuffer)1);
    assert(!locks && !pthread_mutex_trylock(&g_tmu) && !pthread_mutex_unlock(&g_tmu) && (r ? recorded == 1 : !recorded));   // a refusal leaves nothing recorded and nothing locked
    return r;
}
int main(void) {
    t.serial = 5; t.d = (nvn_texdesc){NVN_TEXTURE_TARGET_2D, 0x42, NVN_TEXTURE_FLAGS_IMAGE, 0, 2048, 2048, 1, 1, 0, 0}; nvn_tex_layout(&t.d, &t.L); t.mem = calloc(1, t.L.size); t.pool = (void *)1;
    d = (vka_img){.img = (VkImage)1, .f = {1, 1, 8, 4, 4, 0}, .w = 8192, .h = 8192, .depth = 1, .layers = 68, .levels = 1, .samples = 1, .aspect = VK_IMAGE_ASPECT_COLOR_BIT};
    assert(go() && last.imageSubresource.baseArrayLayer == 3 && last.imageOffset.x == 64 && last.imageExtent.width == 256 && last.imageExtent.height == 256);
    on = 0; assert(!go()); on = 1;
    has_image = 1; assert(!go()); has_image = 0;             // it has its image
    pool_ok = 0; assert(!go()); pool_ok = 1;                 // its pool is gone
    sparse = 1; assert(!go()); sparse = 0; pflags = NVN_MEMORY_POOL_FLAGS_VIRTUAL; assert(!go()); pflags = 0;
    pending = 1; assert(!go()); pending = 0;                 // a GPU write over the storage has not landed
    drawn = 1; assert(!go()); drawn = 0;
    first = ST_ZERO; assert(!go()); first = ST_FILL; assert(go());
    unmapped = 1; assert(!go()); unmapped = 0;
    spans = 0; assert(!go()); spans = 99;                    // no staging
    vka_img o = {.mem = t.mem, .same = 1}; live = &o; assert(!go());       // an image it would share
    o.dead = 1; assert(go()); o.gpu_owned = 1; assert(!go());               // of a finalized pool: only one the GPU drew is taken over
    o.same = 0; o.dead = 0; assert(!go()); o.gpu_owned = 0; assert(go()); live = NULL;
    d.f.bpb = 16; assert(!go()); d.f.bpb = 8; d.layers = 3; assert(!go()); d.layers = 68;
    spans = 1; t.L.size = CD_MIN - 1; assert(!go());
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "direct.c"
            src.write_text(code, encoding="utf-8")
            hostcc.run(["cc", "-std=gnu11", "-Wall", "-Werror", "-Wno-unused", "-Wno-address", "-fsanitize=address,undefined", "-I", VKA, "-I", DM / "gfx/nvn", "-I", DM / "gfx/nvn/include",
                        "-I", DM / "third_party/vulkan-headers/include", src, DM / "gfx/tex/nvn_deswizzle.c", DM / "gfx/nvn/nvn_tex.c", "-o", Path(tmp) / "direct"], check=True)
            subprocess.run([Path(tmp) / "direct"], check=True)


if __name__ == "__main__":
    unittest.main()
