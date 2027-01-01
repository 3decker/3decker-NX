// 3DECKER-NX: DM_VK_MALI_BC4_SET, from MaliPeanutGPT-G720 (MIT, Copyright (c) 2026 seedds and Swap2-Native contributors; NOTICE): the blocks a pass drew into a BC4 texture
// decoded by a descriptor set of the submission's pools, on a driver without push descriptors, where the decoder of vka_bc_gpu.c cannot run and the texture kept its old
// picture. Included by vka_draw.c; the replay's thread only. The set goes with the slot's pools
#include "bcn_spv/rgtc_spv.h"
static struct { VkDescriptorSetLayout dsl; VkPipelineLayout lay; VkPipeline pipe; int bad; } g_b4;
static int bc4_make(void) {
    if (g_b4.pipe) return 1;
    if (g_b4.bad) return 0;
    VkDescriptorSetLayoutBinding b[2] = {{0, VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, 1, VK_SHADER_STAGE_COMPUTE_BIT, NULL}, {1, VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, 1, VK_SHADER_STAGE_COMPUTE_BIT, NULL}};
    VkDescriptorSetLayoutCreateInfo di = {VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO, .bindingCount = 2, .pBindings = b};
    VkPushConstantRange pr = {VK_SHADER_STAGE_COMPUTE_BIT, 0, 9 * sizeof(int32_t)};
    VkPipelineLayoutCreateInfo li = {VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO, .setLayoutCount = 1, .pSetLayouts = &g_b4.dsl, .pushConstantRangeCount = 1, .pPushConstantRanges = &pr};
    VkShaderModuleCreateInfo si = {VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO, .codeSize = sizeof k_bcn_rgtc_spv, .pCode = k_bcn_rgtc_spv};
    VkShaderModule m = VK_NULL_HANDLE;
    if (!vk.vkCreateDescriptorSetLayout(V.dev, &di, NULL, &g_b4.dsl) && !vk.vkCreatePipelineLayout(V.dev, &li, NULL, &g_b4.lay) && !vk.vkCreateShaderModule(V.dev, &si, NULL, &m)) {
        VkComputePipelineCreateInfo pi = {VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO,
            .stage = {VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO, .stage = VK_SHADER_STAGE_COMPUTE_BIT, .module = m, .pName = "main"}, .layout = g_b4.lay};
        if (vk.vkCreateComputePipelines(V.dev, VK_NULL_HANDLE, 1, &pi, NULL, &g_b4.pipe)) g_b4.pipe = VK_NULL_HANDLE;
    }
    if (m) vk.vkDestroyShaderModule(V.dev, m, NULL);
    if (g_b4.pipe) { VLOG("BC4 render targets are decoded through a descriptor set (DM_VK_MALI_BC4_SET)"); return 1; }
    if (g_b4.lay) vk.vkDestroyPipelineLayout(V.dev, g_b4.lay, NULL);
    if (g_b4.dsl) vk.vkDestroyDescriptorSetLayout(V.dev, g_b4.dsl, NULL);
    g_b4.lay = VK_NULL_HANDLE; g_b4.dsl = VK_NULL_HANDLE; g_b4.bad = 1; return 0;   // (not asked for again: every pass would)
}
// bx, by: the blocks of a layer in `in`; 4 bytes a texel out. 1 = recorded, with the barrier for the copy that follows; 0 = nothing recorded
static int bc4_decode(VkCommandBuffer cb, VkDescriptorBufferInfo in, VkDescriptorBufferInfo out, uint32_t w, uint32_t h, uint32_t layers, uint32_t bx, uint32_t by) {
    if (!vkb4_fits(w, h, layers, bx, by, in.range, out.range, V.sb_range) || !bc4_make()) return 0;
    VkDescriptorSet ds = set_alloc(g_b4.dsl); if (!ds) return 0;
    VkWriteDescriptorSet wr[2] = {
        {VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET, .dstSet = ds, .dstBinding = 0, .descriptorCount = 1, .descriptorType = VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, .pBufferInfo = &out},
        {VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET, .dstSet = ds, .dstBinding = 1, .descriptorCount = 1, .descriptorType = VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, .pBufferInfo = &in}};
    int32_t pc[9] = {VK_FORMAT_BC4_UNORM_BLOCK, (int32_t)w, (int32_t)h, (int32_t)layers, 0, (int32_t)(bx * 4), (int32_t)(by * 4), 0, 0};   // (vka_bc_gpu.c bc_gpu_pc_t)
    vk.vkUpdateDescriptorSets(V.dev, 2, wr, 0, NULL);
    vk.vkCmdBindPipeline(cb, VK_PIPELINE_BIND_POINT_COMPUTE, g_b4.pipe);
    vk.vkCmdBindDescriptorSets(cb, VK_PIPELINE_BIND_POINT_COMPUTE, g_b4.lay, 0, 1, &ds, 0, NULL);
    vk.vkCmdPushConstants(cb, g_b4.lay, VK_SHADER_STAGE_COMPUTE_BIT, 0, sizeof pc, pc);
    vk.vkCmdDispatch(cb, (w + 7) / 8, (h + 7) / 8, layers);
    VkMemoryBarrier mb = {VK_STRUCTURE_TYPE_MEMORY_BARRIER, .srcAccessMask = VK_ACCESS_SHADER_WRITE_BIT, .dstAccessMask = VK_ACCESS_TRANSFER_READ_BIT | VK_ACCESS_HOST_READ_BIT};
    vk.vkCmdPipelineBarrier(cb, VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT, VK_PIPELINE_STAGE_TRANSFER_BIT | VK_PIPELINE_STAGE_HOST_BIT, 0, 1, &mb, 0, NULL, 0, NULL);
    return 1;
}
