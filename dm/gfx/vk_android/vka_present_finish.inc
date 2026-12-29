// ---------- The picture touch-ups: one pass over the finished picture (vka_finish.h, finish/finish.frag) ---------- 3DECKER-NX
// DM_VK_FINISH (live; the launcher's Picture touch-ups): sharpening, colour, colour blindness help, smooth colour bands, smooth edges. While it is on, whatever scaling step the
// present takes (the blit, the turned copy, FSR, SGSR, the CRT look) draws into an image of ours in place of the swapchain's (fin_begin puts it in g_simg / g_sview), and fin_end
// draws that image into the swapchain's. Generated frames get it too; the launcher's overlay is drawn after it, and the screenshot reads the game's own texture before it.
// Off, nothing here is made and the present records the commands it always did. This file is the same in vk_android, vk_android_mali and s2: change one, change the others
static struct { int state; VkFormat fmt; VkPipeline pipe; VkPipelineLayout lay; VkDescriptorSetLayout dsl; VkDescriptorPool pool; VkDescriptorSet set; VkSampler samp;
                VkImage img, simg; VkDeviceMemory mem; VkImageView view, sview; uint32_t w, h; VkFormat ifmt; } g_fin;   // one image: the queue runs the frames in order
static vkfin g_fin_on;   // this present's numbers
// GPU time of the pass, for the log: two timestamps a frame slot, read once its fence has signalled
static struct { int state; VkQueryPool qp; PFN_vkCmdResetQueryPool reset; PFN_vkCmdWriteTimestamp ts; PFN_vkGetQueryPoolResults res; int have[NFRAME]; double ms; unsigned n; } g_fin_t;

