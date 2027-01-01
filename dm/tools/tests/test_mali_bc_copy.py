"""Mali: copies into a compressed texture of blocks the GPU wrote (vk_android_mali vka_exec.c copy_bt, bc_copy_on_gpu; DM_VK_MALI_BC_COPY_GPU). FIFA 23's reports 3811 and 3712: one wait for
the GPU per copy, 17 and 35 in one part of a frame, 3,873 in a session. Here copy_bt itself, cut from the source, runs on a real Vulkan device (Mesa's lavapipe does; skipped
without one): the GPU writes the blocks, the guest's own memory holds other bytes, and the images are read back at the end. With the switch off there is a wait per copy; with it on
none, and the same texels within the decoders' rounding. A copy the decoder cannot take goes the old way."""
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
MALI = ROOT / 'dm/gfx/vk_android_mali'
BCN = ROOT / 'dm/peanuts/third_party/bc_decoder'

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
#include "nvn_obj.h"
#define FNS(X) X(vkGetDeviceProcAddr) X(vkGetPhysicalDeviceFormatProperties) X(vkGetPhysicalDeviceProperties) X(vkGetPhysicalDeviceMemoryProperties) X(vkGetPhysicalDeviceQueueFamilyProperties) X(vkCreateDevice) \
    X(vkEnumeratePhysicalDevices) X(vkEnumerateDeviceExtensionProperties)
#define DFNS(X) X(vkCreateShaderModule) X(vkDestroyShaderModule) X(vkCreateComputePipelines) X(vkCreateDescriptorSetLayout) X(vkDestroyDescriptorSetLayout) X(vkCreatePipelineLayout) \
    X(vkDestroyPipelineLayout) X(vkDestroyPipeline) X(vkCmdBindPipeline) X(vkCmdPushDescriptorSetKHR) X(vkCmdPushConstants) X(vkCmdDispatch) X(vkCmdPipelineBarrier) X(vkCreateBuffer) \
    X(vkDestroyBuffer) X(vkGetBufferMemoryRequirements) X(vkAllocateMemory) X(vkFreeMemory) X(vkBindBufferMemory) X(vkMapMemory) X(vkUnmapMemory) X(vkAllocateCommandBuffers) X(vkBeginCommandBuffer) \
    X(vkEndCommandBuffer) X(vkResetFences) X(vkQueueSubmit) X(vkWaitForFences) X(vkCreateCommandPool) X(vkDestroyCommandPool) X(vkCreateFence) X(vkDestroyFence) X(vkCmdCopyBuffer) \
    X(vkCmdCopyBufferToImage) X(vkCmdCopyImageToBuffer) X(vkGetDeviceQueue) X(vkUpdateDescriptorSets) X(vkCmdBindDescriptorSets) X(vkCreateDescriptorPool) X(vkAllocateDescriptorSets) X(vkResetDescriptorPool) X(vkCreateImage) X(vkGetImageMemoryRequirements) X(vkBindImageMemory) X(vkDeviceWaitIdle)
