// 3DECKER-NX: guest Vulkan fixes for what NVIDIA's Switch driver lets pass and the phone's drivers do not, ported from BananaNative dff7c0c5af22
// (dm/gfx/vk_android/vka_guest.c and vka_guest_vin.c, its pull request #728 and related; MIT, copyright seedds, Swap2-Native contributors, EddizEge), where they were
// found on Super Mario 3D All-Stars' Super Mario 64 and Super Mario Sunshine. BananaNative's guest runs on the replay's own device with the Tegra's memory types; here the
// guest has the phone's driver through the Android loader, so the fixes are rebuilt on that: each one acts only where its condition occurs, and a guest Vulkan game
// without it gets the driver's own result as before (the wrappers below add a table lookup, nothing else):
//  - R4G4 images neither driver samples (gx_twin_*): a linear R4G4 image is made as an R4G4B4A4 twin, unpacked from the game's bytes before each submission (DM_VK_GUEST_R4G4);
//  - commands recorded into a command buffer the game has already ended (gx_late_*): they go into a side buffer submitted right after it (DM_VK_GUEST_LATE_CMDS);
//  - query ranges past their pool (gx_qrange): cut to the pool, as NVIDIA's driver ignores the queries outside it;
//  - scaled vertex formats the driver cannot fetch (gx_pso_*): fed as integers and converted in the vertex shader (vka_guest_vin.c; DM_VK_GUEST_SCALED);
//  - transfers recorded inside a render pass (gx_pass_*): the pass is paused around them (vka_guest_pass.h; DM_VK_GUEST_PASS_COPY, a default gate);
//  - and one line in the log for each distinct kind of copy, the first 32 (gx_copy_seen): it changes no command.
// Included once by vka_guest.c, after its loader, last_physical / last_device, px_* and tr_* entries.

// ---------- A small table (BananaNative's gv_map): 64-bit keys (0 is never a key) with a value; under the caller's lock ----------
typedef struct { uint64_t *k, *v; uint32_t cap, n, dead; } gx_map;
static uint64_t gx_hash(uint64_t k) { k ^= k >> 33; k *= 0xff51afd7ed558ccdull; k ^= k >> 33; return k; }
static int gx_map_find(const gx_map *m, uint64_t k) {
    if (!m->cap || !k) return -1;
    for (uint32_t i = (uint32_t)gx_hash(k) & (m->cap - 1);; i = (i + 1) & (m->cap - 1)) {
        if (m->k[i] == k) return (int)i;
        if (!m->k[i]) return -1;
    }
}
static void gx_map_put(gx_map *m, uint64_t k, uint64_t v);
static void gx_map_grow(gx_map *m) {
    gx_map o = *m; m->cap = o.cap ? o.cap * 2 : 256; m->n = m->dead = 0;
    if (o.cap && (o.n - o.dead) * 4 < o.cap) m->cap = o.cap;   // mostly tombstones: rebuilt at the same size
    m->k = calloc(m->cap, 8); m->v = calloc(m->cap, 8);
    if (!m->k || !m->v) { free(m->k); free(m->v); *m = o; return; }
    for (uint32_t i = 0; i < o.cap; i++) if (o.k[i] && o.k[i] != ~0ull) gx_map_put(m, o.k[i], o.v[i]);
    free(o.k); free(o.v);
}
static void gx_map_put(gx_map *m, uint64_t k, uint64_t v) {
    if (!k) return;
    int f = gx_map_find(m, k); if (f >= 0) { m->v[f] = v; return; }
    if ((m->n + 1) * 4 > m->cap * 3) gx_map_grow(m);
    if ((m->n + 1) * 4 > m->cap * 3) return;   // (out of memory)
    for (uint32_t i = (uint32_t)gx_hash(k) & (m->cap - 1);; i = (i + 1) & (m->cap - 1))
        if (!m->k[i]) { m->k[i] = k; m->v[i] = v; m->n++; return; }
}
static void gx_map_del(gx_map *m, uint64_t k) { int f = gx_map_find(m, k); if (f >= 0) { m->k[f] = ~0ull; m->v[f] = 0; m->dead++; } }
static int gx_map_get(pthread_mutex_t *mu, const gx_map *m, uint64_t k, uint64_t *v) {   // 1: found (*v its value)
    pthread_mutex_lock(mu); int f = gx_map_find(m, k); if (f >= 0) *v = m->v[f]; pthread_mutex_unlock(mu); return f >= 0;
}

// ---------- The driver's entry points (the Android loader's exports) ----------
#define GX_REAL(X) X(vkCreateImage) X(vkDestroyImage) X(vkGetImageMemoryRequirements) X(vkGetImageMemoryRequirements2) X(vkBindImageMemory) X(vkBindImageMemory2) \
    X(vkGetImageSubresourceLayout) X(vkCreateImageView) X(vkAllocateMemory) X(vkMapMemory) X(vkUnmapMemory) X(vkFreeMemory) \
    X(vkBeginCommandBuffer) X(vkEndCommandBuffer) X(vkCmdPipelineBarrier) X(vkResetCommandBuffer) \
    X(vkCreateQueryPool) X(vkDestroyQueryPool) X(vkCmdResetQueryPool) X(vkCmdBeginQuery) X(vkCmdEndQuery) X(vkCmdCopyQueryPoolResults) X(vkGetQueryPoolResults) \
    X(vkDestroyShaderModule) \
    X(vkCreateRenderPass) X(vkDestroyRenderPass) X(vkCreateFramebuffer) X(vkDestroyFramebuffer) X(vkDestroyImageView) \
    X(vkCmdBeginRenderPass) X(vkCmdEndRenderPass) X(vkCmdNextSubpass) \
    X(vkCmdCopyImage) X(vkCmdBlitImage) X(vkCmdCopyImageToBuffer) X(vkCmdCopyBufferToImage) X(vkCmdResolveImage)
#define GX_DECL(f) static PFN_##f gxr_##f;
GX_REAL(GX_DECL)
#undef GX_DECL
static PFN_vkResetQueryPool gxr_vkResetQueryPool;   // (Vulkan 1.2: may be missing)
static void gx_load(void) {
#define GX_LOAD(f) gxr_##f = (PFN_##f)dlsym(loader, #f); if (!gxr_##f) die("[RED] guest Vulkan: selected loader lacks " #f);
    GX_REAL(GX_LOAD)
#undef GX_LOAD
    gxr_vkResetQueryPool = (PFN_vkResetQueryPool)dlsym(loader, "vkResetQueryPool");
}
static pthread_mutex_t gx_mu = PTHREAD_MUTEX_INITIALIZER;   // the tables below but the command buffers'

// ---------- Mapped memory: where the game mapped each allocation (the twins read their source through it) ----------
static gx_map gx_mapped;   // device memory → the address the game mapped it at, minus the map offset (its byte 0)
static VkResult gx_vkMapMemory(VkDevice d, VkDeviceMemory m, VkDeviceSize off, VkDeviceSize size, VkMemoryMapFlags f, void **pp) {
    pthread_mutex_lock(&gx_mu);   // (held over the call: gx_twin_sync maps an unmapped source itself under it)
    VkResult r = gxr_vkMapMemory(d, m, off, size, f, pp);
    if (r == VK_SUCCESS && pp && *pp) gx_map_put(&gx_mapped, (uint64_t)m, (uint64_t)(uintptr_t)*pp - off);
    pthread_mutex_unlock(&gx_mu);
    return r;
}
static void gx_vkUnmapMemory(VkDevice d, VkDeviceMemory m) {
    pthread_mutex_lock(&gx_mu); gx_map_del(&gx_mapped, (uint64_t)m); gxr_vkUnmapMemory(d, m); pthread_mutex_unlock(&gx_mu);
}

// ---------- R4G4 images the driver cannot sample: a twin image ----------
// VK_FORMAT_R4G4_UNORM_PACK8 is optional, and Qualcomm's driver on the Adreno 740 has no use of it at all; Super Mario 64 keeps N64 textures in linear R4G4 images the
// CPU writes. Such an image is made as an R4G4B4A4_UNORM_PACK16 twin with memory of its own: the game sees the 1-byte layout it asked for (requirements, subresource
// layout: rows of 64-byte multiples) and binds its memory as the twin's source; before each submission every twin whose source bytes changed since its last unpack is
// unpacked into it (r and g from the high and low nibble; views read b 0 and a 1). Only linear, single-level, single-layer 2D images; any other R4G4 image goes to the
// driver as before. DM_VK_GUEST_R4G4=0 (live: images made from then on): no twins
typedef struct gx_twin { struct gx_twin *next; VkDevice dev; VkImage img; VkDeviceMemory own; uint8_t *dst; VkDeviceSize dpitch, spitch; uint32_t w, h;
                         VkDeviceMemory src; VkDeviceSize soff; uint64_t hash; int unpacked; } gx_twin;
