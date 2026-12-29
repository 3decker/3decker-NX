"""Mali: a classic pass without attachments (vk_android_mali vka_draw.c, vka_rpbegin.h; DM_VK_NOATT_LIST). Reports 3920, 3801 and 1956: ARM's driver faults at address 0x10 in
vkCmdBeginRenderPass, because it reads the list of views of an imageless framebuffer without looking whether there is one. Here the begin goes through the encoder's own copy (cut from
vka_enc.c) to a driver that reads the list as ARM's does, and then to a real one (Mesa's lavapipe; that half is skipped without one), with Khronos' validation layer when it is there."""
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
MALI = ROOT / 'dm/gfx/vk_android_mali'

MAIN = r'''
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "vka_rpbegin.h"
#ifndef _WIN32
#include <dlfcn.h>
#endif
#define A8(n) (((size_t)(n) + 7) & ~(size_t)7)
typedef struct { uint32_t id, size; } hdr;
#define CB_FIELD hdr h; VkCommandBuffer cb;
@RECORD@
enum { E_vkCmdBeginRenderPass = 16 };
static struct { PFN_vkCmdBeginRenderPass vkCmdBeginRenderPass; } R;
static uint64_t g_mem[512]; static int g_direct;
static void *rec_alloc(uint32_t id, size_t n) { memset(g_mem, 0xCC, sizeof g_mem); hdr *h = (hdr *)g_mem; h->id = id; h->size = (uint32_t)n; return h; }
static uint8_t *cpy(uint8_t **at, const void *src, size_t n) { uint8_t *d = *at; if (n) memcpy(d, src, n); *at += A8(n); return d; }
#define BEGIN(T, id, extra) T *r = rec_alloc(id, A8(sizeof(T)) + (extra)); uint8_t *at = (uint8_t *)r + A8(sizeof(T)); (void)at; r->cb = cb;
#define END() (void)0
#define DIRECT(f, ...) (void)0
#define FALLBACK(f, ...) do { g_direct++; R.f(__VA_ARGS__); return; } while (0)
@ENCODE@
static void replay(void) {
    const void *p = g_mem;
#define C(T) const T *r = p
    switch (((const hdr *)p)->id) {
@REPLAY@
    }
}
static int g_fault; static uint32_t g_count; static const VkImageView *g_views;
static void VKAPI_CALL arm_begin(VkCommandBuffer cb, const VkRenderPassBeginInfo *rb, VkSubpassContents sc) {   // the read ARM's driver makes, its address looked at instead of faulting
    (void)cb; (void)sc; const VkRenderPassAttachmentBeginInfo *ab = rb->pNext;
    uintptr_t at = (uintptr_t)ab + offsetof(VkRenderPassAttachmentBeginInfo, attachmentCount);
    if (at < 4096) { g_fault = (int)at; return; }
    g_fault = 0; g_count = ab->attachmentCount; g_views = ab->pAttachments;
}
static int once(uint32_t na, int list) {
    VkImageView v[2] = {(VkImageView)(uintptr_t)0x111, (VkImageView)(uintptr_t)0x222}; VkClearValue cv[2] = {0}; VkRenderPassBeginInfo rb; VkRenderPassAttachmentBeginInfo ab;
    vkrb_imageless(&rb, &ab, (VkRenderPass)(uintptr_t)1, (VkFramebuffer)(uintptr_t)2, (VkRect2D){{0, 0}, {512, 16384}}, na, v, cv, list);
    g_fault = -1; e_vkCmdBeginRenderPass(NULL, &rb, VK_SUBPASS_CONTENTS_INLINE); memset(&ab, 0xAA, sizeof ab); memset(v, 0xAA, sizeof v); replay();   // (the caller's memory is reused)
    return g_fault;
}
#ifdef _WIN32
static void real(void) { puts("skipped: no Vulkan on this system"); }
#else
static int g_msgs;
static VKAPI_ATTR VkBool32 VKAPI_CALL said(VkDebugUtilsMessageSeverityFlagBitsEXT s, VkDebugUtilsMessageTypeFlagsEXT t, const VkDebugUtilsMessengerCallbackDataEXT *d, void *u) {
    (void)s; (void)t; (void)u; g_msgs++; printf("validation: %s\n", d->pMessage); return VK_FALSE;
}
#define OK(x) do { VkResult r_ = (x); if (r_) { printf("%s: %d\n", #x, r_); exit(1); } } while (0)
static void real(void) {
    void *lib = dlopen("libvulkan.so.1", RTLD_NOW); if (!lib) { puts("skipped: no libvulkan"); return; }
    PFN_vkGetInstanceProcAddr gi = (PFN_vkGetInstanceProcAddr)dlsym(lib, "vkGetInstanceProcAddr");
#define G(i, f) PFN_##f f = (PFN_##f)gi(i, #f)
    G(NULL, vkCreateInstance); G(NULL, vkEnumerateInstanceLayerProperties);
    VkLayerProperties lp[64]; uint32_t n = 64; int layer = 0; vkEnumerateInstanceLayerProperties(&n, lp);
    const char *ln = "VK_LAYER_KHRONOS_validation", *ie = VK_EXT_DEBUG_UTILS_EXTENSION_NAME; for (uint32_t i = 0; i < n; i++) layer |= !strcmp(lp[i].layerName, ln);
    VkApplicationInfo app = {VK_STRUCTURE_TYPE_APPLICATION_INFO, .apiVersion = VK_API_VERSION_1_3};
    VkDebugUtilsMessengerCreateInfoEXT mi = {VK_STRUCTURE_TYPE_DEBUG_UTILS_MESSENGER_CREATE_INFO_EXT, .messageSeverity = VK_DEBUG_UTILS_MESSAGE_SEVERITY_ERROR_BIT_EXT | VK_DEBUG_UTILS_MESSAGE_SEVERITY_WARNING_BIT_EXT,
                                             .messageType = VK_DEBUG_UTILS_MESSAGE_TYPE_VALIDATION_BIT_EXT, .pfnUserCallback = said};
    VkInstanceCreateInfo ii = {VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO, .pApplicationInfo = &app, .enabledLayerCount = (uint32_t)layer, .ppEnabledLayerNames = &ln, .enabledExtensionCount = (uint32_t)layer,
                               .ppEnabledExtensionNames = &ie};
    VkInstance in; if (vkCreateInstance(&ii, NULL, &in)) { puts("skipped: no instance"); return; }
    if (layer) { G(in, vkCreateDebugUtilsMessengerEXT); VkDebugUtilsMessengerEXT m; OK(vkCreateDebugUtilsMessengerEXT(in, &mi, NULL, &m)); }
    G(in, vkEnumeratePhysicalDevices); G(in, vkCreateDevice); G(in, vkGetPhysicalDeviceFeatures2); VkPhysicalDevice pd; n = 1; vkEnumeratePhysicalDevices(in, &n, &pd); if (!n) { puts("skipped: no device"); return; }
    VkPhysicalDeviceImagelessFramebufferFeatures f = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_IMAGELESS_FRAMEBUFFER_FEATURES}; VkPhysicalDeviceFeatures2 f2 = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_FEATURES_2, &f};
    vkGetPhysicalDeviceFeatures2(pd, &f2); if (!f.imagelessFramebuffer) { puts("skipped: no imageless framebuffers"); return; }
    float pr = 1; VkDeviceQueueCreateInfo qi = {VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO, .queueCount = 1, .pQueuePriorities = &pr}; VkDeviceCreateInfo di = {VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO, .pNext = &f, .queueCreateInfoCount = 1, .pQueueCreateInfos = &qi};
    VkDevice dev; OK(vkCreateDevice(pd, &di, NULL, &dev));
    G(in, vkGetDeviceQueue); G(in, vkCreateRenderPass); G(in, vkCreateFramebuffer); G(in, vkCreateCommandPool); G(in, vkAllocateCommandBuffers); G(in, vkBeginCommandBuffer); G(in, vkEndCommandBuffer);
    G(in, vkCmdBeginRenderPass); G(in, vkCmdEndRenderPass); G(in, vkQueueSubmit); G(in, vkQueueWaitIdle);
    VkSubpassDescription sd = {.pipelineBindPoint = VK_PIPELINE_BIND_POINT_GRAPHICS}; VkRenderPassCreateInfo ri = {VK_STRUCTURE_TYPE_RENDER_PASS_CREATE_INFO, .subpassCount = 1, .pSubpasses = &sd}; VkRenderPass rp; OK(vkCreateRenderPass(dev, &ri, NULL, &rp));
    // as fb_obtain makes it
    VkFramebufferAttachmentImageInfo ai[9]; VkFramebufferAttachmentsCreateInfo fa = {VK_STRUCTURE_TYPE_FRAMEBUFFER_ATTACHMENTS_CREATE_INFO, NULL, 0, ai};
    VkFramebufferCreateInfo ci = {VK_STRUCTURE_TYPE_FRAMEBUFFER_CREATE_INFO, .pNext = &fa, .flags = VK_FRAMEBUFFER_CREATE_IMAGELESS_BIT, .renderPass = rp, .width = 512, .height = 16384, .layers = 1}; VkFramebuffer fb; OK(vkCreateFramebuffer(dev, &ci, NULL, &fb));
    VkCommandPoolCreateInfo pi = {VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO}; VkCommandPool cp; OK(vkCreateCommandPool(dev, &pi, NULL, &cp));
    VkCommandBufferAllocateInfo ca = {VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO, .commandPool = cp, .commandBufferCount = 1}; VkCommandBuffer cb; OK(vkAllocateCommandBuffers(dev, &ca, &cb));
    VkCommandBufferBeginInfo bi = {VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO}; OK(vkBeginCommandBuffer(cb, &bi)); int before = g_msgs;
    VkRenderPassBeginInfo rb; VkRenderPassAttachmentBeginInfo ab; vkrb_imageless(&rb, &ab, rp, fb, (VkRect2D){{0, 0}, {512, 16384}}, 0, NULL, NULL, 1);
    R.vkCmdBeginRenderPass = vkCmdBeginRenderPass; e_vkCmdBeginRenderPass(cb, &rb, VK_SUBPASS_CONTENTS_INLINE); replay(); vkCmdEndRenderPass(cb); OK(vkEndCommandBuffer(cb));
    VkQueue q; vkGetDeviceQueue(dev, 0, 0, &q); VkSubmitInfo si = {VK_STRUCTURE_TYPE_SUBMIT_INFO, .commandBufferCount = 1, .pCommandBuffers = &cb}; OK(vkQueueSubmit(q, 1, &si, VK_NULL_HANDLE)); OK(vkQueueWaitIdle(q));
    printf("real driver: ran, validation %s, %d messages (%d before the pass)\n", layer ? "on" : "absent", g_msgs, before);
}
#endif
int main(void) {
    R.vkCmdBeginRenderPass = arm_begin;
    printf("without the list: fault %#x\n", once(0, 0));
    printf("with it: fault %#x count %u\n", once(0, 1), g_count);
    for (int l = 0; l < 2; l++) { int f = once(2, l); printf("two views, switch %d: fault %#x count %u views %d\n", l, f, g_count, g_views[0] == (VkImageView)(uintptr_t)0x111 && g_views[1] == (VkImageView)(uintptr_t)0x222); }
    printf("direct %d\n", g_direct); real(); return 0;
}
'''


