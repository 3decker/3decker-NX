// 3DECKER-NX: a transfer command the guest records inside a render pass (vka_guest_fix.h gx_pass_*): the pure parts, kept apart for the host test
// (dm/host/tests/t_vk_guest_pass.c). Super Mario Galaxy copies from its EFB with vkCmdCopyImage between vkCmdBeginRenderPass and vkCmdEndRenderPass
// (dm/games/010099C022B96000/README.md, Copies inside a render pass). Vulkan has no transfer inside a render pass; NVIDIA's immediate-mode driver runs it where it
// stands. A phone's GPU draws a pass in tiles and writes them out at the pass's end, and Turnip puts a transfer recorded in a pass in the command stream ahead of the
// pass's draws (its draws go to a stream of their own, replayed per tile at vkCmdEndRenderPass): the copy reads what the image held before the pass. So the layer
// pauses the pass around such a command: the pass is begun with a variant that stores every attachment, ended before the copy, and begun again after it with a
// variant that loads them. The variants differ from the game's pass only in load and store operations and layouts, so they are compatible with its pipelines.
#pragma once
#include <stdint.h>
#include <stdio.h>
#include <vulkan/vulkan_core.h>

#define GXP_MAX_ATT 16

static inline VkImageAspectFlags gxp_aspect(VkFormat f) {
    switch (f) {
    case VK_FORMAT_D16_UNORM: case VK_FORMAT_X8_D24_UNORM_PACK32: case VK_FORMAT_D32_SFLOAT: return VK_IMAGE_ASPECT_DEPTH_BIT;
    case VK_FORMAT_S8_UINT: return VK_IMAGE_ASPECT_STENCIL_BIT;
    case VK_FORMAT_D16_UNORM_S8_UINT: case VK_FORMAT_D24_UNORM_S8_UINT: case VK_FORMAT_D32_SFLOAT_S8_UINT: return VK_IMAGE_ASPECT_DEPTH_BIT | VK_IMAGE_ASPECT_STENCIL_BIT;
    default: return VK_IMAGE_ASPECT_COLOR_BIT;
    }
}

// The layout an attachment takes for the transfer: its source, its destination, or both
static inline VkImageLayout gxp_copy_layout(int src, int dst) {
    return src && dst ? VK_IMAGE_LAYOUT_GENERAL : src ? VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL : VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL;
}

// The attachments of the two variants of a pass. store: the game's, each stored (depth and stencil where the format has them). resume: each loaded and stored,
// from and to the game's final layout (the layout the stored variant leaves it in). Returns 0 for a pass the layer does not pause: more than one subpass, more
// than GXP_MAX_ATT attachments, no attachment, or an extension structure (multiview, input attachment aspects). *store_same: the game's pass already stores
// everything, so it serves as the stored variant itself
static inline int gxp_variants(const VkRenderPassCreateInfo *ci, VkAttachmentDescription store[GXP_MAX_ATT], VkAttachmentDescription resume[GXP_MAX_ATT], int *store_same) {
    if (!ci || ci->pNext || ci->subpassCount != 1 || !ci->attachmentCount || ci->attachmentCount > GXP_MAX_ATT || !ci->pAttachments) return 0;
    int same = 1;
    for (uint32_t i = 0; i < ci->attachmentCount; i++) {
        const VkAttachmentDescription *a = &ci->pAttachments[i];
        VkImageAspectFlags asp = gxp_aspect(a->format);
        int color_or_depth = (asp & (VK_IMAGE_ASPECT_COLOR_BIT | VK_IMAGE_ASPECT_DEPTH_BIT)) != 0, stencil = (asp & VK_IMAGE_ASPECT_STENCIL_BIT) != 0;
        if ((color_or_depth && a->storeOp != VK_ATTACHMENT_STORE_OP_STORE) || (stencil && a->stencilStoreOp != VK_ATTACHMENT_STORE_OP_STORE)) same = 0;
        store[i] = *a;
        store[i].storeOp = VK_ATTACHMENT_STORE_OP_STORE; store[i].stencilStoreOp = VK_ATTACHMENT_STORE_OP_STORE;
        resume[i] = store[i];
        resume[i].loadOp = VK_ATTACHMENT_LOAD_OP_LOAD; resume[i].stencilLoadOp = VK_ATTACHMENT_LOAD_OP_LOAD;
        resume[i].initialLayout = a->finalLayout;
    }
    *store_same = same;
    return 1;
}