static gx_twin *gx_twins; static _Atomic int gx_twins_any; static pthread_mutex_t gx_twin_mu = PTHREAD_MUTEX_INITIALIZER;
static gx_twin *gx_twin_of(VkImage im) {
    if (!atomic_load_explicit(&gx_twins_any, memory_order_relaxed) || !im) return NULL;
    pthread_mutex_lock(&gx_twin_mu); gx_twin *t = gx_twins; while (t && t->img != im) t = t->next; pthread_mutex_unlock(&gx_twin_mu); return t;
}
static int gx_fmt_sampled(VkPhysicalDevice pd, VkFormat f, int linear) {
    VkFormatProperties p = {0}; px_vkGetPhysicalDeviceFormatProperties(pd, f, &p);
    return ((linear ? p.linearTilingFeatures : p.optimalTilingFeatures) & VK_FORMAT_FEATURE_SAMPLED_IMAGE_BIT) != 0;
}
// 1: R4G4 the driver cannot sample in a linear image, and its twin's format it can (the format queries tell the guest it is there). pd: the physical device the guest
// asks about (a format query may come before its device); NULL: the device's
static int gx_r4g4_twinned(VkPhysicalDevice pd) {
    static int v = -1;
    if (!pd) pd = last_physical;
    if (v < 0 && pd && px_vkGetPhysicalDeviceFormatProperties) v = !gx_fmt_sampled(pd, VK_FORMAT_R4G4_UNORM_PACK8, 1) && gx_fmt_sampled(pd, VK_FORMAT_R4G4B4A4_UNORM_PACK16, 1);
    return v > 0 && VKA_ENV("DM_VK_GUEST_R4G4", 1);
}
static uint32_t gx_host_types(int coherent) {   // the device's host-visible memory types (and host-coherent ones)
    VkPhysicalDeviceMemoryProperties mp = {0}; if (last_physical) px_vkGetPhysicalDeviceMemoryProperties(last_physical, &mp);
    VkMemoryPropertyFlags want = VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | (coherent ? VK_MEMORY_PROPERTY_HOST_COHERENT_BIT : 0);
    uint32_t bits = 0; for (uint32_t i = 0; i < mp.memoryTypeCount && i < 32; i++) if ((mp.memoryTypes[i].propertyFlags & want) == want) bits |= 1u << i;
    return bits;
}
static int gx_needs_twin(const VkImageCreateInfo *ci) {
    if (!ci || ci->format != VK_FORMAT_R4G4_UNORM_PACK8 || !gx_r4g4_twinned(NULL)) return 0;
    if (ci->tiling != VK_IMAGE_TILING_LINEAR || ci->imageType != VK_IMAGE_TYPE_2D || ci->mipLevels != 1 || ci->arrayLayers != 1) {
        VRED_ONCE("guest R4G4 image (the driver samples none) %s, %u levels, %u layers: only linear single-level 2D images get a twin; this one goes to the driver",
                  ci->tiling == VK_IMAGE_TILING_LINEAR ? "linear" : "optimal", ci->mipLevels, ci->arrayLayers);
        return 0;
    }
    return 1;
}
static VkResult gx_twin_make(VkDevice d, const VkImageCreateInfo *ci, VkImage *out) {
    gx_twin *t = calloc(1, sizeof *t); if (!t) return VK_ERROR_OUT_OF_HOST_MEMORY;
    VkImageCreateInfo c = *ci; c.format = VK_FORMAT_R4G4B4A4_UNORM_PACK16; c.flags &= ~VK_IMAGE_CREATE_MUTABLE_FORMAT_BIT; c.pNext = NULL; c.initialLayout = VK_IMAGE_LAYOUT_PREINITIALIZED;
    c.usage &= VK_IMAGE_USAGE_SAMPLED_BIT | VK_IMAGE_USAGE_TRANSFER_SRC_BIT | VK_IMAGE_USAGE_TRANSFER_DST_BIT; if (!c.usage) c.usage = VK_IMAGE_USAGE_SAMPLED_BIT;
    VkResult r = gxr_vkCreateImage(d, &c, NULL, &t->img);
    VkMemoryRequirements mr = {0}; if (r == VK_SUCCESS) gxr_vkGetImageMemoryRequirements(d, t->img, &mr);
    uint32_t type = UINT32_MAX, ok = mr.memoryTypeBits & gx_host_types(1);
    for (uint32_t i = 0; i < 32 && type == UINT32_MAX; i++) if (ok >> i & 1) type = i;
    if (r == VK_SUCCESS && type == UINT32_MAX) r = VK_ERROR_OUT_OF_DEVICE_MEMORY;
    VkMemoryAllocateInfo ai = {.sType = VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO, .allocationSize = mr.size, .memoryTypeIndex = type};
    if (r == VK_SUCCESS) r = gxr_vkAllocateMemory(d, &ai, NULL, &t->own);
    if (r == VK_SUCCESS) r = gxr_vkBindImageMemory(d, t->img, t->own, 0);
    void *p = NULL; if (r == VK_SUCCESS) r = gxr_vkMapMemory(d, t->own, 0, VK_WHOLE_SIZE, 0, &p);
    if (r != VK_SUCCESS) {
        VRED("guest R4G4 twin %ux%u: %d", ci->extent.width, ci->extent.height, r);
        if (t->img) gxr_vkDestroyImage(d, t->img, NULL);
        if (t->own) gxr_vkFreeMemory(d, t->own, NULL);
        free(t); return r;
    }
    VkImageSubresource sub = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 0}; VkSubresourceLayout lay = {0}; gxr_vkGetImageSubresourceLayout(d, t->img, &sub, &lay);
    t->dev = d; t->dst = (uint8_t *)p + lay.offset; t->dpitch = lay.rowPitch; t->w = ci->extent.width; t->h = ci->extent.height;
    t->spitch = (t->w + 63) & ~(VkDeviceSize)63;   // the game's 1-byte rows (what vkGetImageSubresourceLayout tells it)
    pthread_mutex_lock(&gx_twin_mu); t->next = gx_twins; gx_twins = t; atomic_store(&gx_twins_any, 1); pthread_mutex_unlock(&gx_twin_mu);
    static _Atomic int told; if (atomic_fetch_add(&told, 1) < 3) VLOG("guest R4G4 image %ux%u (the driver samples none): an R4G4B4A4 twin, unpacked from the game's bytes before each submission that follows a change", t->w, t->h);
    *out = t->img; return VK_SUCCESS;
}
static void gx_twin_sync(void) {   // before a submission (the twins' images are read by the GPU only after it)
    if (!atomic_load_explicit(&gx_twins_any, memory_order_relaxed)) return;
    pthread_mutex_lock(&gx_twin_mu);
    for (gx_twin *t = gx_twins; t; t = t->next) {
        if (!t->src) continue;
        pthread_mutex_lock(&gx_mu);
        int k = gx_map_find(&gx_mapped, (uint64_t)t->src); const uint8_t *s = NULL; void *own = NULL;
        if (k >= 0) s = (const uint8_t *)(uintptr_t)gx_mapped.v[k] + t->soff;
        else if (gxr_vkMapMemory(t->dev, t->src, t->soff, t->spitch * t->h, 0, &own) == VK_SUCCESS) s = own;   // (not mapped by the game now: read under gx_mu)
        if (s) {
            uint64_t h = 1469598103934665603ull;
            for (uint32_t y = 0; y < t->h; y++) for (uint32_t x = 0; x < t->w; x++) h = (h ^ s[y * t->spitch + x]) * 1099511628211ull;
            if (!t->unpacked || h != t->hash) {
                for (uint32_t y = 0; y < t->h; y++) {
                    const uint8_t *sr = s + y * t->spitch; uint16_t *dr = (uint16_t *)(t->dst + y * t->dpitch);
                    for (uint32_t x = 0; x < t->w; x++) dr[x] = (uint16_t)((sr[x] & 0xf0) << 8 | (sr[x] & 0x0f) << 8 | 0x000f);   // R4G4: r bits 7-4, g 3-0 → R4G4B4A4: r 15-12, g 11-8, a 3-0
                }
                t->hash = h; t->unpacked = 1;
            }
        }
        if (own) gxr_vkUnmapMemory(t->dev, t->src);
        pthread_mutex_unlock(&gx_mu);
    }
    pthread_mutex_unlock(&gx_twin_mu);
}
static void gx_img_made(VkImage im, const VkImageCreateInfo *ci); static void gx_img_gone(VkImage im);   // (the copies' log line, below)
static VkResult gx_vkCreateImage(VkDevice d, const VkImageCreateInfo *ci, const VkAllocationCallbacks *a, VkImage *out) {
    (void)a; VkResult r = gx_needs_twin(ci) ? gx_twin_make(d, ci, out) : gxr_vkCreateImage(d, ci, NULL, out);
    if (r == VK_SUCCESS) gx_img_made(*out, ci);
    return r;
}
static void gx_vkDestroyImage(VkDevice d, VkImage im, const VkAllocationCallbacks *a) {
    (void)a; gx_twin *tw = NULL;
    if (im && atomic_load_explicit(&gx_twins_any, memory_order_relaxed)) {
        pthread_mutex_lock(&gx_twin_mu); gx_twin **pp = &gx_twins; while (*pp && (*pp)->img != im) pp = &(*pp)->next; tw = *pp; if (tw) *pp = tw->next; pthread_mutex_unlock(&gx_twin_mu);
    }
    gx_img_gone(im);
    gxr_vkDestroyImage(d, im, NULL);
    if (tw) { gxr_vkFreeMemory(d, tw->own, NULL); free(tw); }
}
static void gx_vkFreeMemory(VkDevice d, VkDeviceMemory m, const VkAllocationCallbacks *a) {
    (void)a; if (!m) { gxr_vkFreeMemory(d, m, NULL); return; }
    pthread_mutex_lock(&gx_mu); gx_map_del(&gx_mapped, (uint64_t)m); pthread_mutex_unlock(&gx_mu);
    if (atomic_load_explicit(&gx_twins_any, memory_order_relaxed)) { pthread_mutex_lock(&gx_twin_mu); for (gx_twin *t = gx_twins; t; t = t->next) if (t->src == m) t->src = VK_NULL_HANDLE; pthread_mutex_unlock(&gx_twin_mu); }
    gxr_vkFreeMemory(d, m, NULL);
}
static int gx_twin_req(VkImage im, VkMemoryRequirements *m) {   // a twin's source: the game's 1-byte rows in host-visible memory
    gx_twin *t = gx_twin_of(im); if (!t) return 0;
    m->size = t->spitch * t->h; m->alignment = 256; m->memoryTypeBits = gx_host_types(0); return 1;
}
static void gx_no_dedicated(void *pn) {   // a twin's source never needs a dedicated allocation
    for (VkBaseOutStructure *s = pn; s; s = s->pNext)
        if (s->sType == VK_STRUCTURE_TYPE_MEMORY_DEDICATED_REQUIREMENTS) { VkMemoryDedicatedRequirements *q = (void *)s; q->prefersDedicatedAllocation = q->requiresDedicatedAllocation = VK_FALSE; }
}
static void gx_vkGetImageMemoryRequirements(VkDevice d, VkImage im, VkMemoryRequirements *m) {
    if (!gx_twin_req(im, m)) gxr_vkGetImageMemoryRequirements(d, im, m);
}
static void gx_vkGetImageMemoryRequirements2(VkDevice d, const VkImageMemoryRequirementsInfo2 *i, VkMemoryRequirements2 *m) {
    if (i && m && gx_twin_req(i->image, &m->memoryRequirements)) { gx_no_dedicated(m->pNext); return; }
    gxr_vkGetImageMemoryRequirements2(d, i, m);
}
static VkResult gx_vkBindImageMemory(VkDevice d, VkImage im, VkDeviceMemory m, VkDeviceSize off) {
    gx_twin *t = gx_twin_of(im);
    if (t) { pthread_mutex_lock(&gx_twin_mu); t->src = m; t->soff = off; t->unpacked = 0; pthread_mutex_unlock(&gx_twin_mu); return VK_SUCCESS; }
    return gxr_vkBindImageMemory(d, im, m, off);
}
static VkResult gx_vkBindImageMemory2(VkDevice d, uint32_t n, const VkBindImageMemoryInfo *bi) {
    if (!atomic_load_explicit(&gx_twins_any, memory_order_relaxed)) return gxr_vkBindImageMemory2(d, n, bi);
    VkBindImageMemoryInfo keep[32]; uint32_t nk = 0; VkResult r = VK_SUCCESS;
    for (uint32_t i = 0; i < n; i++) {
        gx_twin *t = gx_twin_of(bi[i].image);
        if (t) { pthread_mutex_lock(&gx_twin_mu); t->src = bi[i].memory; t->soff = bi[i].memoryOffset; t->unpacked = 0; pthread_mutex_unlock(&gx_twin_mu); continue; }
        keep[nk++] = bi[i];
        if (nk == 32) { r = gxr_vkBindImageMemory2(d, nk, keep); nk = 0; if (r != VK_SUCCESS) return r; }
    }
    return nk ? gxr_vkBindImageMemory2(d, nk, keep) : r;
}
static void gx_vkGetImageSubresourceLayout(VkDevice d, VkImage im, const VkImageSubresource *s, VkSubresourceLayout *l) {
    gx_twin *t = gx_twin_of(im);
    if (t) { l->offset = 0; l->rowPitch = t->spitch; l->size = t->spitch * t->h; l->arrayPitch = l->depthPitch = l->size; return; }
    gxr_vkGetImageSubresourceLayout(d, im, s, l);
}
static VkComponentSwizzle gx_swz(VkComponentSwizzle s, VkComponentSwizzle self, const VkComponentSwizzle base[4]) {   // a view swizzle composed over the twin's (r, g, 0, 1)
    if (s == VK_COMPONENT_SWIZZLE_IDENTITY) s = self;
    return s >= VK_COMPONENT_SWIZZLE_R && s <= VK_COMPONENT_SWIZZLE_A ? base[s - VK_COMPONENT_SWIZZLE_R] : s;
}
static void gx_view_made(VkImageView v, const VkImageViewCreateInfo *ci);   // (gx_pass_*, below)
static VkResult gx_vkCreateImageView1(VkDevice d, const VkImageViewCreateInfo *ci, VkImageView *out);
static VkResult gx_vkCreateImageView(VkDevice d, const VkImageViewCreateInfo *ci, const VkAllocationCallbacks *a, VkImageView *out) {
    (void)a;
    VkResult r = gx_vkCreateImageView1(d, ci, out);
    if (r == VK_SUCCESS && out) gx_view_made(*out, ci);
    return r;
}
static VkResult gx_vkCreateImageView1(VkDevice d, const VkImageViewCreateInfo *ci, VkImageView *out) {
    if (ci && ci->format == VK_FORMAT_R4G4_UNORM_PACK8 && gx_twin_of(ci->image)) {
        static const VkComponentSwizzle base[4] = {VK_COMPONENT_SWIZZLE_R, VK_COMPONENT_SWIZZLE_G, VK_COMPONENT_SWIZZLE_ZERO, VK_COMPONENT_SWIZZLE_ONE};
        VkImageViewCreateInfo c = *ci; c.format = VK_FORMAT_R4G4B4A4_UNORM_PACK16;
        c.components.r = gx_swz(ci->components.r, VK_COMPONENT_SWIZZLE_R, base); c.components.g = gx_swz(ci->components.g, VK_COMPONENT_SWIZZLE_G, base);
        c.components.b = gx_swz(ci->components.b, VK_COMPONENT_SWIZZLE_B, base); c.components.a = gx_swz(ci->components.a, VK_COMPONENT_SWIZZLE_A, base);
        return gxr_vkCreateImageView(d, &c, NULL, out);
    }
    return gxr_vkCreateImageView(d, ci, NULL, out);
}
// The format queries (direct imports, vkGetPhysicalDeviceFormatProperties[2] and ImageFormatProperties): R4G4 in a linear image is told as sampled where it gets a twin
static void gx_fmt_props(VkPhysicalDevice pd, VkFormat f, VkFormatProperties *p) {
    if (f != VK_FORMAT_R4G4_UNORM_PACK8 || !p || !pd || !gx_r4g4_twinned(pd)) return;
    VkFormatProperties q = {0}; px_vkGetPhysicalDeviceFormatProperties(pd, VK_FORMAT_R4G4B4A4_UNORM_PACK16, &q);
    p->linearTilingFeatures |= q.linearTilingFeatures & (VK_FORMAT_FEATURE_SAMPLED_IMAGE_BIT | VK_FORMAT_FEATURE_SAMPLED_IMAGE_FILTER_LINEAR_BIT);
}

