"""Mali: the texture decoders' own push descriptors and the replay's memo of its last push (vk_android_mali vka_draw.c push_same, vka_dyn_push_lost). A decode recorded between two dispatches
of the game with the same descriptors: the second one skipped its push and ran on the decoder's two buffers. Here push_same and sets_push, cut from the source, and the decoders themselves
(vka_bc_gpu.c, vka_astc_gpu.c) record into a model of a command buffer's set 0, where a push through another layout leaves only what it pushed.
And the decoders on a driver without push descriptors (vka_helper_bind): each decode has a set of its own with its two buffers, from the submission's pools."""
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
MALI = ROOT / 'dm/gfx/vk_android_mali'

STUB = r'''
#pragma once
#include <assert.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define VK_NO_PROTOTYPES
#include <vulkan/vulkan_core.h>
@VKFNS@
extern vkfns vk;
extern struct vkv { VkDevice dev; VkPhysicalDevice pd; VkQueue q; uint32_t qf; int push_desc, mali_staging, driver_id, null_desc, astc_ldr, astc_caps; VkDeviceSize sb_align, sb_range; VkPhysicalDeviceProperties props; } V;
typedef struct { VkBuffer buf; uint8_t *ptr; VkDeviceSize off; } vka_span;
int vka_scratch(VkDeviceSize n, VkDeviceSize align, vka_span *out);
uint32_t vka_mem_type(uint32_t bits, VkMemoryPropertyFlags want, VkMemoryPropertyFlags avoid);
void vka_dyn_push_lost(VkCommandBuffer cb);
int vka_helper_bind(VkCommandBuffer cb, VkPipelineLayout lay, VkDescriptorSetLayout l, uint32_t n, VkWriteDescriptorSet *w);
#define VLOG(...) ((void)(printf(__VA_ARGS__), puts("")))
#define VRED(...) VLOG(__VA_ARGS__)
#define VRED_ONCE(...) VLOG(__VA_ARGS__)
#define VKA_ENV(k, d) (d)
enum { VKA_ASTC_4X4 = 1 };
'''

