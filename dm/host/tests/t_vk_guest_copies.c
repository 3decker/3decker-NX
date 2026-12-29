// 3DECKER-NX: the log's line on each distinct kind of guest copy, through the guest's own wrappers (dm/gfx/vk_android/vka_guest_fix.h gx_vk*), over a driver that only counts.
// GX_FIX: the engine's copy of the file to test (the Makefile and dm/tools/tests/test_picture_diagnostics.py build both)
#include <assert.h>
#include <pthread.h>
#include <stdarg.h>
#include <stdatomic.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <vulkan/vulkan_core.h>
static char lines[64][1000]; static int nlines;
static void say(const char *f, ...) { va_list a; va_start(a, f); vsnprintf(lines[nlines++ & 63], sizeof *lines, f, a); va_end(a); }
#define VLOG(...) say(__VA_ARGS__)
#define VRED(...) say(__VA_ARGS__)
#define VRED_ONCE(...) do { static int o_; if (!o_++) say(__VA_ARGS__); } while (0)
#define VKA_ENV(n, d) (d)
#define FP_IN int fp_ = 0
#define FP_OUT (void)fp_
#define QFAM_MAX 8
static void *loader; static void die(const char *m) { puts(m); exit(1); }
static VkPhysicalDevice last_physical; static VkDevice last_device;
static PFN_vkGetPhysicalDeviceFormatProperties px_vkGetPhysicalDeviceFormatProperties; static PFN_vkGetPhysicalDeviceMemoryProperties px_vkGetPhysicalDeviceMemoryProperties;
static PFN_vkCreateShaderModule fpreal_vkCreateShaderModule; static PFN_vkCreateCommandPool tr_create_pool; static PFN_vkAllocateCommandBuffers tr_alloc_cbs; static PFN_vkFreeCommandBuffers tr_free_cbs;
static void *dlsym(void *l, const char *n) { (void)l; (void)n; return NULL; }
#include GX_FIX
uint32_t *vkg_spv_scaled(const uint32_t *w, size_t n, const uint8_t c[32], size_t *o, char *y, size_t z) { (void)w; (void)n; (void)c; (void)o; (void)y; (void)z; return NULL; }

static uint64_t next = 1; static int copies, begins, ends;
static VkResult d_image(VkDevice d, const VkImageCreateInfo *c, const VkAllocationCallbacks *a, VkImage *o) { (void)d; (void)c; (void)a; *o = (VkImage)++next; return VK_SUCCESS; }
static void d_no_image(VkDevice d, VkImage i, const VkAllocationCallbacks *a) { (void)d; (void)i; (void)a; }
static VkResult d_view(VkDevice d, const VkImageViewCreateInfo *c, const VkAllocationCallbacks *a, VkImageView *o) { (void)d; (void)c; (void)a; *o = (VkImageView)++next; return VK_SUCCESS; }
static VkResult d_pass(VkDevice d, const VkRenderPassCreateInfo *c, const VkAllocationCallbacks *a, VkRenderPass *o) { (void)d; (void)c; (void)a; *o = (VkRenderPass)++next; return VK_SUCCESS; }
static VkResult d_fb(VkDevice d, const VkFramebufferCreateInfo *c, const VkAllocationCallbacks *a, VkFramebuffer *o) { (void)d; (void)c; (void)a; *o = (VkFramebuffer)++next; return VK_SUCCESS; }
static VkResult d_begin(VkCommandBuffer c, const VkCommandBufferBeginInfo *b) { (void)c; (void)b; return VK_SUCCESS; }
static void d_begin_pass(VkCommandBuffer c, const VkRenderPassBeginInfo *b, VkSubpassContents s) { (void)c; (void)b; (void)s; begins++; }
static void d_next(VkCommandBuffer c, VkSubpassContents s) { (void)c; (void)s; }
static void d_end_pass(VkCommandBuffer c) { (void)c; ends++; }
static void d_barrier(VkCommandBuffer c, VkPipelineStageFlags a, VkPipelineStageFlags b, VkDependencyFlags d, uint32_t n, const VkMemoryBarrier *m, uint32_t o, const VkBufferMemoryBarrier *p, uint32_t q, const VkImageMemoryBarrier *r) {
    (void)c; (void)a; (void)b; (void)d; (void)n; (void)m; (void)o; (void)p; (void)q; (void)r; }