// ---------- Commands recorded into an ended command buffer ----------
// Super Mario 64 records a layout barrier for a texture the CPU just wrote (PREINITIALIZED -> SHADER_READ_ONLY) into a command buffer it has already ended. NVIDIA's
// driver appends it (Turnip lets it pass too); Qualcomm's dereferenced null (SIGSEGV in its vkCmdPipelineBarrier at boot, BananaNative). Vulkan cannot append to an
// ended buffer: such a barrier goes into a side buffer of the host's (a pool of the command buffer's queue family), submitted right after that buffer the next time
// it goes to a queue (vkQueueSubmit), and reset when the game begins its buffer again. DM_VK_GUEST_LATE_CMDS=0 (live): the barrier goes to the driver as before
typedef struct gx_rp gx_rp; typedef struct gx_fb gx_fb;
typedef struct { uint32_t family; int rec, begun, late_open, late_ready; VkCommandBuffer late;
                 // gx_pass_*: in a render pass (in_pass), the one the layer can pause (rp, fb, their begin), occlusion queries begun in it and not ended
                 int in_pass, queries; const gx_rp *rp; const gx_fb *fb; VkFramebuffer fbh; VkRect2D area; VkSubpassContents contents;
                 int sec, cont; } gx_cb;   // a secondary command buffer; begun to go on with another's render pass (gx_copy_seen)
