// The pipeline cache's session segments (vka_pcdelta.h, vka_pcdelta.inc) over a made-up driver whose cache is a list of numbers: what a killed session keeps, that a warm
// start compiles nothing and writes nothing, a compile that runs through a change of segment, a full save, and files that are not this driver's or library's.
#include <vulkan/vulkan_core.h>
#include <dirent.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdlib.h>
#include <time.h>
#include "../../gfx/vk_android/vka_cachefile.h"
#include "../../gfx/vk_android/vka_pckeep.h"
#include "../../gfx/vk_android/vka_pso_saver.h"
#include "../../gfx/vk_android/vka_pcdelta.h"
#define CHECK(x) do { if (!(x)) { printf("line %d: %s\n", __LINE__, #x); exit(1); } } while (0)
#ifndef MADV_PAGEOUT
#define MADV_PAGEOUT MADV_DONTNEED
#endif
enum { OBJ = 1 << 20, MAXO = 64 };   // a pipeline's bytes in the made-up cache
typedef struct { unsigned n, id[MAXO]; } fake;
static int compiles, creates, refuse_merge;
static unsigned char head[32];
static VkResult f_create(VkDevice d, const VkPipelineCacheCreateInfo *ci, const VkAllocationCallbacks *a, VkPipelineCache *p) {
    (void)d; (void)a; creates++;
    fake *f = calloc(1, sizeof *f);
    for (size_t o = 32; o + OBJ <= ci->initialDataSize; o += OBJ) memcpy(&f->id[f->n++], (const char *)ci->pInitialData + o, 4);
    if (ci->pNext) ((uint32_t *)((char *)ci->pNext + sizeof(VkBaseInStructure)))[1] = 1;   // honoured
    *p = (VkPipelineCache)f; return VK_SUCCESS;
}
static VkResult f_data(VkDevice d, VkPipelineCache c, size_t *n, void *out) {
    (void)d; fake *f = (fake *)c; size_t want = 32 + (size_t)f->n * OBJ;
    if (!out) { *n = want; return VK_SUCCESS; }
    CHECK(*n >= want); *n = want; memset(out, 0, want); memcpy(out, head, 32);
    for (unsigned i = 0; i < f->n; i++) memcpy((char *)out + 32 + (size_t)i * OBJ, &f->id[i], 4);
    return VK_SUCCESS;
}
static void f_destroy(VkDevice d, VkPipelineCache c, const VkAllocationCallbacks *a) { (void)d; (void)a; free((void *)c); }
static int has(VkPipelineCache c, unsigned id) { fake *f = (fake *)c; for (unsigned i = 0; i < f->n; i++) if (f->id[i] == id) return 1; return 0; }
static void put(VkPipelineCache c, unsigned id) { fake *f = (fake *)c; if (!has(c, id)) { CHECK(f->n < MAXO); f->id[f->n++] = id; } }
static VkResult f_merge(VkDevice d, VkPipelineCache to, uint32_t n, const VkPipelineCache *from) {
    (void)d; CHECK(n == 1); if (refuse_merge) return VK_ERROR_OUT_OF_HOST_MEMORY;
    for (unsigned i = 0; i < ((fake *)from[0])->n; i++) put(to, ((fake *)from[0])->id[i]);
    return VK_SUCCESS;
}
static VkResult f_graphics(VkDevice d, VkPipelineCache c, uint32_t n, const VkGraphicsPipelineCreateInfo *ci, const VkAllocationCallbacks *a, VkPipeline *p) {
    (void)d; (void)n; (void)a; unsigned id = ci->subpass;   // (the pipeline's number)
    if (!has(c, id)) {
        if (ci->flags & VK_PIPELINE_CREATE_FAIL_ON_PIPELINE_COMPILE_REQUIRED_BIT) return VK_PIPELINE_COMPILE_REQUIRED;
        compiles++; put(c, id);
    }
    *p = (VkPipeline)(uintptr_t)id; return VK_SUCCESS;
}
static PFN_vkVoidFunction f_proc(VkDevice d, const char *s) { (void)d; return strcmp(s, "vkMergePipelineCaches") ? NULL : (PFN_vkVoidFunction)f_merge; }
static struct { PFN_vkCreatePipelineCache vkCreatePipelineCache; PFN_vkGetPipelineCacheData vkGetPipelineCacheData; PFN_vkDestroyPipelineCache vkDestroyPipelineCache;
                PFN_vkCreateGraphicsPipelines vkCreateGraphicsPipelines; PFN_vkGetDeviceProcAddr vkGetDeviceProcAddr; } vk = {f_create, f_data, f_destroy, f_graphics, f_proc};
