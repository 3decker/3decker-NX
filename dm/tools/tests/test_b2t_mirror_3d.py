"""A buffer -> texture copy into a 3D texture also reaches the texture's storage, slice by slice (LEGO Star Wars: The Skywalker Saga).

The game fills its light volumes a slice at a time with GPU copies, then moves their storage. The Vulkan replays left 3D copies out of the storage, so the moved volumes held old bytes
(nxnative issue #1856: everything they light comes out white). This compiles vka_tex_b2t_mirror as it is, for the engine and its Mali copy, with a stand-in device that runs
block_linear.comp as C over the same memory, and reads the storage back with nvn_deswizzle.
"""
from pathlib import Path
import os
import re
import shutil
import struct
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
TREES = ('dm/gfx/vk_android', 'dm/gfx/vk_android_mali')

PRELUDE = r'''
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <vulkan/vulkan_core.h>
#include "nvn.h"
#include "../tex/nvn_deswizzle.h"
#include "vka_block_linear_spv.h"
#include "vka_mirror_grid.h"
typedef uint32_t uint;
static const char *g_game = "0100000000000000";
#define DM_GAME_ID g_game
#define VKA_ENV(k, d) (d)
#define VLOG(...) ((void)(printf(__VA_ARGS__), puts("")))
#define CHECK(c, ...) do { if (!(c)) { fprintf(stderr, "line %d: %s: ", __LINE__, #c); fprintf(stderr, __VA_ARGS__); fprintf(stderr, "\n"); exit(2); } } while (0)
typedef struct { uint8_t kind, bpb, bw, bh; } vka_fmt;
typedef struct vka_img { struct vka_img *par; uint64_t serial, pgen; nvn_texdesc d; vka_fmt f; uint32_t w, h, samples; const void *pool; } vka_img;
typedef struct { nvn_texdesc d; nvn_texlayout L; uint8_t *mem; const void *pool; } tex_t;
static struct { VkDevice dev; VkPhysicalDeviceProperties props; int mali_staging, push_desc; } V = {.push_desc = 1};
static uint64_t nvn_pool_live(const void *p, unsigned *f, int *s) { (void)p; *f = NVN_MEMORY_POOL_FLAGS_CPU_CACHED; *s = 0; return 5; }
static int vka_addr(uint64_t a, uint64_t n, VkBuffer *b, VkDeviceSize *o, VkDeviceAddress *d) { (void)n; (void)d; *b = (VkBuffer)1; *o = a; return 1; }   // one buffer, from address 0
static void vka_barrier(VkCommandBuffer cb) { (void)cb; }
static void vka_dyn_invalidate(void) {}
static uint64_t g_lo, g_hi;
static void vka_tex_gw_opaque(uint64_t a, uint64_t n) { g_lo = a; g_hi = a + n; }
static VkResult mk_setlayout(VkDevice d, const VkDescriptorSetLayoutCreateInfo *i, const VkAllocationCallbacks *a, VkDescriptorSetLayout *o) { *o = (VkDescriptorSetLayout)1; return VK_SUCCESS; }
static void rm_setlayout(VkDevice d, VkDescriptorSetLayout l, const VkAllocationCallbacks *a) {}
static uint32_t g_push;
static VkResult mk_layout(VkDevice d, const VkPipelineLayoutCreateInfo *i, const VkAllocationCallbacks *a, VkPipelineLayout *o) { g_push = i->pPushConstantRanges->size; *o = (VkPipelineLayout)1; return VK_SUCCESS; }
static void rm_layout(VkDevice d, VkPipelineLayout l, const VkAllocationCallbacks *a) {}
static VkResult mk_module(VkDevice d, const VkShaderModuleCreateInfo *i, const VkAllocationCallbacks *a, VkShaderModule *o) { *o = (VkShaderModule)1; return VK_SUCCESS; }
static void rm_module(VkDevice d, VkShaderModule m, const VkAllocationCallbacks *a) {}
static VkResult mk_pipe(VkDevice d, VkPipelineCache c, uint32_t n, const VkComputePipelineCreateInfo *i, const VkAllocationCallbacks *a, VkPipeline *o) { *o = (VkPipeline)1; return VK_SUCCESS; }

// block_linear.comp as C
static struct { uint32_t *words; } src, dst;
static uint32_t g_size[2];
static inline uint min_(uint a, uint b) { return a < b ? a : b; }
#define min min_
/*SHADER*/
#undef min
static void c_bind(VkCommandBuffer c, VkPipelineBindPoint p, VkPipeline q) {}
static void c_push(VkCommandBuffer c, VkPipelineBindPoint p, VkPipelineLayout l, uint32_t s, uint32_t n, const VkWriteDescriptorSet *w) {
    src.words = (uint32_t *)(uintptr_t)w[0].pBufferInfo->offset; dst.words = (uint32_t *)(uintptr_t)w[1].pBufferInfo->offset; g_size[1] = (uint32_t)(w[1].pBufferInfo->range / 4); }
static void c_const(VkCommandBuffer c, VkPipelineLayout l, VkShaderStageFlags s, uint32_t o, uint32_t n, const void *p) { CHECK(n <= sizeof g && n <= g_push, "%u bytes pushed, %u declared", n, g_push); memset(&g, 0, sizeof g); memcpy(&g, p, n); }
static int g_dispatches;
static void c_dispatch(VkCommandBuffer c, uint32_t x, uint32_t y, uint32_t z) {
    CHECK(x <= V.props.limits.maxComputeWorkGroupCount[0], "%u groups", x); g_dispatches++;
    for (uint32_t j = 0; j < y; j++) for (uint32_t i = 0; i < x * 64; i++) shader(i, j, x); }
static struct {
    PFN_vkCreateDescriptorSetLayout vkCreateDescriptorSetLayout; PFN_vkDestroyDescriptorSetLayout vkDestroyDescriptorSetLayout; PFN_vkCreatePipelineLayout vkCreatePipelineLayout;
    PFN_vkDestroyPipelineLayout vkDestroyPipelineLayout; PFN_vkCreateShaderModule vkCreateShaderModule; PFN_vkDestroyShaderModule vkDestroyShaderModule;
    PFN_vkCreateComputePipelines vkCreateComputePipelines; PFN_vkCmdBindPipeline vkCmdBindPipeline; PFN_vkCmdPushDescriptorSetKHR vkCmdPushDescriptorSetKHR;
    PFN_vkCmdPushConstants vkCmdPushConstants; PFN_vkCmdDispatch vkCmdDispatch;
} vk = {mk_setlayout, rm_setlayout, mk_layout, rm_layout, mk_module, rm_module, mk_pipe, c_bind, c_push, c_const, c_dispatch};
'''