#define DECL(f) PFN_##f f;
typedef struct { FNS(DECL) DFNS(DECL) } vkfns;
extern vkfns vk;
extern struct vkv { VkDevice dev; VkPhysicalDevice pd; VkQueue q; uint32_t qf; int push_desc, mali_staging; VkDeviceSize sb_align, sb_range; VkPhysicalDeviceProperties props; } V;
typedef struct { VkBuffer buf; uint8_t *ptr; VkDeviceSize off; } vka_span;
int vka_scratch(VkDeviceSize n, VkDeviceSize align, vka_span *out);
void vka_dyn_push_lost(VkCommandBuffer cb);
int vka_helper_bind(VkCommandBuffer cb, VkPipelineLayout lay, VkDescriptorSetLayout l, uint32_t n, VkWriteDescriptorSet *w);
uint32_t vka_mem_type(uint32_t bits, VkMemoryPropertyFlags want, VkMemoryPropertyFlags avoid);
#define VLOG(...) ((void)(printf("[vk] " __VA_ARGS__), puts("")))
#define VRED(...) VLOG(__VA_ARGS__)
#define VRED_ONCE(...) VLOG(__VA_ARGS__)
'''

MAIN = r'''
#include "vka.h"
#include "vka_bc_gpu.h"
#include "vka_bc_dec.h"
#include <dlfcn.h>
#include <time.h>
#include "vka_rectime.h"
#include "vka_bc1alpha.h"
#include "bt_region.h"
vkfns vk; struct vkv V;
typedef struct { uint8_t kind, bw, bh, bpb; VkFormat vk; } vka_fmt;
typedef struct { uint64_t serial; struct { int format; } d; vka_fmt f; uint32_t w, h, layers, depth; int samples, rsc, mali_bc_dec, mali_astc_out; VkImage img; } vka_img;
static VkCommandBuffer g_cb; static VkCommandPool g_cp; static VkFence g_fence; static vka_img *g_im;
static struct { int copy_stride, copy_img_stride; } S;
static int g_switch, g_waits, g_inval, g_written; static uint64_t g_stat_ops, g_readback_safe_seq;
static struct { uint32_t copies; } g_part_info[1][1]; enum { NCHUNK = 1, g_cur_slot = 0, g_cur_part = 0 };
static struct { _Atomic uint64_t bytes_from_gpu, rb_copy_bt_calls, rb_copy_bt_bytes, readback_waits, readback_wait_ns; } g_m5b_diag;
enum { RS_WHY_B2T, RS_WHY_T2B, VKA_BC_SITE_COPY_BT, M6E_SRC_EXEC_COPY };
static struct { int skip; } vka_rs_st;
static vka_rct g_rct;
static int env(const char *k, int d) { return !strcmp(k, "DM_VK_MALI_BC_COPY_GPU") ? g_switch : d; }
#define VKA_ENV(k, d) env(k, d)
static uint64_t now_ns(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (uint64_t)t.tv_sec * 1000000000ull + (uint64_t)t.tv_nsec; }
#define OK(x) do { VkResult r_ = (x); if (r_) { printf("%s: %d\n", #x, r_); exit(1); } } while (0)