static struct { VkDevice dev; VkPhysicalDeviceProperties props; int driver_id, cache_ctl; } V;
static VkPipelineCache g_pc; static char g_pc_path[1024];
static uint64_t g_pc_lib = 1; static vka_pck_stamp g_pck; static int g_pc_persisted = 1; static _Atomic size_t g_pc_size;
static _Atomic uint64_t g_made, g_save_ns_total; static pthread_rwlock_t g_pc_access = PTHREAD_RWLOCK_INITIALIZER;
#define VKA_PC_REF_STYPE ((VkStructureType)0x41575043)
typedef struct { VkStructureType sType; const void *pNext; uint32_t requested, honoured; } vka_pc_ref;
#define VKA_ENV(k, d) (d)
#define VLOG(...) ((void)snprintf(NULL, 0, __VA_ARGS__))
#define VRED VLOG
static int pc_host_sync(void) { return 1; }
static int vka_hung(void) { return 0; }
static uint64_t now_ns(void) { return 0; }
static void pc_prefetch(const void *m, size_t n) { (void)m; (void)n; }
static uint64_t content = 7;   // the library's hash of every shader
static uint64_t pck_hash_of(void *ctx, uint64_t k) { (void)ctx; (void)k; return content; }
static vka_pck_ent *vka_shader_made(size_t *n) { vka_pck_ent *e = malloc(sizeof *e); *e = (vka_pck_ent){5, content}; *n = 1; return e; }
static VkResult pd_graphics(const VkGraphicsPipelineCreateInfo *ci, VkPipeline *p); static int pd_routes(VkPipelineCache cache, VkPipelineCreateFlags flags);
static VkResult pc_graphics(VkPipelineCache c, const VkGraphicsPipelineCreateInfo *ci, VkPipeline *p) {
    return pd_routes(c, ci->flags) ? pd_graphics(ci, p) : vk.vkCreateGraphicsPipelines(V.dev, c, 1, ci, NULL, p);
}
#include "../../gfx/vk_android/vka_pcdelta.inc"

static void make(unsigned from, unsigned to) {
    for (unsigned i = from; i <= to; i++) {
        VkGraphicsPipelineCreateInfo ci = {.subpass = i}; VkPipeline p = 0;
        CHECK(!pc_graphics(g_pc, &ci, &p) && (uintptr_t)p == i); g_made++;
    }
}
// The process ends without a word and starts again: the cache file (the made-up one holds 1 and 2) and the segments are all there is
static void start(void) {
    if (g_pd) { vk.vkDestroyPipelineCache(V.dev, g_pd->c, NULL); free(g_pd); }
    if (g_pd_old) { vk.vkDestroyPipelineCache(V.dev, g_pd_old->c, NULL); free(g_pd_old); }
    if (g_pc) vk.vkDestroyPipelineCache(V.dev, g_pc, NULL);
    for (unsigned i = 0; i < g_pd_nmap; i++) munmap((void *)g_pd_map[i].p, g_pd_map[i].n);
    g_pd = g_pd_old = NULL; g_pd_on = 0; g_pd_files = 0; g_pd_bytes = 0; g_pd_made = 0; g_pd_nmap = 0; g_pd_last = 0; g_pd_dead = 0; g_made = 0; compiles = 0;
    vka_pck_free(&g_pck);
    VkPipelineCacheCreateInfo ci = {.sType = VK_STRUCTURE_TYPE_PIPELINE_CACHE_CREATE_INFO}; vk.vkCreatePipelineCache(V.dev, &ci, NULL, &g_pc); put(g_pc, 1); put(g_pc, 2);
    g_pc_size = 64u << 20;
    pd_open(2 * OBJ);
}
static int seg(unsigned i) { char p[1100]; vka_pcd_name(p, sizeof p, g_pc_path, i); return !access(p, F_OK); }

