// The render pass variants a transfer inside a guest render pass is recorded between (dm/gfx/vk_android/vka_guest_pass.h, vka_guest_fix.h gx_pass_*): Super Mario
// Galaxy's EFB copies (vkCmdCopyImage between vkCmdBeginRenderPass and vkCmdEndRenderPass), which a tiling GPU's driver runs ahead of the pass's draws.
#include "../../gfx/vk_android/vka_guest_pass.h"
#include <assert.h>
#include <stdio.h>

int main(void) {
    int checks = 0;
    VkAttachmentDescription att[2] = {
        {.format = VK_FORMAT_R8G8B8A8_UNORM, .samples = VK_SAMPLE_COUNT_1_BIT, .loadOp = VK_ATTACHMENT_LOAD_OP_CLEAR, .storeOp = VK_ATTACHMENT_STORE_OP_STORE,
         .stencilLoadOp = VK_ATTACHMENT_LOAD_OP_DONT_CARE, .stencilStoreOp = VK_ATTACHMENT_STORE_OP_DONT_CARE,
         .initialLayout = VK_IMAGE_LAYOUT_UNDEFINED, .finalLayout = VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL},
        {.format = VK_FORMAT_D24_UNORM_S8_UINT, .samples = VK_SAMPLE_COUNT_1_BIT, .loadOp = VK_ATTACHMENT_LOAD_OP_CLEAR, .storeOp = VK_ATTACHMENT_STORE_OP_DONT_CARE,
         .stencilLoadOp = VK_ATTACHMENT_LOAD_OP_CLEAR, .stencilStoreOp = VK_ATTACHMENT_STORE_OP_DONT_CARE,
         .initialLayout = VK_IMAGE_LAYOUT_UNDEFINED, .finalLayout = VK_IMAGE_LAYOUT_DEPTH_STENCIL_ATTACHMENT_OPTIMAL}};
    VkAttachmentReference cref = {0, VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL}, dref = {1, VK_IMAGE_LAYOUT_DEPTH_STENCIL_ATTACHMENT_OPTIMAL};
    VkSubpassDescription sub = {.pipelineBindPoint = VK_PIPELINE_BIND_POINT_GRAPHICS, .colorAttachmentCount = 1, .pColorAttachments = &cref, .pDepthStencilAttachment = &dref};
    VkRenderPassCreateInfo ci = {.sType = VK_STRUCTURE_TYPE_RENDER_PASS_CREATE_INFO, .attachmentCount = 2, .pAttachments = att, .subpassCount = 1, .pSubpasses = &sub};
    VkAttachmentDescription st[GXP_MAX_ATT], re[GXP_MAX_ATT]; int same = -1;

    // a depth buffer the game does not store: the stored variant stores it, the game's pass cannot serve as that variant
    assert(gxp_variants(&ci, st, re, &same) == 1 && same == 0); checks++;
    for (int i = 0; i < 2; i++) {
        assert(st[i].storeOp == VK_ATTACHMENT_STORE_OP_STORE && st[i].stencilStoreOp == VK_ATTACHMENT_STORE_OP_STORE); checks++;
        assert(st[i].loadOp == att[i].loadOp && st[i].initialLayout == att[i].initialLayout && st[i].finalLayout == att[i].finalLayout); checks++;   // begins as the game's
        assert(re[i].loadOp == VK_ATTACHMENT_LOAD_OP_LOAD && re[i].stencilLoadOp == VK_ATTACHMENT_LOAD_OP_LOAD); checks++;
        assert(re[i].initialLayout == att[i].finalLayout && re[i].finalLayout == att[i].finalLayout); checks++;   // goes on from where the stored variant left it
        assert(re[i].storeOp == VK_ATTACHMENT_STORE_OP_STORE && re[i].format == att[i].format && re[i].samples == att[i].samples); checks++;
    }
    // the game stores everything: its own pass is the stored variant (a colour attachment's stencil store does not count)
    att[1].storeOp = att[1].stencilStoreOp = VK_ATTACHMENT_STORE_OP_STORE;
    assert(gxp_variants(&ci, st, re, &same) == 1 && same == 1); checks++;
    att[1].stencilStoreOp = VK_ATTACHMENT_STORE_OP_DONT_CARE;   // a depth/stencil format whose stencil is not stored
    assert(gxp_variants(&ci, st, re, &same) == 1 && same == 0); checks++;
    // not paused: two subpasses, an extension structure, no attachment, too many
    VkSubpassDescription two[2] = {sub, sub}; ci.subpassCount = 2; ci.pSubpasses = two;
    assert(!gxp_variants(&ci, st, re, &same)); checks++;
    ci.subpassCount = 1; ci.pSubpasses = &sub;
    VkRenderPassMultiviewCreateInfo mv = {.sType = VK_STRUCTURE_TYPE_RENDER_PASS_MULTIVIEW_CREATE_INFO}; ci.pNext = &mv;
    assert(!gxp_variants(&ci, st, re, &same)); checks++;
    ci.pNext = NULL; ci.attachmentCount = 0;
    assert(!gxp_variants(&ci, st, re, &same)); checks++;
    ci.attachmentCount = GXP_MAX_ATT + 1;
    assert(!gxp_variants(&ci, st, re, &same)); checks++;
    assert(!gxp_variants(NULL, st, re, &same)); checks++;
    // aspects for the layout barriers, and the transfer layouts
    assert(gxp_aspect(VK_FORMAT_D24_UNORM_S8_UINT) == (VK_IMAGE_ASPECT_DEPTH_BIT | VK_IMAGE_ASPECT_STENCIL_BIT)); checks++;
    assert(gxp_aspect(VK_FORMAT_D32_SFLOAT) == VK_IMAGE_ASPECT_DEPTH_BIT && gxp_aspect(VK_FORMAT_S8_UINT) == VK_IMAGE_ASPECT_STENCIL_BIT); checks++;
    assert(gxp_aspect(VK_FORMAT_B8G8R8A8_UNORM) == VK_IMAGE_ASPECT_COLOR_BIT); checks++;
    assert(gxp_copy_layout(1, 0) == VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL && gxp_copy_layout(0, 1) == VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL); checks++;
    assert(gxp_copy_layout(1, 1) == VK_IMAGE_LAYOUT_GENERAL); checks++;   // an attachment copied onto itself
    printf("t_vk_guest_pass: %d checks passed\n", checks);
    return 0;
}