// ---------- The log's line on a guest copy ----------
// Which copies a game makes, one line for each distinct kind and the first GXP_KINDS of them (vka_guest_fix.h gx_copy_seen): the command, where it stands, both
// images as the game made them, and one region, the first that does not lie inside both images if there is one. Text missing on a phone (Super Mario Galaxy) is a
// copy that read or wrote the wrong thing: without this the log only says that some pass was paused
#define GXP_KINDS 32
typedef struct { VkFormat fmt; uint32_t w, h, d, mips, layers; uint8_t linear, samples, known; } gxp_img;   // known 0: not made by vkCreateImage as the layer saw it (the swapchain's)
typedef struct { VkImageSubresourceLayers sub; int32_t x, y; uint32_t w, h; } gxp_side;   // one side of a region
enum { GXP_AT_OUT, GXP_AT_PAUSED, GXP_AT_PASS, GXP_AT_SEC, GXP_AT_SEC_PASS, GXP_AT_UNKNOWN };
static inline const char *gxp_at_text(int at) {
    switch (at) {
    case GXP_AT_OUT: return "outside a render pass";
    case GXP_AT_PAUSED: return "in a render pass, paused for it";
    case GXP_AT_PASS: return "in a render pass that is NOT paused: the driver gets it as recorded";
    case GXP_AT_SEC: return "in a secondary command buffer, outside a render pass";
    case GXP_AT_SEC_PASS: return "in a secondary command buffer with no pass of its own, run inside another's: nothing to pause, the driver gets it as recorded";
    default: return "not known where (this game's render passes are not followed)";
    }
}
// Where a copy stands. followed: the layer follows this command buffer's passes; sec, cont: a secondary command buffer, begun to go on with another's pass
static inline int gxp_at(int followed, int sec, int cont, int in_pass, int paused) {
    if (sec) return cont ? GXP_AT_SEC_PASS : GXP_AT_SEC;
    return !followed ? GXP_AT_UNKNOWN : paused ? GXP_AT_PAUSED : in_pass ? GXP_AT_PASS : GXP_AT_OUT;
}
static inline void gxp_block(VkFormat f, uint32_t *w, uint32_t *h) {   // a compressed format's block in texels, 1x1 for the others
    static const uint8_t astc[14][2] = {{4, 4}, {5, 4}, {5, 5}, {6, 5}, {6, 6}, {8, 5}, {8, 6}, {8, 8}, {10, 5}, {10, 6}, {10, 8}, {10, 10}, {12, 10}, {12, 12}};
    *w = *h = 1;
    if (f >= VK_FORMAT_BC1_RGB_UNORM_BLOCK && f < VK_FORMAT_ASTC_4x4_UNORM_BLOCK) *w = *h = 4;   // BC, ETC2, EAC
    else if (f >= VK_FORMAT_ASTC_4x4_UNORM_BLOCK && f <= VK_FORMAT_ASTC_12x12_SRGB_BLOCK) { int i = (f - VK_FORMAT_ASTC_4x4_UNORM_BLOCK) / 2; *w = astc[i][0]; *h = astc[i][1]; }
}
// The size the other image's side takes when texels are copied between a compressed format and one that is not (a block is one texel there)
static inline uint32_t gxp_scale(uint32_t n, uint32_t from, uint32_t to) { return from == to ? n : (n + from - 1) / from * to; }
static inline int gxp_inside(const gxp_img *m, const gxp_side *s) {   // 1: the side lies inside its image (an image not known: taken as inside)
    if (!m->known) return 1;
    if (s->sub.mipLevel >= m->mips || s->sub.baseArrayLayer >= m->layers) return 0;
    if (s->sub.layerCount != VK_REMAINING_ARRAY_LAYERS && s->sub.layerCount > m->layers - s->sub.baseArrayLayer) return 0;
    uint32_t bw, bh, w = m->w >> s->sub.mipLevel, h = m->h >> s->sub.mipLevel; gxp_block(m->fmt, &bw, &bh);
    w = ((w ? w : 1) + bw - 1) / bw * bw; h = ((h ? h : 1) + bh - 1) / bh * bh;
    return s->x >= 0 && s->y >= 0 && (uint64_t)s->x + s->w <= w && (uint64_t)s->y + s->h <= h;
}
// The kinds seen: 1-based number of a new one, 0 for one seen before or past the table's end. The images' sizes are not part of a kind (a mip chain would fill it)
typedef struct { uint32_t k[GXP_KINDS][5]; uint32_t n; } gxp_kinds;
typedef struct { const char *cmd; uint32_t cmd_id; int at; gxp_img s, d; gxp_side ss, ds; uint32_t regions; int s_in, d_in; } gxp_copy;   // ss / ds: the region told
static inline uint32_t gxp_kind_new(gxp_kinds *t, const gxp_copy *c) {
    uint32_t k[5] = {c->cmd_id | (uint32_t)c->at << 4 | (uint32_t)c->s.linear << 8 | (uint32_t)c->d.linear << 9 | (uint32_t)c->s.known << 10 | (uint32_t)c->d.known << 11 | (uint32_t)c->s_in << 12 | (uint32_t)c->d_in << 13,
                     (uint32_t)c->s.fmt, (uint32_t)c->d.fmt, c->ss.sub.aspectMask | c->ds.sub.aspectMask << 16, (uint32_t)c->s.samples | (uint32_t)c->d.samples << 8};
    if (t->n >= GXP_KINDS) return 0;
    for (uint32_t i = 0; i < t->n; i++) { int same = 1; for (int j = 0; j < 5; j++) same &= t->k[i][j] == k[j]; if (same) return 0; }
    for (int j = 0; j < 5; j++) t->k[t->n][j] = k[j];
    return ++t->n;
}
static inline void gxp_side_text(char *b, size_t n, const gxp_img *m, const gxp_side *s, int buffer) {
    if (buffer) { snprintf(b, n, "a buffer"); return; }
    if (!m->known) { snprintf(b, n, "an image not made by the game (%ux%u at %d,%d, aspect %#x)", s->w, s->h, s->x, s->y, s->sub.aspectMask); return; }
    char ms[16] = ""; if (m->samples > 1) snprintf(ms, sizeof ms, " %ux MSAA", m->samples);
    snprintf(b, n, "format %d %s %ux%u%s (%ux%u at %d,%d, mip %u of %u, layer %u of %u, aspect %#x)", (int)m->fmt, m->linear ? "linear" : "tiled", m->w, m->h, ms, s->w, s->h, s->x, s->y,
             s->sub.mipLevel, m->mips, s->sub.baseArrayLayer, m->layers, s->sub.aspectMask);
}
static inline void gxp_copy_text(char *b, size_t n, uint32_t kind, const gxp_copy *c, int s_buf, int d_buf) {
    char s[200], d[200]; gxp_side_text(s, sizeof s, &c->s, &c->ss, s_buf); gxp_side_text(d, sizeof d, &c->d, &c->ds, d_buf);
    snprintf(b, n, "guest copy kind %u: %s %s: %s -> %s, %u region%s%s", kind, c->cmd, gxp_at_text(c->at), s, d, c->regions, c->regions == 1 ? "" : "s",
             c->s_in && c->d_in ? "" : !c->s_in && !c->d_in ? "; this one is OUTSIDE both images" : !c->s_in ? "; this one is OUTSIDE its source" : "; this one is OUTSIDE its destination");
}