int main(int argc, char **argv) {
    CHECK(argc == 2);   // an empty folder
    snprintf(g_pc_path, sizeof g_pc_path, "%s/vk_pipelines-x-fp0.bin", argv[1]);
    V.props.vendorID = 3; V.props.deviceID = 4; memset(V.props.pipelineCacheUUID, 9, 16); V.cache_ctl = 1; V.driver_id = VK_DRIVER_ID_MESA_TURNIP;
    uint32_t w[4] = {32, 1, 3, 4}; memcpy(head, w, 16); memset(head + 16, 9, 16);
    CHECK(vka_pcd_seq("a.bin", "a.bin.d012") == 12 && !vka_pcd_seq("a.bin", "a.bin.d012.tmp") && !vka_pcd_seq("a.bin", "a.bin.lib") && !vka_pcd_seq("a.bin", "b.bin.d001") && !vka_pcd_seq("a.bin", "a.bin"));
    CHECK(!vka_pcd_merge_due(23, 1) && vka_pcd_merge_due(24, 1) && vka_pcd_merge_due(1, VKA_PCD_MERGE_BYTES));

    // A session killed after its saves: the next one compiles none of it again, and writes nothing for that
    start(); CHECK(g_pd_on && pd_work(0) == VKA_SAVE_DELTA && pd_work(1) == VKA_SAVE_DELTA);
    make(1, 4); CHECK(compiles == 2 && !has(g_pc, 3)); CHECK(pd_save() && seg(1) && !seg(2) && g_pd_made == 4);
    make(3, 4); CHECK(compiles == 2);                                  // (from the small cache: not compiled twice before a merge)
    make(5, 5); CHECK(compiles == 3); CHECK(pd_save());                // the same segment, whole
    make(6, 6);                                                        // made after the last save: lost
    start(); CHECK(g_pd_files == 1 && has(g_pc, 5) && g_pck.n == 1 && g_pck.ent[0].key == 5);
    t_compiled = 0; make(1, 5); CHECK(!compiles && !t_compiled); CHECK(pd_save() && !seg(2));
    make(6, 6); CHECK(compiles == 1 && t_compiled); CHECK(pd_save() && seg(2));

    // A segment over VKA_PCD_SEAL gives way to a new one while a compile still runs in it: what that compile makes is kept too
    pd *busy = pd_take();
    make(7, 10); CHECK(pd_save() && g_pd != busy && g_pd_old == busy && g_pd->seq == 3 && has(g_pc, 10));
    make(11, 11); put(busy->c, 12); CHECK(!pd_save() && seg(3));        // (0: one is still compiling, asked again)
    pd_give(busy); CHECK(pd_save() && !g_pd_old && has(g_pc, 12));
    start(); make(1, 12); CHECK(!compiles && g_pd_files == 3);

    // Saves with nothing new cost no write; a full save takes the segments in, and only a merge that worked removes them
    make(13, 13); refuse_merge = 1; CHECK(!pd_fold()); refuse_merge = 0; CHECK(pd_fold() && has(g_pc, 13)); pd_saved(); CHECK(!seg(1) && !seg(2) && !seg(3) && !g_pd_files && !g_pd_bytes);
    int n = creates; CHECK(pd_save() && creates == n && !g_pd_files);
    make(14, 14); CHECK(pd_save() && g_pd_files == 1);

    // Another library: kept while its shaders are the same, else removed. A cut file and another driver's go too
    g_pc_lib = 2; start(); CHECK(g_pd_files == 1 && has(g_pc, 14));
    content = 8; start(); CHECK(!g_pd_files && !has(g_pc, 14) && !seg(4)); content = 7;
    unsigned s = g_pd->seq; make(20, 20); CHECK(pd_save() && seg(s)); { char p[1100]; vka_pcd_name(p, sizeof p, g_pc_path, s); CHECK(!truncate(p, 5000)); } start(); CHECK(!seg(s) && !has(g_pc, 20));
    s = g_pd->seq; make(20, 20); CHECK(pd_save() && seg(s)); V.props.pipelineCacheUUID[3] = 1; start(); CHECK(!seg(s)); memset(V.props.pipelineCacheUUID, 9, 16);

    // A small cache, and one whose file is not known good, are saved whole; a session never ended off screen stops at the due point in play and is merged off screen
    start(); g_pc_size = 1 << 20; CHECK(pd_work(0) == VKA_SAVE_ALL); g_pc_size = 64u << 20;
    g_pc_persisted = 0; CHECK(pd_work(1) == VKA_SAVE_ALL && pd_work(0) == VKA_SAVE_DELTA); g_pc_persisted = 1;
    g_pd_files = VKA_PCD_MERGE_N; CHECK(pd_due() && pd_work(1) == VKA_SAVE_ALL && pd_work(0) == VKA_SAVE_DELTA);
    // Other drivers keep the way they had
    V.driver_id = VK_DRIVER_ID_ARM_PROPRIETARY; start(); CHECK(!g_pd_on && pd_work(0) == VKA_SAVE_ALL); make(30, 30); CHECK(has(g_pc, 30));
    puts("t_android_pcdelta: ok");
    return 0;
}