MAIN = r'''
// Every slice (or layer) of a level copied from a padded buffer, last first, over storage full of 0xa5: each reads back whole, and no byte outside the level's texels changes
static void volume(int target, int fmt, int flags, int bpb, int bw, uint32_t w, uint32_t h, uint32_t n, int levels, unsigned lv) {
    tex_t t = {0}; t.d = (nvn_texdesc){0}; t.d.target = target; t.d.format = fmt; t.d.flags = flags; t.d.width = w; t.d.height = h; t.d.depth = n; t.d.levels = levels;
    nvn_tex_layout(&t.d, &t.L); t.pool = &t;
    uint32_t rb, rows, slices, b; uint64_t base; unsigned th, td;
    CHECK(!nvn_deswizzle_geom(&t.d, lv, 0, &rb, &rows, &slices, &base, &th, &td, &b) && (int)b == bpb, "geometry, %u bytes a block", b);
    uint32_t count = target == NVN_TEXTURE_TARGET_3D ? slices : n;
    uint8_t *raw = malloc(t.L.size + 4096), *want = malloc(t.L.size); t.mem = (uint8_t *)(((uintptr_t)raw + 1023) & ~(uintptr_t)1023); memset(t.mem, 0xa5, t.L.size); memset(want, 0xa5, t.L.size);
    size_t row = rb + 32, img = row * rows; uint32_t *buf = malloc(img * count), *tight = malloc((size_t)rb * rows * count);
    for (size_t i = 0; i < img * count / 4; i++) buf[i] = (uint32_t)i * 2654435761u;
    for (uint32_t z = 0; z < count; z++) for (uint32_t y = 0; y < rows; y++) memcpy((uint8_t *)tight + ((size_t)z * rows + y) * rb, (uint8_t *)buf + z * img + y * row, rb);
    if (target == NVN_TEXTURE_TARGET_3D) CHECK(!nvn_swizzle(&t.d, lv, 0, tight, rb, want), "swizzle");
    else for (uint32_t z = 0; z < count; z++) CHECK(!nvn_swizzle(&t.d, lv, z, (uint8_t *)tight + (size_t)z * rows * rb, rb, want), "swizzle");
    vka_img im = {.serial = 1, .pgen = 5, .d = t.d, .f = {0, (uint8_t)bpb, (uint8_t)bw, (uint8_t)bw}, .w = w, .h = h, .samples = 1, .pool = &t};
    NVNcopyRegion r = {0}; r.width = (int)(w >> lv ? w >> lv : 1); r.height = (int)(h >> lv ? h >> lv : 1); r.depth = 1;
    for (int z = (int)count - 1; z >= 0; z--) {
        CHECK(vka_tex_b2t_mirror(NULL, &im, &t, lv, (unsigned)z, &r, (VkBuffer)1, (VkDeviceSize)(uintptr_t)buf + (size_t)z * img, row, img) == 1, "slice %d not mirrored (block %u GOBs deep)", z, 1u << td);
        CHECK(g_lo >= (uintptr_t)t.mem && g_hi <= (uintptr_t)t.mem + t.L.size, "slice %d named outside the texture", z);
    }
    CHECK(!memcmp(want, t.mem, t.L.size), "%ux%ux%u level %u: the storage differs (block 2^%u high, 2^%u deep)", w, h, n, lv, th, td);
    if (target == NVN_TEXTURE_TARGET_3D) CHECK(vka_tex_b2t_mirror(NULL, &im, &t, lv, count, &r, (VkBuffer)1, (VkDeviceSize)(uintptr_t)buf, row, img) == 0, "a slice past the last");
    printf("%ux%ux%u level %u: block 2^%u high, 2^%u deep\n", w, h, n, lv, th, td);
    free(raw); free(want); free(buf); free(tight);
}
int main(int argc, char **argv) {
    const char *c = argc > 1 ? argv[1] : "";
    V.props.limits.minStorageBufferOffsetAlignment = 64; V.props.limits.maxStorageBufferRange = 128u << 20; V.props.limits.maxComputeWorkGroupCount[0] = V.props.limits.maxComputeWorkGroupCount[1] = 65535;
    if (strcmp(c, "flat")) g_game = "010042D00D900000";
    if (!strcmp(c, "others")) {   // any other game: a 3D copy costs nothing and changes nothing
        g_game = "0100000000000000"; tex_t t = {0}; t.d.target = NVN_TEXTURE_TARGET_3D; vka_img im = {0}; NVNcopyRegion r = {0};
        CHECK(vka_tex_b2t_mirror(NULL, &im, &t, 0, 0, &r, (VkBuffer)1, 0, 0, 0) == 0 && !g_dispatches && !g_hi, "mirrored");
    } else if (!strcmp(c, "volume")) {   // BC6H, as the game's light volumes, in several depths
        volume(NVN_TEXTURE_TARGET_3D, 0x50, 0, 16, 4, 64, 64, 32, 1, 0); volume(NVN_TEXTURE_TARGET_3D, 0x50, NVN_TEXTURE_FLAGS_MINIMAL_LAYOUT, 16, 4, 40, 24, 12, 1, 0); volume(NVN_TEXTURE_TARGET_3D, 0x50, 0, 16, 4, 128, 128, 1, 1, 0);
    } else if (!strcmp(c, "levels")) {
        for (unsigned l = 0; l < 4; l++) volume(NVN_TEXTURE_TARGET_3D, NVN_FORMAT_RGBA8, 0, 4, 1, 72, 80, 40, 4, l);
    } else if (!strcmp(c, "flat")) {   // 2D and 2D arrays, as before
        volume(NVN_TEXTURE_TARGET_2D, NVN_FORMAT_RGBA8, 0, 4, 1, 200, 120, 1, 2, 1); volume(NVN_TEXTURE_TARGET_2D_ARRAY, 0x42, 0, 8, 4, 128, 64, 5, 3, 1);
    } else if (!strcmp(c, "wide")) {   // a level of one group more than the device takes along X: left out, except for the game that needs it
        nvn_texdesc d = {0}; d.target = NVN_TEXTURE_TARGET_2D; d.format = 0x44; d.width = d.height = 4096; d.levels = d.depth = 1;
        volume(NVN_TEXTURE_TARGET_2D, 0x44, 0, 16, 4, 4096, 4096, 1, 1, 0); CHECK(g_dispatches == 1, "%d dispatches", g_dispatches);
    } else return 1;
    return 0;
}
'''


