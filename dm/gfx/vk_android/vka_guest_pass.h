// 3DECKER-NX: a transfer command the guest records inside a render pass (vka_guest_fix.h gx_pass_*): the pure parts, kept apart for the host test
// (dm/host/tests/t_vk_guest_pass.c). Super Mario Galaxy copies from its EFB with vkCmdCopyImage between vkCmdBeginRenderPass and vkCmdEndRenderPass
// (dm/games/010099C022B96000/README.md, Copies inside a render pass). Vulkan has no transfer inside a render pass; NVIDIA's immediate-mode driver runs it where it
// stands. A phone's GPU draws a pass in tiles and writes them out at the pass's end, and Turnip puts a transfer recorded in a pass in the command stream ahead of the
// pass's draws (its draws go to a stream of their own, replayed per tile at vkCmdEndRenderPass): the copy reads what the image held before the pass. So the layer
// pauses the pass around such a command: the pass is begun with a variant that stores every attachment, ended before the copy, and begun again after it with a
// variant that loads them. The variants differ from the game's pass only in load and store operations and layouts, so they are compatible with its pipelines.
#pragma once
#include <stdint.h>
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
