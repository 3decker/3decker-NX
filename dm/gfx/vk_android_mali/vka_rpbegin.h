// 3DECKER-NX: what a classic pass (DM_VK_CLASSIC_RP) hands vkCmdBeginRenderPass with an imageless framebuffer. Pure (tests: dm/tools/tests/test_mali_noatt_pass.py).
// A pass with no attachments (draws kept only because they write memory) was begun without the list of views, having none to give. ARM's driver reads the list's count for every
// imageless framebuffer without looking whether the list is there, and faults at address 0x10, attachmentCount's offset in the structure: reports 3920 (Mortal Kombat 1, r49p1 on a
// G925), 3801 (Pokemon Legends: Z-A, r54p1 on a G610), 1956 (Pokemon Scarlet, r49p1 on a G57), each on the encoder thread in this call, pNext NULL. So the list is always given, of
// 0 views when there are none, which is as valid. empty_list 0 (DM_VK_NOATT_LIST=0): left out for those passes, as before
#pragma once
#include <vulkan/vulkan_core.h>
static inline void vkrb_imageless(VkRenderPassBeginInfo *rb, VkRenderPassAttachmentBeginInfo *ab, VkRenderPass rp, VkFramebuffer fb, VkRect2D area,
                                  uint32_t na, const VkImageView *views, const VkClearValue *cv, int empty_list) {
    *ab = (VkRenderPassAttachmentBeginInfo){VK_STRUCTURE_TYPE_RENDER_PASS_ATTACHMENT_BEGIN_INFO, NULL, na, na ? views : NULL};
    *rb = (VkRenderPassBeginInfo){VK_STRUCTURE_TYPE_RENDER_PASS_BEGIN_INFO, .pNext = na || empty_list ? ab : NULL, .renderPass = rp, .framebuffer = fb, .renderArea = area,
                                  .clearValueCount = na, .pClearValues = na ? cv : NULL};
}