// The guest's memory, and the shadow buffer the GPU works on (Mali staging)
enum { GUEST = 8 << 20, NCOPY = 17 };
static uint8_t g_guest[GUEST]; static VkBuffer g_shadow, g_game; static uint8_t *g_shadow_p, *g_game_p;
uint32_t vka_mem_type(uint32_t bits, VkMemoryPropertyFlags want, VkMemoryPropertyFlags avoid) {
    (void)avoid; VkPhysicalDeviceMemoryProperties mp; vk.vkGetPhysicalDeviceMemoryProperties(V.pd, &mp);
    for (uint32_t i = 0; i < mp.memoryTypeCount; i++) if ((bits >> i & 1) && (mp.memoryTypes[i].propertyFlags & want) == want) return i;
    return UINT32_MAX;
}
static VkBuffer mkbuf(VkDeviceSize n, uint8_t **p) {
    VkBuffer b; VkDeviceMemory m; VkMemoryRequirements mr;
    VkBufferCreateInfo bi = {VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO, .size = n, .usage = VK_BUFFER_USAGE_STORAGE_BUFFER_BIT | VK_BUFFER_USAGE_TRANSFER_SRC_BIT | VK_BUFFER_USAGE_TRANSFER_DST_BIT};
    OK(vk.vkCreateBuffer(V.dev, &bi, NULL, &b)); vk.vkGetBufferMemoryRequirements(V.dev, b, &mr);
    VkMemoryAllocateInfo ai = {VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO, .allocationSize = mr.size, .memoryTypeIndex = vka_mem_type(mr.memoryTypeBits, VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT, 0)};
    OK(vk.vkAllocateMemory(V.dev, &ai, NULL, &m)); OK(vk.vkBindBufferMemory(V.dev, b, m, 0)); OK(vk.vkMapMemory(V.dev, m, 0, VK_WHOLE_SIZE, 0, (void **)p)); return b;
}
static VkBuffer g_sb; static uint8_t *g_sp; static VkDeviceSize g_so; enum { SCR = 64 << 20 };
int vka_scratch(VkDeviceSize n, VkDeviceSize al, vka_span *o) {
    VkDeviceSize at = (g_so + al - 1) / al * al; if (at + n > SCR) return 0;
    *o = (vka_span){g_sb, g_sp + at, at}; g_so = at + n; return 1;
}
static void cb_begin(void) {
    VkCommandBufferAllocateInfo ai = {VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO, .commandPool = g_cp, .commandBufferCount = 1};
    OK(vk.vkAllocateCommandBuffers(V.dev, &ai, &g_cb)); VkCommandBufferBeginInfo bi = {VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO}; OK(vk.vkBeginCommandBuffer(g_cb, &bi));
}
static void bar(void) {
    VkMemoryBarrier mb = {VK_STRUCTURE_TYPE_MEMORY_BARRIER, .srcAccessMask = VK_ACCESS_MEMORY_WRITE_BIT, .dstAccessMask = VK_ACCESS_MEMORY_READ_BIT | VK_ACCESS_MEMORY_WRITE_BIT};
    vk.vkCmdPipelineBarrier(g_cb, VK_PIPELINE_STAGE_ALL_COMMANDS_BIT, VK_PIPELINE_STAGE_ALL_COMMANDS_BIT, 0, 1, &mb, 0, NULL, 0, NULL);
}
static void run_cb(void) {
    bar(); OK(vk.vkEndCommandBuffer(g_cb)); VkSubmitInfo si = {VK_STRUCTURE_TYPE_SUBMIT_INFO, .commandBufferCount = 1, .pCommandBuffers = &g_cb};
    OK(vk.vkResetFences(V.dev, 1, &g_fence)); OK(vk.vkQueueSubmit(V.q, 1, &si, g_fence)); OK(vk.vkWaitForFences(V.dev, 1, &g_fence, VK_TRUE, UINT64_MAX)); cb_begin();
}
static void flush_wait_cb(void) { g_waits++; run_cb(); }
// The replay around copy_bt
static uint64_t off_of(uint64_t a) { return a - (uint64_t)(uintptr_t)g_guest; }
static int vka_gpu_addr(uint64_t a, uint64_t n, VkBuffer *b, VkDeviceSize *o) { if (off_of(a) + n > GUEST) return 0; *b = g_shadow; *o = off_of(a); return 1; }
static int vka_cpu_read(uint64_t a, void *d, uint64_t n) { memcpy(d, (const void *)(uintptr_t)a, n); return 1; }
static uint64_t vka_addr_run(uint64_t a, uint64_t n, VkBuffer *b, VkDeviceSize *o) { (void)a; (void)n; (void)b; (void)o; return 0; }
static void vka_mali_sync_from_gpu(uint64_t a, uint64_t n) { memcpy((void *)(uintptr_t)a, g_shadow_p + off_of(a), n); }
static int g_gw = 1;
static int vka_tex_gw_since(uint64_t a, uint64_t n, uint64_t s) { (void)a; (void)n; (void)s; return g_gw; }
static int vka_tex_gw_pending_fence(uint64_t a, uint64_t n, uint64_t s, int *f, uint64_t *w) { (void)a; (void)n; (void)s; (void)w; *f = 1; return 1; }
static void vka_tex_gw_sync_done(uint64_t d) { (void)d; }
static void vka_tex_gw_sync_cpu_to_gpu_src(uint64_t a, uint64_t n, int ro, int s) { (void)a; (void)n; (void)ro; (void)s; }   // (all of it is the GPU's)
static uint64_t vka_done(void) { return 0; } static uint64_t vka_hang_ns(void) { return UINT64_MAX; } static int vka_wait_done(uint64_t f, uint64_t n) { (void)f; (void)n; return 1; }
static vka_img *vka_tex_get(const tex_t *t, VkCommandBuffer cb) { (void)t; (void)cb; return g_im; }
#define vka_tex_get_src vka_tex_get
static void vka_tex_own(vka_img *i, VkCommandBuffer c) { (void)i; (void)c; } static int vka_tex_rs_down(vka_img *i, VkCommandBuffer c, int w) { (void)i; (void)c; (void)w; return 1; }
static VkImageAspectFlags copy_aspect(const vka_img *i, const char *w) { (void)i; (void)w; return VK_IMAGE_ASPECT_COLOR_BIT; }
static void vka_tex_soft_copy(vka_img *i, int l, VkCommandBuffer c) { (void)i; (void)l; (void)c; } static int vka_img_lv(const vka_img *i, unsigned *l) { (void)i; (void)l; return 1; }
int nvn_fmt_bpb(int f, int *bw, int *bh) { *bw = *bh = 4; return f == 0x41 || f == 0x42 || f == 0x45 || f == 0x46 || f == 0x49 || f == 0x4A ? 8 : 16; }
static int vka_bc_gpu_want(const vka_img *i, int f, uint32_t w, uint32_t h, int *r) { (void)i; (void)f; (void)w; (void)h; *r = 0; return 0; }
static void vka_bc_prof_fb(int r) { (void)r; }
static void vka_bc_prof_note(int a, uint64_t b, int c, uint32_t d, uint32_t e, uint64_t f, uint64_t g, uint64_t h, uint64_t i) { (void)a; (void)b; (void)c; (void)d; (void)e; (void)f; (void)g; (void)h; (void)i; }
static void vka_bc_prof_gpu_note(int a, uint64_t b, int c, uint32_t d, uint32_t e, uint64_t f, uint64_t g, uint64_t h, uint64_t i, uint64_t j, int k) { (void)a; (void)b; (void)c; (void)d; (void)e; (void)f; (void)g; (void)h; (void)i; (void)j; (void)k; }
static int vka_astc_encode_and_copy(VkCommandBuffer c, vka_img *i, const vka_span *s, uint32_t l, uint32_t y, uint32_t w, uint32_t h, uint32_t d, int x0, int y0, int z0, int n, uint64_t *b) { (void)c; (void)i; (void)s; (void)l; (void)y; (void)w; (void)h; (void)d; (void)x0; (void)y0; (void)z0; (void)n; (void)b; return 0; }
static int vka_tex_demote_astc(vka_img *i, VkCommandBuffer c) { (void)i; (void)c; return 0; }
static void vka_img_written(vka_img *i) { (void)i; g_written++; } void vka_dyn_push_lost(VkCommandBuffer cb) { g_inval += cb == g_cb; } static void mali_xfer_barrier(VkCommandBuffer c) { (void)c; bar(); }
static int vka_scr_up; static VkDescriptorPool g_dp;
static VkDescriptorSet set_alloc(VkDescriptorSetLayout l) {
    VkDescriptorPoolSize ps = {VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, 256}; VkDescriptorPoolCreateInfo pi = {VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO, .maxSets = 128, .poolSizeCount = 1, .pPoolSizes = &ps};
    if (!g_dp) OK(vk.vkCreateDescriptorPool(V.dev, &pi, NULL, &g_dp));
    VkDescriptorSetAllocateInfo ai = {VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO, .descriptorPool = g_dp, .descriptorSetCount = 1, .pSetLayouts = &l}; VkDescriptorSet s; OK(vk.vkAllocateDescriptorSets(V.dev, &ai, &s)); return s;
}
@HELPER@
@COPY@
}