static _Atomic uint32_t gx_cb_gen;   // bumped when a gx_cb is freed or reset by an allocation: gx_cb_of's per-thread answer is then looked up again
static gx_map gx_cbs, gx_pools;   // command buffer → its gx_cb; command pool → its queue family + 1
static pthread_mutex_t gx_cb_mu = PTHREAD_MUTEX_INITIALIZER;   // gx_cbs, gx_pools and every gx_cb
static pthread_mutex_t gx_late_mu = PTHREAD_MUTEX_INITIALIZER;   // recording into or submitting a side buffer (after gx_cb_mu when both)
static VkCommandPool gx_late_pool[QFAM_MAX]; static VkDevice gx_late_dev; static _Atomic int gx_late_any;
static void gx_pool_made(VkCommandPool p, uint32_t family) { pthread_mutex_lock(&gx_cb_mu); gx_map_put(&gx_pools, (uint64_t)p, (uint64_t)family + 1); pthread_mutex_unlock(&gx_cb_mu); }
static void gx_pool_gone(VkCommandPool p) { pthread_mutex_lock(&gx_cb_mu); gx_map_del(&gx_pools, (uint64_t)p); pthread_mutex_unlock(&gx_cb_mu); }
static void gx_late_free(gx_cb *s) {   // under gx_cb_mu; the game freed (or reuses the handle of) the buffer, which waited for its own submission, and so for the side buffer's
    if (!s->late) return;
    pthread_mutex_lock(&gx_late_mu);
    if (s->late_open) gxr_vkEndCommandBuffer(s->late);
    if (s->family < QFAM_MAX && gx_late_pool[s->family]) tr_free_cbs(gx_late_dev, gx_late_pool[s->family], 1, &s->late);
    pthread_mutex_unlock(&gx_late_mu);
    s->late = VK_NULL_HANDLE; s->late_open = s->late_ready = 0;
}
static void gx_cbs_made(VkCommandPool p, int sec, uint32_t n, const VkCommandBuffer *cbs) {
    pthread_mutex_lock(&gx_cb_mu);
    int k = gx_map_find(&gx_pools, (uint64_t)p); uint32_t fam = k >= 0 ? (uint32_t)gx_pools.v[k] - 1 : UINT32_MAX;
    for (uint32_t i = 0; i < n; i++) {
        if (!cbs[i]) continue;
        int j = gx_map_find(&gx_cbs, (uint64_t)(uintptr_t)cbs[i]); gx_cb *s = j >= 0 ? (gx_cb *)(uintptr_t)gx_cbs.v[j] : NULL;
        if (s) { gx_late_free(s); atomic_fetch_add(&gx_cb_gen, 1); } else if (!(s = malloc(sizeof *s))) continue;
        *s = (gx_cb){.family = fam, .sec = sec};
        gx_map_put(&gx_cbs, (uint64_t)(uintptr_t)cbs[i], (uint64_t)(uintptr_t)s);
    }
    pthread_mutex_unlock(&gx_cb_mu);
}
static void gx_cbs_freed(uint32_t n, const VkCommandBuffer *cbs) {
    pthread_mutex_lock(&gx_cb_mu);
    for (uint32_t i = 0; i < n; i++) {
        int j = cbs[i] ? gx_map_find(&gx_cbs, (uint64_t)(uintptr_t)cbs[i]) : -1; if (j < 0) continue;
        gx_cb *s = (gx_cb *)(uintptr_t)gx_cbs.v[j]; gx_late_free(s); free(s); gx_map_del(&gx_cbs, (uint64_t)(uintptr_t)cbs[i]); atomic_fetch_add(&gx_cb_gen, 1);
    }
    pthread_mutex_unlock(&gx_cb_mu);
}
static VkCommandBuffer gx_late_open(VkDevice d, gx_cb *s) {   // under gx_cb_mu and gx_late_mu
    if (s->family >= QFAM_MAX || !d) return VK_NULL_HANDLE;
    if (!gx_late_pool[s->family]) {
        VkCommandPoolCreateInfo pi = {.sType = VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO, .flags = VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT, .queueFamilyIndex = s->family};
        if (tr_create_pool(d, &pi, NULL, &gx_late_pool[s->family]) != VK_SUCCESS) { gx_late_pool[s->family] = VK_NULL_HANDLE; return VK_NULL_HANDLE; }
        gx_late_dev = d;
    }
    if (!s->late) {
        VkCommandBufferAllocateInfo ai = {.sType = VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO, .commandPool = gx_late_pool[s->family], .level = VK_COMMAND_BUFFER_LEVEL_PRIMARY, .commandBufferCount = 1};
        if (tr_alloc_cbs(d, &ai, &s->late) != VK_SUCCESS) { s->late = VK_NULL_HANDLE; return VK_NULL_HANDLE; }
    }
    if (!s->late_open) {
        VkCommandBufferBeginInfo bi = {.sType = VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO, .flags = VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT};
        if (s->late_ready) gxr_vkResetCommandBuffer(s->late, 0);
        s->late_ready = 0;
        if (gxr_vkBeginCommandBuffer(s->late, &bi) != VK_SUCCESS) return VK_NULL_HANDLE;
        s->late_open = 1;
    }
    return s->late;
}
static VkResult gx_vkBeginCommandBuffer(VkCommandBuffer cb, const VkCommandBufferBeginInfo *bi) {
    pthread_mutex_lock(&gx_cb_mu);
    int j = gx_map_find(&gx_cbs, (uint64_t)(uintptr_t)cb); gx_cb *s = j >= 0 ? (gx_cb *)(uintptr_t)gx_cbs.v[j] : NULL;
    if (s) {
        s->rec = 1; s->begun = 1;
        s->cont = bi && (bi->flags & VK_COMMAND_BUFFER_USAGE_RENDER_PASS_CONTINUE_BIT) != 0;
        s->in_pass = s->queries = 0; s->rp = NULL; s->fb = NULL;
        if (s->late && (s->late_open || s->late_ready)) {
            pthread_mutex_lock(&gx_late_mu);
            if (s->late_open) gxr_vkEndCommandBuffer(s->late);
            gxr_vkResetCommandBuffer(s->late, 0); s->late_open = s->late_ready = 0;
            pthread_mutex_unlock(&gx_late_mu);
        }
    }
    pthread_mutex_unlock(&gx_cb_mu);
    return gxr_vkBeginCommandBuffer(cb, bi);
}
static VkResult gx_vkEndCommandBuffer(VkCommandBuffer cb) {
    pthread_mutex_lock(&gx_cb_mu);
    int j = gx_map_find(&gx_cbs, (uint64_t)(uintptr_t)cb); if (j >= 0) ((gx_cb *)(uintptr_t)gx_cbs.v[j])->rec = 0;
    pthread_mutex_unlock(&gx_cb_mu);
    return gxr_vkEndCommandBuffer(cb);
}
static void gx_vkCmdPipelineBarrier(VkCommandBuffer cb, VkPipelineStageFlags ss, VkPipelineStageFlags ds, VkDependencyFlags df, uint32_t nm, const VkMemoryBarrier *mb,
                                    uint32_t nb, const VkBufferMemoryBarrier *bb, uint32_t ni, const VkImageMemoryBarrier *ib) {
    if (VKA_ENV("DM_VK_GUEST_LATE_CMDS", 1)) {
        pthread_mutex_lock(&gx_cb_mu);
        int j = gx_map_find(&gx_cbs, (uint64_t)(uintptr_t)cb); gx_cb *s = j >= 0 ? (gx_cb *)(uintptr_t)gx_cbs.v[j] : NULL;
        if (s && !s->rec && s->begun) {
            VRED_ONCE("guest records commands into a command buffer it has ended (vkCmdPipelineBarrier): they run right after it, from a buffer of the host's");
            pthread_mutex_lock(&gx_late_mu);
            VkCommandBuffer l = gx_late_open(last_device, s);
            if (l) { gxr_vkCmdPipelineBarrier(l, ss, ds, df, nm, mb, nb, bb, ni, ib); atomic_store(&gx_late_any, 1); }
            pthread_mutex_unlock(&gx_late_mu);
            uint32_t fam = s->family;
            pthread_mutex_unlock(&gx_cb_mu);
            if (l) return;
            VRED_ONCE("guest vkCmdPipelineBarrier after vkEndCommandBuffer: no side buffer (queue family %u): the barrier goes to the driver as the game recorded it", fam);
            gxr_vkCmdPipelineBarrier(cb, ss, ds, df, nm, mb, nb, bb, ni, ib);
            return;
        }
        pthread_mutex_unlock(&gx_cb_mu);
    }
    gxr_vkCmdPipelineBarrier(cb, ss, ds, df, nm, mb, nb, bb, ni, ib);
}
// A submission with the side buffers of its command buffers right after each (*sv, *cbv: the copies, freed by the caller); 0 = none to add
static int gx_late_splice(uint32_t n, const VkSubmitInfo *si, VkSubmitInfo **sv, VkCommandBuffer **cbv) {
    if (!atomic_load_explicit(&gx_late_any, memory_order_relaxed) || !si) return 0;
    pthread_mutex_lock(&gx_cb_mu);
    uint32_t total = 0, add = 0;
    for (uint32_t i = 0; i < n; i++) for (uint32_t k = 0; k < si[i].commandBufferCount; k++) {
        total++; int j = gx_map_find(&gx_cbs, (uint64_t)(uintptr_t)si[i].pCommandBuffers[k]);
        if (j >= 0 && ((gx_cb *)(uintptr_t)gx_cbs.v[j])->late_open) add++;
    }
    VkSubmitInfo *c = add ? malloc(n * sizeof *c) : NULL; VkCommandBuffer *b = add ? malloc((total + add) * sizeof *b) : NULL;
    if (!c || !b) { pthread_mutex_unlock(&gx_cb_mu); free(c); free(b); return 0; }
    uint32_t o = 0;
    pthread_mutex_lock(&gx_late_mu);
    for (uint32_t i = 0; i < n; i++) {
        c[i] = si[i]; c[i].pCommandBuffers = b + o;
        for (uint32_t k = 0; k < si[i].commandBufferCount; k++) {
            b[o++] = si[i].pCommandBuffers[k];
            int j = gx_map_find(&gx_cbs, (uint64_t)(uintptr_t)si[i].pCommandBuffers[k]); gx_cb *s = j >= 0 ? (gx_cb *)(uintptr_t)gx_cbs.v[j] : NULL;
            // (once: a later submission of the same buffer without a new begin does not take it again)
            if (s && s->late_open) { gxr_vkEndCommandBuffer(s->late); s->late_open = 0; s->late_ready = 1; b[o++] = s->late; }
        }
        c[i].commandBufferCount = (uint32_t)(b + o - c[i].pCommandBuffers);
    }
    pthread_mutex_unlock(&gx_late_mu);
    pthread_mutex_unlock(&gx_cb_mu);
    *sv = c; *cbv = b; return 1;
}