def function(src, name):
    m = re.search(r'^(?:static )?[A-Za-z_][\w ]*[ *]' + name + r'\([^;{]*\) \{.*\n', src, re.M)
    if not m:
        return ''
    if m.group().count('{') == m.group().count('}'):
        return m.group()
    return src[m.start():src.index('\n}\n', m.start()) + 3]


def shader_as_c(comp):
    members = re.search(r'uniform Geometry \{(.*?)\} g;', comp, re.S).group(1)
    body = comp[comp.index('void main() {') + len('void main() {'):]
    body = (body.replace('gl_GlobalInvocationID.x', 'gx').replace('gl_WorkGroupID.y', 'wy').replace('gl_NumWorkGroups.x', 'nx').replace('gl_WorkGroupSize.x', '64u'))
    return f'static struct {{ {members} }} g;\nstatic void shader(uint gx, uint wy, uint nx) {{{body}'


def glslc():
    found = shutil.which('glslc')
    if found:
        return found
    for root in (os.environ.get('ANDROID_HOME'), os.environ.get('ANDROID_SDK_ROOT'), os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Android', 'Sdk')):
        for exe in sorted(Path(root).glob('ndk/*/shader-tools/*/glslc*')) if root and Path(root).is_dir() else ():
            return str(exe)
    return None


class B2tMirror3d(unittest.TestCase):
    @unittest.skipUnless(shutil.which('cc'), 'needs a C compiler')
    def test_slices_reach_the_storage(self):
        for tree in TREES:
            src = (ROOT / tree / 'vka_tex.c').read_text(encoding='utf-8')
            code = src[src.index('\nstatic VkPipeline g_tiled_wb_pipe;'):src.index('\nstatic int tiled_wb_pipeline(void)')] + '\n'
            code += ''.join(function(src, f) for f in ('tiled_wb_pipeline', 'b2t_3d', 'b2t_grid', 'vka_tex_b2t_mirror'))
            shader = shader_as_c((ROOT / tree / 'block_linear.comp').read_text(encoding='utf-8'))
            with tempfile.TemporaryDirectory() as d:
                c, exe = Path(d, 't.c'), Path(d, 't')
                c.write_text(PRELUDE.replace('/*SHADER*/', shader) + code + MAIN, encoding='utf-8')
                r = subprocess.run(['cc', '-std=gnu11', '-O1', '-g', '-w', '-Werror=implicit-function-declaration', '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                                    *[f'-I{ROOT / i}' for i in (tree, 'dm/gfx/nvn/include', 'dm/gfx/nvn', 'dm/third_party/vulkan-headers/include')], '-o', str(exe), str(c),
                                    str(ROOT / 'dm/gfx/nvn/nvn_tex.c'), str(ROOT / 'dm/gfx/tex/nvn_deswizzle.c')], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stderr[-6000:])
                for case in ('volume', 'levels', 'flat', 'wide', 'others'):
                    with self.subTest(tree=tree, case=case):
                        run = subprocess.run([str(exe), case], capture_output=True, text=True, timeout=120, env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0'})
                        self.assertEqual(run.returncode, 0, (run.stdout[-1500:] + run.stderr[-3000:]))

    def test_the_replay_asks_for_every_slice(self):
        for tree in TREES:
            with self.subTest(tree=tree):
                calls = [x for x in (ROOT / tree / 'vka_exec.c').read_text(encoding='utf-8').splitlines() if 'vka_tex_b2t_mirror(' in x]
                self.assertEqual(len(calls), 1)
                self.assertNotIn('if (!is3d)', calls[0])
                self.assertIn('(is3d ? 0 : l0)', calls[0])   # a 3D texture's slice is not a layer of the view
        need = function((ROOT / 'dm/gfx/nvn/hle_nvn.c').read_text(encoding='utf-8'), 'b2t_need')
        self.assertIn('on3d && o->d.target == NVN_TEXTURE_TARGET_3D', need)
        self.assertIn('010042D00D900000', need)   # the storage is placed when the copy is recorded

    def test_the_compiled_shader_is_the_source(self):
        exe = glslc()
        if not exe:
            self.skipTest('needs glslc')
        for tree in TREES:
            with self.subTest(tree=tree), tempfile.TemporaryDirectory() as d:
                out = Path(d, 'o.spv')
                subprocess.run([exe, '-O', '--target-env=vulkan1.1', str(ROOT / tree / 'block_linear.comp'), '-o', str(out)], check=True)
                b = out.read_bytes()
                words = [int(x, 16) for x in re.findall(r'0x[0-9a-f]{8}', (ROOT / tree / 'vka_block_linear_spv.h').read_text(encoding='utf-8'))]
                self.assertEqual(words, list(struct.unpack(f'<{len(b) // 4}I', b)))


if __name__ == '__main__':
    unittest.main()