typedef struct { int fmt; uint32_t w, h, nz; int stride, x, y; } job;   // stride: the copy's row stride, 0 = packed
static VkImage mkimg(VkFormat f, uint32_t w, uint32_t h, uint32_t layers) {
    VkImage im; VkDeviceMemory m; VkMemoryRequirements mr;
    VkImageCreateInfo ii = {VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO, .imageType = VK_IMAGE_TYPE_2D, .format = f, .extent = {w, h, 1}, .mipLevels = 1, .arrayLayers = layers, .samples = 1,
                            .usage = VK_IMAGE_USAGE_TRANSFER_DST_BIT | VK_IMAGE_USAGE_TRANSFER_SRC_BIT | VK_IMAGE_USAGE_SAMPLED_BIT};
    OK(vk.vkCreateImage(V.dev, &ii, NULL, &im)); vk.vkGetImageMemoryRequirements(V.dev, im, &mr);
    VkMemoryAllocateInfo ai = {VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO, .allocationSize = mr.size, .memoryTypeIndex = vka_mem_type(mr.memoryTypeBits, 0, 0)};
    OK(vk.vkAllocateMemory(V.dev, &ai, NULL, &m)); OK(vk.vkBindImageMemory(V.dev, im, m, 0));
    VkImageMemoryBarrier b = {VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER, .dstAccessMask = VK_ACCESS_MEMORY_WRITE_BIT, .newLayout = VK_IMAGE_LAYOUT_GENERAL, .image = im, .subresourceRange = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, layers}};
    vk.vkCmdPipelineBarrier(g_cb, VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT, VK_PIPELINE_STAGE_ALL_COMMANDS_BIT, 0, 0, NULL, 0, NULL, 1, &b);
    return im;
}
static double g_ms;
// NCOPY textures: the "game" writes each one's blocks with the GPU, then copies them in. Returns the largest difference from the blocks decoded one job at a time on the CPU
static int frame(const job *jobs, int n, uint32_t seed) {
    static VkBuffer out; static uint8_t *op; if (!out) out = mkbuf(64 << 20, &op);
    static uint8_t want[8 << 20]; vka_img im[NCOPY]; VkDeviceSize src[NCOPY], at = 256, outo[NCOPY], oo = 0; int worst = 0;
    for (int i = 0; i < GUEST; i++) { seed = seed * 1103515245u + 12345u; g_game_p[i] = (uint8_t)(seed >> 16); g_guest[i] = 0xEE; g_shadow_p[i] = 0xDD; }
    g_so = 0; g_waits = g_inval = g_written = 0; run_cb(); if (g_dp) OK(vk.vkResetDescriptorPool(V.dev, g_dp, 0));
    for (int i = 0; i < n; i++) im[i] = (vka_img){.serial = (uint64_t)i, .d.format = jobs[i].fmt, .f = {0, 4, 4, 0, jobs[i].fmt == 0x4A || jobs[i].fmt == 0x4C ? VK_FORMAT_R8G8B8A8_UNORM : vka_bc_gpu_dst_vkfmt(jobs[i].fmt)}, .w = jobs[i].w + 8, .h = jobs[i].h + 8, .layers = jobs[i].nz, .depth = 1, .samples = 1, .mali_bc_dec = 1},
        im[i].img = mkimg(im[i].f.vk, im[i].w, im[i].h, im[i].layers);
    uint64_t t0 = now_ns();
    for (int i = 0; i < n; i++) {
        const job *j = &jobs[i]; int bw, bh, bpb = nvn_fmt_bpb(j->fmt, &bw, &bh); size_t gw = (j->w + 3) / 4, gh = (j->h + 3) / 4, row = j->stride ? (size_t)j->stride : gw * (size_t)bpb, len = row * gh * j->nz;
        src[i] = at; assert(at + len <= GUEST);
        VkBufferCopy bc = {at, at, len}; vk.vkCmdCopyBuffer(g_cb, g_game, g_shadow, 1, &bc); bar();   // the GPU's write
        static tex_t t; memset(&t, 0, sizeof t);
        p_copy_b2t c = {.src = (uint64_t)(uintptr_t)g_guest + at, .tex = &t, .r = {.xoffset = j->x, .yoffset = j->y, .width = (int)j->w, .height = (int)j->h, .depth = (int)j->nz}};
        S.copy_stride = j->stride; g_im = &im[i]; copy_bt(&c, 1); at = (at + len + 255) / 256 * 256;
    }
    run_cb(); g_ms = (now_ns() - t0) / 1e6;
    for (int i = 0; i < n; i++) {
        const job *j = &jobs[i]; outo[i] = oo;
        VkBufferImageCopy r = {oo, 0, 0, {VK_IMAGE_ASPECT_COLOR_BIT, 0, 0, j->nz}, {j->x, j->y, 0}, {j->w, j->h, 1}}; vk.vkCmdCopyImageToBuffer(g_cb, im[i].img, VK_IMAGE_LAYOUT_GENERAL, out, 1, &r);
        oo += (VkDeviceSize)j->w * j->h * j->nz * (VkDeviceSize)vka_bc_dst_bpp(j->fmt);
    }
    run_cb();
    for (int i = 0; i < n; i++) {
        const job *j = &jobs[i]; int bw, bh, bpb = nvn_fmt_bpb(j->fmt, &bw, &bh), bpp = vka_bc_dst_bpp(j->fmt); size_t gw = (j->w + 3) / 4, gh = (j->h + 3) / 4, row = j->stride ? (size_t)j->stride : gw * (size_t)bpb, sl = (size_t)j->w * j->h * (size_t)bpp;
        static uint8_t packed[4 << 20];
        for (uint32_t z = 0; z < j->nz; z++) {
            for (size_t y = 0; y < gh; y++) memcpy(packed + y * gw * (size_t)bpb, g_game_p + src[i] + (z * gh + y) * row, gw * (size_t)bpb);
            vka_bc_decode(j->fmt, packed, want, j->w, j->h);
            const uint8_t *got = op + outo[i] + z * sl;
            for (size_t k = 0; k < sl; k += bpp == 8 ? 2 : 1) {   // (BC6H: half floats)
                int d = bpp == 8 ? abs((want[k] | want[k + 1] << 8) - (got[k] | got[k + 1] << 8)) : abs((int)want[k] - (int)got[k]);
                if (d > worst) worst = d;
            }
        }
    }
    return worst;
}
int main(int argc, char **argv) {   // an argument: as on a driver without push descriptors
    (void)argv; void *lib = dlopen("libvulkan.so.1", RTLD_NOW); if (!lib) { puts("skipped: no libvulkan"); return 0; }
    PFN_vkGetInstanceProcAddr gip = (PFN_vkGetInstanceProcAddr)dlsym(lib, "vkGetInstanceProcAddr"); PFN_vkCreateInstance ci = (PFN_vkCreateInstance)gip(NULL, "vkCreateInstance");
    VkInstance inst; VkApplicationInfo app = {VK_STRUCTURE_TYPE_APPLICATION_INFO, .apiVersion = VK_API_VERSION_1_1}; VkInstanceCreateInfo ii = {VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO, .pApplicationInfo = &app};
    if (ci(&ii, NULL, &inst)) { puts("skipped: no instance"); return 0; }
#define L(f) vk.f = (PFN_##f)gip(inst, #f);
    FNS(L) uint32_t np = 4; VkPhysicalDevice pds[4]; vk.vkEnumeratePhysicalDevices(inst, &np, pds);
    for (uint32_t i = 0; i < np && !V.pd; i++) {
        uint32_t ne = 0; vk.vkEnumerateDeviceExtensionProperties(pds[i], NULL, &ne, NULL); VkExtensionProperties *e = calloc(ne, sizeof *e); vk.vkEnumerateDeviceExtensionProperties(pds[i], NULL, &ne, e);
        for (uint32_t k = 0; k < ne; k++) if (!strcmp(e[k].extensionName, "VK_KHR_push_descriptor")) V.pd = pds[i];
        free(e);
    }
    if (!V.pd) { puts("skipped: no device with push descriptors"); return 0; }
    vk.vkGetPhysicalDeviceProperties(V.pd, &V.props); float pr = 1; const char *x = "VK_KHR_push_descriptor";
    VkDeviceQueueCreateInfo qi = {VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO, .queueCount = 1, .pQueuePriorities = &pr};
    VkDeviceCreateInfo di = {VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO, .queueCreateInfoCount = 1, .pQueueCreateInfos = &qi, .enabledExtensionCount = 1, .ppEnabledExtensionNames = &x};
    OK(vk.vkCreateDevice(V.pd, &di, NULL, &V.dev));
#define D(f) vk.f = (PFN_##f)vk.vkGetDeviceProcAddr(V.dev, #f); if (!vk.f) { puts("skipped: no " #f); return 0; }
    DFNS(D) vk.vkGetDeviceQueue(V.dev, 0, 0, &V.q);
    V.push_desc = argc < 2; V.mali_staging = 1; V.sb_align = V.props.limits.minStorageBufferOffsetAlignment; V.sb_range = V.props.limits.maxStorageBufferRange; printf("device: %s\n", V.props.deviceName);
    VkCommandPoolCreateInfo pi = {VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO}; OK(vk.vkCreateCommandPool(V.dev, &pi, NULL, &g_cp)); VkFenceCreateInfo fi = {VK_STRUCTURE_TYPE_FENCE_CREATE_INFO}; OK(vk.vkCreateFence(V.dev, &fi, NULL, &g_fence));
    g_shadow = mkbuf(GUEST, &g_shadow_p); g_game = mkbuf(GUEST, &g_game_p); g_sb = mkbuf(SCR, &g_sp); cb_begin();
    // sizes that are not whole blocks, rows with a gap, two layers, an offset into the image, more rows than one vkCmdCopyBuffer holds; and FIFA 23's: 17 of about 60 KB
    job a[NCOPY], one = {0x42, 256, 256, 1, 0, 0, 0}; for (int i = 0; i < NCOPY; i++) a[i] = one;
    const int fm[] = {0x41, 0x42, 0x43, 0x44, 0x45, 0x46, 0x47, 0x48, 0x49, 0x4A, 0x4B, 0x4C, 0x4D, 0x4E, 0x4F, 0x50, 0x44};
    job b[NCOPY]; for (int i = 0; i < NCOPY; i++) b[i] = (job){fm[i], 61u + (uint32_t)i, i == 16 ? 600u : 37u + 3u * (uint32_t)i, 1u + (uint32_t)i % 2, i % 3 ? 0 : 512, 4 * (i % 3), 4 * (i % 2)};
    b[16].stride = 1024;
    int bad = 0, d; double off_ms;
#define WANT(c, ...) do { if (!(c)) { bad++; printf("FAIL line %d: ", __LINE__); printf(__VA_ARGS__); puts(""); } } while (0)
    g_switch = 0; frame(a, NCOPY, 3);
    d = frame(a, NCOPY, 1); off_ms = g_ms; WANT(g_waits == NCOPY && d == 0, "off: %d waits, difference %d", g_waits, d); WANT(g_inval == 0, "off: %d", g_inval);
    d = frame(b, NCOPY, 2); WANT(g_waits == NCOPY && d == 0, "off, mixed: %d waits, difference %d", g_waits, d);
    g_switch = 1; frame(a, NCOPY, 3);
    d = frame(a, NCOPY, 1); printf("%d copies: %.2f ms with a wait each, %.2f ms on the GPU\n", NCOPY, off_ms, g_ms); WANT(g_waits == 0 && d <= 2, "on: %d waits, difference %d", g_waits, d);
    WANT(g_inval == NCOPY && g_written == NCOPY, "on: the dispatches' last push forgotten %d times, images written %d", g_inval, g_written);
    d = frame(b, NCOPY, 2); WANT(g_waits == 2 && d <= 2, "on, mixed: %d waits, difference %d", g_waits, d);
    // (above: the two signed formats, whose images here are not signed as with the CPU decoder, go the old way.) So does what is over the decoder's binding limit
    V.sb_range = 1024; d = frame(a, NCOPY, 4); WANT(g_waits == NCOPY && d == 0, "over the limit: %d waits, difference %d", g_waits, d); V.sb_range = V.props.limits.maxStorageBufferRange;
    if (!bad) puts("bc copy ok");
    return bad != 0;
}
'''


def cut(text, start, end):
    i = text.index(start)
    return text[i:text.index(end, i)]


class MaliBcCopy(unittest.TestCase):
    def test_no_wait_and_the_same_texels(self):
        cc, cxx = shutil.which('clang') or shutil.which('gcc'), shutil.which('clang++') or shutil.which('g++')
        if not cc or not cxx or not Path('/usr/include').exists():
            self.skipTest('no C and C++ compiler for this system')
        src = (MALI / 'vka_exec.c').read_text(encoding='utf-8')
        copy = cut(src, 'static int bc_copy_on_gpu(', '    if (to_tex) vka_tex_gw_sync_cpu_to_gpu_src(c->src, span, 1, M6E_SRC_EXEC_COPY);\n    VkBuffer b;')
        helper = cut((MALI / 'vka_draw.c').read_text(encoding='utf-8'), 'int vka_helper_bind(', 'static uint64_t g_pd_skip')
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / 'vka.h').write_text(STUB, encoding='utf-8')
            (d / 't.c').write_text(MAIN.replace('@COPY@', copy).replace('@HELPER@', helper), encoding='utf-8')
            shutil.copy(MALI / 'vka_bc_gpu.c', d)   # (its "vka.h" is the one above)
            fl = ['-O1', '-w', '-D__ANDROID__', '-include', 'stddef.h', '-I', str(d), '-I', str(MALI), '-I', str(BCN), '-I', str(ROOT / 'dm/host'), '-I', str(ROOT / 'dm/gfx/nvn'), '-I', str(ROOT / 'dm/gfx/nvn/include'),
                  '-I', str(ROOT / 'dm/third_party/vulkan-headers/include')]
            for f in ('t.c', 'vka_bc_gpu.c'):
                p = subprocess.run([cc, '-std=gnu11', *fl, '-c', str(d / f), '-o', str(d / (f + '.o'))], capture_output=True, text=True)
                self.assertEqual(p.returncode, 0, p.stderr[-4000:])
            exe = str(d / 't.exe')
            fl.remove('-D__ANDROID__')
            p = subprocess.run([cxx, '-std=c++17', *fl, str(d / 't.c.o'), str(d / 'vka_bc_gpu.c.o'), str(MALI / 'vka_bc_dec.cpp'), str(BCN / 'bc_decoder.cpp'), '-ldl', '-lm', '-lpthread', '-o', exe], capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stderr[-4000:])
            for sets in ([], ['sets']):   # with push descriptors, and without (vka_helper_bind: a set each)
                p = subprocess.run([exe, *sets], capture_output=True, text=True)
                self.assertEqual(p.returncode, 0, p.stdout[-3000:] + p.stderr[-3000:])
                if 'skipped' in p.stdout:
                    self.skipTest(p.stdout.strip())
                self.assertIn('bc copy ok', p.stdout)
                print(p.stdout.strip())

    def test_which_games_have_it(self):
        """off by default; the app turns it on in the games whose reports show the waits, and in FIFA 19, whose compressor programs are FIFA 23's, before the player's own lines"""
        self.assertIn('VKA_ENV("DM_VK_MALI_BC_COPY_GPU", 0)', (MALI / 'vka_exec.c').read_text(encoding='utf-8'))
        java = (ROOT / 'android/app/src/main/java/dev/nxnative/android/GameActivity.java').read_text(encoding='utf-8')
        games = [i for l in cut(java, 'static List<String> maliDefaults(', 'default: return').splitlines() if 'DM_VK_MALI_BC_COPY_GPU=1' in l for i in re.findall(r'case "([0-9A-F]{16})"', l)]
        self.assertEqual(sorted(games), ['01001C8016B4E000', '0100C49025D3E000', '0100F7B002340000', '0100FFA0093E8000'])


if __name__ == '__main__':
    unittest.main()