// ---------- Transfers recorded inside a render pass ----------
// Super Mario Galaxy copies from its EFB with vkCmdCopyImage between vkCmdBeginRenderPass and vkCmdEndRenderPass; NVIDIA's driver runs it where it stands, a phone's
// tiling driver does not (vka_guest_pass.h: Turnip runs it ahead of the pass's draws, so it copies what the image held before the pass). Each single-subpass render
// pass the game makes gets two variants (one that stores every attachment, one that loads them), and each framebuffer the images of its views. A pass begun inline
// with a framebuffer of known views is begun with the storing variant; a vkCmdCopyImage, vkCmdBlitImage, vkCmdResolveImage, vkCmdCopyImageToBuffer or
// vkCmdCopyBufferToImage recorded in it then ends the pass, moves the attachments it touches to a transfer layout, runs the command, moves them back and begins the
// loading variant over the same framebuffer and area. The bound pipeline, descriptor sets and dynamic state are the command buffer's and stay. Not paused: a pass with
// more subpasses or an extension structure, an imageless framebuffer, a pass begun for secondary command buffers or with an extension structure, and a pass with an
// occlusion query open in it (a query must end in the subpass that began it); those transfers go to the driver as recorded.
// DM_VK_GUEST_PASS_COPY=0 (live: render passes, framebuffers and views made from then on): no variants, every transfer goes to the driver as recorded. A default
// gate (epoch 5): a game whose baseline is below 5 keeps 0
#include "vka_guest_pass.h"
struct gx_rp { VkRenderPass store, resume; int store_own; uint32_t n; VkImageLayout final[GXP_MAX_ATT]; VkImageAspectFlags aspect[GXP_MAX_ATT]; };
struct gx_fb { uint32_t n; VkImage img[GXP_MAX_ATT]; VkImageSubresourceRange rng[GXP_MAX_ATT]; };
typedef struct { VkImage img; VkImageSubresourceRange rng; } gx_view;
static gx_map gx_rps, gx_fbs, gx_views;   // (under gx_mu) render pass → gx_rp, framebuffer → gx_fb, view → gx_view (malloc'd)
static _Atomic int gx_pass_any;   // a render pass got its variants: the command wrappers look at their command buffer
static int gx_pass_on(void) { return VKA_ENV("DM_VK_GUEST_PASS_COPY", 1); }
static gx_cb *gx_cb_of(VkCommandBuffer cb) {   // the command buffer's state; a thread records into one buffer at a time, so its last answer is kept
    static __thread VkCommandBuffer tl_cb; static __thread gx_cb *tl_s; static __thread uint32_t tl_gen;
    uint32_t g = atomic_load_explicit(&gx_cb_gen, memory_order_acquire);
    if (cb == tl_cb && g == tl_gen) return tl_s;
    pthread_mutex_lock(&gx_cb_mu); int j = gx_map_find(&gx_cbs, (uint64_t)(uintptr_t)cb); gx_cb *s = j >= 0 ? (gx_cb *)(uintptr_t)gx_cbs.v[j] : NULL; pthread_mutex_unlock(&gx_cb_mu);
    tl_cb = cb; tl_s = s; tl_gen = g; return s;
}
static void gx_view_made(VkImageView v, const VkImageViewCreateInfo *ci) {
    if (!v || !ci || !gx_pass_on()) return;
    gx_view *w = malloc(sizeof *w); if (!w) return;
    w->img = ci->image; w->rng = ci->subresourceRange;
    pthread_mutex_lock(&gx_mu); int k = gx_map_find(&gx_views, (uint64_t)v); if (k >= 0) free((void *)(uintptr_t)gx_views.v[k]); gx_map_put(&gx_views, (uint64_t)v, (uint64_t)(uintptr_t)w); pthread_mutex_unlock(&gx_mu);
}
static void *gx_take(gx_map *m, uint64_t k) {   // under gx_mu: the value, removed
    int f = gx_map_find(m, k); if (f < 0) return NULL;
    void *v = (void *)(uintptr_t)m->v[f]; gx_map_del(m, k); return v;
}
static void gx_vkDestroyImageView(VkDevice d, VkImageView v, const VkAllocationCallbacks *a) {
    (void)a; if (v) { pthread_mutex_lock(&gx_mu); free(gx_take(&gx_views, (uint64_t)v)); pthread_mutex_unlock(&gx_mu); }
    gxr_vkDestroyImageView(d, v, NULL);
}
static VkResult gx_vkCreateRenderPass(VkDevice d, const VkRenderPassCreateInfo *ci, const VkAllocationCallbacks *a, VkRenderPass *out) {
    (void)a; VkResult r = gxr_vkCreateRenderPass(d, ci, NULL, out);
    VkAttachmentDescription st[GXP_MAX_ATT], re[GXP_MAX_ATT]; int same = 0;
    if (r != VK_SUCCESS || !gx_pass_on() || !gxp_variants(ci, st, re, &same)) return r;
    gx_rp *p = calloc(1, sizeof *p); if (!p) return r;
    VkRenderPassCreateInfo c = *ci; VkResult rs = VK_SUCCESS, rr;
    if (same) p->store = *out; else { c.pAttachments = st; rs = gxr_vkCreateRenderPass(d, &c, NULL, &p->store); p->store_own = rs == VK_SUCCESS; }
    c.pAttachments = re; rr = gxr_vkCreateRenderPass(d, &c, NULL, &p->resume);
    if (rs != VK_SUCCESS || rr != VK_SUCCESS) {
        VRED_ONCE("guest render pass variants (store %d, load %d): transfers inside this pass go to the driver as recorded", rs, rr);
        if (p->store_own) gxr_vkDestroyRenderPass(d, p->store, NULL);
        if (rr == VK_SUCCESS) gxr_vkDestroyRenderPass(d, p->resume, NULL);
        free(p); return r;
    }
    p->n = ci->attachmentCount;
    for (uint32_t i = 0; i < p->n; i++) { p->final[i] = ci->pAttachments[i].finalLayout; p->aspect[i] = gxp_aspect(ci->pAttachments[i].format); }
    pthread_mutex_lock(&gx_mu); gx_rp *old = gx_take(&gx_rps, (uint64_t)*out); gx_map_put(&gx_rps, (uint64_t)*out, (uint64_t)(uintptr_t)p); pthread_mutex_unlock(&gx_mu);
    if (old) { if (old->store_own) gxr_vkDestroyRenderPass(d, old->store, NULL); gxr_vkDestroyRenderPass(d, old->resume, NULL); free(old); }   // (a handle the driver gave again)
    atomic_store(&gx_pass_any, 1);
    return r;
}
static void gx_vkDestroyRenderPass(VkDevice d, VkRenderPass rp, const VkAllocationCallbacks *a) {
    (void)a; gx_rp *p = NULL;
    if (rp) { pthread_mutex_lock(&gx_mu); p = gx_take(&gx_rps, (uint64_t)rp); pthread_mutex_unlock(&gx_mu); }
    if (p) { if (p->store_own) gxr_vkDestroyRenderPass(d, p->store, NULL); gxr_vkDestroyRenderPass(d, p->resume, NULL); free(p); }
    gxr_vkDestroyRenderPass(d, rp, NULL);
}
static VkResult gx_vkCreateFramebuffer(VkDevice d, const VkFramebufferCreateInfo *ci, const VkAllocationCallbacks *a, VkFramebuffer *out) {
    (void)a; VkResult r = gxr_vkCreateFramebuffer(d, ci, NULL, out);
    if (r != VK_SUCCESS || !atomic_load(&gx_pass_any) || !ci || (ci->flags & VK_FRAMEBUFFER_CREATE_IMAGELESS_BIT) || !ci->attachmentCount || ci->attachmentCount > GXP_MAX_ATT || !ci->pAttachments) return r;
    gx_fb *f = calloc(1, sizeof *f); if (!f) return r;
    f->n = ci->attachmentCount;
    pthread_mutex_lock(&gx_mu);
    for (uint32_t i = 0; i < f->n && f; i++) {
        int k = gx_map_find(&gx_views, (uint64_t)ci->pAttachments[i]);
        if (k < 0) { free(f); f = NULL; break; }   // a view made before the switch was on
        const gx_view *w = (const gx_view *)(uintptr_t)gx_views.v[k]; f->img[i] = w->img; f->rng[i] = w->rng;
    }
    if (f) { free(gx_take(&gx_fbs, (uint64_t)*out)); gx_map_put(&gx_fbs, (uint64_t)*out, (uint64_t)(uintptr_t)f); }
    pthread_mutex_unlock(&gx_mu);
    return r;
}
static void gx_vkDestroyFramebuffer(VkDevice d, VkFramebuffer fb, const VkAllocationCallbacks *a) {
    (void)a; if (fb) { pthread_mutex_lock(&gx_mu); free(gx_take(&gx_fbs, (uint64_t)fb)); pthread_mutex_unlock(&gx_mu); }
    gxr_vkDestroyFramebuffer(d, fb, NULL);
}
static void gx_vkCmdBeginRenderPass(VkCommandBuffer cb, const VkRenderPassBeginInfo *bi, VkSubpassContents contents) {
    gx_cb *s = atomic_load_explicit(&gx_pass_any, memory_order_relaxed) ? gx_cb_of(cb) : NULL;
    if (s) {
        s->in_pass = 1; s->queries = 0; s->rp = NULL; s->fb = NULL;
        if (bi && !bi->pNext && contents == VK_SUBPASS_CONTENTS_INLINE) {
            const gx_rp *p = NULL; const gx_fb *f = NULL;
            pthread_mutex_lock(&gx_mu);
            int k = gx_map_find(&gx_rps, (uint64_t)bi->renderPass); if (k >= 0) p = (const gx_rp *)(uintptr_t)gx_rps.v[k];
            k = gx_map_find(&gx_fbs, (uint64_t)bi->framebuffer); if (k >= 0) f = (const gx_fb *)(uintptr_t)gx_fbs.v[k];
            pthread_mutex_unlock(&gx_mu);
            if (p && f && p->n == f->n) {
                s->rp = p; s->fb = f; s->fbh = bi->framebuffer; s->area = bi->renderArea; s->contents = contents;
                VkRenderPassBeginInfo b = *bi; b.renderPass = p->store;
                gxr_vkCmdBeginRenderPass(cb, &b, contents);
                return;
            }
        }
    }
    gxr_vkCmdBeginRenderPass(cb, bi, contents);
}
static void gx_vkCmdNextSubpass(VkCommandBuffer cb, VkSubpassContents contents) {
    gx_cb *s = atomic_load_explicit(&gx_pass_any, memory_order_relaxed) ? gx_cb_of(cb) : NULL;
    if (s) s->rp = NULL;   // (a pass the layer pauses has one subpass: not paused from here on)
    gxr_vkCmdNextSubpass(cb, contents);
}
static void gx_vkCmdEndRenderPass(VkCommandBuffer cb) {
    gx_cb *s = atomic_load_explicit(&gx_pass_any, memory_order_relaxed) ? gx_cb_of(cb) : NULL;
    if (s) { s->in_pass = s->queries = 0; s->rp = NULL; s->fb = NULL; }
    gxr_vkCmdEndRenderPass(cb);
}
typedef struct { uint32_t n; VkImageMemoryBarrier b[2 * GXP_MAX_ATT]; } gx_pause;
static const VkAccessFlags GX_ATT_ACCESS = VK_ACCESS_COLOR_ATTACHMENT_READ_BIT | VK_ACCESS_COLOR_ATTACHMENT_WRITE_BIT | VK_ACCESS_DEPTH_STENCIL_ATTACHMENT_READ_BIT |
                                           VK_ACCESS_DEPTH_STENCIL_ATTACHMENT_WRITE_BIT | VK_ACCESS_INPUT_ATTACHMENT_READ_BIT | VK_ACCESS_SHADER_READ_BIT;