MAIN = r'''
#include "vka.h"
#include "vka_bc_gpu.h"
#include "vka_astc_gpu.h"
vkfns vk; struct vkv V;
int vka_scratch(VkDeviceSize n, VkDeviceSize a, vka_span *o) { (void)n; (void)a; (void)o; return 0; }
uint32_t vka_mem_type(uint32_t b, VkMemoryPropertyFlags w, VkMemoryPropertyFlags a) { (void)b; (void)w; (void)a; return 0; }
int vka_bc_decode(int f, const uint8_t *s, uint8_t *d, uint32_t w, uint32_t h) { (void)f; (void)s; (void)d; (void)w; (void)h; return 0; }
int vka_bc_dst_bpp(int f) { (void)f; return 4; }
#define H(t, n) ((t)(uintptr_t)(n))
// Set 0 of the compute bind point, a command buffer each: a push through another layout forgets what was there (Vulkan's pipeline layout compatibility)
static struct { VkPipelineLayout lay; VkBuffer b[8]; } g_set[3]; static int g_pushes;
static VKAPI_ATTR void VKAPI_CALL push(VkCommandBuffer cb, VkPipelineBindPoint bp, VkPipelineLayout l, uint32_t set, uint32_t n, const VkWriteDescriptorSet *w) {
    assert(bp == VK_PIPELINE_BIND_POINT_COMPUTE && !set); int k = (int)(uintptr_t)cb;
    if (g_set[k].lay != l) memset(&g_set[k], 0, sizeof g_set[k]);
    g_set[k].lay = l; g_pushes++;
    for (uint32_t i = 0; i < n; i++) g_set[k].b[w[i].dstBinding] = w[i].pBufferInfo ? w[i].pBufferInfo->buffer : VK_NULL_HANDLE;
}
static VKAPI_ATTR void VKAPI_CALL bindp(VkCommandBuffer c, VkPipelineBindPoint b, VkPipeline p) { (void)c; (void)b; (void)p; }
static VKAPI_ATTR void VKAPI_CALL pconst(VkCommandBuffer c, VkPipelineLayout l, VkShaderStageFlags s, uint32_t o, uint32_t n, const void *p) { (void)c; (void)l; (void)s; (void)o; (void)n; (void)p; }
static VKAPI_ATTR void VKAPI_CALL disp(VkCommandBuffer c, uint32_t x, uint32_t y, uint32_t z) { (void)c; (void)x; (void)y; (void)z; }
static VKAPI_ATTR void VKAPI_CALL bar(VkCommandBuffer c, VkPipelineStageFlags a, VkPipelineStageFlags b, VkDependencyFlags d, uint32_t n, const VkMemoryBarrier *m, uint32_t n2, const VkBufferMemoryBarrier *m2, uint32_t n3, const VkImageMemoryBarrier *m3) { (void)c; (void)a; (void)b; (void)d; (void)n; (void)m; (void)n2; (void)m2; (void)n3; (void)m3; }
static uintptr_t g_next = 0x100;
#define MAKE(name, info, type) static VKAPI_ATTR VkResult VKAPI_CALL name(VkDevice d, const info *i, const VkAllocationCallbacks *a, type *o) { (void)d; (void)i; (void)a; *o = H(type, g_next++); return VK_SUCCESS; }
MAKE(mk_sm, VkShaderModuleCreateInfo, VkShaderModule) MAKE(mk_dsl, VkDescriptorSetLayoutCreateInfo, VkDescriptorSetLayout) MAKE(mk_pl, VkPipelineLayoutCreateInfo, VkPipelineLayout) MAKE(mk_smp, VkSamplerCreateInfo, VkSampler)
static VKAPI_ATTR void VKAPI_CALL no_sm(VkDevice d, VkShaderModule m, const VkAllocationCallbacks *a) { (void)d; (void)m; (void)a; }
static VKAPI_ATTR VkResult VKAPI_CALL mk_cp(VkDevice d, VkPipelineCache c, uint32_t n, const VkComputePipelineCreateInfo *i, const VkAllocationCallbacks *a, VkPipeline *o) { (void)d; (void)c; (void)i; (void)a; for (uint32_t k = 0; k < n; k++) o[k] = H(VkPipeline, g_next++); return VK_SUCCESS; }
static VKAPI_ATTR void VKAPI_CALL fmtp(VkPhysicalDevice p, VkFormat f, VkFormatProperties *o) { (void)p; (void)f; memset(o, 0xff, sizeof *o); }
static VkCommandBuffer g_cb = (VkCommandBuffer)(uintptr_t)1;
enum { VKA_DESC_MAX = 16 };
static struct { uint32_t n; VkWriteDescriptorSet w[VKA_DESC_MAX]; VkDescriptorBufferInfo bi[VKA_DESC_MAX]; } g_w;
static _Thread_local int vka_scr_up; static int g_sets;
static VkDescriptorSet set_alloc(VkDescriptorSetLayout l) { (void)l; return H(VkDescriptorSet, ++g_sets); }
@MEMO@
@PUSH@
// Without push descriptors: what a set was given, and the set bound in each command buffer
static uint32_t g_dsl_flags; static VkBuffer g_sb[64][2]; static int g_bound[3];
static VKAPI_ATTR VkResult VKAPI_CALL mk_dslf(VkDevice d, const VkDescriptorSetLayoutCreateInfo *i, const VkAllocationCallbacks *a, VkDescriptorSetLayout *o) { g_dsl_flags |= i->flags; return mk_dsl(d, i, a, o); }
static VKAPI_ATTR void VKAPI_CALL upd(VkDevice d, uint32_t n, const VkWriteDescriptorSet *w, uint32_t nc, const VkCopyDescriptorSet *c) { (void)d; (void)nc; (void)c; for (uint32_t i = 0; i < n; i++) if (w[i].pBufferInfo) g_sb[(uintptr_t)w[i].dstSet][w[i].dstBinding] = w[i].pBufferInfo->buffer; }
static VKAPI_ATTR void VKAPI_CALL binds(VkCommandBuffer c, VkPipelineBindPoint b, VkPipelineLayout l, uint32_t f, uint32_t n, const VkDescriptorSet *s, uint32_t nd, const uint32_t *dy) { (void)b; (void)l; (void)nd; (void)dy; assert(!f && n == 1); g_bound[(uintptr_t)c] = (int)(uintptr_t)s[0]; }
#define GONE(name, type) static VKAPI_ATTR void VKAPI_CALL name(VkDevice d, type o, const VkAllocationCallbacks *a) { (void)d; (void)o; (void)a; }
GONE(no_p, VkPipeline) GONE(no_pl, VkPipelineLayout) GONE(no_dsl, VkDescriptorSetLayout) GONE(no_smp, VkSampler)
static void game(int second) {   // what bind_sets leaves: three storage buffers, the last one the dispatch's own
    g_w.n = 3;
    for (uint32_t i = 0; i < 3; i++) { g_w.bi[i] = (VkDescriptorBufferInfo){H(VkBuffer, 0x1000 + i + (i == 2 ? second : 0)), 0, 256};
        g_w.w[i] = (VkWriteDescriptorSet){VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET, .dstBinding = i, .descriptorCount = 1, .descriptorType = VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, .pBufferInfo = &g_w.bi[i]}; }
    VkPipelineLayout l = H(VkPipelineLayout, 7); int ps = push_same(VK_PIPELINE_BIND_POINT_COMPUTE, l);   // (as sets_push)
    if (ps == 0) vk.vkCmdPushDescriptorSetKHR(g_cb, VK_PIPELINE_BIND_POINT_COMPUTE, l, 0, g_w.n, g_w.w);
    else if (ps == 2) vk.vkCmdPushDescriptorSetKHR(g_cb, VK_PIPELINE_BIND_POINT_COMPUTE, l, 0, g_dwn, g_dw);
}
static int right(int second) { int ok = g_set[1].lay == H(VkPipelineLayout, 7); for (int i = 0; i < 3; i++) ok &= g_set[1].b[i] == H(VkBuffer, 0x1000 + i + (i == 2 ? second : 0)); return ok; }
static int decode(int which, VkCommandBuffer cb) {
    VkBuffer a = H(VkBuffer, 0x2000), b = H(VkBuffer, 0x2001);
    return which == 0 ? vka_bc_gpu_dispatch(cb, 0x42, a, 0, 128, b, 0, 1024, 16, 16, 1, 4, 4) : which == 1 ? vka_astc_gpu_encode_4x4(cb, a, 0, 1024, b, 0, 256, 16, 16, 16) : vka_astc_gpu_decode_2d(cb, H(VkImageView, 5), b, 0, 1024, 16, 16);
}
int main(void) {
    V.dev = H(VkDevice, 1); V.pd = H(VkPhysicalDevice, 1); V.push_desc = V.mali_staging = V.astc_ldr = V.astc_caps = 1; V.sb_align = 64; V.props.limits.maxComputeWorkGroupCount[0] = V.props.limits.maxComputeWorkGroupCount[1] = 65535;
    vk.vkCmdPushDescriptorSetKHR = push; vk.vkCmdBindPipeline = bindp; vk.vkCmdPushConstants = pconst; vk.vkCmdDispatch = disp; vk.vkCmdPipelineBarrier = bar; vk.vkCreateShaderModule = mk_sm; vk.vkDestroyShaderModule = no_sm;
    vk.vkCreateDescriptorSetLayout = mk_dsl; vk.vkCreatePipelineLayout = mk_pl; vk.vkCreateSampler = mk_smp; vk.vkCreateComputePipelines = mk_cp; vk.vkGetPhysicalDeviceFormatProperties = fmtp;
    int bad = 0; static const char *const nm[] = {"BC decode", "ASTC encode", "ASTC decode"};
    game(0); game(0); if (g_pushes != 1 || !right(0)) { puts("FAIL: the memo without a decode"); bad = 1; }
    for (int w = 0; w < 3; w++) for (int second = 0; second < 2; second++) {   // the same descriptors, and one of three changed (DM_VK_PUSH_DELTA pushes only that one)
        game(0); if (!decode(w, g_cb)) { printf("FAIL: %s not recorded\n", nm[w]); return 1; }
        game(second); if (!right(second)) { printf("FAIL: after an %s the next dispatch (%s) runs on other buffers\n", nm[w], second ? "one descriptor changed" : "the same descriptors"); bad = 1; }
    }
    // in a command buffer of its own (an upload) nothing is lost: no push again
    game(0); g_pushes = 0; decode(0, H(VkCommandBuffer, 2)); game(0); if (g_pushes != 1 || !right(0)) { printf("FAIL: %d pushes with the decode elsewhere\n", g_pushes); bad = 1; }
    // no push descriptors: the decoders are made again for ordinary sets
    vk.vkDestroyPipeline = no_p; vk.vkDestroyPipelineLayout = no_pl; vk.vkDestroyDescriptorSetLayout = no_dsl; vk.vkDestroySampler = no_smp; vka_bc_gpu_destroy(); vka_astc_gpu_destroy();
    V.push_desc = 0; vk.vkCmdPushDescriptorSetKHR = NULL; vk.vkCreateDescriptorSetLayout = mk_dslf; vk.vkUpdateDescriptorSets = upd; vk.vkCmdBindDescriptorSets = binds;
    if (!vka_bc_gpu_supported(0x42) || !vka_astc_gpu_supported()) { puts("FAIL: no decoder without push descriptors"); bad = 1; }
    for (int w = 0; w < 3; w++) for (int up = 0; up < 2; up++) {   // in the submission, and in an upload batch
        int cb = 1 + up, n = g_sets; vka_scr_up = up; int ok = decode(w, H(VkCommandBuffer, cb)); vka_scr_up = 0;
        if (!ok || g_sets != n + 1 || g_bound[cb] != g_sets) { printf("FAIL: %s without push descriptors: recorded %d, %d sets, %d bound\n", nm[w], ok, g_sets - n, g_bound[cb]); bad = 1; continue; }
        VkBuffer s = H(VkBuffer, 0x2000), o = H(VkBuffer, 0x2001), *b = g_sb[g_sets];   // the decoders' binding 0 is what they write; the ASTC decode reads an image and writes binding 1
        if (w == 2 ? b[1] != o : b[0] != o || b[1] != s) { printf("FAIL: %s without push descriptors: other buffers\n", nm[w]); bad = 1; }
    }
    if (g_dsl_flags) { puts("FAIL: a push descriptor layout on a driver without them"); bad = 1; }
    { int n = g_sets; if (decode(0, H(VkCommandBuffer, 2)) || g_sets != n) { puts("FAIL: a set of this submission in another command buffer"); bad = 1; } }
    if (!bad) puts("push ok");
    return bad;
}
'''