static int fin_wanted(void) {   // read again only after a switch changed (vka_env_gen), as picture_aspect
    static uint32_t gen; static int on;   // present thread only
    uint32_t g = atomic_load_explicit(&vka_env_gen, memory_order_acquire);
    if (g != gen) {
        gen = g; int was = on; vkfin f; char fb[256]; on = vkfin_parse(vka_env_str("DM_VK_FINISH", fb, sizeof fb) ? fb : NULL, &f);
        if (on && (!was || memcmp(&f, &g_fin_on, sizeof f))) VLOG("picture touch-ups: sharpening %d, vibrance %d, gamma %d, colour blindness %d, smooth bands %d, smooth edges %d", f.sharp, f.vib, f.gamma, f.cvd, f.band, f.edge);
        else if (was && !on) VLOG("picture touch-ups off");
        g_fin_on = f; g_fin_t.ms = 0; g_fin_t.n = 0;
    }
    return on;
}
static void fin_free(void) {   // the queue is idle
    if (g_fin.view) vk.vkDestroyImageView(V.dev, g_fin.view, NULL);
    if (g_fin.img) vk.vkDestroyImage(V.dev, g_fin.img, NULL);
    if (g_fin.mem) vk.vkFreeMemory(V.dev, g_fin.mem, NULL);
    g_fin.view = VK_NULL_HANDLE; g_fin.img = VK_NULL_HANDLE; g_fin.mem = VK_NULL_HANDLE; g_fin.w = g_fin.h = 0;
}
static void fin_times(void) {
    if (g_fin_t.state) return;
    g_fin_t.state = -1;
    PFN_vkCreateQueryPool create = (PFN_vkCreateQueryPool)vk.vkGetDeviceProcAddr(V.dev, "vkCreateQueryPool");
    g_fin_t.reset = (PFN_vkCmdResetQueryPool)vk.vkGetDeviceProcAddr(V.dev, "vkCmdResetQueryPool"); g_fin_t.ts = (PFN_vkCmdWriteTimestamp)vk.vkGetDeviceProcAddr(V.dev, "vkCmdWriteTimestamp");
    g_fin_t.res = (PFN_vkGetQueryPoolResults)vk.vkGetDeviceProcAddr(V.dev, "vkGetQueryPoolResults");
    VkQueryPoolCreateInfo qi = {VK_STRUCTURE_TYPE_QUERY_POOL_CREATE_INFO, .queryType = VK_QUERY_TYPE_TIMESTAMP, .queryCount = 2 * NFRAME};
    if (create && g_fin_t.reset && g_fin_t.ts && g_fin_t.res && V.props.limits.timestampComputeAndGraphics && V.props.limits.timestampPeriod > 0 && !create(V.dev, &qi, NULL, &g_fin_t.qp)) g_fin_t.state = 1;
}
// The pass and its image for this swapchain: 1 = ready. A failure is logged once and shows the picture without the touch-ups
static int fin_ready(void) {
    if (g_fin.state < 0) return 0;
    if (!g_fin.state) {
        g_fin.state = -1;
        if (!rk_load()) return 0;
        VkDescriptorSetLayoutBinding b = {0, VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER, 1, VK_SHADER_STAGE_FRAGMENT_BIT, NULL};
        VkDescriptorSetLayoutCreateInfo dl = {VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO, .bindingCount = 1, .pBindings = &b};
        VkPushConstantRange pc = {VK_SHADER_STAGE_FRAGMENT_BIT, 0, sizeof(vkfin_pc)};
        VkDescriptorPoolSize ps = {VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER, 1};
        VkDescriptorPoolCreateInfo pi = {VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO, .maxSets = 1, .poolSizeCount = 1, .pPoolSizes = &ps};
        VkSamplerCreateInfo si = {VK_STRUCTURE_TYPE_SAMPLER_CREATE_INFO, .magFilter = VK_FILTER_LINEAR, .minFilter = VK_FILTER_LINEAR, .addressModeU = VK_SAMPLER_ADDRESS_MODE_CLAMP_TO_EDGE,
                                  .addressModeV = VK_SAMPLER_ADDRESS_MODE_CLAMP_TO_EDGE, .addressModeW = VK_SAMPLER_ADDRESS_MODE_CLAMP_TO_EDGE, .maxLod = 0.25f};
        VkResult r = vk.vkCreateDescriptorSetLayout(V.dev, &dl, NULL, &g_fin.dsl);
        VkPipelineLayoutCreateInfo li = {VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO, .setLayoutCount = 1, .pSetLayouts = &g_fin.dsl, .pushConstantRangeCount = 1, .pPushConstantRanges = &pc};
        if (!r) r = rk.vkCreatePipelineLayout(V.dev, &li, NULL, &g_fin.lay);
        if (!r) r = vk.vkCreateDescriptorPool(V.dev, &pi, NULL, &g_fin.pool);
        VkDescriptorSetAllocateInfo ai = {VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO, .descriptorPool = g_fin.pool, .descriptorSetCount = 1, .pSetLayouts = &g_fin.dsl};
        if (!r) r = vk.vkAllocateDescriptorSets(V.dev, &ai, &g_fin.set);
        if (!r) r = vk.vkCreateSampler(V.dev, &si, NULL, &g_fin.samp);
        if (r) { VRED("picture touch-ups: descriptor set, layout or sampler: %d; the picture is shown without them", r); return 0; }
        fin_times();
        g_fin.state = 1;
    }
    if (g_fin.pipe && g_fin.fmt != g_swap_fmt) { if (!vka_queue_idle()) return 0; rk.vkDestroyPipeline(V.dev, g_fin.pipe, NULL); g_fin.pipe = VK_NULL_HANDLE; }
    if (!g_fin.pipe) {
        if (!(g_fin.pipe = fsr_pipe_lay(vka_finish_frag, sizeof vka_finish_frag, g_swap_fmt, g_fin.lay, "picture touch-ups"))) { g_fin.state = -1; return 0; }
        g_fin.fmt = g_swap_fmt;
    }
    if (g_fin.img && g_fin.w == g_ext.width && g_fin.h == g_ext.height && g_fin.ifmt == g_swap_fmt) return 1;
    if (g_fin.img) { if (!vka_queue_idle()) return 0; fin_free(); }   // another window size: no frame in flight reads the old one
    VkImageCreateInfo ci = {VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO, .imageType = VK_IMAGE_TYPE_2D, .format = g_swap_fmt, .extent = {g_ext.width, g_ext.height, 1}, .mipLevels = 1, .arrayLayers = 1,
        .samples = VK_SAMPLE_COUNT_1_BIT, .tiling = VK_IMAGE_TILING_OPTIMAL, .usage = VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT | VK_IMAGE_USAGE_SAMPLED_BIT | VK_IMAGE_USAGE_TRANSFER_DST_BIT};
    VkResult r = vk.vkCreateImage(V.dev, &ci, NULL, &g_fin.img);
    VkMemoryRequirements mr = {0}; if (!r) vk.vkGetImageMemoryRequirements(V.dev, g_fin.img, &mr);
    VkMemoryAllocateInfo ai = {VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO, .allocationSize = mr.size, .memoryTypeIndex = r ? UINT32_MAX : vka_mem_type(mr.memoryTypeBits, VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT, 0)};
    if (!r && ai.memoryTypeIndex == UINT32_MAX) r = VK_ERROR_OUT_OF_DEVICE_MEMORY;
    if (!r) r = vk.vkAllocateMemory(V.dev, &ai, NULL, &g_fin.mem);
    if (!r) r = vk.vkBindImageMemory(V.dev, g_fin.img, g_fin.mem, 0);
    VkImageViewCreateInfo vi = {VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO, .image = g_fin.img, .viewType = VK_IMAGE_VIEW_TYPE_2D, .format = g_swap_fmt, .subresourceRange = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, 1}};
    if (!r) r = vk.vkCreateImageView(V.dev, &vi, NULL, &g_fin.view);
    if (r) { VRED("picture touch-ups: image %ux%u: %d; the picture is shown without them", g_ext.width, g_ext.height, r); fin_free(); g_fin.state = -1; return 0; }
    g_fin.w = g_ext.width; g_fin.h = g_ext.height; g_fin.ifmt = g_swap_fmt;
    VkDescriptorImageInfo ii = {g_fin.samp, g_fin.view, VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL};
    VkWriteDescriptorSet w = {VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET, .dstSet = g_fin.set, .descriptorCount = 1, .descriptorType = VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER, .pImageInfo = &ii};
    vk.vkUpdateDescriptorSets(V.dev, 1, &w, 0, NULL);   // (no command in flight uses the set: it is new, or the queue is idle)
    return 1;
}
// Before the present's scaling step, frame slot k's fence waited for: 1 = that step now draws into our image, and fin_end must follow
static int fin_begin(unsigned k, uint32_t idx) {
    if (g_fin_t.have[k]) {
        uint64_t t[2] = {0}; g_fin_t.have[k] = 0;
        if (!g_fin_t.res(V.dev, g_fin_t.qp, 2 * k, 2, sizeof t, t, sizeof t[0], VK_QUERY_RESULT_64_BIT) && t[1] > t[0]) {
            g_fin_t.ms += (double)(t[1] - t[0]) * V.props.limits.timestampPeriod / 1e6;
            if (++g_fin_t.n == 600) { VLOG("picture touch-ups: %.2f ms of GPU time a picture (%ux%u)", g_fin_t.ms / g_fin_t.n, g_ext.width, g_ext.height); g_fin_t.ms = 0; g_fin_t.n = 0; }
        }
    }
    if (!fin_wanted()) { if (g_fin.img && vka_queue_idle()) fin_free(); return 0; }   // switched off live: its memory given back
    if (!g_sview[idx] || !fin_ready()) return 0;
    g_fin.simg = g_simg[idx]; g_fin.sview = g_sview[idx]; g_simg[idx] = g_fin.img; g_sview[idx] = g_fin.view;
    g_out_lay = VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL;
    return 1;
}
// The scaling step done: our image drawn into the swapchain's, whose places in g_simg and g_sview are put back. cw, ch: the shown part of the game's picture
static void fin_end(VkCommandBuffer cb, unsigned k, uint32_t idx, int cw, int ch, int dx, int dy, int dw, int dh) {
    g_simg[idx] = g_fin.simg; g_sview[idx] = g_fin.sview; g_out_lay = VK_IMAGE_LAYOUT_PRESENT_SRC_KHR;
    int q = g_pre == VK_SURFACE_TRANSFORM_ROTATE_90_BIT_KHR ? 1 : g_pre == VK_SURFACE_TRANSFORM_ROTATE_180_BIT_KHR ? 2 : g_pre == VK_SURFACE_TRANSFORM_ROTATE_270_BIT_KHR ? 3 : 0, r[4];
    vkfin_pc pc; vkfin_rect(q, (int)g_ext.width, (int)g_ext.height, dx, dy, dw, dh, r);
    vkfin_fill(&g_fin_on, r, 0.5f * ((float)dw / (cw > 0 ? cw : 1) + (float)dh / (ch > 0 ? ch : 1)), &pc);
    if (g_fin_t.state > 0) { g_fin_t.reset(cb, g_fin_t.qp, 2 * k, 2); g_fin_t.ts(cb, VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT, g_fin_t.qp, 2 * k); }   // after the scaling step
    vka_img_barrier(cb, g_simg[idx], VK_IMAGE_ASPECT_COLOR_BIT, VK_IMAGE_LAYOUT_UNDEFINED, VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL);
    VkRenderingAttachmentInfo ca = {VK_STRUCTURE_TYPE_RENDERING_ATTACHMENT_INFO, .imageView = g_sview[idx], .imageLayout = VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL,
        .loadOp = VK_ATTACHMENT_LOAD_OP_CLEAR, .storeOp = VK_ATTACHMENT_STORE_OP_STORE, .clearValue = {.color = {{0, 0, 0, 1}}}};   // the bars
    VkRect2D all = {{0, 0}, g_ext}, sc = {{r[0], r[1]}, {(uint32_t)(r[2] - r[0] + 1), (uint32_t)(r[3] - r[1] + 1)}};
    VkRenderingInfo ri = {VK_STRUCTURE_TYPE_RENDERING_INFO, .renderArea = all, .layerCount = 1, .colorAttachmentCount = 1, .pColorAttachments = &ca};
    VkViewport v = {0, 0, (float)g_ext.width, (float)g_ext.height, 0, 1};
    vk.vkCmdBeginRendering(cb, &ri);
    rk.vkCmdBindPipeline(cb, VK_PIPELINE_BIND_POINT_GRAPHICS, g_fin.pipe);
    rk.vkCmdBindDescriptorSets(cb, VK_PIPELINE_BIND_POINT_GRAPHICS, g_fin.lay, 0, 1, &g_fin.set, 0, NULL);
    rk.vkCmdPushConstants(cb, g_fin.lay, VK_SHADER_STAGE_FRAGMENT_BIT, 0, sizeof pc, &pc);
    rk.vkCmdSetViewport(cb, 0, 1, &v);
    rk.vkCmdSetScissor(cb, 0, 1, &sc);
    rk.vkCmdDraw(cb, 3, 1, 0, 0);
    vk.vkCmdEndRendering(cb);
    vka_img_barrier(cb, g_simg[idx], VK_IMAGE_ASPECT_COLOR_BIT, VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL, VK_IMAGE_LAYOUT_PRESENT_SRC_KHR);
    if (g_fin_t.state > 0) { g_fin_t.ts(cb, VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT, g_fin_t.qp, 2 * k + 1); g_fin_t.have[k] = 1; }
}