// Before a transfer: 1 when the pass was ended for it (*sl, *dl: the layouts of the attachments it reads and writes, rewritten); 0: recorded where it stands
static int gx_pass_pause(VkCommandBuffer cb, gx_cb *s, VkImage src, VkImageLayout *sl, VkImage dst, VkImageLayout *dl, gx_pause *z, const char *who) {
    if (!s || !s->in_pass) return 0;
    if (!s->rp) { VRED_ONCE("guest %s inside a render pass the layer cannot pause: it goes to the driver as recorded (a tiling GPU may run it before the pass's draws)", who); return 0; }
    if (s->queries > 0) { VRED_ONCE("guest %s inside a render pass with an occlusion query open: it goes to the driver as recorded", who); return 0; }
    const gx_rp *p = s->rp; const gx_fb *f = s->fb;
    gxr_vkCmdEndRenderPass(cb);
    z->n = 0;
    for (uint32_t k = 0; k < f->n; k++) {
        int is_s = src && f->img[k] == src, is_d = dst && f->img[k] == dst;
        if (!is_s && !is_d) continue;
        VkImageLayout lay = gxp_copy_layout(is_s, is_d);
        if (is_s && sl) *sl = lay;
        if (is_d && dl) *dl = lay;
        VkImageSubresourceRange rg = f->rng[k]; rg.aspectMask = p->aspect[k];
        z->b[z->n++] = (VkImageMemoryBarrier){.sType = VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER, .srcAccessMask = GX_ATT_ACCESS,
            .dstAccessMask = VK_ACCESS_TRANSFER_READ_BIT | VK_ACCESS_TRANSFER_WRITE_BIT, .oldLayout = p->final[k], .newLayout = lay,
            .srcQueueFamilyIndex = VK_QUEUE_FAMILY_IGNORED, .dstQueueFamilyIndex = VK_QUEUE_FAMILY_IGNORED, .image = f->img[k], .subresourceRange = rg};
    }
    VkMemoryBarrier mb = {.sType = VK_STRUCTURE_TYPE_MEMORY_BARRIER, .srcAccessMask = GX_ATT_ACCESS, .dstAccessMask = VK_ACCESS_TRANSFER_READ_BIT | VK_ACCESS_TRANSFER_WRITE_BIT};
    gxr_vkCmdPipelineBarrier(cb, VK_PIPELINE_STAGE_ALL_GRAPHICS_BIT, VK_PIPELINE_STAGE_TRANSFER_BIT, 0, 1, &mb, 0, NULL, z->n, z->b);
    static _Atomic int told; if (!atomic_exchange(&told, 1)) VLOG("guest %s inside a render pass: the pass is stored and ended, the command runs, and the pass goes on with its attachments loaded (DM_VK_GUEST_PASS_COPY)", who);
    return 1;
}
static void gx_pass_resume(VkCommandBuffer cb, gx_cb *s, gx_pause *z) {   // after the transfer: the attachments back in their layout, the pass begun again
    for (uint32_t i = 0; i < z->n; i++) {
        VkImageLayout l = z->b[i].oldLayout; z->b[i].oldLayout = z->b[i].newLayout; z->b[i].newLayout = l;
        z->b[i].srcAccessMask = VK_ACCESS_TRANSFER_READ_BIT | VK_ACCESS_TRANSFER_WRITE_BIT; z->b[i].dstAccessMask = GX_ATT_ACCESS;
    }
    VkMemoryBarrier mb = {.sType = VK_STRUCTURE_TYPE_MEMORY_BARRIER, .srcAccessMask = VK_ACCESS_TRANSFER_WRITE_BIT, .dstAccessMask = GX_ATT_ACCESS | VK_ACCESS_UNIFORM_READ_BIT | VK_ACCESS_VERTEX_ATTRIBUTE_READ_BIT | VK_ACCESS_INDEX_READ_BIT};
    gxr_vkCmdPipelineBarrier(cb, VK_PIPELINE_STAGE_TRANSFER_BIT, VK_PIPELINE_STAGE_ALL_GRAPHICS_BIT, 0, 1, &mb, 0, NULL, z->n, z->b);
    VkRenderPassBeginInfo b = {.sType = VK_STRUCTURE_TYPE_RENDER_PASS_BEGIN_INFO, .renderPass = s->rp->resume, .framebuffer = s->fbh, .renderArea = s->area};
    gxr_vkCmdBeginRenderPass(cb, &b, s->contents);
}
// The log's line on each distinct kind of copy (vka_guest_pass.h gxp_copy). Nothing is kept or looked at any more once GXP_KINDS were told
static gx_map gx_imgs;   // (under gx_mu) image → gxp_img (malloc'd)
static gxp_kinds gx_kinds;   // (under gx_mu)
static _Atomic int gx_copies_told;   // 1: the table is full
static void gx_img_made(VkImage im, const VkImageCreateInfo *ci) {
    if (!im || !ci || atomic_load_explicit(&gx_copies_told, memory_order_relaxed)) return;
    gxp_img *m = malloc(sizeof *m); if (!m) return;
    *m = (gxp_img){.fmt = ci->format, .w = ci->extent.width, .h = ci->extent.height, .d = ci->extent.depth, .mips = ci->mipLevels, .layers = ci->arrayLayers,
                   .linear = ci->tiling == VK_IMAGE_TILING_LINEAR, .samples = (uint8_t)ci->samples, .known = 1};
    pthread_mutex_lock(&gx_mu); free(gx_take(&gx_imgs, (uint64_t)im)); gx_map_put(&gx_imgs, (uint64_t)im, (uint64_t)(uintptr_t)m); pthread_mutex_unlock(&gx_mu);
}
static void gx_img_gone(VkImage im) {
    if (!im) return;
    pthread_mutex_lock(&gx_mu); free(gx_take(&gx_imgs, (uint64_t)im)); pthread_mutex_unlock(&gx_mu);
}
enum { GX_COPY, GX_BLIT, GX_RESOLVE, GX_TO_BUFFER, GX_FROM_BUFFER };
static void gx_copy_side(gxp_side *o, const VkImageSubresourceLayers *l, const VkOffset3D *a, const VkOffset3D *b) {   // a blit's side: two corners, in any order
    *o = (gxp_side){*l, a->x < b->x ? a->x : b->x, a->y < b->y ? a->y : b->y, (uint32_t)abs(b->x - a->x), (uint32_t)abs(b->y - a->y)};
}
static void gx_copy_sides(int cmd, const void *r, uint32_t i, const gxp_img *s, const gxp_img *d, gxp_side *a, gxp_side *b) {   // region i of the command
    if (cmd == GX_BLIT) { const VkImageBlit *q = (const VkImageBlit *)r + i; gx_copy_side(a, &q->srcSubresource, &q->srcOffsets[0], &q->srcOffsets[1]); gx_copy_side(b, &q->dstSubresource, &q->dstOffsets[0], &q->dstOffsets[1]); return; }
    if (cmd == GX_TO_BUFFER || cmd == GX_FROM_BUFFER) {
        const VkBufferImageCopy *q = (const VkBufferImageCopy *)r + i; gxp_side m = {q->imageSubresource, q->imageOffset.x, q->imageOffset.y, q->imageExtent.width, q->imageExtent.height}, no = {{0}, 0, 0, 0, 0};
        *a = cmd == GX_TO_BUFFER ? m : no; *b = cmd == GX_TO_BUFFER ? no : m; return;
    }
    _Static_assert(sizeof(VkImageCopy) == sizeof(VkImageResolve) && offsetof(VkImageCopy, extent) == offsetof(VkImageResolve, extent), "one layout");
    const VkImageCopy *q = (const VkImageCopy *)r + i; uint32_t sw, sh, dw, dh; gxp_block(s->fmt, &sw, &sh); gxp_block(d->fmt, &dw, &dh);
    if (!s->known || !d->known) { sw = dw; sh = dh; }
    *a = (gxp_side){q->srcSubresource, q->srcOffset.x, q->srcOffset.y, q->extent.width, q->extent.height};
    *b = (gxp_side){q->dstSubresource, q->dstOffset.x, q->dstOffset.y, gxp_scale(q->extent.width, sw, dw), gxp_scale(q->extent.height, sh, dh)};
}
static void gx_copy_seen(VkCommandBuffer cb, int cmd, const char *who, VkImage src, VkImage dst, uint32_t n, const void *r, int paused) {
    if (!n || !r) return;
    const gx_cb *s = gx_cb_of(cb); int any = atomic_load_explicit(&gx_pass_any, memory_order_relaxed);
    gxp_copy c = {.cmd = who, .cmd_id = (uint32_t)cmd, .at = gxp_at(s && any, s && s->sec, s && s->cont, s && s->in_pass, paused), .regions = n, .s_in = 1, .d_in = 1};
    pthread_mutex_lock(&gx_mu);
    int k = src ? gx_map_find(&gx_imgs, (uint64_t)src) : -1; if (k >= 0) c.s = *(const gxp_img *)(uintptr_t)gx_imgs.v[k];
    k = dst ? gx_map_find(&gx_imgs, (uint64_t)dst) : -1; if (k >= 0) c.d = *(const gxp_img *)(uintptr_t)gx_imgs.v[k];
    gx_copy_sides(cmd, r, 0, &c.s, &c.d, &c.ss, &c.ds);
    for (uint32_t i = 0; i < n; i++) {
        gxp_side a, b; gx_copy_sides(cmd, r, i, &c.s, &c.d, &a, &b); int si = !src || gxp_inside(&c.s, &a), di = !dst || gxp_inside(&c.d, &b);
        if (!si || !di) { c.ss = a; c.ds = b; c.s_in = si; c.d_in = di; break; }
    }
    uint32_t kind = gxp_kind_new(&gx_kinds, &c);
    if (kind == GXP_KINDS) atomic_store(&gx_copies_told, 1);
    pthread_mutex_unlock(&gx_mu);
    if (!kind) return;
    char t[800]; gxp_copy_text(t, sizeof t, kind, &c, cmd == GX_FROM_BUFFER, cmd == GX_TO_BUFFER);
    VLOG("%s%s", t, kind == GXP_KINDS ? " (the last kind told)" : "");
}
#define GX_PASS_CMD(id, who, src, sl, dst, dl, call) do { \
        gx_cb *s_ = atomic_load_explicit(&gx_pass_any, memory_order_relaxed) ? gx_cb_of(cb) : NULL; gx_pause z_; \
        int p_ = gx_pass_pause(cb, s_, src, sl, dst, dl, &z_, who); \
        if (!atomic_load_explicit(&gx_copies_told, memory_order_relaxed)) gx_copy_seen(cb, id, who, src, dst, n, r, p_); \
        call; \
        if (p_) gx_pass_resume(cb, s_, &z_); \
    } while (0)
