// 3DECKER-NX: nvnCommandBufferDrawTexture (OP_DRAW_TEX), part of vka_exec.c, after color_masked (the Switch 1 replays have their own copy).
// The call draws a rectangle of a texture (texels, through the handle's sampler) into a rectangle of the bound colour targets (pixels), with no shader of the game's. The replay
// skipped it, so what a game draws only this way was missing: Streets of Rage 4 puts each movie frame into its 1920x1080 scene target with it, and its movies were black with sound
// (issue #559). As the Metal replay's draw_tex did: outside the game's pass, one pass per bound colour target, with the scissor and the channel mask; blending is not
// applied, and integer, depth and compressed targets or sources are not drawn (a red line each). The shaders are the present's rotated copy (vka_present_rot.h): a texture
// coordinate that is an affine map of the position, and a plain sample. DM_VK_DRAW_TEX=0 or DM_VK_DRAW_TEXTURE=0 (live): skipped, as before
#include "vka_drawtex.h"
static struct { VkFormat f; uint32_t samples, mask; VkPipeline p; } g_dtx[16]; static int g_ndtx;
static VkDescriptorSetLayout g_dtx_dsl; static VkPipelineLayout g_dtx_lay; static VkShaderModule g_dtx_vs, g_dtx_fs;
static VkPipeline dtx_pipeline(VkFormat fmt, uint32_t samples, uint32_t mask) {
    for (int i = 0; i < g_ndtx; i++) if (g_dtx[i].f == fmt && g_dtx[i].samples == samples && g_dtx[i].mask == mask) return g_dtx[i].p;
    if (g_ndtx == 16 || !V.push_desc) return VK_NULL_HANDLE;
    VkResult r = 0;
    if (!g_dtx_lay) {
        VkDescriptorSetLayoutBinding b = {0, VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER, 1, VK_SHADER_STAGE_FRAGMENT_BIT, NULL};
        VkDescriptorSetLayoutCreateInfo dl = {VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO, .flags = VK_DESCRIPTOR_SET_LAYOUT_CREATE_PUSH_DESCRIPTOR_BIT_KHR, .bindingCount = 1, .pBindings = &b};
        VkPushConstantRange pc = {VK_SHADER_STAGE_VERTEX_BIT, 0, 6 * sizeof(float)};
        VkShaderModuleCreateInfo mv = {VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO, .codeSize = sizeof vka_rot_vert, .pCode = vka_rot_vert};
        VkShaderModuleCreateInfo mf = {VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO, .codeSize = sizeof vka_rot_frag, .pCode = vka_rot_frag};
        r = vk.vkCreateDescriptorSetLayout(V.dev, &dl, NULL, &g_dtx_dsl);
        if (!r) r = vk.vkCreateShaderModule(V.dev, &mv, NULL, &g_dtx_vs);
        if (!r) r = vk.vkCreateShaderModule(V.dev, &mf, NULL, &g_dtx_fs);
        if (!r) {
            VkPipelineLayoutCreateInfo li = {VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO, .setLayoutCount = 1, .pSetLayouts = &g_dtx_dsl, .pushConstantRangeCount = 1, .pPushConstantRanges = &pc};
            r = vk.vkCreatePipelineLayout(V.dev, &li, NULL, &g_dtx_lay);
        }
        if (r) { VRED("DrawTexture: layout / shaders %d", r); g_ndtx = 16; return VK_NULL_HANDLE; }
    }
    VkPipelineShaderStageCreateInfo st[2] = {{VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO, .stage = VK_SHADER_STAGE_VERTEX_BIT, .module = g_dtx_vs, .pName = "main"},
                                             {VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO, .stage = VK_SHADER_STAGE_FRAGMENT_BIT, .module = g_dtx_fs, .pName = "main"}};
    VkPipelineVertexInputStateCreateInfo vi = {VK_STRUCTURE_TYPE_PIPELINE_VERTEX_INPUT_STATE_CREATE_INFO};
    VkPipelineInputAssemblyStateCreateInfo ia = {VK_STRUCTURE_TYPE_PIPELINE_INPUT_ASSEMBLY_STATE_CREATE_INFO, .topology = VK_PRIMITIVE_TOPOLOGY_TRIANGLE_LIST};
    VkPipelineViewportStateCreateInfo vp = {VK_STRUCTURE_TYPE_PIPELINE_VIEWPORT_STATE_CREATE_INFO, .viewportCount = 1, .scissorCount = 1};
    VkPipelineRasterizationStateCreateInfo rs = {VK_STRUCTURE_TYPE_PIPELINE_RASTERIZATION_STATE_CREATE_INFO, .polygonMode = VK_POLYGON_MODE_FILL, .cullMode = VK_CULL_MODE_NONE, .lineWidth = 1};
    VkPipelineMultisampleStateCreateInfo ms = {VK_STRUCTURE_TYPE_PIPELINE_MULTISAMPLE_STATE_CREATE_INFO, .rasterizationSamples = (VkSampleCountFlagBits)samples};
    VkPipelineDepthStencilStateCreateInfo dss = {VK_STRUCTURE_TYPE_PIPELINE_DEPTH_STENCIL_STATE_CREATE_INFO};
    VkPipelineColorBlendAttachmentState ba = {.colorWriteMask = mask};
    VkPipelineColorBlendStateCreateInfo cb = {VK_STRUCTURE_TYPE_PIPELINE_COLOR_BLEND_STATE_CREATE_INFO, .attachmentCount = 1, .pAttachments = &ba};
    VkDynamicState dyn[2] = {VK_DYNAMIC_STATE_VIEWPORT, VK_DYNAMIC_STATE_SCISSOR};
    VkPipelineDynamicStateCreateInfo ds = {VK_STRUCTURE_TYPE_PIPELINE_DYNAMIC_STATE_CREATE_INFO, .dynamicStateCount = 2, .pDynamicStates = dyn};
    VkPipelineRenderingCreateInfo rci = {VK_STRUCTURE_TYPE_PIPELINE_RENDERING_CREATE_INFO, .colorAttachmentCount = 1, .pColorAttachmentFormats = &fmt};
    VkGraphicsPipelineCreateInfo gi = {VK_STRUCTURE_TYPE_GRAPHICS_PIPELINE_CREATE_INFO, .pNext = &rci, .stageCount = 2, .pStages = st, .pVertexInputState = &vi, .pInputAssemblyState = &ia,
        .pViewportState = &vp, .pRasterizationState = &rs, .pMultisampleState = &ms, .pDepthStencilState = &dss, .pColorBlendState = &cb, .pDynamicState = &ds, .layout = g_dtx_lay};
    VkPipeline p = VK_NULL_HANDLE;
    if ((r = vk.vkCreateGraphicsPipelines(V.dev, VK_NULL_HANDLE, 1, &gi, NULL, &p))) { VRED_ONCE("DrawTexture: pipeline (format %d mask %#x): %d", fmt, mask, r); return VK_NULL_HANDLE; }
    g_dtx[g_ndtx++] = (typeof(g_dtx[0])){fmt, samples, mask, p};
    return p;
}
// Only for the targets vka_exec.c's own draw_tex (Asterwake 2.0, which blends) leaves out: a half-size, multisampled or block-compressed-by-the-GPU one
static int dtx_needed(void) {
    for (int i = 0; S.has_rt && i < S.rt.n && i < 8; i++) {
        vka_img *im = S.rt.color[i] && S.d.chmask.mask >> (4 * i) & 0xf ? vka_tex_get(S.rt.color[i], g_cb) : NULL;
        if (im && (im->half || im->samples > 1 || im->block_writer)) return 1;
    }
    return 0;
}
static void draw_tex_plain(const p_draw_tex *c) {
    if (!S.has_rt) return;
    // The handle's IDs are the bound pools' own (hle_nvn.c records them as given on Android), as a bind's: the queue's pools' numbering is added here (vka_bind.c ubo_tex_id)
    const vka_bstate *b = &S.d.b; int tid = (int)(c->h & 0xfffff), sid = (int)((uint32_t)c->h >> 20);
    if (tid) tid += b->tex_base; if (sid) sid += b->samp_base;
    vka_rp_end();   // the pass in progress and the clears waiting for these targets first
    uint32_t tw = 0, th = 0; VkImageLayout sl = VK_IMAGE_LAYOUT_GENERAL;
    // The view first: a texture's first use here is a sample, which is how its storage's content is judged (vka_tex.c storage_mode); dim 1: 2D
    VkImageView sv = tid ? vka_tex_id_view_rec(tid, g_cb, 1, 0, &sl) : VK_NULL_HANDLE;
    vka_img *s = tid ? vka_tex_id_img(tid, g_cb) : NULL;
    if (!s || !vka_tex_id_size(tid, &tw, &th)) { g_stat_skipped++; VRED_ONCE("DrawTexture: handle %#llx (texture ID %d in the host's table) has no texture: not drawn", (unsigned long long)c->h, tid); return; }
    if (s->f.kind || vka_tex_id_class(tid)) { g_stat_skipped++; VRED_ONCE("DrawTexture: source format %#x not drawn (float / unorm only)", s->d.format); return; }
    if (!sv) { g_stat_skipped++; VRED_ONCE("DrawTexture: texture ID %d (format %#x target %d) has no 2D view: not drawn", tid, s->d.format, s->d.target); return; }
    VkSampler sm = sid ? vka_samp_id_rec(sid) : VK_NULL_HANDLE; if (!sm) sm = vka_samp_default();
    if (S.d.color.blend_en) VRED_ONCE("DrawTexture with blending on (targets %#x): drawn without it", (unsigned)S.d.color.blend_en);
    const float dr[4] = {c->d.x0, c->d.y0, c->d.x1, c->d.y1}, sr[4] = {c->s.x0, c->s.y0, c->s.x1, c->s.y1};
    int drawn = 0;
    for (int i = 0; i < S.rt.n && i < 8; i++) {
        const tex_t *t = S.rt.color[i]; const view_t *v = &S.rt.cview[i]; int hv = S.rt.has_cview[i];
        uint32_t mask = S.d.chmask.mask >> (4 * i) & 0xf;
        if (!t || !mask) continue;
        vka_img *im = vka_tex_get(t, g_cb); vka_fmt f;
        if (!im || !vka_fmt_of(hv && v->set_format ? v->format : t->d.format, &f)) continue;
        if (f.kind || im->f.kind || f.bw > 1 || !(im->usage & VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT)) { VRED_ONCE("DrawTexture: target %d (format %#x) not drawn (integer, depth, compressed or not a target)", i, t->d.format); continue; }
        if (im == s) { VRED_ONCE("DrawTexture: target %d is the texture it reads: not drawn", i); continue; }
        uint32_t lv, l0, nl, w, h; rt_range(im, v, hv, &lv, &l0, &nl);
        if (lv >= im->levels || !nl) continue;
        level_size(im, lv, &w, &h);
        VkRect2D rc; scissored(im, lv, &rc);
        vkdt_out o;
        if (!rc.extent.width || !vkdt_plan(dr, sr, (float)tw, (float)th, w, h, im->half ? 0.5f : 1.0f, rc.offset.x, rc.offset.y, (int64_t)rc.offset.x + rc.extent.width,
                                           (int64_t)rc.offset.y + rc.extent.height, &o)) continue;
        VkPipeline p = dtx_pipeline(f.view, im->samples, mask);
        if (!p) { VRED_ONCE("DrawTexture: no pipeline for target format %d (push descriptors: %d): not drawn", f.view, V.push_desc); continue; }
        vka_tex_own(im, g_cb);
        VkImageView dv = vka_view(im, f.view, VK_IMAGE_VIEW_TYPE_2D, VK_IMAGE_ASPECT_COLOR_BIT, lv, 1, l0, 1, NULL);   // (the sRGB view of an sRGB target: encoded, as a draw's)
        if (!dv) continue;
        VkRenderingAttachmentInfo a = {VK_STRUCTURE_TYPE_RENDERING_ATTACHMENT_INFO, .imageView = dv, .imageLayout = VK_IMAGE_LAYOUT_GENERAL, .loadOp = VK_ATTACHMENT_LOAD_OP_LOAD, .storeOp = VK_ATTACHMENT_STORE_OP_STORE};
        VkRenderingInfo ri = {VK_STRUCTURE_TYPE_RENDERING_INFO, .renderArea = {{0, 0}, {w, h}}, .layerCount = 1, .colorAttachmentCount = 1, .pColorAttachments = &a};
        VkDescriptorImageInfo ii = {sm, sv, sl};
        VkWriteDescriptorSet wr = {VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET, .dstBinding = 0, .descriptorCount = 1, .descriptorType = VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER, .pImageInfo = &ii};
        VkViewport vw = {0, 0, (float)w, (float)h, 0, 1}; VkRect2D sc = {{o.x, o.y}, {o.w, o.h}};
        float pc[6] = {o.m[0], o.m[1], o.m[2], o.m[3], o.t[0], o.t[1]};
        vk.vkCmdBeginRendering(g_cb, &ri);
        vk.vkCmdBindPipeline(g_cb, VK_PIPELINE_BIND_POINT_GRAPHICS, p);
        vk.vkCmdPushDescriptorSetKHR(g_cb, VK_PIPELINE_BIND_POINT_GRAPHICS, g_dtx_lay, 0, 1, &wr);
        vk.vkCmdPushConstants(g_cb, g_dtx_lay, VK_SHADER_STAGE_VERTEX_BIT, 0, sizeof pc, pc);
        vk.vkCmdSetViewport(g_cb, 0, 1, &vw); vk.vkCmdSetScissor(g_cb, 0, 1, &sc);
        vk.vkCmdDraw(g_cb, 3, 1, 0, 0);
        vk.vkCmdEndRendering(g_cb);
        im->block_wrote = 1; if (im->block_writer) vka_block_store(g_cb, im, lv, l0, 1, sc);
        vka_img_written(im, VKA_SUP_PART); g_stat_ops++; drawn = 1;
        static _Atomic int n; if (!atomic_exchange(&n, 1))
            VLOG("DrawTexture: first case: texture ID %d serial %llu (%ux%u format %#x%s%s) %g,%g..%g,%g -> target %d serial %llu (%ux%u format %#x%s) %g,%g..%g,%g, %ux%u pixels at %d,%d", tid,
                 (unsigned long long)s->serial, tw, th, s->d.format, s->track ? ", follows the CPU" : "", s->gpu_owned ? ", GPU-written" : "", sr[0], sr[1], sr[2], sr[3], i,
                 (unsigned long long)im->serial, w, h, t->d.format, im->half ? ", half size" : "", dr[0], dr[1], dr[2], dr[3], o.w, o.h, o.x, o.y);
    }
    if (!drawn) return;
    vka_img_read(s);
    vka_dyn_invalidate();   // its pipeline replaced the draws' state
    vka_barrier(g_cb);
}