class MaliNoAttachmentPass(unittest.TestCase):
    def test_the_list_is_always_there(self):
        cc = shutil.which('clang') or shutil.which('gcc')
        if not cc:
            self.skipTest('no C compiler for this system')
        enc = (MALI / 'vka_enc.c').read_text(encoding='utf-8')
        fn = enc[enc.index('static void VKAPI_CALL e_vkCmdBeginRenderPass('):]
        src = MAIN.replace('@RECORD@', re.search(r'^typedef struct \{[^\n]*\} r_rpb;$', enc, re.M).group(0)).replace('@ENCODE@', fn[:fn.index('\n}\n') + 3])
        src = src.replace('@REPLAY@', re.search(r'^ *case E_vkCmdBeginRenderPass: \{[^\n]*$', enc, re.M).group(0))
        with tempfile.TemporaryDirectory() as td:
            c, exe = Path(td) / 't.c', str(Path(td) / 't.exe')
            c.write_text(src, encoding='utf-8')
            p = subprocess.run([cc, '-std=gnu11', '-Wall', '-Werror', '-Wno-unused-function', '-I', str(MALI), '-I', str(ROOT / 'dm/third_party/vulkan-headers/include'), str(c), '-ldl', '-o', exe]
                               if shutil.os.name != 'nt' else
                               [cc, '-std=gnu11', '-Wall', '-Werror', '-Wno-unused-function', '-I', str(MALI), '-I', str(ROOT / 'dm/third_party/vulkan-headers/include'), str(c), '-o', exe], capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stderr)
            p = subprocess.run([exe], capture_output=True, text=True)
        print(p.stdout)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn('without the list: fault 0x10\n', p.stdout)   # the address of the three reports
        self.assertIn('with it: fault 0 count 0\n', p.stdout)
        for k in (0, 1):
            self.assertIn(f'two views, switch {k}: fault 0 count 2 views 1\n', p.stdout)   # the other passes as before
        self.assertIn('direct 0\n', p.stdout)
        if 'real driver' in p.stdout:
            self.assertRegex(p.stdout, r'real driver: ran, validation \w+, 0 messages')

    def test_the_engine_uses_it(self):
        draw = (MALI / 'vka_draw.c').read_text(encoding='utf-8')
        self.assertIn('VKA_ENV("DM_VK_NOATT_LIST", 1)', draw)
        self.assertNotIn('.pNext = na ? &ab : NULL', draw)


if __name__ == '__main__':
    unittest.main()