static void d_copy(VkCommandBuffer c, VkImage s, VkImageLayout l, VkImage d, VkImageLayout m, uint32_t n, const VkImageCopy *r) { (void)c; (void)s; (void)l; (void)d; (void)m; (void)n; (void)r; copies++; }
static void d_blit(VkCommandBuffer c, VkImage s, VkImageLayout l, VkImage d, VkImageLayout m, uint32_t n, const VkImageBlit *r, VkFilter f) { (void)c; (void)s; (void)l; (void)d; (void)m; (void)n; (void)r; (void)f; copies++; }
static void d_upload(VkCommandBuffer c, VkBuffer s, VkImage d, VkImageLayout m, uint32_t n, const VkBufferImageCopy *r) { (void)c; (void)s; (void)d; (void)m; (void)n; (void)r; copies++; }

static VkImage image(VkFormat f, uint32_t w, uint32_t h) {
    VkImageCreateInfo c = {.sType = VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO, .imageType = VK_IMAGE_TYPE_2D, .format = f, .extent = {w, h, 1}, .mipLevels = 1, .arrayLayers = 1, .samples = VK_SAMPLE_COUNT_1_BIT};
    VkImage i; assert(gx_vkCreateImage(NULL, &c, NULL, &i) == VK_SUCCESS); return i;
}
static VkCommandBuffer buffer(int sec, VkCommandBufferUsageFlags f) {
    VkCommandBuffer c = (VkCommandBuffer)(uintptr_t)(++next * 16); VkCommandBufferBeginInfo b = {.sType = VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO, .flags = f};
    gx_cbs_made((VkCommandPool)1, sec, 1, &c); gx_vkBeginCommandBuffer(c, &b); return c;
}
static void copy(VkCommandBuffer c, VkImage s, VkImage d, uint32_t w, uint32_t h) {
    VkImageCopy r = {{VK_IMAGE_ASPECT_COLOR_BIT, 0, 0, 1}, {0}, {VK_IMAGE_ASPECT_COLOR_BIT, 0, 0, 1}, {0}, {w, h, 1}};
    gx_vkCmdCopyImage(c, s, VK_IMAGE_LAYOUT_GENERAL, d, VK_IMAGE_LAYOUT_GENERAL, 1, &r);
}
#define LAST lines[nlines - 1]
int main(void) {
    gxr_vkCreateImage = d_image; gxr_vkDestroyImage = d_no_image; gxr_vkCreateImageView = d_view; gxr_vkCreateRenderPass = d_pass; gxr_vkCreateFramebuffer = d_fb; gxr_vkBeginCommandBuffer = d_begin;
    gxr_vkCmdBeginRenderPass = d_begin_pass; gxr_vkCmdEndRenderPass = d_end_pass; gxr_vkCmdNextSubpass = d_next; gxr_vkCmdPipelineBarrier = d_barrier; gxr_vkCmdCopyImage = d_copy; gxr_vkCmdBlitImage = d_blit; gxr_vkCmdCopyBufferToImage = d_upload;
    VkImage efb = image(VK_FORMAT_R8G8B8A8_UNORM, 640, 456), tex = image(VK_FORMAT_R8G8B8A8_UNORM, 320, 228);
    // before any render pass was made: the layer cannot tell where the copy stands, and says so
    VkCommandBuffer p = buffer(0, 0); copy(p, efb, tex, 320, 228); assert(nlines == 1 && strstr(LAST, "guest copy kind 1: vkCmdCopyImage not known where"));
    VkAttachmentDescription at = {.format = VK_FORMAT_R8G8B8A8_UNORM, .samples = VK_SAMPLE_COUNT_1_BIT, .finalLayout = VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL}; VkSubpassDescription sp = {0};
    VkRenderPassCreateInfo rc = {.sType = VK_STRUCTURE_TYPE_RENDER_PASS_CREATE_INFO, .attachmentCount = 1, .pAttachments = &at, .subpassCount = 1, .pSubpasses = &sp}; VkRenderPass rp; gx_vkCreateRenderPass(NULL, &rc, NULL, &rp);
    VkImageViewCreateInfo vc = {.image = efb, .subresourceRange = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, 1}}; VkImageView v; d_view(NULL, &vc, NULL, &v); gx_view_made(v, &vc);
    VkFramebufferCreateInfo fc = {.renderPass = rp, .attachmentCount = 1, .pAttachments = &v, .width = 640, .height = 456, .layers = 1}; VkFramebuffer fb; gx_vkCreateFramebuffer(NULL, &fc, NULL, &fb);
    VkRenderPassBeginInfo bi = {.sType = VK_STRUCTURE_TYPE_RENDER_PASS_BEGIN_INFO, .renderPass = rp, .framebuffer = fb};
    // outside a pass, then in one the layer pauses (and the copy still runs, between the pass's two halves)
    nlines = 0; copy(p, efb, tex, 320, 228); assert(nlines == 1 && strstr(LAST, "kind 2: vkCmdCopyImage outside a render pass: format 37 tiled 640x456 (320x228 at 0,0"));
    gx_vkCmdBeginRenderPass(p, &bi, VK_SUBPASS_CONTENTS_INLINE); copies = begins = ends = 0; copy(p, efb, tex, 320, 228);
    assert(copies == 1 && ends == 1 && begins == 1 && strstr(LAST, "kind 3: vkCmdCopyImage in a render pass, paused for it"));
    int was = nlines; copy(p, efb, tex, 100, 100); assert(nlines == was);   // the same kind with another size
    copy(p, efb, tex, 640, 456); assert(nlines == was + 1 && strstr(LAST, "OUTSIDE its destination"));
    gx_vkCmdNextSubpass(p, VK_SUBPASS_CONTENTS_INLINE);
    copy(p, efb, tex, 320, 228); assert(strstr(LAST, "in a render pass that is NOT paused")); gx_vkCmdEndRenderPass(p);
    // the silent case: a secondary command buffer that goes on with another's pass, and one that does not
    VkCommandBuffer s = buffer(1, VK_COMMAND_BUFFER_USAGE_RENDER_PASS_CONTINUE_BIT); begins = ends = 0; copy(s, efb, tex, 320, 228);
    assert(!begins && !ends && strstr(LAST, "in a secondary command buffer with no pass of its own, run inside another's"));
    copy(buffer(1, 0), efb, tex, 320, 228); assert(strstr(LAST, "in a secondary command buffer, outside a render pass"));
    // a blit turned over, an upload, an image that is gone (its name may come back as the swapchain's)
    VkImageBlit bl = {{VK_IMAGE_ASPECT_COLOR_BIT, 0, 0, 1}, {{0, 456, 0}, {640, 0, 1}}, {VK_IMAGE_ASPECT_COLOR_BIT, 0, 0, 1}, {{0, 0, 0}, {320, 228, 1}}};
    gx_vkCmdBlitImage(p, efb, VK_IMAGE_LAYOUT_GENERAL, tex, VK_IMAGE_LAYOUT_GENERAL, 1, &bl, VK_FILTER_LINEAR); assert(strstr(LAST, "vkCmdBlitImage outside a render pass: format 37 tiled 640x456 (640x456 at 0,0") && !strstr(LAST, "OUTSIDE"));
    VkBufferImageCopy up = {.imageSubresource = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 0, 1}, .imageExtent = {320, 228, 1}};
    gx_vkCmdCopyBufferToImage(p, (VkBuffer)5, tex, VK_IMAGE_LAYOUT_GENERAL, 1, &up); assert(strstr(LAST, "vkCmdCopyBufferToImage outside a render pass: a buffer -> format 37"));
    gx_vkDestroyImage(NULL, tex, NULL); copy(p, efb, tex, 320, 228); assert(strstr(LAST, "-> an image not made by the game (320x228"));
    // the table's end: 32 lines, the copies go on, nothing more is kept
    for (int i = 0; i < 100; i++) copy(p, efb, image((VkFormat)(1 + i), 640, 456), 8, 8);
    assert(strstr(LAST, "guest copy kind 32: ") && strstr(LAST, "(the last kind told)")); uint32_t kept = gx_imgs.n; image(VK_FORMAT_R8G8B8A8_UNORM, 8, 8); assert(gx_imgs.n == kept);
    was = nlines; copies = 0; copy(p, efb, efb, 8, 8); assert(nlines == was && copies == 1);
    puts("t_vk_guest_copies: passed"); return 0;
}