static void gx_vkCmdCopyImage(VkCommandBuffer cb, VkImage src, VkImageLayout sl, VkImage dst, VkImageLayout dl, uint32_t n, const VkImageCopy *r) {
    GX_PASS_CMD(GX_COPY, "vkCmdCopyImage", src, &sl, dst, &dl, gxr_vkCmdCopyImage(cb, src, sl, dst, dl, n, r));
}
static void gx_vkCmdBlitImage(VkCommandBuffer cb, VkImage src, VkImageLayout sl, VkImage dst, VkImageLayout dl, uint32_t n, const VkImageBlit *r, VkFilter flt) {
    GX_PASS_CMD(GX_BLIT, "vkCmdBlitImage", src, &sl, dst, &dl, gxr_vkCmdBlitImage(cb, src, sl, dst, dl, n, r, flt));
}
static void gx_vkCmdResolveImage(VkCommandBuffer cb, VkImage src, VkImageLayout sl, VkImage dst, VkImageLayout dl, uint32_t n, const VkImageResolve *r) {
    GX_PASS_CMD(GX_RESOLVE, "vkCmdResolveImage", src, &sl, dst, &dl, gxr_vkCmdResolveImage(cb, src, sl, dst, dl, n, r));
}
static void gx_vkCmdCopyImageToBuffer(VkCommandBuffer cb, VkImage src, VkImageLayout sl, VkBuffer dst, uint32_t n, const VkBufferImageCopy *r) {
    GX_PASS_CMD(GX_TO_BUFFER, "vkCmdCopyImageToBuffer", src, &sl, VK_NULL_HANDLE, NULL, gxr_vkCmdCopyImageToBuffer(cb, src, sl, dst, n, r));
}
static void gx_vkCmdCopyBufferToImage(VkCommandBuffer cb, VkBuffer src, VkImage dst, VkImageLayout dl, uint32_t n, const VkBufferImageCopy *r) {
    GX_PASS_CMD(GX_FROM_BUFFER, "vkCmdCopyBufferToImage", VK_NULL_HANDLE, NULL, dst, &dl, gxr_vkCmdCopyBufferToImage(cb, src, dst, dl, n, r));
}
#undef GX_PASS_CMD

// ---------- Query ranges past their pool ----------
// Hagi resets its occlusion pool from the query in use to the pool's end, and when its index wraps it asks for a count of -2169 (first 0, count 0xfffff787 of a
// 2,176-query pool, Super Mario Sunshine at Delfino Airstrip). NVIDIA's driver ignores queries outside the pool; Qualcomm's wrote past its query memory (SIGSEGV in
// vulkan.adreno.so in vkCmdResetQueryPool, ~20 s into play, BananaNative). Queries outside a pool do not exist: a range is cut to the pool, a query outside it skipped
static gx_map gx_qpools;   // query pool → its query count
static int gx_qrange(VkQueryPool p, uint32_t *first, uint32_t *n, const char *who) {   // 0: nothing of the range is in the pool
    uint64_t size = 0; if (!p || !gx_map_get(&gx_mu, &gx_qpools, (uint64_t)p, &size)) return 1;
    uint64_t end = (uint64_t)*first + *n;
    if (*first < size && end <= size) return 1;
    static _Atomic int told; if (atomic_fetch_add(&told, 1) < 4) VRED("guest %s: queries %u + %u of a pool of %u (the Switch's driver ignores those outside the pool): cut to the pool", who, *first, *n, (unsigned)size);
    if (*first >= size) return 0;
    *n = (uint32_t)size - *first; return 1;
}
static VkResult gx_vkCreateQueryPool(VkDevice d, const VkQueryPoolCreateInfo *ci, const VkAllocationCallbacks *a, VkQueryPool *out) {
    (void)a; VkResult r = gxr_vkCreateQueryPool(d, ci, NULL, out);
    if (r == VK_SUCCESS && ci) { pthread_mutex_lock(&gx_mu); gx_map_put(&gx_qpools, (uint64_t)*out, ci->queryCount); pthread_mutex_unlock(&gx_mu); }
    return r;
}
static void gx_vkDestroyQueryPool(VkDevice d, VkQueryPool p, const VkAllocationCallbacks *a) {
    (void)a; if (p) { pthread_mutex_lock(&gx_mu); gx_map_del(&gx_qpools, (uint64_t)p); pthread_mutex_unlock(&gx_mu); }
    gxr_vkDestroyQueryPool(d, p, NULL);
}
static void gx_vkCmdResetQueryPool(VkCommandBuffer cb, VkQueryPool p, uint32_t first, uint32_t n) {
    if (gx_qrange(p, &first, &n, "vkCmdResetQueryPool") && n) gxr_vkCmdResetQueryPool(cb, p, first, n);
}
static void gx_vkResetQueryPool(VkDevice d, VkQueryPool p, uint32_t first, uint32_t n) {
    if (gx_qrange(p, &first, &n, "vkResetQueryPool") && n) gxr_vkResetQueryPool(d, p, first, n);
}
static void gx_vkCmdBeginQuery(VkCommandBuffer cb, VkQueryPool p, uint32_t q, VkQueryControlFlags f) {
    uint32_t one = 1; if (gx_qrange(p, &q, &one, "vkCmdBeginQuery")) gxr_vkCmdBeginQuery(cb, p, q, f);
    if (atomic_load_explicit(&gx_pass_any, memory_order_relaxed)) { gx_cb *c = gx_cb_of(cb); if (c && c->in_pass) c->queries++; }   // (gx_pass_pause)
}
static void gx_vkCmdEndQuery(VkCommandBuffer cb, VkQueryPool p, uint32_t q) {
    uint32_t one = 1; if (gx_qrange(p, &q, &one, "vkCmdEndQuery")) gxr_vkCmdEndQuery(cb, p, q);
    if (atomic_load_explicit(&gx_pass_any, memory_order_relaxed)) { gx_cb *c = gx_cb_of(cb); if (c && c->in_pass && c->queries > 0) c->queries--; }
}
static void gx_vkCmdCopyQueryPoolResults(VkCommandBuffer cb, VkQueryPool p, uint32_t first, uint32_t n, VkBuffer b, VkDeviceSize off, VkDeviceSize stride, VkQueryResultFlags f) {
    if (gx_qrange(p, &first, &n, "vkCmdCopyQueryPoolResults") && n) gxr_vkCmdCopyQueryPoolResults(cb, p, first, n, b, off, stride, f);
}
static VkResult gx_vkGetQueryPoolResults(VkDevice d, VkQueryPool p, uint32_t first, uint32_t n, size_t size, void *data, VkDeviceSize stride, VkQueryResultFlags f) {
    if (!gx_qrange(p, &first, &n, "vkGetQueryPoolResults") || !n) return VK_SUCCESS;
    return gxr_vkGetQueryPoolResults(d, p, first, n, size, data, stride, f);
}