def cut(text, start, end):
    i = text.index(start)
    return text[i:text.index(end, i)]


class MaliPushLost(unittest.TestCase):
    def test_the_next_dispatch_pushes_again(self):
        cc = shutil.which('clang') or shutil.which('gcc')
        if not cc:
            self.skipTest('no C compiler')
        draw = (MALI / 'vka_draw.c').read_text(encoding='utf-8')
        memo = cut(draw, 'static struct { uint64_t *w; size_t n, cap; } g_pd[2];', "// The replay statistics' line:")
        push = cut(draw, 'static VkWriteDescriptorSet g_dw[VKA_DESC_MAX]', 'static int g_sets_dry')
        srcs = [MALI / 'vka_bc_gpu.c', MALI / 'vka_astc_gpu.c']
        fns = sorted(set(re.findall(r'vk\.(vk\w+)', memo + push + ''.join(s.read_text(encoding='utf-8') for s in srcs) + MAIN)))
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / 'vka.h').write_text(STUB.replace('@VKFNS@', 'typedef struct { ' + ' '.join(f'PFN_{f} {f};' for f in fns) + ' } vkfns;'), encoding='utf-8')
            (d / 'vulkan').mkdir()   # the decoders' headers name vulkan.h, which the repository's copy of the headers does not have: a PC without Vulkan's own failed here
            (d / 'vulkan/vulkan.h').write_text('#include <vulkan/vulkan_core.h>\n', encoding='utf-8')
            (d / 'u.c').write_text('void astc_decode_block(void) {}\nvoid astc_decode_ldr(void) {}\n', encoding='utf-8')   # (the encoder's self test's, never run: Windows' linker asks for them)
            (d / 't.c').write_text(MAIN.replace('@MEMO@', memo).replace('@PUSH@', push), encoding='utf-8')
            for s in srcs:
                shutil.copy(s, d)   # (their "vka.h" is the one above)
            exe = str(d / 't.exe')
            p = subprocess.run([cc, '-std=gnu11', '-O1', '-w', '-ffunction-sections', '-Wl,--gc-sections', '-D__ANDROID__', '-include', 'stddef.h', '-I', str(d), '-I', str(MALI), '-I', str(ROOT / 'dm/third_party/vulkan-headers/include'),
                                str(d / 't.c'), str(d / 'u.c'), str(d / 'vka_bc_gpu.c'), str(d / 'vka_astc_gpu.c'), '-lm', '-lpthread', '-o', exe], capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stderr[-4000:])
            p = subprocess.run([exe], capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stdout[-3000:] + p.stderr[-2000:])
            self.assertIn('push ok', p.stdout)


if __name__ == '__main__':
    unittest.main()
