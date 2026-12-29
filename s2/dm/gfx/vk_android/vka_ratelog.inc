// DM_VK_RATE_LOG=<n>: what a game's shading rate images hold (coarse_told only says that one is bound). At the first pass of every 30th frame that has one, its texels are copied out,
// and six frames later a line gives the share of the target each palette entry covers and how many pixel shader runs the console saves there. Decides whether drawing by the image is worth it
static void rate_log(const vka_dstate *d, const p_set_rt *rt, int has_rt) {
    enum { MAX = 1 << 16, EVERY = 30, LATER = 6 };
    static struct { VkBuffer b; VkDeviceMemory m; const uint8_t *p; uint64_t frame; uint32_t w, h, tw, th; p_rate_palette pal; int busy, bad; } G; static int lines;
    if (lines >= VKA_ENV("DM_VK_RATE_LOG", 0) || G.bad) return;
    uint64_t f = vka_frame();
    if (G.busy) {
        if (f < G.frame + LATER) return;
        static const uint8_t runs[16] = {[6] = 1, [7] = 1, [8] = 2, [9] = 3, [10] = 3, [11] = 4};   // log2 of the pixels a run covers
        uint32_t n[16] = {0}, w = (G.tw + 15) / 16, h = (G.th + 15) / 16; if (w > G.w) w = G.w; if (h > G.h) h = G.h;
        for (uint32_t y = 0; y < h; y++) for (uint32_t x = 0; x < w; x++) n[G.p[y * G.w + x] & 15]++;
        char b[300]; size_t at = 0; double left = 0, all = (double)w * h; b[0] = 0;
        for (int i = 0; i < 16; i++) if (n[i] && at < sizeof b) {
            unsigned r = G.pal.rate[i >> 3] >> 4 * (i & 7) & 15; left += n[i] / (double)(1u << runs[r]);
            at += (size_t)snprintf(b + at, sizeof b - at, " %d (rate %u) %.1f%%", i, r, 100 * n[i] / all);
        }
        VLOG("shading rate image %ux%u at frame %llu, %ux%u target: the console saves %.1f%% of the pixel shader runs; entries:%s", G.w, G.h, (unsigned long long)G.frame, G.tw, G.th, 100 * (1 - left / all), b);
        lines++; G.busy = 0; return;
    }
    if (!d->shading.tex || !d->shading.image || !d->shading.pal.on || d->shading.mode != 1 || !has_rt || !rt->color[0] || f < G.frame + EVERY) return;
    vka_img *im = vka_tex_get(d->shading.tex, g_cb);
    if (!im || !im->inited || im->samples != 1 || im->f.vk != VK_FORMAT_R8_UINT || (uint64_t)im->w * im->h > MAX) { VRED_ONCE("shading rate image: not one that can be read here (format %d, %ux%u)", im ? im->f.vk : 0, im ? im->w : 0, im ? im->h : 0); return; }
    if (!G.b) {
        VkBufferCreateInfo bi = {VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO, .size = MAX, .usage = VK_BUFFER_USAGE_TRANSFER_DST_BIT}; VkMemoryRequirements mr; void *p; G.bad = 1;
        if (vk.vkCreateBuffer(V.dev, &bi, NULL, &G.b)) return;
        vk.vkGetBufferMemoryRequirements(V.dev, G.b, &mr);
        VkMemoryAllocateInfo ai = {VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO, .allocationSize = mr.size, .memoryTypeIndex = vka_mem_type(mr.memoryTypeBits, VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT, 0)};
        if (ai.memoryTypeIndex == UINT32_MAX || vk.vkAllocateMemory(V.dev, &ai, NULL, &G.m) || vk.vkBindBufferMemory(V.dev, G.b, G.m, 0) || vk.vkMapMemory(V.dev, G.m, 0, VK_WHOLE_SIZE, 0, &p)) return;
        G.p = p; G.bad = 0;
    }
    vka_barrier(g_cb);
    VkBufferImageCopy r = {0, 0, 0, {VK_IMAGE_ASPECT_COLOR_BIT, 0, 0, 1}, {0, 0, 0}, {im->w, im->h, 1}};
    vk.vkCmdCopyImageToBuffer(g_cb, im->img, VK_IMAGE_LAYOUT_GENERAL, G.b, 1, &r);
    VkMemoryBarrier mb = {VK_STRUCTURE_TYPE_MEMORY_BARRIER, .srcAccessMask = VK_ACCESS_TRANSFER_WRITE_BIT, .dstAccessMask = VK_ACCESS_HOST_READ_BIT};
    vk.vkCmdPipelineBarrier(g_cb, VK_PIPELINE_STAGE_TRANSFER_BIT, VK_PIPELINE_STAGE_HOST_BIT, 0, 1, &mb, 0, NULL, 0, NULL);
    G.w = im->w; G.h = im->h; G.tw = (uint32_t)rt->color[0]->d.width; G.th = (uint32_t)rt->color[0]->d.height; G.pal = d->shading.pal; G.frame = f; G.busy = 1;
}