// ---------- Scaled vertex formats the driver cannot fetch ----------
// VK_FORMAT_*_USCALED / *_SSCALED vertex fetch is optional; Qualcomm's driver has none (Super Mario Sunshine's positions, colours and texture coordinates come in them).
// While the driver lacks some, a vertex module's code is kept as long as the module lives, and a pipeline that feeds one of its inputs in such a format gets a copy whose
// input reads the matching UINT / SINT format and converts it (vka_guest_vin.c). A driver that fetches them all (Turnip) keeps nothing and changes nothing.
// DM_VK_GUEST_SCALED=0 (live: modules and pipelines made from then on): pipelines as the game made them
uint32_t *vkg_spv_scaled(const uint32_t *w, size_t n, const uint8_t conv[32], size_t *out_n, char *why, size_t wn);   // vka_guest_vin.c
static gx_map gx_vcode;   // vertex modules → their code (malloc'd: u64 word count, then the words)
static int gx_scaled_of(VkFormat f, VkFormat *ifmt) {   // 1 USCALED, 2 SSCALED (*ifmt: its UINT / SINT twin, two values on in every group), 0 neither
    static const VkFormat us[] = {VK_FORMAT_R8_USCALED, VK_FORMAT_R8G8_USCALED, VK_FORMAT_R8G8B8_USCALED, VK_FORMAT_B8G8R8_USCALED, VK_FORMAT_R8G8B8A8_USCALED,
        VK_FORMAT_B8G8R8A8_USCALED, VK_FORMAT_A8B8G8R8_USCALED_PACK32, VK_FORMAT_A2R10G10B10_USCALED_PACK32, VK_FORMAT_A2B10G10R10_USCALED_PACK32, VK_FORMAT_R16_USCALED,
        VK_FORMAT_R16G16_USCALED, VK_FORMAT_R16G16B16_USCALED, VK_FORMAT_R16G16B16A16_USCALED};
    for (size_t i = 0; i < sizeof us / sizeof *us; i++) {
        if (f == us[i]) { *ifmt = (VkFormat)(f + 2); return 1; }
        if (f == us[i] + 1) { *ifmt = (VkFormat)(f + 2); return 2; }
    }
    return 0;
}
static int gx_vtx_ok(VkFormat f) { VkFormatProperties p = {0}; px_vkGetPhysicalDeviceFormatProperties(last_physical, f, &p); return (p.bufferFeatures & VK_FORMAT_FEATURE_VERTEX_BUFFER_BIT) != 0; }
static int gx_scaled_needed(void) {   // 1: the driver lacks some scaled vertex format (and DM_VK_GUEST_SCALED is on)
    static int lacks = -1;
    if (lacks < 0 && last_physical) {
        int miss = 0; VkFormat i;
        for (int f = VK_FORMAT_R8_USCALED; f <= VK_FORMAT_R16G16B16A16_SSCALED; f++) if (gx_scaled_of((VkFormat)f, &i) && !gx_vtx_ok((VkFormat)f)) miss++;
        lacks = miss > 0;
        VLOG("guest scaled vertex formats: %s", miss ? "the driver lacks some: attributes in them are fed as integers and converted in the vertex shader" : "the driver fetches them all");
    }
    return lacks > 0 && VKA_ENV("DM_VK_GUEST_SCALED", 1);
}
static int gx_has_entry(const uint32_t *w, size_t n, uint32_t model) {   // an entry point of that execution model (0: vertex)
    for (size_t i = 5; i < n && (w[i] >> 16);) { if ((w[i] & 0xffff) == 15 && (w[i] >> 16) >= 3 && w[i + 1] == model) return 1; if ((w[i] & 0xffff) == 54) break; i += w[i] >> 16; }
    return 0;
}
static void gx_shader_made(VkShaderModule m, const VkShaderModuleCreateInfo *ci) {   // after vkCreateShaderModule, with the code the driver got
    if (!m || !ci || !ci->pCode || ci->codeSize < 20 || ci->codeSize % 4 || !gx_scaled_needed() || !gx_has_entry(ci->pCode, ci->codeSize / 4, 0)) return;
    uint64_t *keep = malloc(8 + ci->codeSize); if (!keep) return;
    keep[0] = ci->codeSize / 4; memcpy(keep + 1, ci->pCode, ci->codeSize);
    pthread_mutex_lock(&gx_mu); gx_map_put(&gx_vcode, (uint64_t)m, (uint64_t)(uintptr_t)keep); pthread_mutex_unlock(&gx_mu);
}
static void gx_vkDestroyShaderModule(VkDevice d, VkShaderModule m, const VkAllocationCallbacks *a) {
    (void)a; void *keep = NULL;
    if (m) { pthread_mutex_lock(&gx_mu); int k = gx_map_find(&gx_vcode, (uint64_t)m); if (k >= 0) { keep = (void *)(uintptr_t)gx_vcode.v[k]; gx_map_del(&gx_vcode, (uint64_t)m); } pthread_mutex_unlock(&gx_mu); }
    free(keep); gxr_vkDestroyShaderModule(d, m, NULL);
}
// One pipeline's copies (its stage array, vertex input state, attributes) and the rewritten vertex module, destroyed once the pipelines are made
typedef struct { VkPipelineShaderStageCreateInfo st[8]; VkPipelineVertexInputStateCreateInfo vi; VkVertexInputAttributeDescription at[32]; VkShaderModule mod; } gx_vin;
typedef struct { VkGraphicsPipelineCreateInfo *ci; gx_vin *fx; uint32_t n; VkDevice dev; } gx_pso;
static int gx_pso_fix1(VkDevice d, VkGraphicsPipelineCreateInfo *ci, gx_vin *fx) {   // 1: ci now points at fx's copies
    const VkPipelineVertexInputStateCreateInfo *vi = ci->pVertexInputState;
    if (!vi || !vi->vertexAttributeDescriptionCount || vi->vertexAttributeDescriptionCount > 32 || ci->stageCount > 8 || !ci->pStages) return 0;
    uint8_t conv[32] = {0}; int any = 0; VkFormat ifmt[32];
    for (uint32_t j = 0; j < vi->vertexAttributeDescriptionCount; j++) {
        const VkVertexInputAttributeDescription *a = &vi->pVertexAttributeDescriptions[j];
        int s = a->location < 32 ? gx_scaled_of(a->format, &ifmt[j]) : 0;
        if (s && !gx_vtx_ok(a->format)) {
            if (!gx_vtx_ok(ifmt[j])) { VRED_ONCE("guest vertex format %d: neither it nor its integer twin %d can be fetched here", a->format, ifmt[j]); return 0; }
            conv[a->location] = (uint8_t)s; any = 1;
        }
    }
    if (!any) return 0;
    int vs = -1; for (uint32_t k = 0; k < ci->stageCount; k++) if (ci->pStages[k].stage == VK_SHADER_STAGE_VERTEX_BIT) vs = (int)k;
    if (vs < 0) return 0;
    uint64_t kv = 0; if (!gx_map_get(&gx_mu, &gx_vcode, (uint64_t)ci->pStages[vs].module, &kv)) { VRED_ONCE("guest pipeline feeds a scaled vertex format the driver lacks, and its vertex module's code was not kept: drawn as made"); return 0; }
    // (the kept code is read outside the lock: a module is not destroyed while a pipeline is made from it)
    const uint64_t *keep = (const uint64_t *)(uintptr_t)kv;
    char why[128]; size_t nn = 0; uint32_t *code = vkg_spv_scaled((const uint32_t *)(keep + 1), (size_t)keep[0], conv, &nn, why, sizeof why);
    if (!code) { if (why[0]) VRED_ONCE("guest scaled vertex input not rewritten: %s (drawn as made)", why); return 0; }
    VkShaderModuleCreateInfo mi = {.sType = VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO, .codeSize = nn * 4, .pCode = code};
    FP_IN; VkResult r = fpreal_vkCreateShaderModule(d, &mi, NULL, &fx->mod); FP_OUT;
    free(code);
    if (r != VK_SUCCESS) { fx->mod = VK_NULL_HANDLE; VRED_ONCE("guest scaled vertex input: the rewritten module was refused: %d (drawn as made)", r); return 0; }
    memcpy(fx->st, ci->pStages, ci->stageCount * sizeof *fx->st); fx->st[vs].module = fx->mod; ci->pStages = fx->st;
    fx->vi = *vi; memcpy(fx->at, vi->pVertexAttributeDescriptions, vi->vertexAttributeDescriptionCount * sizeof *fx->at); fx->vi.pVertexAttributeDescriptions = fx->at;
    for (uint32_t j = 0; j < vi->vertexAttributeDescriptionCount; j++) if (fx->at[j].location < 32 && conv[fx->at[j].location]) fx->at[j].format = ifmt[j];
    ci->pVertexInputState = &fx->vi;
    static _Atomic int told; if (!atomic_exchange(&told, 1)) VLOG("guest scaled vertex input: a pipeline's scaled attributes fed as integers and converted in its vertex shader (and every such pipeline from now on)");
    return 1;
}
// The create infos to compile: the game's own, or copies with the rewritten pipelines (*undo: what gx_pso_done frees, NULL when nothing was copied)
static const VkGraphicsPipelineCreateInfo *gx_pso_prep(VkDevice d, uint32_t n, const VkGraphicsPipelineCreateInfo *ci, void **undo) {
    *undo = NULL;
    if (!ci || !n || !gx_scaled_needed()) return ci;
    int need = 0; VkFormat i;
    for (uint32_t p = 0; p < n && !need; p++) {
        const VkPipelineVertexInputStateCreateInfo *vi = ci[p].pVertexInputState;
        for (uint32_t j = 0; vi && j < vi->vertexAttributeDescriptionCount && !need; j++) need = gx_scaled_of(vi->pVertexAttributeDescriptions[j].format, &i) && !gx_vtx_ok(vi->pVertexAttributeDescriptions[j].format);
    }
    if (!need) return ci;
    gx_pso *x = calloc(1, sizeof *x); if (!x) return ci;
    x->ci = malloc(n * sizeof *x->ci); x->fx = calloc(n, sizeof *x->fx);
    if (!x->ci || !x->fx) { free(x->ci); free(x->fx); free(x); return ci; }
    memcpy(x->ci, ci, n * sizeof *x->ci); x->n = n; x->dev = d;
    for (uint32_t p = 0; p < n; p++) gx_pso_fix1(d, &x->ci[p], &x->fx[p]);
    *undo = x; return x->ci;
}
static void gx_pso_done(void *undo) {
    gx_pso *x = undo; if (!x) return;
    for (uint32_t p = 0; p < x->n; p++) if (x->fx[p].mod) gxr_vkDestroyShaderModule(x->dev, x->fx[p].mod, NULL);
    free(x->ci); free(x->fx); free(x);
}

// The entries above for the guest's lookups (vka_guest.c wrapped)
#define GX_WRAPPED(X) X(vkCreateImage) X(vkDestroyImage) X(vkGetImageMemoryRequirements) X(vkGetImageMemoryRequirements2) X(vkBindImageMemory) X(vkBindImageMemory2) \
    X(vkGetImageSubresourceLayout) X(vkCreateImageView) X(vkMapMemory) X(vkUnmapMemory) X(vkFreeMemory) \
    X(vkBeginCommandBuffer) X(vkEndCommandBuffer) X(vkCmdPipelineBarrier) \
    X(vkCreateQueryPool) X(vkDestroyQueryPool) X(vkCmdResetQueryPool) X(vkCmdBeginQuery) X(vkCmdEndQuery) X(vkCmdCopyQueryPoolResults) X(vkGetQueryPoolResults) \
    X(vkDestroyShaderModule) \
    X(vkCreateRenderPass) X(vkDestroyRenderPass) X(vkCreateFramebuffer) X(vkDestroyFramebuffer) X(vkDestroyImageView) \
    X(vkCmdBeginRenderPass) X(vkCmdEndRenderPass) X(vkCmdNextSubpass) \
    X(vkCmdCopyImage) X(vkCmdBlitImage) X(vkCmdCopyImageToBuffer) X(vkCmdCopyBufferToImage) X(vkCmdResolveImage)
static void *gx_wrapped(const char *name) {
#define GX_W(f) if (!strcmp(name, #f)) return (void *)gx_##f;
    GX_WRAPPED(GX_W)
#undef GX_W
    if (!strcmp(name, "vkResetQueryPool")) return gxr_vkResetQueryPool ? (void *)gx_vkResetQueryPool : NULL;
    return NULL;
}
