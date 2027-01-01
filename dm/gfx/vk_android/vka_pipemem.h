// 3DECKER-NX: the driver memory of each pipeline (DM_VK_PIPE_MEM, a diagnostic). Qualcomm's driver gives a pipeline whose shaders need any scratch memory a block of its own, for every
// fiber the GPU runs at once, and holds it until the pipeline is destroyed: 12 MiB (compute) or 24 MiB (graphics) for a few spilled bytes on an Adreno 740, measured by the author of
// droidplay-core. Before anything is done about it here, this counts how many of a game's pipelines are like that. VK_EXT_device_memory_report tells each memory object the driver makes
// and the kind of Vulkan object it is for, on the thread that makes it; vka_dev.c puts pm_graphics / pm_compute in place of the two create calls. Nothing is changed about the pipelines.
// The measure and the 4 MiB line are after droidplay-core 151f1557 (enjoyerofslop, dm/android/gfx_vk_memreport.inc, pheavy_rule.h), MIT, Copyright (c) 2026 seedds (NOTICE)
// Included by vka_dev.c and dm/tools/tests/test_pipe_mem.py; needs the Vulkan headers, pthread.h, string.h and VLOG
#pragma once
#define PM_BLOCK (4ull << 20)   // a driver object this big, made with a pipeline, is its scratch block (the smallest known is 8 MiB, code is about 1 MB at most)
#define PM_LINES 200            // pipelines with a block that get a line of their own (1); every pipeline does with 2
enum { PM_HELD = 1024 };
static struct {
    int level; PFN_vkCreateGraphicsPipelines gfx; PFN_vkCreateComputePipelines cs; pthread_mutex_t mu;
    uint64_t n[2], bytes[2], nbig[2], big[2], unseen, lines;   // graphics, compute: pipelines made, their bytes, those with a block, the blocks' bytes; pipelines no report came for
    struct { uint64_t id, size; } held[PM_HELD]; uint64_t nheld, bheld;   // the blocks the driver holds now
} g_pm = {.mu = PTHREAD_MUTEX_INITIALIZER};
static __thread uint64_t t_pm_sum, t_pm_big, t_pm_vs, t_pm_fs;
void vka_pipemem_tag(uint64_t vs, uint64_t fs) { t_pm_vs = vs; t_pm_fs = fs; }   // the shaders of the pipeline this thread makes next (vka_pso.c build_begin)
static void VKAPI_PTR pm_report(const VkDeviceMemoryReportCallbackDataEXT *d, void *user) {
    (void)user; int made = d->type == VK_DEVICE_MEMORY_REPORT_EVENT_TYPE_ALLOCATE_EXT || d->type == VK_DEVICE_MEMORY_REPORT_EVENT_TYPE_IMPORT_EXT;
    int gone = d->type == VK_DEVICE_MEMORY_REPORT_EVENT_TYPE_FREE_EXT || d->type == VK_DEVICE_MEMORY_REPORT_EVENT_TYPE_UNIMPORT_EXT;
    if (made) {
        if (d->objectType != VK_OBJECT_TYPE_PIPELINE) return;
        t_pm_sum += d->size; if (d->size > t_pm_big) t_pm_big = d->size;
        if (d->size < PM_BLOCK) return;
    } else if (!gone) return;
    pthread_mutex_lock(&g_pm.mu);
    if (made) { if (g_pm.nheld < PM_HELD) { g_pm.held[g_pm.nheld].id = d->memoryObjectId; g_pm.held[g_pm.nheld++].size = d->size; g_pm.bheld += d->size; } }
    else for (uint64_t i = 0; i < g_pm.nheld; i++) if (g_pm.held[i].id == d->memoryObjectId) { g_pm.bheld -= g_pm.held[i].size; g_pm.held[i] = g_pm.held[--g_pm.nheld]; break; }   // (a free names no size)
    pthread_mutex_unlock(&g_pm.mu);
}
static void pm_note(int cs, VkResult r, double ms) {
    uint64_t sum = t_pm_sum, big = t_pm_big >= PM_BLOCK ? t_pm_big : 0, vs = t_pm_vs, fs = t_pm_fs; t_pm_vs = t_pm_fs = 0;
    if (r) return;   // (not in the driver's cache, or refused: no pipeline)
    pthread_mutex_lock(&g_pm.mu);
    g_pm.n[cs]++; g_pm.bytes[cs] += sum; if (!sum) g_pm.unseen++;
    if (big) { g_pm.nbig[cs]++; g_pm.big[cs] += big; }
    uint64_t all = g_pm.n[0] + g_pm.n[1]; int line = g_pm.level > 1 || (big && g_pm.lines < PM_LINES); if (line) g_pm.lines++;
    if (line) VLOG("[pipe-mem] %s pipeline %016llx / %016llx: %.2f MiB of driver memory%s, made in %.1f ms", cs ? "compute" : "graphics", (unsigned long long)vs, (unsigned long long)fs, sum / 1048576.0,
                   big ? " with a scratch block" : "", ms);
    if (!(all & 63)) VLOG("[pipe-mem] %llu graphics pipelines %.1f MiB, %llu with a scratch block (%.1f MiB); %llu compute %.1f MiB, %llu with one (%.1f MiB); blocks held now %llu, %.1f MiB; %llu pipelines with no report",
                          (unsigned long long)g_pm.n[0], g_pm.bytes[0] / 1048576.0, (unsigned long long)g_pm.nbig[0], g_pm.big[0] / 1048576.0, (unsigned long long)g_pm.n[1], g_pm.bytes[1] / 1048576.0,
                          (unsigned long long)g_pm.nbig[1], g_pm.big[1] / 1048576.0, (unsigned long long)g_pm.nheld, g_pm.bheld / 1048576.0, (unsigned long long)g_pm.unseen);
    pthread_mutex_unlock(&g_pm.mu);
}
static double pm_ms(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec * 1e3 + t.tv_nsec / 1e6; }
static VKAPI_ATTR VkResult VKAPI_CALL pm_graphics(VkDevice d, VkPipelineCache c, uint32_t n, const VkGraphicsPipelineCreateInfo *ci, const VkAllocationCallbacks *a, VkPipeline *p) {
    t_pm_sum = t_pm_big = 0; double t0 = pm_ms(); VkResult r = g_pm.gfx(d, c, n, ci, a, p); pm_note(0, r, pm_ms() - t0); return r;
}
static VKAPI_ATTR VkResult VKAPI_CALL pm_compute(VkDevice d, VkPipelineCache c, uint32_t n, const VkComputePipelineCreateInfo *ci, const VkAllocationCallbacks *a, VkPipeline *p) {
    t_pm_sum = t_pm_big = 0; double t0 = pm_ms(); VkResult r = g_pm.cs(d, c, n, ci, a, p); pm_note(1, r, pm_ms() - t0); return r;
}
