// PEANUTS: Direct ARM64 Vulkan imports for a build with a verified embedded shader bank.
// The Android loader owns dispatch; the VI surface is presented through the current game window.
// 3DECKER-NX: from our vk_android: this file is dm/gfx/vk_android/vka_guest.c as is (the guest pipeline cache, SPIR-V strides, NonUniform uniform block arrays,
// the surface caps, the upright swapchain, Zoom to fill / picture shape / stretch). Cherry Native Mali's copy was an older Peanuts version of the same file with no Mali-only
// code. The Mali engine builds without NX_LSFG: the guest frame generation below compiles out and a game that asks for it is told "not in this build"
#if defined(__ANDROID__)
#include "vka.h"
#include "vka_swapimgs.h"
#include "vka_pcwrite.h"   // 3DECKER-NX
#include "vk_android.h"
#include "vka_guest_ext.h"
#include "vka_guest_crop.h"
#include "../vk_android/vka_guest_layers.h"
#include "../vk_android/vka_guest_pool.h"
#include "../vk_android/vka_guest_devs.h"   // 3DECKER-NX: the live devices and their physical devices
#include "game_profile.h"
#include <dlfcn.h>
#include <stdio.h>
#include <sys/stat.h>
#include <unistd.h>

static void *loader;
static PFN_vkGetInstanceProcAddr gipa;
static PFN_vkGetDeviceProcAddr real_gdpa;
static PFN_vkCreateInstance create_instance;
static PFN_vkEnumerateInstanceExtensionProperties enumerate_extensions;
static PFN_vkCreateGraphicsPipelines compile_pipelines __attribute__((used));  // read by the entry below

// KH2 draws on a 72 KiB nn::os fiber. A cold Android pipeline compile may use
// more stack than the entire fiber. All six Vulkan arguments are in x0-x5;
// use the same guarded host stack as the Metal backend, without copying them.
// PEANUTS (Hades): every entry the guest gets for a call that can reach the driver's compiler, device creation or WSI runs on the big
// host stack (dm_bigstack_enter carries x0-x7) with the host's FPCR (vka_fpenv.h, as vka_gl.c's HOOK): the driver's compiler and the threads it starts at
// device creation must not inherit the game's flush-to-zero FPCR. Hades creates ~1,900 pipelines a minute on game threads.
#define GUEST_BIGSTACK(fn) extern const char fn##_bs[];                                              \
    __asm__(".text\n.p2align 2\n.hidden " #fn "_bs\n" #fn "_bs:\n"                                  \
            "    adrp x16, " #fn "\n    add x16, x16, :lo12:" #fn "\n    b dm_bigstack_enter\n");
#define FP_IN uint64_t fp_ = vka_fp_enter(vka_fp_guest())
#define FP_OUT vka_fp_leave(fp_)
// A guest's own vertex input goes to the driver unchanged. A format the driver cannot fetch (no VERTEX_BUFFER in bufferFeatures: on Adreno some
// three-component and scaled formats) is undefined behaviour: vertices fly off the screen with no error. Each such format is named once
static void vin_formats_check(uint32_t n, const VkGraphicsPipelineCreateInfo *ci);
static VkPipelineCache gpc_for(VkDevice d, VkPipelineCache c);   // the pipeline cache kept between runs (below, "The guest's pipelines kept between runs")
// 3DECKER-NX: fixes ported from BananaNative (vka_guest_fix.h, included below): scaled vertex formats, R4G4 twins, commands after vkEndCommandBuffer, query ranges
static const VkGraphicsPipelineCreateInfo *gx_pso_prep(VkDevice d, uint32_t n, const VkGraphicsPipelineCreateInfo *ci, void **undo);
static void gx_pso_done(void *undo);
static void gx_shader_made(VkShaderModule m, const VkShaderModuleCreateInfo *ci);
static void gx_twin_sync(void);
static int gx_late_splice(uint32_t n, const VkSubmitInfo *si, VkSubmitInfo **sv, VkCommandBuffer **cbv);
static VkResult fp_vkCreateGraphicsPipelines(VkDevice d, VkPipelineCache c, uint32_t n, const VkGraphicsPipelineCreateInfo *ci, const VkAllocationCallbacks *a, VkPipeline *out) __attribute__((used));
static VkResult fp_vkCreateGraphicsPipelines(VkDevice d, VkPipelineCache c, uint32_t n, const VkGraphicsPipelineCreateInfo *ci, const VkAllocationCallbacks *a, VkPipeline *out) {
    vin_formats_check(n, ci);
    void *undo; const VkGraphicsPipelineCreateInfo *use = gx_pso_prep(d, n, ci, &undo);   // scaled vertex formats the driver cannot fetch (vka_guest_fix.h)
    FP_IN; VkResult r = compile_pipelines(d, gpc_for(d, c), n, use, NULL, out); FP_OUT;
    gx_pso_done(undo);
    // A refused compile leaves the guest a null pipeline it may bind without checking (a crash in the driver's vkCmdBindPipeline): say so in the log
    uint32_t nulls = 0;
    for (uint32_t i = 0; i < n && out; i++) nulls += out[i] == VK_NULL_HANDLE;
    if (r != VK_SUCCESS || nulls)
        VRED_ONCE("guest vkCreateGraphicsPipelines: %d, %u of %u pipelines null (stages of the first: %u)", r, nulls, n, n && ci ? ci[0].stageCount : 0);
    return r;
}
GUEST_BIGSTACK(fp_vkCreateGraphicsPipelines)
// A guest's SPIR-V may put ArrayStride on the struct member (OpMemberDecorate) and not on the array type: Super Mario Galaxy's generated GX
// shaders do (dm/gfx/tools/vk_shaders.py fix_strides, the Metal path). NVIDIA's driver takes the member's stride; on Adreno the array then has
// no declared stride and its elements are read at the wrong places. Each such stride is copied onto its array type (an OpDecorate after the last
// of those member decorations), as fix_strides does. A module without such members is passed on as it is. The copy is this thread's buffer:
// the driver reads the code only during vkCreateShaderModule. DM_VK_GUEST_SPV_STRIDES=0 passes every module on as it is (a default gate: a game whose
// baseline is below its epoch keeps 0)
enum { SPV_OP_DECORATE = 71, SPV_OP_MEMBER_DECORATE = 72, SPV_OP_TYPE_ARRAY = 28, SPV_OP_TYPE_RTARRAY = 29, SPV_OP_TYPE_STRUCT = 30, SPV_DEC_ARRAY_STRIDE = 6 };
// DM_VK_SPV_DUMP=<dir> (or 1: /storage/emulated/0/Download/peanuts_spv; read at the first module): every guest shader module, as the game gave it (before
// fix_strides), is written once as <dir>/<FNV-1a 64 of its words>.spv, at most 8192 files, to read the game's run-time SPIR-V off the phone (spirv-dis)
static void spv_dump(const VkShaderModuleCreateInfo *ci) {
    static _Atomic int state; static char dir[512]; static _Atomic unsigned files;
    int s = state;
    if (!s) {
        static pthread_mutex_t mu = PTHREAD_MUTEX_INITIALIZER; pthread_mutex_lock(&mu);
        if (!(s = state)) {
            const char *e = getenv("DM_VK_SPV_DUMP");
            if (e && *e && strcmp(e, "0")) {
                snprintf(dir, sizeof dir, "%s", strcmp(e, "1") ? e : "/storage/emulated/0/Download/peanuts_spv");
                mkdir(dir, 0775);
                s = access(dir, W_OK) ? 2 : 1;
                if (s == 1) VLOG("guest shader modules: written to %s (DM_VK_SPV_DUMP)", dir); else VRED("DM_VK_SPV_DUMP: %s cannot be written", dir);
            } else s = 2;
            state = s;
        }
        pthread_mutex_unlock(&mu);
    }
    if (s != 1 || files >= 8192) return;
    uint64_t h = 0xcbf29ce484222325ull; const uint8_t *b = (const uint8_t *)ci->pCode;
    for (size_t i = 0; i < ci->codeSize; i++) { h ^= b[i]; h *= 0x100000001b3ull; }
    char path[600], tmp[620]; snprintf(path, sizeof path, "%s/%016llx.spv", dir, (unsigned long long)h);
    if (!access(path, F_OK)) return;
    snprintf(tmp, sizeof tmp, "%s.%d.tmp", path, gettid());
    FILE *f = fopen(tmp, "wb"); if (!f) return;
    int ok = fwrite(ci->pCode, 1, ci->codeSize, f) == ci->codeSize; ok &= !fclose(f);
    if (ok && !rename(tmp, path)) { unsigned k = ++files; if (!(k & (k - 1)) || k == 8192) VLOG("guest shader modules: %u written (DM_VK_SPV_DUMP)", k); }
    else unlink(tmp);
}
static const VkShaderModuleCreateInfo *spv_fix_strides(const VkShaderModuleCreateInfo *ci) {
    static __thread VkShaderModuleCreateInfo fixed; static __thread uint32_t *buf; static __thread size_t cap;
    static _Atomic unsigned modules, strides;
    if (!ci || !ci->pCode || ci->codeSize < 20 || ci->codeSize % 4 || ci->pCode[0] != 0x07230203) return ci;
    spv_dump(ci);
    if (!VKA_ENV("DM_VK_GUEST_SPV_STRIDES", 1)) return ci;
    const uint32_t *w = ci->pCode; size_t nw = ci->codeSize / 4, at = 0;
    // first pass: is there a member stride at all (most modules: no, and nothing is allocated)
    int any = 0;
    for (size_t i = 5; i < nw; ) { uint32_t op = w[i] & 0xffff, n = w[i] >> 16; if (!n || i + n > nw) return ci;
        if (op == SPV_OP_MEMBER_DECORATE && n >= 5 && w[i + 3] == SPV_DEC_ARRAY_STRIDE) { any = 1; at = i + n; } i += n; }
    if (!any) return ci;
    // ids are below the bound (word 3): mark array types and the ones that already have a stride
    uint32_t bound = w[3]; if (!bound || bound > (1u << 22)) return ci;
    uint8_t *kind = calloc(bound, 1); uint32_t *add = calloc(bound, sizeof *add);   // kind bit 1: array type, bit 2: has ArrayStride; add: stride to give it
    if (!kind || !add) { free(kind); free(add); return ci; }
    for (size_t i = 5; i < nw; i += w[i] >> 16) { uint32_t op = w[i] & 0xffff, n = w[i] >> 16;
        if ((op == SPV_OP_TYPE_ARRAY || op == SPV_OP_TYPE_RTARRAY) && n >= 2 && w[i + 1] < bound) kind[w[i + 1]] |= 1;
        else if (op == SPV_OP_DECORATE && n >= 4 && w[i + 2] == SPV_DEC_ARRAY_STRIDE && w[i + 1] < bound) kind[w[i + 1]] |= 2; }
    for (size_t i = 5; i < nw; i += w[i] >> 16) { uint32_t op = w[i] & 0xffff, n = w[i] >> 16;
        if (op != SPV_OP_MEMBER_DECORATE || n < 5 || w[i + 3] != SPV_DEC_ARRAY_STRIDE) continue;
        uint32_t st = w[i + 1], m = w[i + 2];
        for (size_t j = 5; j < nw; j += w[j] >> 16)   // the struct's member type
            if ((w[j] & 0xffff) == SPV_OP_TYPE_STRUCT && (w[j] >> 16) >= 2 && w[j + 1] == st) {
                if (m + 2 < (w[j] >> 16)) { uint32_t t = w[j + 2 + m]; if (t < bound && kind[t] == 1 && !add[t]) add[t] = w[i + 4]; }
                break; }
    }
    size_t extra = 0; for (uint32_t t = 0; t < bound; t++) extra += add[t] ? 4 : 0;
    if (!extra) { free(kind); free(add); return ci; }
    if (cap < nw + extra) { uint32_t *b = realloc(buf, (nw + extra) * 4); if (!b) { free(kind); free(add); return ci; } buf = b; cap = nw + extra; }
    memcpy(buf, w, at * 4); size_t o = at;
    for (uint32_t t = 0; t < bound; t++) if (add[t]) { buf[o++] = (4u << 16) | SPV_OP_DECORATE; buf[o++] = t; buf[o++] = SPV_DEC_ARRAY_STRIDE; buf[o++] = add[t]; }
    memcpy(buf + o, w + at, (nw - at) * 4);
    free(kind); free(add);
    fixed = *ci; fixed.pCode = buf; fixed.codeSize = (nw + extra) * 4;
    unsigned k = ++modules; strides += extra / 4;
    if (k <= 3 || !(k & (k - 1))) VLOG("guest shader modules: %u with ArrayStride only on struct members, %u strides copied onto their array types (SPIR-V fix_strides)", k, (unsigned)strides);
    return &fixed;
}
// A guest's vertex shader may pick one of an array of uniform blocks by a value from a vertex input: Super Mario Galaxy's skinned models read their
// bone matrices from `set 3 binding 0`, a 4-block array, at (in_MatIdx & 255) / 16 (199 of the game's 1,484 vertex shaders, dumped with DM_VK_SPV_DUMP).
// Without a NonUniform decoration Vulkan lets the driver take one invocation's index for the whole subgroup: NVIDIA's driver does not, Adreno's does,
// and the vertices that pick another block get another block's matrices (Mario explodes, the still scenery is right). Each access chain into such an
// array at an index that is not a constant is marked NonUniform, with the chains and loads made from it, plus the capabilities ShaderNonUniform and
// UniformBufferArrayNonUniformIndexing and, before SPIR-V 1.5, SPV_EXT_descriptor_indexing (dm/gfx/tools/vk_android_spv.py nonuniform_arrays does the
// same for texture arrays). Only once the guest's device has shaderUniformBufferArrayNonUniformIndexing on (fp_vkCreateDevice); DM_VK_UBO_NONUNIFORM=0 leaves
// the modules as they are (a default gate: a game whose baseline is below its epoch keeps 0). The copy is this thread's buffer, as in spv_fix_strides
enum { SPV_OP_EXTENSION = 10, SPV_OP_CAPABILITY = 17, SPV_OP_TYPE_POINTER = 32, SPV_OP_VARIABLE = 59, SPV_OP_LOAD = 61, SPV_OP_ACCESS_CHAIN = 65,
       SPV_OP_IN_BOUNDS_ACCESS_CHAIN = 66, SPV_OP_COPY_OBJECT = 83, SPV_SC_UNIFORM = 2, SPV_DEC_BLOCK = 2, SPV_DEC_NON_UNIFORM = 5300,
       SPV_CAP_SHADER_NON_UNIFORM = 5301, SPV_CAP_UBO_ARRAY_NON_UNIFORM = 5306 };
static _Atomic int ubo_nonuniform;   // 1: the guest's device has shaderUniformBufferArrayNonUniformIndexing on
static uint32_t guest_instance_api = VK_API_VERSION_1_0;   // the apiVersion the guest gave vkCreateInstance
static int guest_instance_props2;   // 1: the guest's instance answers vkGetPhysicalDeviceFeatures2 (made for 1.1 or later, or with the extension: vka_guest_layers.h)
static int spv_is_const(uint32_t op) { return (op >= 41 && op <= 46) || (op >= 48 && op <= 52); }   // OpConstantTrue … OpConstantNull, OpSpecConstant*
static int spv_preamble(uint32_t op) {   // the instructions before the first type: capabilities, extensions, imports, memory model, entry points, debug, annotations
    return (op >= 2 && op <= 7) || op == SPV_OP_EXTENSION || op == 11 || (op >= 14 && op <= SPV_OP_CAPABILITY) || op == SPV_OP_DECORATE || op == SPV_OP_MEMBER_DECORATE
        || (op >= 73 && op <= 75) || op == 330 || op == 331 || op == 332 || op == 5632 || op == 5633;
}
static const VkShaderModuleCreateInfo *spv_ubo_nonuniform(const VkShaderModuleCreateInfo *ci) {
    static __thread VkShaderModuleCreateInfo fixed; static __thread uint32_t *buf; static __thread size_t cap;
    static _Atomic unsigned modules, marks;
    if (!ubo_nonuniform || !ci || !ci->pCode || ci->codeSize < 20 || ci->codeSize % 4 || ci->pCode[0] != 0x07230203) return ci;
    const uint32_t *w = ci->pCode; size_t nw = ci->codeSize / 4;
    uint32_t bound = w[3]; if (!bound || bound > (1u << 22)) return ci;
    for (size_t i = 5; i < nw; ) { uint32_t n = w[i] >> 16; if (!n || i + n > nw) return ci; i += n; }
    // flag bits per id: 1 Block struct, 2 array type of a Block (or a pointer to one: Uniform), 4 constant, 8 a UBO-array variable, 16 marked, 32 already NonUniform
    uint8_t *f = calloc(bound, 1);
    if (!f) return ci;
    int has_cap_nu = 0, has_cap_ubo = 0, has_ext = 0; size_t cap_end = 0, pre_end = 0; uint32_t nmark = 0;
    for (size_t i = 5; i < nw; i += w[i] >> 16) {
        uint32_t op = w[i] & 0xffff, n = w[i] >> 16;
        if (spv_preamble(op)) pre_end = i + n;
        if (op == SPV_OP_CAPABILITY && n >= 2) { cap_end = i + n; has_cap_nu |= w[i + 1] == SPV_CAP_SHADER_NON_UNIFORM; has_cap_ubo |= w[i + 1] == SPV_CAP_UBO_ARRAY_NON_UNIFORM; }
        else if (op == SPV_OP_EXTENSION && n >= 2) has_ext |= n * 4 - 4 >= 27 && !memcmp(w + i + 1, "SPV_EXT_descriptor_indexing", 27);
        else if (op == SPV_OP_DECORATE && n >= 3 && w[i + 1] < bound) { if (w[i + 2] == SPV_DEC_BLOCK) f[w[i + 1]] |= 1; if (w[i + 2] == SPV_DEC_NON_UNIFORM) f[w[i + 1]] |= 32; }
        else if ((op == SPV_OP_TYPE_ARRAY || op == SPV_OP_TYPE_RTARRAY) && n >= 3 && w[i + 1] < bound && w[i + 2] < bound && (f[w[i + 2]] & 1)) f[w[i + 1]] |= 2;
        else if (op == SPV_OP_TYPE_POINTER && n >= 4 && w[i + 1] < bound && w[i + 2] == SPV_SC_UNIFORM && w[i + 3] < bound && (f[w[i + 3]] & 2)) f[w[i + 1]] |= 2;
        else if (spv_is_const(op) && n >= 3 && w[i + 2] < bound) f[w[i + 2]] |= 4;
        else if (op == SPV_OP_VARIABLE && n >= 4 && w[i + 1] < bound && w[i + 2] < bound && w[i + 3] == SPV_SC_UNIFORM && (f[w[i + 1]] & 2)) f[w[i + 2]] |= 8;
        else if ((op == SPV_OP_ACCESS_CHAIN || op == SPV_OP_IN_BOUNDS_ACCESS_CHAIN) && n >= 4 && w[i + 2] < bound && w[i + 3] < bound) {
            uint32_t base = w[i + 3];
            if (((f[base] & 8) && n >= 5 && w[i + 4] < bound && !(f[w[i + 4]] & 4)) || (f[base] & 16)) f[w[i + 2]] |= 16;
        } else if ((op == SPV_OP_LOAD || op == SPV_OP_COPY_OBJECT) && n >= 4 && w[i + 2] < bound && w[i + 3] < bound && (f[w[i + 3]] & 16)) f[w[i + 2]] |= 16;
    }
    for (uint32_t id = 0; id < bound; id++) nmark += (f[id] & 48) == 16;
    if (!nmark || !cap_end || pre_end < cap_end) { free(f); return ci; }
    static const char ext_name[28] = "SPV_EXT_descriptor_indexing";   // 27 characters and the terminating 0: 7 words
    int add_ext = !has_ext && w[1] < 0x10500;
    size_t extra = (has_cap_nu ? 0 : 2) + (has_cap_ubo ? 0 : 2) + (add_ext ? 8 : 0) + (size_t)nmark * 3;
    if (cap < nw + extra) { uint32_t *b = realloc(buf, (nw + extra) * 4); if (!b) { free(f); return ci; } buf = b; cap = nw + extra; }
    memcpy(buf, w, cap_end * 4); size_t o = cap_end;
    if (!has_cap_nu) { buf[o++] = (2u << 16) | SPV_OP_CAPABILITY; buf[o++] = SPV_CAP_SHADER_NON_UNIFORM; }
    if (!has_cap_ubo) { buf[o++] = (2u << 16) | SPV_OP_CAPABILITY; buf[o++] = SPV_CAP_UBO_ARRAY_NON_UNIFORM; }
    if (add_ext) { buf[o++] = (8u << 16) | SPV_OP_EXTENSION; memcpy(buf + o, ext_name, 28); o += 7; }
    memcpy(buf + o, w + cap_end, (pre_end - cap_end) * 4); o += pre_end - cap_end;
    for (uint32_t id = 0; id < bound; id++) if ((f[id] & 48) == 16) { buf[o++] = (3u << 16) | SPV_OP_DECORATE; buf[o++] = id; buf[o++] = SPV_DEC_NON_UNIFORM; }
    memcpy(buf + o, w + pre_end, (nw - pre_end) * 4);
    free(f);
    fixed = *ci; fixed.pCode = buf; fixed.codeSize = (nw + extra) * 4;
    unsigned k = ++modules; marks += nmark;
    if (k <= 3 || !(k & (k - 1))) VLOG("guest shader modules: %u with a uniform block array read at a computed index, %u values marked NonUniform", k, (unsigned)marks);
    return &fixed;
}
// The other calls the host FPCR matters for: (name, return, params, args)
#define GUEST_FP(X) \
    X(vkCreateComputePipelines, VkResult, (VkDevice d, VkPipelineCache c, uint32_t n, const VkComputePipelineCreateInfo *ci, const VkAllocationCallbacks *a, VkPipeline *out), (d, gpc_for(d, c), n, ci, NULL, out)) \
    X(vkDeviceWaitIdle, VkResult, (VkDevice d), (d)) \
    X(vkWaitForFences, VkResult, (VkDevice d, uint32_t n, const VkFence *f, VkBool32 all, uint64_t t), (d, n, f, all, t)) \
    X(vkEnumeratePhysicalDevices, VkResult, (VkInstance i, uint32_t *n, VkPhysicalDevice *out), (i, n, out)) \
    X(vkCreatePipelineCache, VkResult, (VkDevice d, const VkPipelineCacheCreateInfo *ci, const VkAllocationCallbacks *a, VkPipelineCache *out), (d, ci, NULL, out))
#define UNPAREN(...) __VA_ARGS__
#define FP_WRAP(f, ret, params, args) static PFN_##f fpreal_##f;                                     \
    static ret fp_##f params __attribute__((used));                                                   \
    static ret fp_##f params { FP_IN; ret r = fpreal_##f args; FP_OUT; return r; }                   \
    GUEST_BIGSTACK(fp_##f)
GUEST_FP(FP_WRAP)
#undef FP_WRAP
// vkCreateShaderModule: the fixes above, and the code kept for the scaled vertex input rewrite where the driver needs it (vka_guest_fix.h gx_shader_made)
static PFN_vkCreateShaderModule fpreal_vkCreateShaderModule;
static VkResult fp_vkCreateShaderModule(VkDevice d, const VkShaderModuleCreateInfo *ci, const VkAllocationCallbacks *a, VkShaderModule *out) __attribute__((used));
static VkResult fp_vkCreateShaderModule(VkDevice d, const VkShaderModuleCreateInfo *ci, const VkAllocationCallbacks *a, VkShaderModule *out) {
    const VkShaderModuleCreateInfo *c = spv_ubo_nonuniform(spv_fix_strides(ci));
    FP_IN; VkResult r = fpreal_vkCreateShaderModule(d, c, NULL, out); FP_OUT;
    if (r == VK_SUCCESS && out) gx_shader_made(*out, c);
    return r;
}
GUEST_BIGSTACK(fp_vkCreateShaderModule)
// PEANUTS (Hades): submissions and queue waits hold their queue's lock (queue_lock below): the host's present copy may go on another queue than the
// present's (Hades presents on Turnip's queue family 1, which runs no commands), one the game may be submitting to from another thread
static pthread_mutex_t *queue_lock(VkQueue q);
static PFN_vkQueueSubmit fpreal_vkQueueSubmit; static PFN_vkQueueWaitIdle fpreal_vkQueueWaitIdle;
static VkResult fp_vkQueueSubmit(VkQueue q, uint32_t n, const VkSubmitInfo *s, VkFence f) __attribute__((used));
static VkResult fp_vkQueueSubmit(VkQueue q, uint32_t n, const VkSubmitInfo *s, VkFence f) {
    gx_twin_sync();   // R4G4 twins whose source bytes changed (vka_guest_fix.h)
    VkSubmitInfo *sv = NULL; VkCommandBuffer *cbv = NULL;
    if (gx_late_splice(n, s, &sv, &cbv)) s = sv;   // the side buffers of commands recorded after vkEndCommandBuffer
    pthread_mutex_t *m = queue_lock(q); pthread_mutex_lock(m);
    FP_IN; VkResult r = fpreal_vkQueueSubmit(q, n, s, f); FP_OUT;
    pthread_mutex_unlock(m); free(sv); free(cbv); return r;
}
GUEST_BIGSTACK(fp_vkQueueSubmit)
static VkResult fp_vkQueueWaitIdle(VkQueue q) __attribute__((used));
static VkResult fp_vkQueueWaitIdle(VkQueue q) {
    pthread_mutex_t *m = queue_lock(q); pthread_mutex_lock(m);
    FP_IN; VkResult r = fpreal_vkQueueWaitIdle(q); FP_OUT;
    pthread_mutex_unlock(m); return r;
}
GUEST_BIGSTACK(fp_vkQueueWaitIdle)
// PEANUTS: the guest's pipelines kept between runs. A guest Vulkan game compiles its pipelines on the phone as it meets them, and the driver's work was lost at
// every exit: the same places stuttered again on each run. One pipeline cache of the host's own, read from $DM_TEMP/guest_vk_pipelines[-<driver>].bin (the
// game's own folder) at vkCreateDevice, is given to every pipeline the game makes, in place of the cache the game passes (an empty one on the Switch's
// driver, an optimization only: a game reading its cache's data back gets what it put in, none); a thread writes it back (a temporary file renamed over it) every
// 20 s after new pipelines were made. A file of another driver or GPU is left out (its header's IDs). DM_VK_GUEST_PCACHE=0 (Game settings › Shader cache, per
// game; restart): no cache, as before
static struct { VkDevice dev; VkPipelineCache pc; char path[1024]; _Atomic int dirty; int gap; size_t bytes; PFN_vkGetPipelineCacheData get; } GPC;
static pthread_mutex_t gpc_mu = PTHREAD_MUTEX_INITIALIZER;   // 3DECKER-NX: the saving thread against the device going
// 3DECKER-NX: DM_VK_GUEST_DEVS=1 (at start; default 0, on by the profiles of Trails from Zero and Trails to Azure): the game's devices are kept apart (vka_guest_devs.h).
// 0: one device and one physical device, the last made, and no wrapper of vkDestroyDevice, as 2.1.4
static int devs_on(void) { static _Atomic int on = -1; int v = atomic_load(&on); if (v < 0) { const char *e = getenv("DM_VK_GUEST_DEVS"); atomic_store(&on, v = e && atoi(e) > 0); } return v; }
static VkPipelineCache gpc_for(VkDevice d, VkPipelineCache c) {
    if (!GPC.pc || d != GPC.dev) return c;
    atomic_store_explicit(&GPC.dirty, 1, memory_order_relaxed);
    return GPC.pc;
}
static void gpc_save(void) {
    size_t n = 0;
    FP_IN; VkResult r = GPC.get(GPC.dev, GPC.pc, &n, NULL); FP_OUT;
    if (r != VK_SUCCESS || n <= 32 || n == GPC.bytes || n > (768u << 20)) return;   // (the same size: nothing new kept by the driver)
    void *data = malloc(n);
    if (!data) return;
    uint64_t t0 = now_ns();
    { FP_IN; r = GPC.get(GPC.dev, GPC.pc, &n, data); FP_OUT; }
    char tmp[1100]; snprintf(tmp, sizeof tmp, "%s.tmp", GPC.path);
    FILE *f = r == VK_SUCCESS || r == VK_INCOMPLETE ? fopen(tmp, "wb") : NULL;
    // 3DECKER-NX: in pieces with rests (vka_pcwrite.h, DM_VK_PCACHE_PACE), and on the storage before it replaces the file
    vka_pcw_pace pace = {VKA_ENV("DM_VK_PCACHE_PACE", 25), NULL, 1, 0};
    int ok = f && vka_pcw_write(f, data, n, &pace) && !fflush(f) && !fsync(fileno(f));
    if (f && fclose(f)) ok = 0;
    if (ok && rename(tmp, GPC.path)) ok = 0;
    int gap = vka_pcw_gap_s(pace.paced_ns); GPC.gap = gap > 120 ? 120 : gap;   // (no save at the end here: two minutes at most)
    if (!ok) { unlink(tmp); VRED("guest pipeline cache %s: not saved (%zu bytes)", GPC.path, n); }
    else { static int told; if (told++ < 20) VLOG("guest pipeline cache %s: %zu bytes saved (%.0f ms)", GPC.path, n, (now_ns() - t0) / 1e6); GPC.bytes = n; }
    free(data);
}
static void *gpc_main(void *arg) {
    (void)arg;
    pthread_setname_np(pthread_self(), "guest-pcache");
    for (;;) {
        sleep(20); if (GPC.gap > 20) sleep((unsigned)GPC.gap - 20);
        if (!atomic_exchange_explicit(&GPC.dirty, 0, memory_order_relaxed)) continue;
        if (!devs_on()) { gpc_save(); continue; }   // 3DECKER-NX: this and the next line
        pthread_mutex_lock(&gpc_mu); if (GPC.pc) gpc_save(); pthread_mutex_unlock(&gpc_mu);
    }
    return NULL;
}
static void gpc_open(VkPhysicalDevice p, VkDevice dev) {
    const char *e = getenv("DM_VK_GUEST_PCACHE"), *t = getenv("DM_TEMP");
    if ((e && !strcmp(e, "0")) || !t || !*t || GPC.pc) { if (e && !strcmp(e, "0")) VLOG("guest pipeline cache: off (DM_VK_GUEST_PCACHE=0)"); return; }
    const char *dt = vka_driver_tag();
    snprintf(GPC.path, sizeof GPC.path, "%s/guest_vk_pipelines%s%s.bin", t, dt ? "-" : "", dt ? dt : "");
    PFN_vkCreatePipelineCache create = (PFN_vkCreatePipelineCache)real_gdpa(dev, "vkCreatePipelineCache");
    GPC.get = (PFN_vkGetPipelineCacheData)real_gdpa(dev, "vkGetPipelineCacheData");
    PFN_vkGetPhysicalDeviceProperties props = (PFN_vkGetPhysicalDeviceProperties)dlsym(loader, "vkGetPhysicalDeviceProperties");
    if (!create || !GPC.get || !props) return;
    void *data = NULL; size_t n = 0;
    FILE *f = fopen(GPC.path, "rb");
    if (f) {
        fseek(f, 0, SEEK_END); long sz = ftell(f); fseek(f, 0, SEEK_SET);
        if (sz > 32 && sz < (768l << 20) && (data = malloc((size_t)sz)) && fread(data, 1, (size_t)sz, f) == (size_t)sz) n = (size_t)sz;
        fclose(f);
    }
    if (n) {   // the header names the GPU and the driver's cache version: another one's is left out (the driver would ignore it too)
        VkPhysicalDeviceProperties pp; { FP_IN; props(p, &pp); FP_OUT; }
        uint32_t hl, ver, vendor, devid; memcpy(&hl, data, 4); memcpy(&ver, (uint8_t *)data + 4, 4); memcpy(&vendor, (uint8_t *)data + 8, 4); memcpy(&devid, (uint8_t *)data + 12, 4);
        if (hl < 32 || ver != VK_PIPELINE_CACHE_HEADER_VERSION_ONE || vendor != pp.vendorID || devid != pp.deviceID || memcmp((uint8_t *)data + 16, pp.pipelineCacheUUID, VK_UUID_SIZE)) {
            VLOG("guest pipeline cache %s is another driver's: started empty", GPC.path); n = 0;
        }
    }
    VkPipelineCacheCreateInfo ci = {.sType = VK_STRUCTURE_TYPE_PIPELINE_CACHE_CREATE_INFO, .initialDataSize = n, .pInitialData = n ? data : NULL};
    VkResult r; { FP_IN; r = create(dev, &ci, NULL, &GPC.pc); FP_OUT; }
    if (r != VK_SUCCESS && n) { ci.initialDataSize = 0; ci.pInitialData = NULL; n = 0; FP_IN; r = create(dev, &ci, NULL, &GPC.pc); FP_OUT; }
    free(data);
    if (r != VK_SUCCESS) { GPC.pc = VK_NULL_HANDLE; VRED("guest pipeline cache: vkCreatePipelineCache %d: pipelines are made without one", r); return; }
    GPC.dev = dev; GPC.bytes = n;
    VLOG("guest pipeline cache %s: %zu bytes read%s", GPC.path, n, n ? " (pipelines of earlier runs)" : "");
    static int started; pthread_t th;   // 3DECKER-NX: one thread, when a second device takes the cache
    if (!(devs_on() && started) && !pthread_create(&th, NULL, gpc_main, NULL)) { started = 1; pthread_detach(th); }
}

// vkCreateDevice also remembers the device's physical device: the swapchain wrapper checks the game's transform and alpha against the Android surface.
static PFN_vkCreateDevice fpreal_vkCreateDevice;
static VkPhysicalDevice last_physical; static VkDevice last_device;   // of the last made, with DM_VK_GUEST_DEVS the newest live one
static VkPhysicalDevice phys_of(VkDevice d) { return devs_on() ? (VkPhysicalDevice)guest_devs_phys(d) : last_physical; }   // 3DECKER-NX

// PEANUTS: frame generation on a guest Vulkan game's own device (Lossless Scaling's LSFG, as vka_framegen.c on the replay's; the present below, "Frame generation").
// The chain's shaders need shaderFloat16, shaderStorageImageExtendedFormats, shaderStorageImageWriteWithoutFormat, null descriptors (VK_EXT_robustness2) and storage
// images of RGBA8, R8 and RGBA16F; the present paces with VK_GOOGLE_display_timing. They are asked for at vkCreateDevice only when frame generation is on as the game
// starts (DM_LSFG=1, the launcher's setting) and the user's Lossless.dll was found (DM_LSFG_DLL): set on the game's own structures for the call (and put back), or
// structures put in front of its chain, with their extensions. A game started with frame generation off gets its device exactly as it asked
int vka_fg_settings(int *mult, int *target, int *flow);
void vka_fg_report(int state, const char *why);
static struct { int ok, timing, told; } gfg;   // ok: the device has what the chain needs; timing: VK_GOOGLE_display_timing is on; told: the status says why not
static pthread_mutex_t fps_mu = PTHREAD_MUTEX_INITIALIZER;   // vka_fps_note normally has one present thread; Vulkan permits several queues, and frame generation presents on its own
static uint32_t fg_extra_images(void);   // (the present, below)
static void fg_free_for(VkDevice d);
static void fg_idle(void);
struct GSwap;
static void fgw_flush(struct GSwap *s);   // frame generation's present thread is done with s and drops what it still has of it (under present_mu)
#ifdef NX_LSFG
static VkResult fgw_acquire(struct GSwap *s, uint64_t timeout, VkSemaphore sem, VkFence f, uint32_t *image);
#endif
#ifdef NX_LSFG
typedef struct {
    VkPhysicalDeviceFeatures feats; VkPhysicalDeviceShaderFloat16Int8Features f16; VkPhysicalDeviceRobustness2FeaturesEXT rb2;
    const char **names; VkBool32 *flag[6]; VkBool32 was[6]; int nflag, timing;
} fg_prep;
static void fg_set(fg_prep *x, VkBool32 *f) { if (x->nflag < 6) { x->flag[x->nflag] = f; x->was[x->nflag++] = *f; } *f = VK_TRUE; }
static void fg_unset(fg_prep *x) { while (x->nflag) { x->nflag--; *x->flag[x->nflag] = x->was[x->nflag]; } free(x->names); x->names = NULL; }
static int has_name(const char *const *l, uint32_t n, const char *s) { for (uint32_t i = 0; i < n; i++) if (!strcmp(l[i], s)) return 1; return 0; }
// 1: nci now asks for what frame generation needs (fg_unset after the call); 0: it is unchanged, with the reason in the log
static int fg_prepare(VkPhysicalDevice p, VkDeviceCreateInfo *nci, fg_prep *x, uint32_t dev_api, PFN_vkGetPhysicalDeviceFeatures2 feats2, PFN_vkEnumerateDeviceExtensionProperties dexts) {
    const char *dll = getenv("DM_LSFG_DLL");
    if (!vka_fg_settings(NULL, NULL, NULL)) return 0;
    if (!dll || !*dll) { gfg.told = 1; vka_fg_report(-1, "no Lossless.dll (the launcher looks in Documents/Emulation/bios, Switch2 and the app's files; or pick it in the launcher)"); return 0; }
    memset(x, 0, sizeof *x);
    uint32_t n = 0; FP_IN; dexts(p, NULL, &n, NULL); FP_OUT;
    VkExtensionProperties *ep = n ? calloc(n, sizeof *ep) : NULL; int sup_rb2 = 0, sup_f16 = 0, sup_timing = 0;
    if (ep) { FP_IN; dexts(p, NULL, &n, ep); FP_OUT;
        for (uint32_t i = 0; i < n; i++) { sup_rb2 |= !strcmp(ep[i].extensionName, VK_EXT_ROBUSTNESS_2_EXTENSION_NAME); sup_f16 |= !strcmp(ep[i].extensionName, VK_KHR_SHADER_FLOAT16_INT8_EXTENSION_NAME);
            sup_timing |= !strcmp(ep[i].extensionName, VK_GOOGLE_DISPLAY_TIMING_EXTENSION_NAME); } }
    free(ep);
    int core12 = guest_instance_api >= VK_API_VERSION_1_2 && dev_api >= VK_API_VERSION_1_2;
    VkPhysicalDeviceRobustness2FeaturesEXT qr = {.sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_ROBUSTNESS_2_FEATURES_EXT};
    VkPhysicalDeviceShaderFloat16Int8Features qf = {.sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_SHADER_FLOAT16_INT8_FEATURES, .pNext = sup_rb2 ? &qr : NULL};
    VkPhysicalDeviceFeatures2 f2 = {.sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_FEATURES_2, .pNext = (core12 || sup_f16) ? (void *)&qf : sup_rb2 ? (void *)&qr : NULL};
    { FP_IN; feats2(p, &f2); FP_OUT; }
    const char *miss = !sup_rb2 || !qr.nullDescriptor ? "null descriptors (VK_EXT_robustness2)" : !(core12 || sup_f16) || !qf.shaderFloat16 ? "shaderFloat16"
                     : !f2.features.shaderStorageImageExtendedFormats ? "shaderStorageImageExtendedFormats" : !f2.features.shaderStorageImageWriteWithoutFormat ? "shaderStorageImageWriteWithoutFormat" : NULL;
    VkFormat fmts[3] = {VK_FORMAT_R8G8B8A8_UNORM, VK_FORMAT_R8_UNORM, VK_FORMAT_R16G16B16A16_SFLOAT};
    PFN_vkGetPhysicalDeviceFormatProperties fprops = (PFN_vkGetPhysicalDeviceFormatProperties)dlsym(loader, "vkGetPhysicalDeviceFormatProperties");
    for (int i = 0; i < 3 && !miss; i++) {
        VkFormatProperties fp = {0}; if (fprops) { FP_IN; fprops(p, fmts[i], &fp); FP_OUT; }
        if (!(fp.optimalTilingFeatures & VK_FORMAT_FEATURE_STORAGE_IMAGE_BIT) || !(fp.optimalTilingFeatures & VK_FORMAT_FEATURE_SAMPLED_IMAGE_FILTER_LINEAR_BIT)) miss = "storage images of R8, RGBA8 or RGBA16F";
    }
    if (miss) { char b[160]; snprintf(b, sizeof b, "the GPU lacks %s", miss); gfg.told = 1; vka_fg_report(-1, b); VRED("guest frame generation unavailable: %s", b); return 0; }
    // the core features: on the game's VkPhysicalDeviceFeatures2 if it chains one, else on (a copy of) pEnabledFeatures
    VkPhysicalDeviceFeatures2 *gf2 = NULL; VkPhysicalDeviceVulkan12Features *g12 = NULL; VkPhysicalDeviceShaderFloat16Int8Features *gf16 = NULL; VkPhysicalDeviceRobustness2FeaturesEXT *grb2 = NULL;
    for (VkBaseOutStructure *s = (VkBaseOutStructure *)nci->pNext; s; s = s->pNext)
        if (s->sType == VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_FEATURES_2) gf2 = (VkPhysicalDeviceFeatures2 *)s;
        else if (s->sType == VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_2_FEATURES) g12 = (VkPhysicalDeviceVulkan12Features *)s;
        else if (s->sType == VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_SHADER_FLOAT16_INT8_FEATURES) gf16 = (VkPhysicalDeviceShaderFloat16Int8Features *)s;
        else if (s->sType == VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_ROBUSTNESS_2_FEATURES_EXT) grb2 = (VkPhysicalDeviceRobustness2FeaturesEXT *)s;
    if (gf2) { fg_set(x, &gf2->features.shaderStorageImageExtendedFormats); fg_set(x, &gf2->features.shaderStorageImageWriteWithoutFormat); }
    else { if (nci->pEnabledFeatures) x->feats = *nci->pEnabledFeatures; x->feats.shaderStorageImageExtendedFormats = x->feats.shaderStorageImageWriteWithoutFormat = VK_TRUE; nci->pEnabledFeatures = &x->feats; }
    int add_f16 = 0, add_rb2 = !has_name(nci->ppEnabledExtensionNames, nci->enabledExtensionCount, VK_EXT_ROBUSTNESS_2_EXTENSION_NAME);
    if (g12) fg_set(x, &g12->shaderFloat16);
    else if (gf16) fg_set(x, &gf16->shaderFloat16);
    else { x->f16 = (VkPhysicalDeviceShaderFloat16Int8Features){.sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_SHADER_FLOAT16_INT8_FEATURES, .pNext = (void *)nci->pNext, .shaderFloat16 = VK_TRUE}; nci->pNext = &x->f16; }
    if (!g12 && !core12) add_f16 = !has_name(nci->ppEnabledExtensionNames, nci->enabledExtensionCount, VK_KHR_SHADER_FLOAT16_INT8_EXTENSION_NAME);
    if (grb2) fg_set(x, &grb2->nullDescriptor);
    else { x->rb2 = (VkPhysicalDeviceRobustness2FeaturesEXT){.sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_ROBUSTNESS_2_FEATURES_EXT, .pNext = (void *)nci->pNext, .nullDescriptor = VK_TRUE}; nci->pNext = &x->rb2; }
    x->timing = sup_timing;
    int add_timing = sup_timing && !has_name(nci->ppEnabledExtensionNames, nci->enabledExtensionCount, VK_GOOGLE_DISPLAY_TIMING_EXTENSION_NAME);
    if (add_f16 || add_rb2 || add_timing) {
        x->names = malloc((nci->enabledExtensionCount + 3) * sizeof *x->names);
        if (!x->names) { fg_unset(x); return 0; }
        uint32_t k = 0; for (uint32_t i = 0; i < nci->enabledExtensionCount; i++) x->names[k++] = nci->ppEnabledExtensionNames[i];
        if (add_f16) x->names[k++] = VK_KHR_SHADER_FLOAT16_INT8_EXTENSION_NAME;
        if (add_rb2) x->names[k++] = VK_EXT_ROBUSTNESS_2_EXTENSION_NAME;
        if (add_timing) x->names[k++] = VK_GOOGLE_DISPLAY_TIMING_EXTENSION_NAME;
        nci->enabledExtensionCount = k; nci->ppEnabledExtensionNames = x->names;
    }
    return 1;
}
#endif
// The Switch's queues for the guest (DM_VK_GUEST_QUEUES=<n>, default 16, restart; 0: the driver's own counts). The Switch's driver has 16 queues in its
// graphics family (seedds/nxnative's host says the same); Turnip and Qualcomm's driver have 1. A queue family the driver lists with graphics or compute
// is told to the guest (vkGetPhysicalDeviceQueueFamilyProperties[2], direct imports) with at least n queues. vkCreateDevice asks the driver for at most
// its own count, and the guest's queue i of a family is the driver's queue i modulo its count: two guest queues may be one, and submissions to it hold
// its lock (queue_lock). A guest that asks for one queue, as every guest Vulkan game before Nintendo 64 – Nintendo Switch Online, gets what it got
enum { QFAM_MAX = 16 };
static uint32_t qfam_real[QFAM_MAX];   // the driver's queue count of each family, from the device's creation (0: not known: the index goes through)
static uint32_t guest_queues(void) { int n = VKA_ENV("DM_VK_GUEST_QUEUES", 16); return n > 0 ? (uint32_t)(n > 64 ? 64 : n) : 0; }
static void qfam_view(VkQueueFamilyProperties *f, uint32_t n) {   // the guest's view of the driver's families (f: n of them)
    uint32_t want = guest_queues();
    for (uint32_t i = 0; i < n && want; i++)
        if ((f[i].queueFlags & (VK_QUEUE_GRAPHICS_BIT | VK_QUEUE_COMPUTE_BIT)) && f[i].queueCount < want) f[i].queueCount = want;
}
static uint32_t qfam_index(uint32_t family, uint32_t index) { return family < QFAM_MAX && qfam_real[family] ? index % qfam_real[family] : index; }

static VkResult fp_vkCreateDevice(VkPhysicalDevice p, const VkDeviceCreateInfo *ci, const VkAllocationCallbacks *a, VkDevice *out) __attribute__((used));
static VkResult fp_vkCreateDevice(VkPhysicalDevice p, const VkDeviceCreateInfo *ci, const VkAllocationCallbacks *a, VkDevice *out) {
    // shaderUniformBufferArrayNonUniformIndexing on, for spv_ubo_nonuniform: set on the guest's own Vulkan12Features or DescriptorIndexingFeatures
    // for the call (and put back), or a DescriptorIndexingFeatures put in front of its chain (with VK_EXT_descriptor_indexing and VK_KHR_maintenance3
    // added where Vulkan 1.2 is not there for both the instance and the device). Only where the driver lists the feature; DM_VK_UBO_NONUNIFORM=0: not
    // (a default gate: a game whose baseline is below its epoch keeps 0)
    VkDeviceCreateInfo nci; VkPhysicalDeviceDescriptorIndexingFeatures dif = { .sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_DESCRIPTOR_INDEXING_FEATURES };
    const char **names = NULL; VkBool32 *flag = NULL, was = VK_FALSE; int nu = 0;
    if (ci) nci = *ci;
    // Queues: at most the driver's own count of each family (the guest was told more: guest_queues)
    VkDeviceQueueCreateInfo qci[QFAM_MAX]; int qclamped = 0;
    PFN_vkGetPhysicalDeviceQueueFamilyProperties qfp = (PFN_vkGetPhysicalDeviceQueueFamilyProperties)dlsym(loader, "vkGetPhysicalDeviceQueueFamilyProperties");
    if (ci && qfp && ci->queueCreateInfoCount <= QFAM_MAX) {
        VkQueueFamilyProperties fam[QFAM_MAX]; uint32_t nf = QFAM_MAX;
        { FP_IN; qfp(p, &nf, fam); FP_OUT; }
        for (uint32_t i = 0; i < QFAM_MAX; i++) qfam_real[i] = i < nf ? fam[i].queueCount : 0;
        for (uint32_t i = 0; i < ci->queueCreateInfoCount; i++) {
            qci[i] = ci->pQueueCreateInfos[i];
            uint32_t f = qci[i].queueFamilyIndex;
            if (f < nf && fam[f].queueCount && qci[i].queueCount > fam[f].queueCount) {
                VLOG("guest vkCreateDevice: family %u: %u queues asked, the driver has %u: guest queue i is the driver's i mod %u", f, qci[i].queueCount, fam[f].queueCount, fam[f].queueCount);
                qci[i].queueCount = fam[f].queueCount; qclamped = 1;
            }
        }
        if (qclamped) nci.pQueueCreateInfos = qci;
    }
    int want_nu = VKA_ENV("DM_VK_UBO_NONUNIFORM", 1);
    // (only where the guest's instance answers it: Android's loader jumps to 0 on an instance of Vulkan 1.0 without VK_KHR_get_physical_device_properties2)
    PFN_vkGetPhysicalDeviceFeatures2 feats2 = guest_instance_props2 ? (PFN_vkGetPhysicalDeviceFeatures2)dlsym(loader, "vkGetPhysicalDeviceFeatures2") : NULL;
    PFN_vkGetPhysicalDeviceProperties props = (PFN_vkGetPhysicalDeviceProperties)dlsym(loader, "vkGetPhysicalDeviceProperties");
    PFN_vkEnumerateDeviceExtensionProperties dexts = (PFN_vkEnumerateDeviceExtensionProperties)dlsym(loader, "vkEnumerateDeviceExtensionProperties");
    if (ci && want_nu && feats2 && props && dexts) {
        VkPhysicalDeviceDescriptorIndexingFeatures q = { .sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_DESCRIPTOR_INDEXING_FEATURES };
        VkPhysicalDeviceFeatures2 f2 = { .sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_FEATURES_2, .pNext = &q };
        { FP_IN; feats2(p, &f2); FP_OUT; }
        VkPhysicalDeviceProperties pp; { FP_IN; props(p, &pp); FP_OUT; }
        if (!q.shaderUniformBufferArrayNonUniformIndexing) VRED("guest vkCreateDevice: the driver has no shaderUniformBufferArrayNonUniformIndexing: uniform block arrays stay unmarked");
        else {
            for (VkBaseOutStructure *s = (VkBaseOutStructure *)ci->pNext; s && !flag; s = s->pNext)
                if (s->sType == VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_2_FEATURES) flag = &((VkPhysicalDeviceVulkan12Features *)s)->shaderUniformBufferArrayNonUniformIndexing;
                else if (s->sType == VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_DESCRIPTOR_INDEXING_FEATURES) flag = &((VkPhysicalDeviceDescriptorIndexingFeatures *)s)->shaderUniformBufferArrayNonUniformIndexing;
            if (flag) { was = *flag; *flag = VK_TRUE; nu = 1; }
            else {
                int has_di = 0, has_m3 = 0;
                for (uint32_t i = 0; i < ci->enabledExtensionCount; i++) {
                    has_di |= !strcmp(ci->ppEnabledExtensionNames[i], VK_EXT_DESCRIPTOR_INDEXING_EXTENSION_NAME);
                    has_m3 |= !strcmp(ci->ppEnabledExtensionNames[i], VK_KHR_MAINTENANCE_3_EXTENSION_NAME);
                }
                int core12 = guest_instance_api >= VK_API_VERSION_1_2 && pp.apiVersion >= VK_API_VERSION_1_2;
                int ok = core12 || has_di;
                if (!ok) {   // the extension, where the driver lists it (and maintenance3, which it needs before Vulkan 1.1)
                    uint32_t n = 0; FP_IN; dexts(p, NULL, &n, NULL); FP_OUT;
                    VkExtensionProperties *ep = n ? calloc(n, sizeof *ep) : NULL; int sup_di = 0, sup_m3 = 0;
                    if (ep) { FP_IN; dexts(p, NULL, &n, ep); FP_OUT;
                        for (uint32_t i = 0; i < n; i++) { sup_di |= !strcmp(ep[i].extensionName, VK_EXT_DESCRIPTOR_INDEXING_EXTENSION_NAME); sup_m3 |= !strcmp(ep[i].extensionName, VK_KHR_MAINTENANCE_3_EXTENSION_NAME); } }
                    free(ep);
                    int need_m3 = !has_m3 && (guest_instance_api < VK_API_VERSION_1_1 || pp.apiVersion < VK_API_VERSION_1_1);
                    if (sup_di && (!need_m3 || sup_m3) && (names = malloc((ci->enabledExtensionCount + 2) * sizeof *names))) {
                        uint32_t k = 0; for (uint32_t i = 0; i < ci->enabledExtensionCount; i++) names[k++] = ci->ppEnabledExtensionNames[i];
                        names[k++] = VK_EXT_DESCRIPTOR_INDEXING_EXTENSION_NAME; if (need_m3) names[k++] = VK_KHR_MAINTENANCE_3_EXTENSION_NAME;
                        nci.enabledExtensionCount = k; nci.ppEnabledExtensionNames = names; ok = 1;
                    }
                }
                if (ok) { dif.pNext = (void *)ci->pNext; dif.shaderUniformBufferArrayNonUniformIndexing = VK_TRUE; nci.pNext = &dif; nu = 1; }
                else VRED("guest vkCreateDevice: no Vulkan 1.2 and no VK_EXT_descriptor_indexing to enable: uniform block arrays stay unmarked");
            }
        }
    }
    int fgp = 0;
#ifdef NX_LSFG
    fg_prep fx;
    if (ci && feats2 && props && dexts) { VkPhysicalDeviceProperties pp; { FP_IN; props(p, &pp); FP_OUT; } fgp = fg_prepare(p, &nci, &fx, pp.apiVersion, feats2, dexts); }
#endif
    FP_IN; VkResult r = fpreal_vkCreateDevice(p, ci ? &nci : ci, NULL, out); FP_OUT;
    if (flag) *flag = was;
#ifdef NX_LSFG
    if (fgp) fg_unset(&fx);
#endif
    free(names);
    if ((nu || fgp) && r != VK_SUCCESS) {   // the guest's own create info, as it gave it
        VRED("guest vkCreateDevice: %d with%s%s: again as the game asked", r, nu ? " shaderUniformBufferArrayNonUniformIndexing on" : "", fgp ? " frame generation's features" : "");
        if (fgp) { gfg.told = 1; vka_fg_report(-1, "the GPU refused the device with frame generation's features"); }
        VkDeviceCreateInfo oci = *ci; if (qclamped) oci.pQueueCreateInfos = qci;
        FP_IN; r = fpreal_vkCreateDevice(p, &oci, NULL, out); FP_OUT; nu = 0; fgp = 0;
    }
    ubo_nonuniform = nu && r == VK_SUCCESS;
    gfg.ok = fgp && r == VK_SUCCESS;
#ifdef NX_LSFG
    gfg.timing = gfg.ok && fx.timing;
#endif
    VLOG("guest vkCreateDevice: %d (%u queue families, %u extensions; uniform block arrays marked NonUniform: %s, frame generation: %s, instance API 0x%x)", r, ci ? ci->queueCreateInfoCount : 0,
         ci ? ci->enabledExtensionCount : 0, ubo_nonuniform ? "yes" : "no", gfg.ok ? (gfg.timing ? "ready, display timing" : "ready") : "no", guest_instance_api);
    if (r == VK_SUCCESS) {
        last_physical = p; last_device = *out;
        if (devs_on()) { guest_devs_add(*out, p); pthread_mutex_lock(&gpc_mu); gpc_open(p, *out); pthread_mutex_unlock(&gpc_mu); }   // 3DECKER-NX
        else gpc_open(p, *out);
    }
    // 3DECKER-NX: what Turnip got from the launcher (a game option such as Super Mario Galaxy's sysmem, Turnip render mode, a line of the player's); the host
    // device's line (vka_dev.c) never runs for a guest Vulkan game. Only Turnip reads TU_DEBUG
    if (r == VK_SUCCESS && getenv("TU_AUTOTUNE_ALGO")) VLOG("guest vkCreateDevice: TU_AUTOTUNE_ALGO=%s (read by Turnip only)", getenv("TU_AUTOTUNE_ALGO"));   // 3DECKER-NX
    if (r == VK_SUCCESS && getenv("TU_DEBUG")) VLOG("guest vkCreateDevice: TU_DEBUG=%s (read by Turnip only)", getenv("TU_DEBUG"));
    return r;
}
GUEST_BIGSTACK(fp_vkCreateDevice)
#define GUEST_WSI(X) X(vkQueuePresentKHR) X(vkCreateSwapchainKHR) X(vkDestroySwapchainKHR) X(vkDestroySurfaceKHR) X(vkAcquireNextImageKHR) \
    X(vkGetPhysicalDeviceSurfaceSupportKHR) X(vkGetPhysicalDeviceSurfaceCapabilitiesKHR) X(vkGetPhysicalDeviceSurfaceFormatsKHR) X(vkGetPhysicalDeviceSurfacePresentModesKHR) \
    X(vkGetSwapchainImagesKHR) X(vkGetDeviceQueue)
#define DECLARE(f) static PFN_##f real_##f;
GUEST_WSI(DECLARE)
#undef DECLARE
static pthread_once_t once = PTHREAD_ONCE_INIT;

static void load_noalloc(void);
static void gx_load(void);
static void load_proxy(void);
static void load_diag(void);
static int diag_first(const char *a, const char *b, long c);
static void diag_result(const char *name, VkResult r, const char *what);
static void open_loader(void) {
    loader = vka_driver_open();
    if (!loader) loader = dlopen("libvulkan.so", RTLD_NOW | RTLD_LOCAL);
    if (!loader) die("[RED] guest Vulkan: cannot open Android's Vulkan loader: %s", dlerror());
    gipa = (PFN_vkGetInstanceProcAddr)dlsym(loader, "vkGetInstanceProcAddr");
    create_instance = (PFN_vkCreateInstance)dlsym(loader, "vkCreateInstance");
    enumerate_extensions = (PFN_vkEnumerateInstanceExtensionProperties)dlsym(loader, "vkEnumerateInstanceExtensionProperties");
    compile_pipelines = (PFN_vkCreateGraphicsPipelines)dlsym(loader, "vkCreateGraphicsPipelines");
    if (!compile_pipelines) die("[RED] guest Vulkan: selected loader lacks vkCreateGraphicsPipelines");
    real_gdpa = (PFN_vkGetDeviceProcAddr)dlsym(loader, "vkGetDeviceProcAddr");
#define LOADFP(f, ret, params, args) fpreal_##f = (PFN_##f)dlsym(loader, #f); if (!fpreal_##f) die("[RED] guest Vulkan: selected loader lacks " #f);
    GUEST_FP(LOADFP)
    LOADFP(vkCreateDevice, , , )
    LOADFP(vkQueueSubmit, , , )
    LOADFP(vkQueueWaitIdle, , , )
    LOADFP(vkCreateShaderModule, , , )
#undef LOADFP
#define LOAD(f) real_##f = (PFN_##f)dlsym(loader, #f); if (!real_##f) die("[RED] guest Vulkan: selected loader lacks " #f);
    GUEST_WSI(LOAD)
#undef LOAD
    if (!gipa || !create_instance || !enumerate_extensions) die("[RED] guest Vulkan: selected loader lacks Vulkan instance dispatch");
    load_noalloc();
    gx_load();
    load_proxy();
    load_diag();
    VLOG("guest Vulkan: Android loader (%s), mapping VI surfaces to the game window", vka_driver_tag() ? vka_driver_tag() : "system");
}

static VkResult enumerate(const char *layer, uint32_t *count, VkExtensionProperties *props) {
    uint32_t asked = count ? *count : 0;
    if (DM_GAME_VK_VI_LAYER && count && guest_layer_ours(layer)) { *count = 0; return VK_SUCCESS; }   // 3DECKER-NX: the layer of dg_vkEnumerateInstanceLayerProperties adds none
    VkResult r = enumerate_extensions(layer, count, props);
    if (props && (r == VK_SUCCESS || r == VK_INCOMPLETE)) guest_extension_names(props, *count);
    if (diag_first("call", "vkEnumerateInstanceExtensionProperties", (layer ? 2 : 0) | (props != NULL)))
        VLOG("guest vkEnumerateInstanceExtensionProperties (%s%s%s): %d, %u (room for %u)", props ? "list" : "count", layer ? ", layer " : "", layer ? layer : "", r, count ? *count : 0, asked);
    diag_result("vkEnumerateInstanceExtensionProperties", r, layer ? layer : NULL);
    return r;
}

static VkResult create(const VkInstanceCreateInfo *in, const VkAllocationCallbacks *alloc, VkInstance *instance) {
    const char *local[8], **names = local;
    if (in->enabledExtensionCount > sizeof local / sizeof *local) {
        names = malloc((size_t)in->enabledExtensionCount * sizeof *names);
        if (!names) return VK_ERROR_OUT_OF_HOST_MEMORY;
    }
    for (uint32_t i = 0; i < in->enabledExtensionCount; ++i) names[i] = android_extension_name(in->ppEnabledExtensionNames[i]);
    VkInstanceCreateInfo ci = *in;
    ci.ppEnabledExtensionNames = names;
    const char *layer_local[8], **layers = layer_local;   // less the Switch's own VK_LAYER_NN_* layers (vka_guest_layers.h)
    if (in->enabledLayerCount > sizeof layer_local / sizeof *layer_local) {
        layers = malloc((size_t)in->enabledLayerCount * sizeof *layers);
        if (!layers) { if (names != local) free(names); return VK_ERROR_OUT_OF_HOST_MEMORY; }
    }
    ci.enabledLayerCount = guest_layers_keep(in->ppEnabledLayerNames, in->enabledLayerCount, layers);
    ci.ppEnabledLayerNames = ci.enabledLayerCount ? layers : NULL;
    if (ci.enabledLayerCount != in->enabledLayerCount && diag_first("note", "guest system layers", 0))
        VLOG("guest vkCreateInstance: %u of the %u layers asked for are the Switch's own (" GUEST_SYSTEM_LAYER_PREFIX "*), left out", in->enabledLayerCount - ci.enabledLayerCount, in->enabledLayerCount);
    guest_instance_api = in->pApplicationInfo && in->pApplicationInfo->apiVersion ? in->pApplicationInfo->apiVersion : VK_API_VERSION_1_0;
    // made for Vulkan 1.1 where the guest asks for 1.0 (vka_guest_layers.h: on Turnip, Android's loader jumps to 0 for 1.1 functions it calls itself)
    uint32_t loader_api = VK_API_VERSION_1_0;
    PFN_vkEnumerateInstanceVersion eiv = (PFN_vkEnumerateInstanceVersion)dlsym(loader, "vkEnumerateInstanceVersion");
    if (eiv) { FP_IN; if (eiv(&loader_api) != VK_SUCCESS) loader_api = VK_API_VERSION_1_0; FP_OUT; }
    uint32_t api = guest_instance_api_for_loader(guest_instance_api, loader_api);
    VkApplicationInfo app = {.sType = VK_STRUCTURE_TYPE_APPLICATION_INFO};
    if (api != guest_instance_api) { if (in->pApplicationInfo) app = *in->pApplicationInfo; app.apiVersion = api; ci.pApplicationInfo = &app; }
    FP_IN; VkResult r = create_instance(&ci, NULL, instance); FP_OUT;
    if (api != guest_instance_api && r != VK_SUCCESS) {   // as the guest asked
        VRED("guest vkCreateInstance: %d for Vulkan %u.%u: again for the %u.%u the game asked for", r, VK_API_VERSION_MAJOR(api), VK_API_VERSION_MINOR(api),
             VK_API_VERSION_MAJOR(guest_instance_api), VK_API_VERSION_MINOR(guest_instance_api));
        api = guest_instance_api; ci.pApplicationInfo = in->pApplicationInfo;
        FP_IN; r = create_instance(&ci, NULL, instance); FP_OUT;
    }
    if (r == VK_SUCCESS) {
        guest_instance_props2 = guest_instance_has_props2(api, ci.ppEnabledExtensionNames, ci.enabledExtensionCount);
        if (api != guest_instance_api && diag_first("note", "guest instance 1.1", 0))
            VLOG("guest vkCreateInstance: made for Vulkan %u.%u (the game asked for %u.%u): Android's loader calls Vulkan 1.1 functions itself", VK_API_VERSION_MAJOR(api),
                 VK_API_VERSION_MINOR(api), VK_API_VERSION_MAJOR(guest_instance_api), VK_API_VERSION_MINOR(guest_instance_api));
        if (!guest_instance_props2) VRED("guest vkCreateInstance: Vulkan 1.0 without " GUEST_PROPS2_EXTENSION ": the host does not ask for the driver's device features");
    }
    if (names != local) free(names);
    if (layers != layer_local) free(layers);
    VLOG("guest vkCreateInstance: %d", r);
    if (diag_first("call", "vkCreateInstance", 0) || r != VK_SUCCESS) {   // what the guest asked for (its first instance, or a failed one)
        char ext[768]; size_t o = 0; ext[0] = 0;
        for (uint32_t i = 0; i < in->enabledExtensionCount && o + 2 < sizeof ext; ++i) {
            int w = snprintf(ext + o, sizeof ext - o, "%s%s", i ? " " : "", in->ppEnabledExtensionNames[i] ? in->ppEnabledExtensionNames[i] : "(null)");
            if (w < 0) break;
            o += (size_t)w;
        }
        const VkApplicationInfo *ai = in->pApplicationInfo;
        VLOG("guest vkCreateInstance asked: application %s, engine %s, API %u.%u.%u; %u extensions: %s; %u layers%s%s; pNext %s",
             ai && ai->pApplicationName ? ai->pApplicationName : "-", ai && ai->pEngineName ? ai->pEngineName : "-",
             VK_API_VERSION_MAJOR(guest_instance_api), VK_API_VERSION_MINOR(guest_instance_api), VK_API_VERSION_PATCH(guest_instance_api),
             in->enabledExtensionCount, in->enabledExtensionCount ? ext : "none", in->enabledLayerCount,
             in->enabledLayerCount && in->ppEnabledLayerNames && in->ppEnabledLayerNames[0] ? ", the first " : "",
             in->enabledLayerCount && in->ppEnabledLayerNames && in->ppEnabledLayerNames[0] ? in->ppEnabledLayerNames[0] : "", in->pNext ? "set" : "none");
    }
    return r;
}

// PEANUTS (Hades): the guest's swapchain outlives the Android window. On the Switch the VI layer never goes away, so a Switch game has no path for a lost
// surface: Hades given VK_ERROR_SURFACE_LOST_KHR after the Home button ... (see the game's README). The guest gets handles of the host's own:
//  - a surface (GSurf) whose Android surface is made again on the window Android gives back;
//  - a swapchain (GSwap) whose images are plain images of the host's (proxies). Each present copies the proxy into an image of the real Android
//    swapchain and presents that. The real swapchain is made again on a new window; while there is none, acquire and present wait (the game is
//    in the background, and the launcher has paused it) in 16 ms slices that never hold the window, so surfaceDestroyed is not held up.
// The guest has exactly the images it asked for (a guest may index its per-frame arrays with the image index) and gets them in turn; the real
// swapchain has as many where Android allows it, more where it does not (Android 15 and later: at least 4). Each present goes to the real image
// its acquire took; after a window change a present may copy into another real image (acquired by the host itself).
// The swap extent is in the same pre-transform buffer coordinates as the VI source crop (not the display size).
enum { GMAX = 8, GREAL = VKA_SWAP_IMGS };   // the guest's images at most; Android's under them (the driver may make more than asked for, vka_swapimgs.h)
typedef struct GSurf { struct GSurf *next; VkInstance inst; VkSurfaceKHR real; uint64_t epoch; } GSurf;
typedef struct GSwap {
    struct GSwap *next; VkDevice dev; GSurf *surf; VkSwapchainCreateInfoKHR ci; uint32_t asked, want_min;
    VkSwapchainKHR real; uint64_t epoch; uint32_t nreal; VkImage img[GREAL]; VkSemaphore copied[GREAL], acq[GREAL]; uint32_t acq_at;
    uint32_t n; VkImage proxy[GMAX]; VkDeviceMemory mem[GMAX]; VkFence done[GMAX]; int busy[GMAX];
    uint32_t family; VkQueue cq; VkCommandPool pool; VkCommandBuffer cb[GMAX];
    uint32_t turn, real_of[GMAX];   // the guest's next image; the real image each guest image was acquired from
    uint32_t fg_room;               // frame generation: the Android images the host can acquire beside the game's (swap_window)
    uint32_t win_w, win_h;          // PEANUTS: the window as the user sees it when the swapchain was made (swap_window), for Zoom to fill (guest_zoom_crop)
    // Frame generation's present thread (fgw_*, below): ready[i] is signalled when the game's work on guest image i is done; pending[i]: the thread has not
    // copied it out yet (the guest's acquire waits); dying: being destroyed or retired (its queued frames are dropped); stale: the Android present or acquire
    // said the window went (the swapchain is made again)
    VkSemaphore ready[GMAX]; int pending[GMAX], dying, stale;
} GSwap;

// PEANUTS: Display › Zoom to fill (DM_VK_ZOOM=<pct>, live; Stretch wins): the compositor scales the queued crop over the game view, so the crop is cut to the
// view's shape and nothing is stretched. Below 100 % the launcher makes the view itself smaller, the picture's shown part with black around it, and says its
// size (DM_VK_GUEST_VIEW_W/_H, GameActivity.guestView); without them (100 %, or a launcher that does not send them) the window's own size counts
static guest_crop_rect guest_zoom(const GSwap *s, guest_crop_rect rect) {
    vka_ctl_guest();   // the in-game panel's lines, applied here: no replay frame boundary in a guest game
    if (VKA_ENV("DM_VK_STRETCH", 0)) return rect;
    int vw = VKA_ENV("DM_VK_GUEST_VIEW_W", 0), vh = VKA_ENV("DM_VK_GUEST_VIEW_H", 0), view = vw > 0 && vh > 0;
    if (!view && VKA_ENV("DM_VK_ZOOM", 0) <= 0) return rect;   // Fit with no view size sent: the window's whole, as before
    uint32_t ww = view ? (uint32_t)vw : s->win_w, wh = view ? (uint32_t)vh : s->win_h;
    return guest_zoom_crop(rect, s->ci.imageExtent.width, s->ci.imageExtent.height, ww, wh);
}static GSurf *surfaces; static GSwap *swaps;
static pthread_mutex_t present_mu = PTHREAD_MUTEX_INITIALIZER;   // the surface / swapchain lists and every real swapchain call but the acquire
// The Android surfaces and swapchains themselves (made, dropped, acquired from, presented to): taken inside present_mu, never the other way round; recursive
// (swap_window drops through swap_drop_real). Frame generation's present thread holds it, not present_mu, while it acquires and presents
static pthread_mutex_t real_mu;
static pthread_once_t real_mu_once = PTHREAD_ONCE_INIT;
static void real_mu_init(void) { pthread_mutexattr_t a; pthread_mutexattr_init(&a); pthread_mutexattr_settype(&a, PTHREAD_MUTEX_RECURSIVE); pthread_mutex_init(&real_mu, &a); }
static void real_lock(void) { pthread_once(&real_mu_once, real_mu_init); pthread_mutex_lock(&real_mu); }
static void real_unlock(void) { pthread_mutex_unlock(&real_mu); }
static int crop_applied;  // reset on swapchain creation, even for a recycled native window
static guest_crop_rect last_crop;
static struct { VkQueue q; uint32_t family; pthread_mutex_t mu; } queues[16] = {[0 ... 15] = {.mu = PTHREAD_MUTEX_INITIALIZER}}; static _Atomic unsigned nqueues;
static pthread_mutex_t other_queue_mu = PTHREAD_MUTEX_INITIALIZER;   // a queue not from vkGetDeviceQueue
static pthread_mutex_t *queue_lock(VkQueue q) {
    unsigned n = atomic_load(&nqueues);
    for (unsigned i = 0; i < n; i++) if (queues[i].q == q) return &queues[i].mu;
    return &other_queue_mu;
}
#define PROXY_FNS(X) X(vkCreateImage) X(vkDestroyImage) X(vkGetImageMemoryRequirements) X(vkAllocateMemory) X(vkFreeMemory) X(vkBindImageMemory) \
    X(vkCreateCommandPool) X(vkDestroyCommandPool) X(vkAllocateCommandBuffers) X(vkBeginCommandBuffer) X(vkEndCommandBuffer) X(vkResetCommandBuffer) \
    X(vkCmdPipelineBarrier) X(vkCmdCopyImage) X(vkCreateSemaphore) X(vkDestroySemaphore) X(vkCreateFence) X(vkDestroyFence) X(vkResetFences) \
    X(vkGetPhysicalDeviceMemoryProperties) \
    X(vkGetPhysicalDeviceQueueFamilyProperties) X(vkGetPhysicalDeviceFormatProperties)
#define PX_DECL(f) static PFN_##f px_##f;
PROXY_FNS(PX_DECL)
#undef PX_DECL
static void load_proxy(void) {
#define PX_LOAD(f) px_##f = (PFN_##f)dlsym(loader, #f); if (!px_##f) die("[RED] guest Vulkan: selected loader lacks " #f);
    PROXY_FNS(PX_LOAD)
#undef PX_LOAD
}
static void vin_formats_check(uint32_t n, const VkGraphicsPipelineCreateInfo *ci) {
    static uint64_t seen[(VK_FORMAT_ASTC_12x12_SRGB_BLOCK + 64) / 64]; static pthread_mutex_t mu = PTHREAD_MUTEX_INITIALIZER; static int bad;
    if (!last_physical || !px_vkGetPhysicalDeviceFormatProperties || !ci) return;
    for (uint32_t i = 0; i < n; i++) {
        const VkPipelineVertexInputStateCreateInfo *v = ci[i].pVertexInputState;
        for (uint32_t k = 0; v && k < v->vertexAttributeDescriptionCount; k++) {
            VkFormat f = v->pVertexAttributeDescriptions[k].format;
            if ((uint32_t)f >= sizeof seen * 8) continue;
            pthread_mutex_lock(&mu);
            int fresh = !(seen[f / 64] >> (f % 64) & 1); seen[f / 64] |= 1ull << (f % 64);
            pthread_mutex_unlock(&mu);
            if (!fresh) continue;
            VkFormatProperties fp = {0}; px_vkGetPhysicalDeviceFormatProperties(last_physical, f, &fp);
            if (fp.bufferFeatures & VK_FORMAT_FEATURE_VERTEX_BUFFER_BIT) VLOG("guest vertex format %d: the driver fetches it", f);
            else { bad++; VRED("guest vertex format %d (attribute location %u, offset %u): the driver lists no VERTEX_BUFFER for it (%d such so far)", f, v->pVertexAttributeDescriptions[k].location, v->pVertexAttributeDescriptions[k].offset, bad); }
        }
    }
}
static GSurf *surf_of(VkSurfaceKHR h) { for (GSurf *s = surfaces; s; s = s->next) if ((uint64_t)(uintptr_t)s == (uint64_t)h) return s; return NULL; }
static GSwap *swap_of(VkSwapchainKHR h) { for (GSwap *s = swaps; s; s = s->next) if ((uint64_t)(uintptr_t)s == (uint64_t)h) return s; return NULL; }
static uint64_t now_epoch(void) { uint64_t e; ANativeWindow *w = vka_guest_acquire_window(&e); if (!w) return 0; ANativeWindow_release(w); vka_guest_end_wsi(); return e; }

static VkResult surface(VkInstance instance, const VkViSurfaceCreateInfoNN *in, const VkAllocationCallbacks *alloc, VkSurfaceKHR *out) {
    // The VI token, flags and chain are not used (the surface is the game window's): only a create info that is not one is refused. A null window,
    // flags or a pNext the Switch's driver may take were refused silently before, and the game had a failed result with nothing in the log
    if (!in || in->sType != VK_STRUCTURE_TYPE_VI_SURFACE_CREATE_INFO_NN) {
        VRED("guest vkCreateViSurfaceNN: refused, %s (sType %d): VK_ERROR_INITIALIZATION_FAILED", in ? "not a VkViSurfaceCreateInfoNN" : "no create info", in ? (int)in->sType : -1);
        return VK_ERROR_INITIALIZATION_FAILED;
    }
    if (!in->window || in->flags || in->pNext)
        VRED_ONCE("guest vkCreateViSurfaceNN: window %p, flags 0x%x, pNext %p (sType %d): taken anyway, the surface is the game window's", in->window, (unsigned)in->flags, in->pNext,
                  in->pNext ? (int)((const VkBaseInStructure *)in->pNext)->sType : 0);
    // vi::GetNativeWindow returns the guest's VI token, not an ANativeWindow pointer: the Android surface is made on the game window (surf_window)
    GSurf *s = calloc(1, sizeof *s);
    if (!s) return VK_ERROR_OUT_OF_HOST_MEMORY;
    s->inst = instance;
    pthread_mutex_lock(&present_mu);
    s->next = surfaces; surfaces = s;
    pthread_mutex_unlock(&present_mu);
    *out = (VkSurfaceKHR)(uintptr_t)s;
    VLOG("guest vkCreateViSurfaceNN: %d", VK_SUCCESS);
    return VK_SUCCESS;
}

// The real swapchain's images, semaphores, the copies' command buffers; under present_mu
static void swap_drop_real(GSwap *s) {
    real_lock();
    fg_idle();   // frame generation's copies into the real images
    for (uint32_t i = 0; i < s->n; i++) if (s->busy[i]) { FP_IN; fpreal_vkWaitForFences(s->dev, 1, &s->done[i], VK_TRUE, UINT64_MAX); FP_OUT; s->busy[i] = 0; }
    for (uint32_t i = 0; i < GREAL; i++) s->img[i] = VK_NULL_HANDLE;   // the semaphores stay: a failed present still waits on its semaphore, and they serve the next swapchain
    if (s->real) real_vkDestroySwapchainKHR(s->dev, s->real, NULL);
    s->real = VK_NULL_HANDLE; s->nreal = 0; s->epoch = 0; s->stale = 0;
    real_unlock();
}
// The Android surface of the current window for s; under present_mu. 0: no window now
static int surf_window_locked(GSurf *g);
static int surf_window(GSurf *g) { real_lock(); int ok = surf_window_locked(g); real_unlock(); return ok; }
static int surf_window_locked(GSurf *g) {
    uint64_t e; ANativeWindow *w = vka_guest_acquire_window(&e);
    if (!w) return 0;
    if (g->real && g->epoch == e) { ANativeWindow_release(w); vka_guest_end_wsi(); return 1; }
    for (GSwap *s = swaps; s; s = s->next) if (s->surf == g && s->real) swap_drop_real(s);   // made on the old window
    if (g->real) real_vkDestroySurfaceKHR(g->inst, g->real, NULL);
    g->real = VK_NULL_HANDLE;
    PFN_vkCreateAndroidSurfaceKHR fn = (PFN_vkCreateAndroidSurfaceKHR)gipa(g->inst, "vkCreateAndroidSurfaceKHR");
    VkAndroidSurfaceCreateInfoKHR ci = {.sType = VK_STRUCTURE_TYPE_ANDROID_SURFACE_CREATE_INFO_KHR, .window = w};
    FP_IN; VkResult r = fn ? fn(g->inst, &ci, NULL, &g->real) : VK_ERROR_EXTENSION_NOT_PRESENT; FP_OUT;
    ANativeWindow_release(w); vka_guest_end_wsi();
    if (r != VK_SUCCESS) { g->real = VK_NULL_HANDLE; VRED("guest Vulkan: the Android surface on window %p: %d", (void *)w, r); return 0; }
    static int n; if (n++ < 8) VLOG("guest surface: Android surface on window %p (window generation %llu)", (void *)w, (unsigned long long)e);
    g->epoch = e;
    return 1;
}
// The real swapchain on the current window, as many images as the guest asked for; under present_mu. 0: no window now
static int swap_window_locked(GSwap *s);
static int swap_window(GSwap *s) { real_lock(); int ok = swap_window_locked(s); real_unlock(); return ok; }
static int swap_window_locked(GSwap *s) {
    if (!surf_window(s->surf)) return 0;
    if (s->real && s->stale) swap_drop_real(s);   // (frame generation's present thread: the window went)
    if (s->real && s->epoch == s->surf->epoch) return 1;
    if (s->real) swap_drop_real(s);
    uint64_t e = s->surf->epoch;
    if (!vka_guest_begin_wsi(e)) return 0;
    VkSwapchainCreateInfoKHR ci = s->ci;
    ci.surface = s->surf->real; ci.oldSwapchain = VK_NULL_HANDLE; ci.minImageCount = s->want_min;
    ci.imageUsage |= VK_IMAGE_USAGE_TRANSFER_DST_BIT;
    // Frame generation (below): FIFO, so each generated frame keeps its refresh (MAILBOX would replace it with the game's own frame presented right after it)
    // and one more Android image for each generated frame a game frame can have, which the host acquires while the game holds its own: on top of the surface's
    // minimum too (Android 15 and later: 4, all of which the system's own buffers and the game's acquire use up)
    uint32_t extra = fg_extra_images();
    if (gfg.ok) ci.presentMode = VK_PRESENT_MODE_FIFO_KHR;
    uint32_t least = 1;   // the fewest images worth asking Android for
    { int f = VKA_ENV("DM_VK_SWAP_IMAGES", 0); if (f > 0) { least = f < GREAL ? (uint32_t)f : GREAL; if (ci.minImageCount < least) ci.minImageCount = least; } }   // a test of a driver that makes more
    VkPhysicalDevice phys = phys_of(s->dev);   // 3DECKER-NX: this swapchain's, not the last made
    if (phys) {   // Android lists IDENTITY / rotations and OPAQUE / INHERIT; a Switch game may ask for a transform or alpha the Android surface lacks
        VkSurfaceCapabilitiesKHR caps;
        if (real_vkGetPhysicalDeviceSurfaceCapabilitiesKHR(phys, ci.surface, &caps) == VK_SUCCESS) {
            if (!(caps.supportedTransforms & ci.preTransform)) ci.preTransform = caps.currentTransform;
            {   // PEANUTS: the window's shape as the user sees it (a quarter turn swaps the extent), for Zoom to fill
                int q = !!(caps.currentTransform & (VK_SURFACE_TRANSFORM_ROTATE_90_BIT_KHR | VK_SURFACE_TRANSFORM_ROTATE_270_BIT_KHR | VK_SURFACE_TRANSFORM_HORIZONTAL_MIRROR_ROTATE_90_BIT_KHR | VK_SURFACE_TRANSFORM_HORIZONTAL_MIRROR_ROTATE_270_BIT_KHR));
                uint32_t cw = caps.currentExtent.width, chh = caps.currentExtent.height;
                if (cw != UINT32_MAX && cw && chh) { s->win_w = q ? chh : cw; s->win_h = q ? cw : chh; }
            }
            // PEANUTS: a Switch game never draws pre-rotated. MARVEL Cosmic Invasion passes the surface's currentTransform as its preTransform, and a swapchain made while
            // the phone reported a rotation (0x8, 1856x2160, 2026-12-15) showed the game's upright frames turned 90 degrees. IDENTITY: the compositor rotates (DM_VK_GUEST_IDENTITY=0: the game's)
            if (VKA_ENV("DM_VK_GUEST_IDENTITY", 1) && (caps.supportedTransforms & VK_SURFACE_TRANSFORM_IDENTITY_BIT_KHR) && ci.preTransform != VK_SURFACE_TRANSFORM_IDENTITY_BIT_KHR) {
                static int told; if (told++ < 4) VLOG("guest swapchain: transform 0x%x asked, IDENTITY used (the game draws upright; DM_VK_GUEST_IDENTITY)", ci.preTransform);
                ci.preTransform = VK_SURFACE_TRANSFORM_IDENTITY_BIT_KHR;
            }
            if (!(caps.supportedCompositeAlpha & ci.compositeAlpha))
                ci.compositeAlpha = caps.supportedCompositeAlpha & VK_COMPOSITE_ALPHA_OPAQUE_BIT_KHR ? VK_COMPOSITE_ALPHA_OPAQUE_BIT_KHR : VK_COMPOSITE_ALPHA_INHERIT_BIT_KHR;
            // The surface's minimum is above the guest's ask (Android 15 and later: 4): asking for fewer is outside the spec and gives no fewer images
            if (caps.minImageCount > s->asked) { if (least < caps.minImageCount) least = caps.minImageCount; if (ci.minImageCount < least) ci.minImageCount = least; }
            ci.minImageCount += extra; extra = 0;   // (counted in)
            if (caps.maxImageCount && ci.minImageCount > caps.maxImageCount) ci.minImageCount = caps.maxImageCount;
            if (!(caps.supportedUsageFlags & VK_IMAGE_USAGE_TRANSFER_DST_BIT)) VRED("guest swapchain: the Android surface lists no transfer destination use (0x%x)", caps.supportedUsageFlags);
            static int told; if (told++ < 4) VLOG("guest surface caps: current %ux%u transform 0x%x (supported 0x%x), alpha 0x%x, images %u..%u", caps.currentExtent.width, caps.currentExtent.height,
                 caps.currentTransform, caps.supportedTransforms, caps.supportedCompositeAlpha, caps.minImageCount, caps.maxImageCount);
        }
    }
    ci.minImageCount += extra;   // (no surface caps)
    extra = fg_extra_images();
    if (ci.minImageCount > GREAL) ci.minImageCount = GREAL;
    uint32_t floor_n = s->asked > least ? s->asked : least, asked = floor_n + extra;   // the images the game and the system need, and those with frame generation's
    FP_IN; VkResult r = real_vkCreateSwapchainKHR(s->dev, &ci, NULL, &s->real); FP_OUT;
    // The Switch gives exactly the images asked for. Android's WSI adds the compositor's undequeued buffers: ask for fewer until the count matches (crash with a 4th image, 2026-11-30)
    uint32_t n = 0;
    for (int tries = 0; r == VK_SUCCESS && tries < 4; tries++) {
        n = 0; real_vkGetSwapchainImagesKHR(s->dev, s->real, &n, NULL);
        VLOG("guest swapchain: %u images for minImageCount %u (game asked %u%s)", n, ci.minImageCount, s->asked, extra ? ", and frame generation's" : "");
        if (n <= asked || ci.minImageCount <= least + extra) break;
        uint32_t want = ci.minImageCount > n - asked ? ci.minImageCount - (n - asked) : 1;
        real_vkDestroySwapchainKHR(s->dev, s->real, NULL); s->real = VK_NULL_HANDLE;
        ci.minImageCount = want;
        FP_IN; r = real_vkCreateSwapchainKHR(s->dev, &ci, NULL, &s->real); FP_OUT;
    }
    if (r == VK_SUCCESS) {
        uint32_t have = n; n = GREAL; VkResult g = real_vkGetSwapchainImagesKHR(s->dev, s->real, &n, s->img);
        if (vka_swap_all(g, n)) s->nreal = n;
        else {
            static int told; if (told++ < 8) VRED("guest swapchain: vkGetSwapchainImagesKHR %d: %u of %u images (at most %d): this swapchain is not used", g, n, have, GREAL);
            real_vkDestroySwapchainKHR(s->dev, s->real, NULL); s->real = VK_NULL_HANDLE; r = VK_ERROR_INITIALIZATION_FAILED;
        }
    }
    VkSemaphoreCreateInfo sci = {.sType = VK_STRUCTURE_TYPE_SEMAPHORE_CREATE_INFO};
    for (uint32_t i = 0; r == VK_SUCCESS && i < s->nreal; i++) {
        if (!s->copied[i]) r = px_vkCreateSemaphore(s->dev, &sci, NULL, &s->copied[i]);
        if (r == VK_SUCCESS && !s->acq[i]) r = px_vkCreateSemaphore(s->dev, &sci, NULL, &s->acq[i]);
    }
    VLOG("guest vkCreateSwapchainKHR: %d (%ux%u, format %d, %u images, transform 0x%x, present mode %d; Android swapchain under the guest's)", r, ci.imageExtent.width, ci.imageExtent.height,
         ci.imageFormat, s->nreal, ci.preTransform, ci.presentMode);
    crop_applied = 0;  // WSI may reconfigure the producer, including on a failed replacement
    vka_guest_end_wsi();
    if (r != VK_SUCCESS) { if (s->real) swap_drop_real(s); s->real = VK_NULL_HANDLE; return 0; }
    s->want_min = ci.minImageCount > extra ? ci.minImageCount - extra : 1; s->epoch = e;
    s->fg_room = s->nreal > floor_n ? s->nreal - floor_n : 0;   // the generated frames' Android images a game frame can have
    if (extra) VLOG("guest swapchain: %u Android images for frame generation's frames (asked for %u)", s->fg_room, extra);
    if (s->nreal < s->n) VRED("guest swapchain: %u Android images for the guest's %u", s->nreal, s->n);
    else if (s->nreal > s->n) VLOG("guest swapchain: %u Android images for the guest's %u (the guest gets its own in turn)", s->nreal, s->n);
    return 1;
}

static void swap_free(GSwap *s) {   // under present_mu
    fg_free_for(s->dev);   // frame generation's submissions copy into this swapchain's images
    swap_drop_real(s);
    for (uint32_t i = 0; i < GREAL; i++) {
        if (s->copied[i]) px_vkDestroySemaphore(s->dev, s->copied[i], NULL);
        if (s->acq[i]) px_vkDestroySemaphore(s->dev, s->acq[i], NULL);
        if (i < GMAX && s->ready[i]) px_vkDestroySemaphore(s->dev, s->ready[i], NULL);
    }
    for (uint32_t i = 0; i < s->n; i++) {
        if (s->done[i]) px_vkDestroyFence(s->dev, s->done[i], NULL);
        if (s->proxy[i]) px_vkDestroyImage(s->dev, s->proxy[i], NULL);
        if (s->mem[i]) px_vkFreeMemory(s->dev, s->mem[i], NULL);
    }
    if (s->pool) px_vkDestroyCommandPool(s->dev, s->pool, NULL);
    free(s);
}

static void guest_vkDestroySurfaceKHR(VkInstance i, VkSurfaceKHR h, const VkAllocationCallbacks *a) {
    pthread_mutex_lock(&present_mu);
    for (GSurf **p = &surfaces; *p; p = &(*p)->next) if ((uint64_t)(uintptr_t)*p == (uint64_t)h) {
        GSurf *g = *p; *p = g->next;
        static int n; if (n++ < 8) VLOG("guest vkDestroySurfaceKHR %p", (void *)g);
        real_lock(); if (g->real) real_vkDestroySurfaceKHR(i, g->real, NULL); real_unlock();
        free(g); break;
    }
    pthread_mutex_unlock(&present_mu);
}

static VkResult guest_vkCreateSwapchainKHR(VkDevice d, const VkSwapchainCreateInfoKHR *ci, const VkAllocationCallbacks *a, VkSwapchainKHR *out) {
    pthread_mutex_lock(&present_mu);
    GSurf *g = surf_of(ci->surface);
    GSwap *s = g && ci->minImageCount && ci->minImageCount <= GMAX ? calloc(1, sizeof *s) : NULL;
    if (!s) { pthread_mutex_unlock(&present_mu); VRED("guest vkCreateSwapchainKHR: unknown surface or %u images", ci->minImageCount); return g ? VK_ERROR_OUT_OF_HOST_MEMORY : VK_ERROR_SURFACE_LOST_KHR; }
    s->dev = d; s->surf = g; s->ci = *ci; s->ci.pNext = NULL; s->ci.oldSwapchain = VK_NULL_HANDLE; s->ci.flags = 0;
    s->ci.imageSharingMode = VK_SHARING_MODE_EXCLUSIVE; s->ci.queueFamilyIndexCount = 0; s->ci.pQueueFamilyIndices = NULL;
    s->asked = s->want_min = s->n = ci->minImageCount;
    GSwap *old = swap_of(ci->oldSwapchain);
    if (old) { fgw_flush(old); swap_drop_real(old); s->want_min = old->want_min; }   // retired: its images stay the guest's until it destroys it
    // The guest's images: plain device-local images of the swapchain's format, size and use, which a copy reads at the present
    VkImageCreateInfo ii = {.sType = VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO, .imageType = VK_IMAGE_TYPE_2D, .format = ci->imageFormat,
        .extent = {ci->imageExtent.width, ci->imageExtent.height, 1}, .mipLevels = 1, .arrayLayers = ci->imageArrayLayers ? ci->imageArrayLayers : 1,
        .samples = VK_SAMPLE_COUNT_1_BIT, .tiling = VK_IMAGE_TILING_OPTIMAL, .usage = ci->imageUsage | VK_IMAGE_USAGE_TRANSFER_SRC_BIT,
        .sharingMode = VK_SHARING_MODE_EXCLUSIVE, .initialLayout = VK_IMAGE_LAYOUT_UNDEFINED};
    VkPhysicalDeviceMemoryProperties mp = {0};
    VkPhysicalDevice phys = phys_of(d);   // 3DECKER-NX: as in swap_window
    if (phys) px_vkGetPhysicalDeviceMemoryProperties(phys, &mp);
    VkFenceCreateInfo fci = {.sType = VK_STRUCTURE_TYPE_FENCE_CREATE_INFO};
    VkResult r = VK_SUCCESS;
    for (uint32_t i = 0; r == VK_SUCCESS && i < s->n; i++) {
        r = px_vkCreateImage(d, &ii, NULL, &s->proxy[i]);
        if (r != VK_SUCCESS) break;
        VkMemoryRequirements mr; px_vkGetImageMemoryRequirements(d, s->proxy[i], &mr);
        uint32_t type = UINT32_MAX;
        for (uint32_t t = 0; t < mp.memoryTypeCount && type == UINT32_MAX; t++)
            if ((mr.memoryTypeBits >> t & 1) && (mp.memoryTypes[t].propertyFlags & VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT)) type = t;
        for (uint32_t t = 0; t < 32 && type == UINT32_MAX; t++) if (mr.memoryTypeBits >> t & 1) type = t;
        VkMemoryAllocateInfo ai = {.sType = VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO, .allocationSize = mr.size, .memoryTypeIndex = type};
        r = px_vkAllocateMemory(d, &ai, NULL, &s->mem[i]);
        if (r == VK_SUCCESS) r = px_vkBindImageMemory(d, s->proxy[i], s->mem[i], 0);
        if (r == VK_SUCCESS) r = px_vkCreateFence(d, &fci, NULL, &s->done[i]);
    }
    if (r != VK_SUCCESS) { VRED("guest swapchain: its images: %d", r); swap_free(s); pthread_mutex_unlock(&present_mu); return r; }
    s->next = swaps; swaps = s;
    if (!swap_window(s)) VLOG("guest vkCreateSwapchainKHR: no window now; the Android swapchain is made when one comes");
    pthread_mutex_unlock(&present_mu);
    *out = (VkSwapchainKHR)(uintptr_t)s;
    return VK_SUCCESS;
}

static void guest_vkDestroySwapchainKHR(VkDevice d, VkSwapchainKHR h, const VkAllocationCallbacks *a) {
    pthread_mutex_lock(&present_mu);
    for (GSwap **p = &swaps; *p; p = &(*p)->next) if ((uint64_t)(uintptr_t)*p == (uint64_t)h) { GSwap *s = *p; fgw_flush(s); *p = s->next; swap_free(s); break; }
    static int n; if (n++ < 8) VLOG("guest vkDestroySwapchainKHR %p", (void *)(uintptr_t)h);
    pthread_mutex_unlock(&present_mu);
}

static VkResult guest_vkGetSwapchainImagesKHR(VkDevice d, VkSwapchainKHR h, uint32_t *n, VkImage *out) {
    pthread_mutex_lock(&present_mu);
    GSwap *s = swap_of(h);
    VkResult r = VK_ERROR_SURFACE_LOST_KHR;
    if (s) {
        if (!out) { *n = s->n; r = VK_SUCCESS; }
        else { uint32_t k = *n < s->n ? *n : s->n; memcpy(out, s->proxy, k * sizeof *out); *n = k; r = k < s->n ? VK_INCOMPLETE : VK_SUCCESS; }
    }
    pthread_mutex_unlock(&present_mu);
    static int told; if (told++ < 6) VLOG("guest vkGetSwapchainImagesKHR %p: %d (%u)", (void *)(uintptr_t)h, r, *n);
    return r;
}

static void guest_vkGetDeviceQueue(VkDevice d, uint32_t family, uint32_t index, VkQueue *q) {
    real_vkGetDeviceQueue(d, family, qfam_index(family, index), q);
    pthread_mutex_lock(&present_mu);
    unsigned n = atomic_load(&nqueues), i = 0;
    while (i < n && queues[i].q != *q) i++;
    if (i == n && n < sizeof queues / sizeof *queues) { queues[i].q = *q; queues[i].family = family; atomic_store(&nqueues, n + 1); VLOG("guest vkGetDeviceQueue: family %u queue %u", family, index); }
    pthread_mutex_unlock(&present_mu);
}

#define SURFACE_QUERY(name, params, args) static VkResult guest_##name params {                         \
    pthread_mutex_lock(&present_mu);                                                                       \
    GSurf *g = surf_of(s); VkResult r = VK_ERROR_SURFACE_LOST_KHR;                                         \
    if (g && surf_window(g) && vka_guest_begin_wsi(g->epoch)) { VkSurfaceKHR rs = g->real; r = real_##name args; vka_guest_end_wsi(); } \
    pthread_mutex_unlock(&present_mu); return r; }
SURFACE_QUERY(vkGetPhysicalDeviceSurfaceSupportKHR, (VkPhysicalDevice d, uint32_t queue, VkSurfaceKHR s, VkBool32 *out), (d, queue, rs, out))
// A guest may ask for the surface's minimum image count, yet size its per-frame arrays for 3 and index them with the acquired image index.
// Android 15 and later surfaces report a minimum of 4 (Qualcomm's driver and Turnip alike); image 3 then reads past those arrays (Hades).
// A guest may also check the caps itself: Super Mario Galaxy asks for 2 images and asserts (a trap word, SIGILL) when 2 is outside
// minImageCount..maxImageCount, so the Switch's surface allows 2. The guest's images are this file's own (GSwap, handed out in turn; the
// Android swapchain under them keeps the surface's minimum), so the guest is told what the Switch tells it: a minimum of at most 2, and a
// maximum of at most GMAX (0, no limit, would fail that check too). DM_VK_GUEST_SURFACE_CAPS=0 (a default gate: a game whose baseline is below its
// epoch keeps 0) tells the guest the caps as before: the surface's own, with a minimum of at most 3, what Android 13 reports
enum { GUEST_MIN_IMAGES = 2, GUEST_MIN_IMAGES_OLD = 3 };
static VkResult guest_vkGetPhysicalDeviceSurfaceCapabilitiesKHR(VkPhysicalDevice d, VkSurfaceKHR s, VkSurfaceCapabilitiesKHR *out) {
    pthread_mutex_lock(&present_mu);
    GSurf *g = surf_of(s); VkResult r = VK_ERROR_SURFACE_LOST_KHR;
    if (g && surf_window(g) && vka_guest_begin_wsi(g->epoch)) { r = real_vkGetPhysicalDeviceSurfaceCapabilitiesKHR(d, g->real, out); vka_guest_end_wsi(); }
    pthread_mutex_unlock(&present_mu);
    if (r == VK_SUCCESS && !VKA_ENV("DM_VK_GUEST_SURFACE_CAPS", 1)) {
        if (out->minImageCount > GUEST_MIN_IMAGES_OLD) {
            static int told_old; if (!told_old++) VLOG("guest surface caps for the guest: images from %u (Android %u)", GUEST_MIN_IMAGES_OLD, out->minImageCount);
            out->minImageCount = GUEST_MIN_IMAGES_OLD;
        }
    } else if (r == VK_SUCCESS) {
        uint32_t amin = out->minImageCount, amax = out->maxImageCount, axf = out->supportedTransforms, aalpha = out->supportedCompositeAlpha;
        if (out->minImageCount > GUEST_MIN_IMAGES) out->minImageCount = GUEST_MIN_IMAGES;
        if (!out->maxImageCount || out->maxImageCount > GMAX) out->maxImageCount = GMAX;
        // Super Mario Galaxy asks for OPAQUE composite alpha and asserts (the same trap word, CRASH sig=4 pc=main+0x4d26e0, the check at main+0x5f64d4)
        // when supportedCompositeAlpha lacks it: Android 17's surface (Adreno 750) lists only INHERIT (0x8). It asks for transform INHERIT too, which that
        // surface lists (0x1ff). swap_window replaces an alpha or transform the Android surface lacks with one it has, so the guest is told OPAQUE and
        // INHERIT alpha, and IDENTITY and INHERIT transforms, are supported
        out->supportedTransforms |= VK_SURFACE_TRANSFORM_IDENTITY_BIT_KHR | VK_SURFACE_TRANSFORM_INHERIT_BIT_KHR;
        // PEANUTS: the guest is told the surface is upright (swap_window presents with IDENTITY): a rotated phone's currentTransform and its swapped extent are not the game's
        if (VKA_ENV("DM_VK_GUEST_IDENTITY", 1) && out->currentTransform & (VK_SURFACE_TRANSFORM_ROTATE_90_BIT_KHR | VK_SURFACE_TRANSFORM_ROTATE_270_BIT_KHR | VK_SURFACE_TRANSFORM_HORIZONTAL_MIRROR_ROTATE_90_BIT_KHR | VK_SURFACE_TRANSFORM_HORIZONTAL_MIRROR_ROTATE_270_BIT_KHR)) {
            uint32_t w = out->currentExtent.width; out->currentExtent.width = out->currentExtent.height; out->currentExtent.height = w;
        }
        if (VKA_ENV("DM_VK_GUEST_IDENTITY", 1)) out->currentTransform = VK_SURFACE_TRANSFORM_IDENTITY_BIT_KHR;
        out->supportedCompositeAlpha |= VK_COMPOSITE_ALPHA_OPAQUE_BIT_KHR | VK_COMPOSITE_ALPHA_INHERIT_BIT_KHR;
        static int told; if (!told++) VLOG("guest surface caps for the guest: images %u..%u (Android %u..%u), transforms 0x%x (Android 0x%x), alpha 0x%x (Android 0x%x)",
            out->minImageCount, out->maxImageCount, amin, amax, out->supportedTransforms, axf, out->supportedCompositeAlpha, aalpha);
    }
    return r;
}
SURFACE_QUERY(vkGetPhysicalDeviceSurfaceFormatsKHR, (VkPhysicalDevice d, VkSurfaceKHR s, uint32_t *n, VkSurfaceFormatKHR *out), (d, rs, n, out))
SURFACE_QUERY(vkGetPhysicalDeviceSurfacePresentModesKHR, (VkPhysicalDevice d, VkSurfaceKHR s, uint32_t *n, VkPresentModeKHR *out), (d, rs, n, out))
#undef SURFACE_QUERY

// The host's own acquire semaphore sem stays signalled with nothing to wait for it: its slot gets a new one (a semaphore of the game's own is in no slot)
static void acq_renew(GSwap *s, VkSemaphore sem) {
    if (sem) for (uint32_t k = 0; k < GREAL; k++) if (s->acq[k] == sem) {
        VkSemaphoreCreateInfo sci = {.sType = VK_STRUCTURE_TYPE_SEMAPHORE_CREATE_INFO};
        if (px_vkCreateSemaphore(s->dev, &sci, NULL, &s->acq[k]) != VK_SUCCESS) s->acq[k] = VK_NULL_HANDLE;
    }
}
// An acquire that worked gave image j of n: 1 when the swapchain listed it
static int real_index(uint32_t j, uint32_t n) {
    if (j < n) return 1;
    static int told; if (told++ < 8) VRED("guest swapchain: the Android acquire gave image %u of %u", j, n);
    return 0;
}
// A real image for s on the current window, made again if the window changed. idx: the real index. sem / fence: what the acquire signals.
// VK_NOT_READY: no window now (the caller waits). Called without present_mu, takes it to (re)make the swapchain
static VkResult real_acquire(GSwap *s, uint64_t timeout, VkSemaphore sem, VkFence f, uint32_t *idx) {
    pthread_mutex_lock(&present_mu);
    int ok = swap_window(s);
    VkSwapchainKHR real = s->real; uint64_t e = s->epoch; uint32_t nreal = s->nreal;
    pthread_mutex_unlock(&present_mu);
    if (!ok) return VK_NOT_READY;
    if (!vka_guest_begin_wsi(e)) return VK_NOT_READY;
    FP_IN; VkResult r = real_vkAcquireNextImageKHR(s->dev, real, timeout, sem, f, idx); FP_OUT;
    vka_guest_end_wsi();
    if (r == VK_SUBOPTIMAL_KHR) r = VK_SUCCESS;   // as at present, the image is usable
    if (r == VK_ERROR_OUT_OF_DATE_KHR || r == VK_ERROR_SURFACE_LOST_KHR) {
        static int n; if (n++ < 8) VLOG("guest swapchain: the Android acquire gave %d: made again on the next window", r);
        pthread_mutex_lock(&present_mu); if (s->real == real) swap_drop_real(s); pthread_mutex_unlock(&present_mu);
        return VK_NOT_READY;
    }
    if (r == VK_SUCCESS && !real_index(*idx, nreal)) {
        pthread_mutex_lock(&present_mu); acq_renew(s, sem); if (s->real == real) swap_drop_real(s); pthread_mutex_unlock(&present_mu);
        return VK_ERROR_INITIALIZATION_FAILED;
    }
    return r;
}
static void wait_window(void) { struct timespec t = {0, 16000000}; nanosleep(&t, NULL); }
// The game is stopping (input_android.c nxhost_request_exit, #3023): no window may come again (its task was removed from Recents), and a game that waits for one
// never reads message 4 nor writes its save. From here on, while there is no window, an acquire gives the next image at once and a present drops its frame
static _Atomic int exiting;
#define NO_IMAGE UINT32_MAX   // real_of: the guest image was given without an Android image
void vka_guest_exiting(void) { atomic_store(&exiting, 1); }
// Signals (an acquire's) or takes back (a present's waits) semaphores with an empty submission; sem and f may be null
static VkResult no_window_submit(VkQueue q, uint32_t nw, const VkSemaphore *waits, VkSemaphore sem, VkFence f) {
    VkPipelineStageFlags stages[16]; if (nw > 16) nw = 16;
    for (uint32_t k = 0; k < nw; k++) stages[k] = VK_PIPELINE_STAGE_ALL_COMMANDS_BIT;
    VkSubmitInfo si = {.sType = VK_STRUCTURE_TYPE_SUBMIT_INFO, .waitSemaphoreCount = nw, .pWaitSemaphores = waits, .pWaitDstStageMask = stages,
        .signalSemaphoreCount = sem ? 1 : 0, .pSignalSemaphores = &sem};
    pthread_mutex_t *m = queue_lock(q); pthread_mutex_lock(m);
    FP_IN; VkResult r = fpreal_vkQueueSubmit(q, 1, &si, f); FP_OUT;
    pthread_mutex_unlock(m);
    return r;
}

static VkResult guest_vkAcquireNextImageKHR(VkDevice d, VkSwapchainKHR h, uint64_t timeout, VkSemaphore sem, VkFence f, uint32_t *image) {
    pthread_mutex_lock(&present_mu); GSwap *s = swap_of(h); pthread_mutex_unlock(&present_mu);
    if (!s) return VK_ERROR_SURFACE_LOST_KHR;
#ifdef NX_LSFG
    if (gfg.ok) return fgw_acquire(s, timeout, sem, f, image);   // frame generation: Android's images are its present thread's
#endif
    const uint64_t slice = 16000000, start = now_ns();
    static int waiting;
    for (;;) {
        uint64_t spent = now_ns() - start, left = timeout == UINT64_MAX ? UINT64_MAX : timeout > spent ? timeout - spent : 0;
        uint32_t j = 0;
        // An infinite acquire on a disappearing window must not deadlock surfaceDestroyed: the driver is asked in slices
        VkResult r = real_acquire(s, left < slice ? left : slice, sem, f, &j);
        if (r == VK_SUCCESS) {
            pthread_mutex_lock(&present_mu);
            uint32_t i = s->turn++ % s->n;   // in turn, as the Switch gives them: Android may have more real images than the guest
            s->real_of[i] = j;
            if (s->busy[i]) { FP_IN; fpreal_vkWaitForFences(s->dev, 1, &s->done[i], VK_TRUE, UINT64_MAX); FP_OUT; }   // the last copy out of this image (a present after a window change)
            pthread_mutex_unlock(&present_mu);
            if (waiting) { VLOG("guest vkAcquireNextImageKHR: a window again after %d waits", waiting); waiting = 0; }
            *image = i;
            return VK_SUCCESS;
        }
        if (r != VK_TIMEOUT && r != VK_NOT_READY) return r;
        if (r == VK_NOT_READY && atomic_load(&exiting) && atomic_load(&nqueues)) {
            pthread_mutex_lock(&present_mu);
            uint32_t i = s->turn++ % s->n;
            s->real_of[i] = NO_IMAGE;
            if (s->busy[i]) { FP_IN; fpreal_vkWaitForFences(s->dev, 1, &s->done[i], VK_TRUE, UINT64_MAX); FP_OUT; }
            VkQueue q = s->cq ? s->cq : queues[0].q;
            pthread_mutex_unlock(&present_mu);
            static int told; if (!told++) VLOG("guest vkAcquireNextImageKHR: no window while the game stops: it runs on without one");
            wait_window();   // a frame's time: the game does not spin
            r = no_window_submit(q, 0, NULL, sem, f);
            if (r == VK_SUCCESS) *image = i;
            return r;
        }
        if (timeout != UINT64_MAX && now_ns() - start >= timeout) return VK_TIMEOUT;
        if (r == VK_NOT_READY) { if (!waiting++) VLOG("guest vkAcquireNextImageKHR: no window: waiting for one"); wait_window(); }
    }
}

void dm_guest_frame_tick(void);
void dm_vi_layer_crop(int c[4]);
__attribute__((weak)) void peanuts_tick(void);
void dm_fps_lock_tick(void);
// PEANUTS (Hades): frame times between the guest's presents, as the NVN path's summary: every 30 s one line with the window's p50 / p95 / max and the same
// over the whole run (0.25 ms bins up to 250 ms, longer frames in the last bin and in the max). Called under the present statistics lock
static int float_order(const void *a, const void *b) { float x = *(const float *)a, y = *(const float *)b; return (x > y) - (x < y); }
static void guest_frame_times(uint64_t t) {
    enum { WIN = 4096, BINS = 1000 };
    static uint64_t last, win_t0; static float win[WIN]; static unsigned nwin; static uint32_t hist[BINS + 1]; static uint64_t total; static float run_max;
    if (last && t > last) {
        float ms = (float)((t - last) / 1e6);
        if (nwin < WIN) win[nwin++] = ms;
        unsigned b = (unsigned)(ms * 4); hist[b < BINS ? b : BINS]++; total++; if (ms > run_max) run_max = ms;
    }
    last = t;
    if (!win_t0) win_t0 = t;
    if (t - win_t0 < 30000000000ull || !nwin) return;
    qsort(win, nwin, sizeof *win, float_order);
    uint64_t at50 = total / 2, at95 = total * 95 / 100, c = 0; float r50 = 0, r95 = 0; int got50 = 0;
    for (unsigned b = 0; b <= BINS; b++) { c += hist[b]; if (!got50 && c > at50) { r50 = (b + 0.5f) / 4; got50 = 1; } if (c > at95) { r95 = (b + 0.5f) / 4; break; } }
    VLOG("guest frame times: last %.0f s p50 %.2f / p95 %.2f / max %.2f ms (%u frames); run p50 %.2f / p95 %.2f / max %.2f ms (%llu frames)", (t - win_t0) / 1e9,
         win[nwin / 2], win[nwin * 95 / 100], win[nwin - 1], nwin, r50, r95, run_max, (unsigned long long)total);
    win_t0 = t; nwin = 0;
}

static void barrier(VkCommandBuffer cb, VkImage img, VkImageLayout from, VkImageLayout to, VkAccessFlags src, VkAccessFlags dst, VkPipelineStageFlags ss, VkPipelineStageFlags ds) {
    VkImageMemoryBarrier b = {.sType = VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER, .srcAccessMask = src, .dstAccessMask = dst, .oldLayout = from, .newLayout = to,
        .srcQueueFamilyIndex = VK_QUEUE_FAMILY_IGNORED, .dstQueueFamilyIndex = VK_QUEUE_FAMILY_IGNORED, .image = img,
        .subresourceRange = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, VK_REMAINING_ARRAY_LAYERS}};
    px_vkCmdPipelineBarrier(cb, ss, ds, 0, 0, NULL, 0, NULL, 1, &b);
}
// Copy the guest's image i into real image j and submit it on q after the guest's waits (and the host's own acquire, own_acq); under present_mu.
// fg_in: frame generation's input (GENERAL layout), which gets the picture (fg_area of the image, at its own origin) bit for bit, in this command buffer: the
// guest's next acquire of i waits for its fence
static VkResult copy_submit(GSwap *s, VkQueue q, uint32_t i, uint32_t j, const VkPresentInfoKHR *info, VkSemaphore own_acq, VkImage fg_in, VkRect2D fg_area) {
    if (!s->pool) {
        // The copy goes on a queue whose family runs transfer commands: the present's if it does, else one the game took of a graphics family
        VkQueueFamilyProperties fp[16]; uint32_t nf = 16;
        px_vkGetPhysicalDeviceQueueFamilyProperties(phys_of(s->dev), &nf, fp);   // 3DECKER-NX
        uint32_t fam = UINT32_MAX; VkQueue cq = VK_NULL_HANDLE; unsigned nq = atomic_load(&nqueues);
        const VkQueueFlags runs = VK_QUEUE_GRAPHICS_BIT | VK_QUEUE_COMPUTE_BIT | VK_QUEUE_TRANSFER_BIT;
        for (unsigned k = 0; k < nq; k++) if (queues[k].q == q && queues[k].family < nf && (fp[queues[k].family].queueFlags & runs)) { cq = q; fam = queues[k].family; }
        for (unsigned k = 0; k < nq && !cq; k++) if (queues[k].family < nf && (fp[queues[k].family].queueFlags & VK_QUEUE_GRAPHICS_BIT)) { cq = queues[k].q; fam = queues[k].family; }
        if (!cq) { VRED("guest present: no queue of the game's runs transfer commands (present queue %p)", (void *)q); return VK_ERROR_INITIALIZATION_FAILED; }
        for (unsigned k = 0; k < nq; k++) if (queues[k].q == q) VLOG("guest present: on family %u (flags 0x%x); the copy on family %u (flags 0x%x)%s", queues[k].family,
            queues[k].family < nf ? fp[queues[k].family].queueFlags : 0, fam, fp[fam].queueFlags, cq == q ? "" : ", another queue");
        s->cq = cq;
        VkCommandPoolCreateInfo pci = {.sType = VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO, .flags = VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT, .queueFamilyIndex = fam};
        VkResult r = px_vkCreateCommandPool(s->dev, &pci, NULL, &s->pool);
        VkCommandBufferAllocateInfo ai = {.sType = VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO, .commandPool = s->pool, .level = VK_COMMAND_BUFFER_LEVEL_PRIMARY, .commandBufferCount = s->n};
        if (r == VK_SUCCESS) r = px_vkAllocateCommandBuffers(s->dev, &ai, s->cb);
        if (r != VK_SUCCESS) { VRED("guest present: the copy's command buffers: %d", r); if (s->pool) px_vkDestroyCommandPool(s->dev, s->pool, NULL); s->pool = VK_NULL_HANDLE; return r; }
        s->family = fam;
    }
    if (s->busy[i]) { FP_IN; fpreal_vkWaitForFences(s->dev, 1, &s->done[i], VK_TRUE, UINT64_MAX); FP_OUT; s->busy[i] = 0; }
    px_vkResetFences(s->dev, 1, &s->done[i]);
    // CommandBuffers are dispatchable: the loader's trampolines need the device's dispatch in them (vkAllocateCommandBuffers did it)
    VkCommandBuffer cb = s->cb[i];
    px_vkResetCommandBuffer(cb, 0);
    VkCommandBufferBeginInfo bi = {.sType = VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO, .flags = VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT};
    px_vkBeginCommandBuffer(cb, &bi);
    barrier(cb, s->proxy[i], VK_IMAGE_LAYOUT_PRESENT_SRC_KHR, VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL, 0, VK_ACCESS_TRANSFER_READ_BIT, VK_PIPELINE_STAGE_ALL_COMMANDS_BIT, VK_PIPELINE_STAGE_TRANSFER_BIT);
    barrier(cb, s->img[j], VK_IMAGE_LAYOUT_UNDEFINED, VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL, 0, VK_ACCESS_TRANSFER_WRITE_BIT, VK_PIPELINE_STAGE_ALL_COMMANDS_BIT, VK_PIPELINE_STAGE_TRANSFER_BIT);
    VkImageCopy rg = {.srcSubresource = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 0, 1}, .dstSubresource = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 0, 1},
                      .extent = {s->ci.imageExtent.width, s->ci.imageExtent.height, 1}};
    px_vkCmdCopyImage(cb, s->proxy[i], VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL, s->img[j], VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL, 1, &rg);
    barrier(cb, s->img[j], VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL, VK_IMAGE_LAYOUT_PRESENT_SRC_KHR, VK_ACCESS_TRANSFER_WRITE_BIT, 0, VK_PIPELINE_STAGE_TRANSFER_BIT, VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT);
    if (fg_in) {   // the chain's reads of this input two frames ago (earlier submissions on this queue) before the write
        barrier(cb, fg_in, VK_IMAGE_LAYOUT_GENERAL, VK_IMAGE_LAYOUT_GENERAL, VK_ACCESS_MEMORY_READ_BIT | VK_ACCESS_MEMORY_WRITE_BIT, VK_ACCESS_TRANSFER_WRITE_BIT, VK_PIPELINE_STAGE_ALL_COMMANDS_BIT, VK_PIPELINE_STAGE_TRANSFER_BIT);
        VkImageCopy fr = {.srcSubresource = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 0, 1}, .srcOffset = {fg_area.offset.x, fg_area.offset.y, 0},
                          .dstSubresource = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 0, 1}, .extent = {fg_area.extent.width, fg_area.extent.height, 1}};
        px_vkCmdCopyImage(cb, s->proxy[i], VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL, fg_in, VK_IMAGE_LAYOUT_GENERAL, 1, &fr);
    }
    barrier(cb, s->proxy[i], VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL, VK_IMAGE_LAYOUT_PRESENT_SRC_KHR, 0, 0, VK_PIPELINE_STAGE_TRANSFER_BIT, VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT);
    px_vkEndCommandBuffer(cb);
    VkSemaphore waits[17]; VkPipelineStageFlags stages[17]; uint32_t nw = 0;
    for (uint32_t k = 0; k < info->waitSemaphoreCount && nw < 16; k++) { waits[nw] = info->pWaitSemaphores[k]; stages[nw++] = VK_PIPELINE_STAGE_ALL_COMMANDS_BIT; }
    if (own_acq) { waits[nw] = own_acq; stages[nw++] = VK_PIPELINE_STAGE_TRANSFER_BIT; }
    VkSubmitInfo si = {.sType = VK_STRUCTURE_TYPE_SUBMIT_INFO, .waitSemaphoreCount = nw, .pWaitSemaphores = waits, .pWaitDstStageMask = stages,
        .commandBufferCount = 1, .pCommandBuffers = &cb, .signalSemaphoreCount = 1, .pSignalSemaphores = &s->copied[j]};
    pthread_mutex_t *m = queue_lock(s->cq); pthread_mutex_lock(m);
    FP_IN; VkResult r = fpreal_vkQueueSubmit(s->cq, 1, &si, s->done[i]); FP_OUT;
    pthread_mutex_unlock(m);
    if (r == VK_SUCCESS) s->busy[i] = 1;
    return r;
}

#ifdef NX_LSFG
// PEANUTS: frame generation in the guest's present (Lossless Scaling's LSFG, GPL-3.0-or-later: dm/gfx/vk_android/lsfg, the chain vka_framegen.c runs for the NVN replay,
// here on the game's own device and queue). copy_submit copies each game frame also into the chain's input; one more submission on the copy's queue runs the chain and
// copies each generated frame into an Android image the host acquires itself, and those are presented before the game's frame: FIFO (swap_window), each held for an
// equal share of the game's frame interval with VK_GOOGLE_display_timing where the device has it. The Android swapchain gets as many more images as generated frames a
// game frame can have. Pacing and the launcher's status are vka_framegen.c's (vka_fg_pace_step, vka_fg_report). The guest's 32-bit 8-bit-per-channel formats (RGBA, BGRA,
// either sRGB or not) are copied bit for bit into the chain's RGBA8 input and back: the chain sees red and blue swapped for BGRA, which its output undoes
#include "lsfg/lsfg.h"
#include "vka_fg_pace.h"
enum { GFG_SLOTS = 3 };
static struct {
    int state;   // 0 not tried, 1 shaders loaded, -1 unavailable
    lsfg_modules mods;
    VkDevice dev; vka_fns fn; lsfg_dev d; VkPhysicalDeviceMemoryProperties mp;
    lsfg_chain *chain; VkExtent2D ext; int flow;
    VkImage out[LSFG_MAX_GENERATIONS]; VkDeviceMemory out_mem[LSFG_MAX_GENERATIONS]; VkImageView out_view[LSFG_MAX_GENERATIONS];
    VkCommandPool pool; struct { VkCommandBuffer cb; VkFence fence; int busy; VkSemaphore acq[LSFG_MAX_GENERATIONS]; } fr[GFG_SLOTS]; unsigned fi;
    lsfg_pacer pacer; uint64_t count; uint32_t warm_streak; size_t prev_ng; double acq_s; uint64_t last_desired; uint32_t present_id;
    lsfg_watch *watch; vka_fg_caphold caphold; vka_fg_autoflow af;   // GPU time and the still picture, the refresh cap held, the automatic flow (as vka_framegen.c)
    int movie;   // PEANUTS: this frame's generation paused for a movie (DM_LSFG_MOVIE)
} G;
static double fgw_idle_s;   // how long the present thread (below) waited for the game's last frame
static double fg_mono_s(void) { return now_ns() / 1e9; }
static uint32_t gd_mem_type(const lsfg_dev *d, uint32_t bits, VkMemoryPropertyFlags want) {
    (void)d;
    for (uint32_t t = 0; t < G.mp.memoryTypeCount; t++) if ((bits >> t & 1) && (G.mp.memoryTypes[t].propertyFlags & want) == want) return t;
    return UINT32_MAX;
}
static int gd_queue_idle(const lsfg_dev *d) {
    pthread_mutex_lock(d->qmu); FP_IN; VkResult r = fpreal_vkQueueWaitIdle(d->q); FP_OUT; pthread_mutex_unlock(d->qmu);
    return r == VK_SUCCESS;
}
static int fg_fmt_ok(VkFormat f) {
    switch (f) {
    case VK_FORMAT_R8G8B8A8_UNORM: case VK_FORMAT_R8G8B8A8_SRGB: case VK_FORMAT_B8G8R8A8_UNORM: case VK_FORMAT_B8G8R8A8_SRGB:
    case VK_FORMAT_A8B8G8R8_UNORM_PACK32: case VK_FORMAT_A8B8G8R8_SRGB_PACK32: return 1;
    default: return 0;
    }
}
static void fg_idle(void) {   // under present_mu
    for (int k = 0; k < GFG_SLOTS; k++) if (G.fr[k].busy) { FP_IN; fpreal_vkWaitForFences(G.dev, 1, &G.fr[k].fence, VK_TRUE, UINT64_MAX); FP_OUT; G.fr[k].busy = 0; }
}
// The chain, its outputs and the submissions' objects; the shaders stay. Under present_mu
static void fg_teardown(void) {
    if (!G.dev) return;
    fg_idle();
    { FP_IN; lsfg_watch_free(G.watch); FP_OUT; } G.watch = NULL; memset(&G.caphold, 0, sizeof G.caphold);
    lsfg_chain_free(G.chain); G.chain = NULL;
    for (int i = 0; i < LSFG_MAX_GENERATIONS; i++) {
        if (G.out_view[i]) G.fn.vkDestroyImageView(G.dev, G.out_view[i], NULL);
        if (G.out[i]) G.fn.vkDestroyImage(G.dev, G.out[i], NULL);
        if (G.out_mem[i]) G.fn.vkFreeMemory(G.dev, G.out_mem[i], NULL);
        G.out_view[i] = VK_NULL_HANDLE; G.out[i] = VK_NULL_HANDLE; G.out_mem[i] = VK_NULL_HANDLE;
    }
    for (int k = 0; k < GFG_SLOTS; k++) {
        if (G.fr[k].fence) G.fn.vkDestroyFence(G.dev, G.fr[k].fence, NULL);
        for (int g = 0; g < LSFG_MAX_GENERATIONS; g++) if (G.fr[k].acq[g]) G.fn.vkDestroySemaphore(G.dev, G.fr[k].acq[g], NULL);
    }
    memset(G.fr, 0, sizeof G.fr);
    if (G.pool) G.fn.vkDestroyCommandPool(G.dev, G.pool, NULL);
    G.pool = VK_NULL_HANDLE; G.ext = (VkExtent2D){0, 0};
    lsfg_pacer_reset(&G.pacer); G.count = 0; G.warm_streak = 0; G.prev_ng = 0; G.acq_s = 0; G.last_desired = 0;
}
static int fg_load(void) {
    if (G.state) return G.state > 0;
    const char *path = getenv("DM_LSFG_DLL");
    if (!path || !*path) { G.state = -1; vka_fg_report(-1, "no Lossless.dll (the launcher looks in Documents/Emulation/bios, Switch2 and the app's files; or pick it in the launcher)"); return 0; }
    uint64_t t0 = now_ns();
    int r = lsfg_dll_load(path, &G.mods);
    if (r) { char b[200]; snprintf(b, sizeof b, "%s: %s", path, lsfg_status_name(r)); G.state = -1; vka_fg_report(-1, b); VRED("guest frame generation unavailable: %s", b); return 0; }
    VLOG("guest frame generation: %d shaders from %s (%.1f ms)", G.mods.n, path, (now_ns() - t0) / 1e6);
#ifdef NX_VK_LEGACY
    {   // 3DECKER-NX Legacy: a Vulkan 1.1 / 1.2 device takes SPIR-V up to 1.3 / 1.5 only (fg_prepare checked the features the chain needs)
        PFN_vkGetPhysicalDeviceProperties props = (PFN_vkGetPhysicalDeviceProperties)dlsym(loader, "vkGetPhysicalDeviceProperties");
        VkPhysicalDeviceProperties pp = {0}; if (props && last_physical) props(last_physical, &pp);
        uint32_t ver = 0, caps[64], most = pp.apiVersion >= VK_API_VERSION_1_3 ? 0x10600u : pp.apiVersion >= VK_API_VERSION_1_2 ? 0x10500u : 0x10300u; int nc;
        if (!lsfg_modules_scan(&G.mods, &ver, caps, 64, &nc) || ver > most) {
            char b[160]; snprintf(b, sizeof b, "the GPU lacks SPIR-V %u.%u (the device takes up to %u.%u)", ver >> 16 & 0xff, ver >> 8 & 0xff, most >> 16 & 0xff, most >> 8 & 0xff);
            lsfg_modules_free(&G.mods); G.state = -1; vka_fg_report(-1, b); VRED("guest frame generation unavailable: %s", b); return 0;
        }
    }
#endif
    G.state = 1;
    return 1;
}
// The chain for s's images on s's copy queue, made again when they changed. Under present_mu
static int fg_chain(GSwap *s, int flow, VkExtent2D e) {   // e: the picture's size
    if (G.chain && G.dev == s->dev && G.d.q == s->cq && G.ext.width == e.width && G.ext.height == e.height && G.flow == flow) return 1;
    fg_teardown();
    if (G.dev != s->dev) {   // the game's device: its entry points (a missing optional one is NULL) and memory types
        memset(&G.fn, 0, sizeof G.fn);
        G.fn.vkGetDeviceProcAddr = real_gdpa;
#define GD(f) G.fn.f = (PFN_##f)real_gdpa(s->dev, #f);
        VKA_DEVICE_FNS(GD)
#undef GD
        px_vkGetPhysicalDeviceMemoryProperties(phys_of(s->dev), &G.mp);   // 3DECKER-NX
        G.dev = s->dev;
    }
    PFN_vkGetPhysicalDeviceProperties props = (PFN_vkGetPhysicalDeviceProperties)dlsym(loader, "vkGetPhysicalDeviceProperties");
    VkPhysicalDeviceProperties pp = {0}; if (props) props(phys_of(s->dev), &pp);   // 3DECKER-NX
    G.d = (lsfg_dev){s->dev, s->cq, s->family, queue_lock(s->cq), pp.limits.minUniformBufferOffsetAlignment ? pp.limits.minUniformBufferOffsetAlignment : 256, &G.fn, gd_mem_type, gd_queue_idle, NULL};
    VkResult r = VK_SUCCESS;
    for (int i = 0; i < LSFG_MAX_GENERATIONS && r == VK_SUCCESS; i++) {
        VkImageCreateInfo ci = {.sType = VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO, .imageType = VK_IMAGE_TYPE_2D, .format = VK_FORMAT_R8G8B8A8_UNORM, .extent = {e.width, e.height, 1}, .mipLevels = 1, .arrayLayers = 1,
            .samples = VK_SAMPLE_COUNT_1_BIT, .tiling = VK_IMAGE_TILING_OPTIMAL, .usage = VK_IMAGE_USAGE_STORAGE_BIT | VK_IMAGE_USAGE_SAMPLED_BIT | VK_IMAGE_USAGE_TRANSFER_SRC_BIT | VK_IMAGE_USAGE_TRANSFER_DST_BIT};
        r = G.fn.vkCreateImage(s->dev, &ci, NULL, &G.out[i]);
        VkMemoryRequirements mr = {0}; if (r == VK_SUCCESS) G.fn.vkGetImageMemoryRequirements(s->dev, G.out[i], &mr);
        VkMemoryAllocateInfo ai = {.sType = VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO, .allocationSize = mr.size, .memoryTypeIndex = gd_mem_type(&G.d, mr.memoryTypeBits, VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT)};
        if (r == VK_SUCCESS && ai.memoryTypeIndex == UINT32_MAX) r = VK_ERROR_OUT_OF_DEVICE_MEMORY;
        if (r == VK_SUCCESS) r = G.fn.vkAllocateMemory(s->dev, &ai, NULL, &G.out_mem[i]);
        if (r == VK_SUCCESS) r = G.fn.vkBindImageMemory(s->dev, G.out[i], G.out_mem[i], 0);
        VkImageViewCreateInfo vi = {.sType = VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO, .image = G.out[i], .viewType = VK_IMAGE_VIEW_TYPE_2D, .format = VK_FORMAT_R8G8B8A8_UNORM,
            .subresourceRange = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, 1}};
        if (r == VK_SUCCESS) r = G.fn.vkCreateImageView(s->dev, &vi, NULL, &G.out_view[i]);
    }
    VkCommandPoolCreateInfo pci = {.sType = VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO, .flags = VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT, .queueFamilyIndex = s->family};
    if (r == VK_SUCCESS) r = G.fn.vkCreateCommandPool(s->dev, &pci, NULL, &G.pool);
    VkSemaphoreCreateInfo sci = {.sType = VK_STRUCTURE_TYPE_SEMAPHORE_CREATE_INFO};
    VkFenceCreateInfo fci = {.sType = VK_STRUCTURE_TYPE_FENCE_CREATE_INFO};
    for (int k = 0; k < GFG_SLOTS && r == VK_SUCCESS; k++) {
        VkCommandBufferAllocateInfo ai = {.sType = VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO, .commandPool = G.pool, .level = VK_COMMAND_BUFFER_LEVEL_PRIMARY, .commandBufferCount = 1};
        r = G.fn.vkAllocateCommandBuffers(s->dev, &ai, &G.fr[k].cb);
        if (r == VK_SUCCESS) r = G.fn.vkCreateFence(s->dev, &fci, NULL, &G.fr[k].fence);
        for (int g = 0; g < LSFG_MAX_GENERATIONS && r == VK_SUCCESS; g++) r = G.fn.vkCreateSemaphore(s->dev, &sci, NULL, &G.fr[k].acq[g]);
    }
    if (r != VK_SUCCESS) { VRED("guest frame generation: its images and command buffers: %d", r); fg_teardown(); return 0; }
    uint64_t t0 = now_ns();
    { FP_IN; G.chain = lsfg_chain_new(&G.d, &G.mods, e, flow ? flow / 100.0f : 1.0f, G.out, G.out_view); FP_OUT; }
    if (!G.chain) { fg_teardown(); return 0; }
    G.ext = e; G.flow = flow;
    { FP_IN; G.watch = lsfg_watch_new(&G.d, G.chain, GFG_SLOTS, pp.limits.timestampPeriod); FP_OUT; }   // (without it the GPU time and the still picture are off)
    VLOG("guest frame generation: chain for %ux%u (format %d), flow %d%%, made in %.1f ms on queue family %u", e.width, e.height, s->ci.imageFormat, flow, (now_ns() - t0) / 1e6, s->family);
    return 1;
}
static void fg_free_for(VkDevice d) { real_lock(); if (G.dev == d) { fg_teardown(); G.dev = VK_NULL_HANDLE; } real_unlock(); }   // (real_mu: the present thread's chain)   // a swapchain of d went: the next present makes the chain again

// The output frame rate as the window's (ANativeWindow_setFrameRate, as vka_present.c does for the NVN path): without it the system runs a 120 Hz panel at the game's
// own 60 and pacing finds no refresh left for a generated frame. Up at once, down only after the lower rate held for 2 s; 0: no preference (frame generation off)
static void fg_window_rate(ANativeWindow *win, int fps) {
    static ANativeWindow *set_win; static int set_fps, want_low; static uint64_t low_since;
    if (fps > 0 && fps < 30) fps = 30;
    if (fps > 0 && fps < set_fps && win == set_win) {
        if (fps != want_low) { want_low = fps; low_since = now_ns(); }
        if (now_ns() - low_since < 2000000000ull) return;
    }
    want_low = 0;
    if (fps == set_fps && win == set_win) return;
    static int (*set_rate)(ANativeWindow *, float, int8_t); static int looked;   // libnativewindow (API 30)
    if (!looked) { looked = 1; void *h = dlopen("libnativewindow.so", RTLD_NOW); if (h) set_rate = (int (*)(ANativeWindow *, float, int8_t))dlsym(h, "ANativeWindow_setFrameRate"); }
    if (!set_rate || !win) return;
    int r = set_rate(win, (float)fps, 0 /* ANATIVEWINDOW_FRAME_RATE_COMPATIBILITY_DEFAULT */);
    set_win = win; set_fps = fps;
    VLOG("guest frame generation: window frame rate %d fps%s", fps, r ? " (not taken)" : "");
}

// The game's frame (guest image i, in Android image j) and the generated frames before it; under present_mu, inside vka_guest_begin_wsi (window win). *shown: the generated frames presented
static VkResult fg_present(GSwap *s, VkQueue q, uint32_t i, uint32_t j, const VkPresentInfoKHR *info, VkSemaphore own, ANativeWindow *win, const guest_crop_rect *crop, int *shown) {
    int mult = 2, target = 0, flow = 75;
    int on = vka_fg_settings(&mult, &target, &flow);
    size_t ng = 0; uint32_t kg[LSFG_MAX_GENERATIONS]; unsigned k = 0; uint64_t count = 0; vka_fg_pace_out po = {0}; uint64_t rns = 0; int still = 0;
    int run = on && s->pool && fg_fmt_ok(s->ci.imageFormat) && fg_load();   // (s->pool: the copy's queue is known after the first present)
    if (!on) { if (G.chain) { fg_teardown(); VLOG("guest frame generation off"); } vka_fg_report(0, "off"); vka_fps_fg(0, 1); fg_window_rate(win, 0); }
    else if (s->pool && !fg_fmt_ok(s->ci.imageFormat)) {
        char b[96]; snprintf(b, sizeof b, "the game's swapchain format %d cannot be copied into the chain", s->ci.imageFormat);
        static int told; if (!told++) VRED("guest frame generation: %s", b);
        vka_fg_report(-1, b); vka_fps_fg(-1, 1);
    } else if (G.state < 0) vka_fps_fg(-1, 1);
    // The chain runs on the picture the window shows (the VI source rectangle, crop): Super Mario Galaxy draws 1280x720 into the top left of a 1920x1080
    // image, and a chain on the whole image did 2.25 times the work on pixels never shown (and took the empty border for part of the scene at the picture's
    // edges). The picture's pixels are copied 1:1, so the generated frames' detail is the same. A rectangle that changes makes the chain again (~0.5 s) only
    // once the new one held for 30 game frames (a game's first frames and menus switch it): until then no frame is generated
    VkRect2D area = crop && crop->right ? (VkRect2D){{crop->left, crop->top}, {(uint32_t)(crop->right - crop->left), (uint32_t)(crop->bottom - crop->top)}}
                                        : (VkRect2D){{0, 0}, s->ci.imageExtent};
    { static VkRect2D held; static int held_n;
      if (memcmp(&area, &held, sizeof area)) { held = area; held_n = 0; } else if (held_n < 1000) held_n++;
      if (run && held_n < 30 && (!G.chain || G.ext.width != area.extent.width || G.ext.height != area.extent.height)) run = 0; }
    // The automatic flow (DM_LSFG_AUTOFLOW, as vka_framegen.c): the setting's flow is the most it uses, lowered while frame generation's GPU time is over its share
    if (run) {
        double age = 1e9, ms = G.chain ? lsfg_watch_ms(G.watch, G.flow, &age) : 0; int from = 0, budget = VKA_ENV("DM_LSFG_AUTOFLOW", 25);
        flow = vka_fg_autoflow_step(&G.af, flow, budget, ms, age, G.pacer.smoothed_interval, fg_mono_s(), &from);
        if (from) VLOG("guest frame generation: flow %d%% -> %d%% (automatic: GPU %.2f ms a game frame, %.0f%% of the %.1f ms game frame interval, DM_LSFG_AUTOFLOW=%d%%; the setting is %d%%)",
                       from, flow, ms, ms / (G.pacer.smoothed_interval * 1e3) * 100.0, G.pacer.smoothed_interval * 1e3, budget, G.af.user);
    }
    if (run && !fg_chain(s, flow, area.extent)) {
        G.state = -1; vka_fg_report(-1, "the frame generation chain could not be made (see the [RED] lines)"); vka_fps_fg(-1, 1); run = 0;
    }
    if (run) {
        int nxhost_fps_limit_get(void) __attribute__((weak)), nxhost_fps_decoupled(void) __attribute__((weak));
        if (gfg.timing && VKA_ENV("DM_VK_FG_REFRESH_CAP", 1) && G.fn.vkGetRefreshCycleDurationGOOGLE) {
            VkRefreshCycleDurationGOOGLE rc = {0};
            FP_IN; if (G.fn.vkGetRefreshCycleDurationGOOGLE(s->dev, s->real, &rc) == VK_SUCCESS) rns = rc.refreshDuration; FP_OUT;
        }
        int lim = &nxhost_fps_limit_get ? nxhost_fps_limit_get() : 0;
        double period = lim > 0 ? 1.0 / lim : rns ? rns / 1e9 : 1.0 / 60;
        G.pacer.decoupled = &nxhost_fps_decoupled && nxhost_fps_decoupled();
        G.pacer.min_base = (float)VKA_ENV("DM_LSFG_MIN_FPS", 30);
        count = G.count;
        po = vka_fg_pace_step_h(&G.pacer, &G.count, &G.warm_streak, LSFG_MAX_GENERATIONS, mult, target, period, rns, fg_mono_s(), G.prev_ng, G.acq_s, fgw_idle_s,
                                &G.caphold, VKA_ENV("DM_LSFG_CAP_HOLD", 3000) / 1000.0);   // the refresh cap's verdict held
        ng = po.ng;
        still = ng && lsfg_watch_still(G.watch) >= 2 && VKA_ENV("DM_LSFG_STILL", 1);   // three identical game frames: nothing generated until one differs
        if (still) { ng = 0; G.pacer.issued = 0; }
        { int dm_movie_playing(void);   // PEANUTS: pause during movies (DM_LSFG_MOVIE=1, the player's choice; off by default), as vka_framegen.c
          int on = VKA_ENV("DM_LSFG_MOVIE", 0) && dm_movie_playing(), mv = ng && on;   // logged on on: ng is 0 on some frames of its own
          if (mv) { ng = 0; G.pacer.issued = 0; still = 0; G.movie = 1; } else G.movie = 0;
          static int was; if (on != was) { was = on; mv = on; VLOG("guest frame generation: %s (DM_LSFG_MOVIE)", mv ? "paused while a movie plays" : "resumed after the movie"); } }
        if (ng > s->fg_room) ng = s->fg_room;   // no more than the Android images beside the game's: an acquire past them waits (and stutters the game)
        int out_fps = target > 0 ? target : (int)(mult / (po.interval > 0 ? po.interval : period) + 0.5);
        // No more than the panel runs at (x4 of a 60 fps game asked for 240). 3DECKER-NX: but a panel held at 60 Hz (Android 15+ runs games at 60 Hz unless the window
        // asks for more) is not the ceiling: capped to it, 60 fps x2 asked for 60, the panel stayed at 60 and the pacing found no refresh left for a generated frame.
        // Under 90 Hz the ceiling is 120 (a panel without such a mode keeps its own: the request is a preference)
        { int hz = rns ? (int)(1e9 / rns + 0.5) : 0, top = hz >= 90 ? hz : 120; if (out_fps > top) out_fps = top; }
        fg_window_rate(win, out_fps);
        k = G.fi++ % GFG_SLOTS;
        if (G.fr[k].busy) { FP_IN; fpreal_vkWaitForFences(s->dev, 1, &G.fr[k].fence, VK_TRUE, UINT64_MAX); lsfg_watch_take(G.watch, (int)k); FP_OUT; G.fr[k].busy = 0; }
        // The generated frames' Android images: the host acquires them itself, as many as the swapchain gives within a refresh or two
        uint64_t t0 = now_ns(), to = rns ? 3 * rns : 50000000ull;
        for (size_t g = 0; g < ng; g++) {
            FP_IN; VkResult ar = real_vkAcquireNextImageKHR(s->dev, s->real, to, G.fr[k].acq[g], VK_NULL_HANDLE, &kg[g]); FP_OUT;
            if (ar != VK_SUCCESS && ar != VK_SUBOPTIMAL_KHR) { static int n; if (n++ < 8) VLOG("guest frame generation: no Android image for generated frame %zu of %zu (%d)", g + 1, ng, ar); ng = g; break; }
            if (!real_index(kg[g], s->nreal)) {   // its semaphore is signalled: a new one, and the swapchain is made again before the next frame
                VkSemaphoreCreateInfo sci = {.sType = VK_STRUCTURE_TYPE_SEMAPHORE_CREATE_INFO}; VkSemaphore ns = VK_NULL_HANDLE;
                if (px_vkCreateSemaphore(s->dev, &sci, NULL, &ns) == VK_SUCCESS) G.fr[k].acq[g] = ns;
                s->stale = 1; ng = g; break;
            }
        }
        G.acq_s = (now_ns() - t0) / 1e9;
    }
    VkResult r = copy_submit(s, q, i, j, info, own, run ? lsfg_chain_input(G.chain, count) : VK_NULL_HANDLE, area);
    if (run && r == VK_SUCCESS && (po.warm || ng)) {
        VkCommandBuffer cb = G.fr[k].cb;
        G.fn.vkResetFences(s->dev, 1, &G.fr[k].fence);
        G.fn.vkResetCommandBuffer(cb, 0);
        VkCommandBufferBeginInfo bi = {.sType = VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO, .flags = VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT};
        G.fn.vkBeginCommandBuffer(cb, &bi);
        VkMemoryBarrier mb = {.sType = VK_STRUCTURE_TYPE_MEMORY_BARRIER, .srcAccessMask = VK_ACCESS_MEMORY_WRITE_BIT, .dstAccessMask = VK_ACCESS_MEMORY_READ_BIT | VK_ACCESS_MEMORY_WRITE_BIT};
        // the input copy (copy_submit, earlier on this queue) and the copies out of the last generated frames before the chain
        G.fn.vkCmdPipelineBarrier(cb, VK_PIPELINE_STAGE_ALL_COMMANDS_BIT, VK_PIPELINE_STAGE_ALL_COMMANDS_BIT, 0, 1, &mb, 0, NULL, 0, NULL);
        lsfg_watch_begin(G.watch, cb, (int)k);
        if (po.warm) lsfg_chain_shared(G.chain, cb, count);
        for (size_t g = 0; g < ng; g++) lsfg_chain_generate(G.chain, cb, count, ng, g);
        lsfg_watch_end(G.watch, cb, (int)k, po.warm, ng, G.flow);   // GPU time, and the probe of the frame the shared passes took
        G.fn.vkCmdPipelineBarrier(cb, VK_PIPELINE_STAGE_ALL_COMMANDS_BIT, VK_PIPELINE_STAGE_TRANSFER_BIT, 0, 1, &mb, 0, NULL, 0, NULL);
        VkImageCopy rg = {.srcSubresource = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 0, 1}, .dstSubresource = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 0, 1},
                          .dstOffset = {area.offset.x, area.offset.y, 0}, .extent = {G.ext.width, G.ext.height, 1}};   // into the picture's place (the window shows only it)
        for (size_t g = 0; g < ng; g++) {
            barrier(cb, s->img[kg[g]], VK_IMAGE_LAYOUT_UNDEFINED, VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL, 0, VK_ACCESS_TRANSFER_WRITE_BIT, VK_PIPELINE_STAGE_TRANSFER_BIT, VK_PIPELINE_STAGE_TRANSFER_BIT);
            G.fn.vkCmdCopyImage(cb, G.out[g], VK_IMAGE_LAYOUT_GENERAL, s->img[kg[g]], VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL, 1, &rg);
            barrier(cb, s->img[kg[g]], VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL, VK_IMAGE_LAYOUT_PRESENT_SRC_KHR, VK_ACCESS_TRANSFER_WRITE_BIT, 0, VK_PIPELINE_STAGE_TRANSFER_BIT, VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT);
        }
        G.fn.vkEndCommandBuffer(cb);
        VkPipelineStageFlags st[LSFG_MAX_GENERATIONS] = {VK_PIPELINE_STAGE_TRANSFER_BIT, VK_PIPELINE_STAGE_TRANSFER_BIT, VK_PIPELINE_STAGE_TRANSFER_BIT};
        VkSemaphore sig[LSFG_MAX_GENERATIONS]; for (size_t g = 0; g < ng; g++) sig[g] = s->copied[kg[g]];
        VkSubmitInfo si = {.sType = VK_STRUCTURE_TYPE_SUBMIT_INFO, .waitSemaphoreCount = (uint32_t)ng, .pWaitSemaphores = G.fr[k].acq, .pWaitDstStageMask = st,
            .commandBufferCount = 1, .pCommandBuffers = &cb, .signalSemaphoreCount = (uint32_t)ng, .pSignalSemaphores = sig};
        pthread_mutex_t *m = queue_lock(s->cq); pthread_mutex_lock(m);
        FP_IN; VkResult sr = fpreal_vkQueueSubmit(s->cq, 1, &si, G.fr[k].fence); FP_OUT;
        pthread_mutex_unlock(m);
        if (sr == VK_SUCCESS) G.fr[k].busy = 1;
        else { static int n; if (n++ < 8) VRED("guest frame generation submission: %d", sr); ng = 0; }   // (any images it acquired are given back by the swapchain's next re-creation)
    } else if (run && ng) ng = 0;
    // The presents: the generated frames, then the game's; with display timing each is held for hold (the first at once when the last one's time is past)
    uint64_t hold = run && ng && gfg.timing ? (uint64_t)(po.hold * 1e9) : 0, t = 0;
    if (hold) { uint64_t now = now_ns(); t = G.last_desired && G.last_desired + hold > now ? G.last_desired + hold : now; }
    VkResult worst = VK_SUCCESS;
    for (size_t g = 0; g <= ng && r == VK_SUCCESS; g++) {
        uint32_t idx = g < ng ? kg[g] : j;
        VkPresentTimeGOOGLE pt = {.presentID = ++G.present_id, .desiredPresentTime = t + g * hold};
        VkPresentTimesInfoGOOGLE ptv = {.sType = VK_STRUCTURE_TYPE_PRESENT_TIMES_INFO_GOOGLE, .swapchainCount = 1, .pTimes = &pt};
        VkPresentInfoKHR pi = {.sType = VK_STRUCTURE_TYPE_PRESENT_INFO_KHR, .pNext = hold ? &ptv : NULL, .waitSemaphoreCount = 1, .pWaitSemaphores = &s->copied[idx],
                               .swapchainCount = 1, .pSwapchains = &s->real, .pImageIndices = &idx};
        pthread_mutex_t *qm = queue_lock(q); pthread_mutex_lock(qm);   // (the present thread: the game submits to this queue meanwhile)
        FP_IN; VkResult pr = real_vkQueuePresentKHR(q, &pi); FP_OUT;
        pthread_mutex_unlock(qm);
        if (g < ng && (pr == VK_SUCCESS || pr == VK_SUBOPTIMAL_KHR)) (*shown)++;
        if (pr != VK_SUCCESS && worst == VK_SUCCESS) worst = pr;
        if (g == ng) G.last_desired = hold ? pt.desiredPresentTime : 0;
    }
    if (r == VK_SUCCESS) r = worst;
    if (run) {
        G.prev_ng = ng;
        int st2 = ng ? 1 : 2;
        char why[96]; snprintf(why, sizeof why, "on, the display runs at %.0f Hz: no refresh left for a generated frame", rns ? 1e9 / (double)rns : 0.0);
        vka_fg_report(st2, st2 == 1 ? "generating" : G.movie ? "on, paused while a movie plays" : still ? "on, the picture is still: nothing to generate" : po.capped ? why : "on, waiting for a steady frame rate");
        { static double last; double tn = fg_mono_s(); if (still && tn - last >= 10.0) { last = tn; VLOG("guest frame generation: the picture is still: not generating until it changes (at most a line in 10 s)"); } }
        static int logged; if (st2 == 1 && !logged) { logged = 1; VLOG("guest frame generation: first %zu generated frame(s), game frame interval %.1f ms, hold %.1f ms%s", ng, po.interval * 1e3, po.hold * 1e3, hold ? " (display timing)" : ""); }
        vka_fps_fg(st2, (int)ng + 1);
    }
    return r;
}
// ---- Frame generation's present thread (PEANUTS) ----
// With frame generation (a device made with what the chain needs, gfg.ok) the game's thread does not copy, generate or present: its vkQueuePresentKHR
// submits one wait for the game's semaphores, which signals the guest image's ready semaphore, queues the image here and returns. This thread takes an
// Android image for it, copies it there and into the chain, runs the chain and presents the generated frames and the game's (fg_present): its waits for
// Android images (FIFO, display timing) and for the queue no longer hold the game's thread, the game's 1% lows. The guest's acquire hands its images out in
// turn as the Switch does, each once this thread has copied it out (pending), and signals the game's semaphore or fence itself; FIFO backpressure reaches the
// game through those images, one frame behind at most. Lock order: present_mu, then real_mu (this thread holds only real_mu while it acquires and presents)
typedef struct { GSwap *s; uint32_t i; VkQueue q; } fgw_job;
static struct {
    pthread_t th; int started; pthread_cond_t cv;   // cv (with present_mu): a job queued, one done, a guest image free
    fgw_job ring[2 * GMAX]; unsigned head, tail; GSwap *cur;
} W = {.cv = PTHREAD_COND_INITIALIZER};
static int fgw_queued(GSwap *s) { for (unsigned k = W.head; k != W.tail; k++) if (W.ring[k % (2 * GMAX)].s == s) return 1; return 0; }
// A queued frame that is not shown: its ready semaphore is waited (so it can be signalled again) and the guest image is free once that wait is done
static void fgw_drop(GSwap *s, uint32_t i, VkQueue q) {
    VkQueue dq = s->cq ? s->cq : q;
    VkPipelineStageFlags st = VK_PIPELINE_STAGE_ALL_COMMANDS_BIT;
    VkSubmitInfo si = {.sType = VK_STRUCTURE_TYPE_SUBMIT_INFO, .waitSemaphoreCount = 1, .pWaitSemaphores = &s->ready[i], .pWaitDstStageMask = &st};
    if (s->busy[i]) { FP_IN; fpreal_vkWaitForFences(s->dev, 1, &s->done[i], VK_TRUE, UINT64_MAX); FP_OUT; s->busy[i] = 0; }
    px_vkResetFences(s->dev, 1, &s->done[i]);
    pthread_mutex_t *m = queue_lock(dq); pthread_mutex_lock(m);
    FP_IN; VkResult r = fpreal_vkQueueSubmit(dq, 1, &si, s->done[i]); FP_OUT;
    pthread_mutex_unlock(m);
    if (r == VK_SUCCESS) s->busy[i] = 1;
}
// One queued frame: an Android image for it, then fg_present. Called without locks; returns with none
static void fgw_frame(fgw_job jb) {
    GSwap *s = jb.s; uint32_t i = jb.i;
    static int waits;
    for (;;) {   // the Android swapchain on the current window (made again after a window change), waiting for a window as the game's acquire did
        pthread_mutex_lock(&present_mu);
        if (s->dying) { fgw_drop(s, i, jb.q); pthread_mutex_unlock(&present_mu); return; }
        int ok = swap_window(s);
        pthread_mutex_unlock(&present_mu);
        if (ok) break;
        if (!waits++) VLOG("guest frame generation: no window: waiting for one");
        wait_window();
    }
    if (waits) { VLOG("guest frame generation: a window again after %d waits", waits); waits = 0; }
    real_lock();
    VkResult r = VK_NOT_READY; uint32_t j = 0; VkSemaphore own = VK_NULL_HANDLE;
    ANativeWindow *win = s->real && !s->stale ? vka_guest_begin_wsi(s->epoch) : NULL;
    if (win) {
        uint64_t t0 = now_ns();
        while (now_ns() - t0 < 1000000000ull) {   // (slices: a window going away is not held up)
            own = s->acq[s->acq_at++ % s->nreal];
            FP_IN; r = real_vkAcquireNextImageKHR(s->dev, s->real, 50000000ull, own, VK_NULL_HANDLE, &j); FP_OUT;
            if (r != VK_TIMEOUT && r != VK_NOT_READY) break;
        }
        if (r == VK_SUBOPTIMAL_KHR) r = VK_SUCCESS;
        if (r == VK_SUCCESS && !real_index(j, s->nreal)) { acq_renew(s, own); r = VK_ERROR_SURFACE_LOST_KHR; }   // made again before the next frame (below)
        if (r == VK_SUCCESS) {
            int xywh[4]; dm_vi_layer_crop(xywh);   // the VI source rectangle, as the game's own present does
            guest_crop_rect rect = guest_buffer_crop(xywh, s->ci.imageExtent.width, s->ci.imageExtent.height);
            rect = guest_zoom(s, rect);   // PEANUTS: Display › Zoom to fill
            if (!crop_applied || memcmp(&rect, &last_crop, sizeof rect)) {
                int err = guest_set_buffer_crop(win, &rect);
                if (err) VRED("guest VI buffer crop rejected: %d", err);
                else { last_crop = rect; crop_applied = 1; VLOG("guest VI source [%d,%d..%d,%d] on %ux%u (empty = full)", rect.left, rect.top, rect.right, rect.bottom, s->ci.imageExtent.width, s->ci.imageExtent.height); }
            }
            VkPresentInfoKHR info = {.sType = VK_STRUCTURE_TYPE_PRESENT_INFO_KHR, .waitSemaphoreCount = 1, .pWaitSemaphores = &s->ready[i]};
            int shown = 0;
            r = fg_present(s, jb.q, i, j, &info, own, win, crop_applied ? &last_crop : NULL, &shown);   // (the window shows the whole image when it refused the crop)
            static int presents; if (presents++ < 3 || (r != VK_SUCCESS && r != VK_SUBOPTIMAL_KHR && presents < 50)) VLOG("guest frame generation present #%d: %d (guest image %u, Android image %u, %d generated)", presents, r, i, j, shown);
            pthread_mutex_lock(&fps_mu);
            for (int g = 0; g < shown; g++) vka_fps_note(1, 1);
            if (r == VK_SUCCESS || r == VK_SUBOPTIMAL_KHR) vka_fps_note(1, 0);
            pthread_mutex_unlock(&fps_mu);
        } else {   // an acquire that gave nothing in a second, or the window went: the frame is not shown
            static int n; if (n++ < 8) VLOG("guest frame generation: the Android acquire gave %d: frame dropped", r);
            own = VK_NULL_HANDLE;
        }
        vka_guest_end_wsi();
        if (r == VK_ERROR_OUT_OF_DATE_KHR || r == VK_ERROR_SURFACE_LOST_KHR) s->stale = 1;   // made again before the next frame (swap_window)
    }
    real_unlock();
    pthread_mutex_lock(&present_mu);
    if (!win || (r != VK_SUCCESS && r != VK_SUBOPTIMAL_KHR && !s->busy[i])) {
        if (!win) s->stale = s->real != VK_NULL_HANDLE;
        fgw_drop(s, i, jb.q);   // (when copy_submit did not take the ready semaphore)
    }
    pthread_mutex_unlock(&present_mu);
}
static void *fgw_main(void *arg) {
    (void)arg;
    pthread_setname_np(pthread_self(), "guest-fg");
    pthread_mutex_lock(&present_mu);
    for (;;) {
        uint64_t t0 = now_ns();
        while (W.head == W.tail) pthread_cond_wait(&W.cv, &present_mu);
        fgw_idle_s = (now_ns() - t0) / 1e9;   // the time this thread waited for the game (frame generation's pacing: was the display holding it, or the game)
        fgw_job jb = W.ring[W.head % (2 * GMAX)]; W.head++;
        W.cur = jb.s;
        pthread_mutex_unlock(&present_mu);
        fgw_frame(jb);
        pthread_mutex_lock(&present_mu);
        jb.s->pending[jb.i] = 0; W.cur = NULL;
        pthread_cond_broadcast(&W.cv);
    }
    return NULL;
}
static void fgw_flush(GSwap *s) {   // under present_mu
    if (!W.started) return;
    s->dying = 1;
    while (W.cur == s || fgw_queued(s)) pthread_cond_wait(&W.cv, &present_mu);
    s->dying = 0;
}
// The game's present of guest image i: a wait for its semaphores that signals ready[i], and the frame queued. Under present_mu
static VkResult fgw_present(GSwap *s, VkQueue q, uint32_t i, const VkPresentInfoKHR *info) {
    if (!W.started) {
        if (pthread_create(&W.th, NULL, fgw_main, NULL)) { VRED("guest frame generation: no present thread"); return VK_ERROR_INITIALIZATION_FAILED; }
        pthread_detach(W.th); W.started = 1;
        VLOG("guest frame generation: the game's frames are copied, generated and presented on their own thread");
    }
    if (!s->ready[i]) { VkSemaphoreCreateInfo sci = {.sType = VK_STRUCTURE_TYPE_SEMAPHORE_CREATE_INFO}; VkResult cr = px_vkCreateSemaphore(s->dev, &sci, NULL, &s->ready[i]); if (cr) return cr; }
    VkQueue wq = s->cq ? s->cq : q;   // (Hades presents on a queue family that runs no commands: a submit of waits only is fine there too)
    VkSemaphore waits[16]; VkPipelineStageFlags stages[16]; uint32_t nw = 0;
    for (uint32_t k = 0; k < info->waitSemaphoreCount && nw < 16; k++) { waits[nw] = info->pWaitSemaphores[k]; stages[nw++] = VK_PIPELINE_STAGE_ALL_COMMANDS_BIT; }
    VkSubmitInfo si = {.sType = VK_STRUCTURE_TYPE_SUBMIT_INFO, .waitSemaphoreCount = nw, .pWaitSemaphores = waits, .pWaitDstStageMask = stages,
                       .signalSemaphoreCount = 1, .pSignalSemaphores = &s->ready[i]};
    pthread_mutex_t *m = queue_lock(wq); pthread_mutex_lock(m);
    FP_IN; VkResult r = fpreal_vkQueueSubmit(wq, 1, &si, VK_NULL_HANDLE); FP_OUT;
    pthread_mutex_unlock(m);
    if (r != VK_SUCCESS) { VRED("guest frame generation: the present's wait: %d", r); return r; }
    while (W.tail - W.head >= 2 * GMAX) pthread_cond_wait(&W.cv, &present_mu);   // (cannot fill: one job per guest image)
    s->pending[i] = 1;
    W.ring[W.tail % (2 * GMAX)] = (fgw_job){s, i, q}; W.tail++;
    pthread_cond_broadcast(&W.cv);
    return VK_SUCCESS;
}
// The game's acquire: the next guest image in turn once the present thread copied it out, and the game's semaphore or fence signalled by a submit of no work
static VkResult fgw_acquire(GSwap *s, uint64_t timeout, VkSemaphore sem, VkFence f, uint32_t *image) {
    uint64_t start = now_ns();
    pthread_mutex_lock(&present_mu);
    uint32_t i = s->turn % s->n;
    while (s->pending[i]) {
        uint64_t spent = now_ns() - start;
        if (timeout != UINT64_MAX && spent >= timeout) { pthread_mutex_unlock(&present_mu); return timeout ? VK_TIMEOUT : VK_NOT_READY; }
        struct timespec ts; clock_gettime(CLOCK_REALTIME, &ts);
        ts.tv_nsec += 2000000; if (ts.tv_nsec >= 1000000000) { ts.tv_sec++; ts.tv_nsec -= 1000000000; }
        pthread_cond_timedwait(&W.cv, &present_mu, &ts);
    }
    s->turn++;
    if (s->busy[i]) { FP_IN; fpreal_vkWaitForFences(s->dev, 1, &s->done[i], VK_TRUE, UINT64_MAX); FP_OUT; s->busy[i] = 0; }   // the copy out of it
    VkQueue q = s->cq; unsigned nq = atomic_load(&nqueues);
    if (!q && nq) q = queues[0].q;
    if (!q) real_vkGetDeviceQueue(s->dev, 0, 0, &q);
    pthread_mutex_unlock(&present_mu);
    VkSubmitInfo si = {.sType = VK_STRUCTURE_TYPE_SUBMIT_INFO, .signalSemaphoreCount = sem ? 1 : 0, .pSignalSemaphores = &sem};
    pthread_mutex_t *m = queue_lock(q); pthread_mutex_lock(m);
    FP_IN; VkResult r = fpreal_vkQueueSubmit(q, 1, &si, f); FP_OUT;
    pthread_mutex_unlock(m);
    if (r != VK_SUCCESS) return r;
    *image = i;
    return VK_SUCCESS;
}

// The Android images a game's swapchain gets beyond its own: one for each generated frame a game frame can have. As many as the chain can make, whatever the
// multiplier: a target frame rate (120) asks for more generated frames when the game slows down, and the multiplier can change while the game runs
static uint32_t fg_extra_images(void) { return gfg.ok ? LSFG_MAX_GENERATIONS : 0; }
#else
static uint32_t fg_extra_images(void) { return 0; }
static void fg_free_for(VkDevice d) { (void)d; }
static void fg_idle(void) {}
static void fgw_flush(GSwap *s) { (void)s; }
#endif

static VkResult guest_vkQueuePresentKHR(VkQueue q, const VkPresentInfoKHR *info) {
    // PEANUTS (Hades): the host's frame limit (game.tsv fps_limit, DM_FPS_LIMIT, the in-game panel; hle_fpslock.c fps_limit_wait) waits here on the game's
    // thread before the present, as nvnQueuePresentTexture does, and before the window is held (a wait must not hold off surfaceDestroyed)
    dm_fps_lock_tick();
    pthread_mutex_lock(&present_mu);
    GSwap *s = info->swapchainCount == 1 ? swap_of(info->pSwapchains[0]) : NULL;
    if (!s || info->pImageIndices[0] >= s->n) {
        pthread_mutex_unlock(&present_mu);
        VRED("guest vkQueuePresentKHR: %u swapchains (one known one is supported)", info->swapchainCount);
        if (info->pResults) for (uint32_t i = 0; i < info->swapchainCount; ++i) info->pResults[i] = VK_ERROR_SURFACE_LOST_KHR;
        return VK_ERROR_SURFACE_LOST_KHR;
    }
    uint32_t i = info->pImageIndices[0], j = s->real_of[i];
    VkSemaphore own = VK_NULL_HANDLE;
    VkResult r = VK_SUCCESS;
#ifdef NX_LSFG
    if (gfg.ok) {   // frame generation: queued for its present thread, which presents it (and the frames it generates) to Android
        r = fgw_present(s, q, i, info);
        pthread_mutex_unlock(&present_mu);
        if (info->pResults) info->pResults[0] = r;
        if (r == VK_SUCCESS) {
            pthread_mutex_lock(&fps_mu); guest_frame_times(now_ns()); pthread_mutex_unlock(&fps_mu);
            dm_guest_frame_tick();
            if (peanuts_tick) peanuts_tick();
        }
        return r;
    }
#endif
    // The guest's image i goes to the real image its acquire took. After a window change that real image is not acquired: the host takes one
    // itself (its own semaphore), waiting for a window as the acquire does
    int same = j != NO_IMAGE && s->real && s->epoch == s->surf->epoch && s->epoch == now_epoch();
    if (!same) {
        static int waits;
        for (;;) {
            VkSemaphore sem = VK_NULL_HANDLE;
            if (swap_window(s)) { sem = s->acq[s->acq_at++ % s->nreal]; }
            pthread_mutex_unlock(&present_mu);
            r = sem ? real_acquire(s, 16000000, sem, VK_NULL_HANDLE, &j) : VK_NOT_READY;
            pthread_mutex_lock(&present_mu);
            if (r == VK_SUCCESS) { own = sem; break; }
            if (r != VK_TIMEOUT && r != VK_NOT_READY) break;
            if (s != swap_of(info->pSwapchains[0])) { r = VK_ERROR_SURFACE_LOST_KHR; s = NULL; break; }   // destroyed meanwhile
            if (r == VK_NOT_READY && atomic_load(&exiting)) { r = no_window_submit(q, info->waitSemaphoreCount, info->pWaitSemaphores, VK_NULL_HANDLE, VK_NULL_HANDLE); goto done; }   // dropped frame
            if (!waits++) VLOG("guest vkQueuePresentKHR: no window: waiting for one");
            pthread_mutex_unlock(&present_mu); wait_window(); pthread_mutex_lock(&present_mu);
        }
        if (r == VK_SUCCESS && waits) { VLOG("guest vkQueuePresentKHR: a window again after %d waits (guest image %u into Android image %u)", waits, i, j); waits = 0; }
    }
    ANativeWindow *win = r == VK_SUCCESS ? vka_guest_begin_wsi(s->epoch) : NULL;
    if (r == VK_SUCCESS && !win) {   // the window went since: the host's own acquire semaphore stays signalled, so its slot gets a new one
        r = VK_ERROR_OUT_OF_DATE_KHR;
        acq_renew(s, own);
        swap_drop_real(s); r = VK_SUCCESS; win = NULL;   // dropped frame; the next acquire waits for the window
        goto done;
    }
    if (r == VK_SUCCESS) {
        // The Android swapchain scales the queued source rectangle to the window. Do not redraw or resize the guest image
        int xywh[4]; dm_vi_layer_crop(xywh);
        guest_crop_rect rect = guest_buffer_crop(xywh, s->ci.imageExtent.width, s->ci.imageExtent.height);
        rect = guest_zoom(s, rect);   // PEANUTS: Display › Zoom to fill
        if (!crop_applied || memcmp(&rect, &last_crop, sizeof rect)) {
            int err = guest_set_buffer_crop(win, &rect);
            if (err) VRED("guest VI buffer crop rejected: %d", err);
            else { last_crop = rect; crop_applied = 1; VLOG("guest VI source [%d,%d..%d,%d] on %ux%u (empty = full)", rect.left, rect.top, rect.right, rect.bottom, s->ci.imageExtent.width, s->ci.imageExtent.height); }
        }
        {
            if (!gfg.told && vka_fg_settings(NULL, NULL, NULL)) {   // turned on in the game: the device was made without what the chain needs
                gfg.told = 1;
#ifdef NX_LSFG
                vka_fg_report(-1, "turned on after the game started: it starts with the game's next launch"); vka_fps_fg(-1, 1);
#else
                vka_fg_report(-1, "not in this build (built without NX_LSFG)"); vka_fps_fg(-1, 1);
#endif
            }
            r = copy_submit(s, q, i, j, info, own, VK_NULL_HANDLE, (VkRect2D){{0, 0}, {0, 0}});
            if (r == VK_SUCCESS) {
                VkPresentInfoKHR pi = {.sType = VK_STRUCTURE_TYPE_PRESENT_INFO_KHR, .waitSemaphoreCount = 1, .pWaitSemaphores = &s->copied[j],
                                       .swapchainCount = 1, .pSwapchains = &s->real, .pImageIndices = &j};
                FP_IN; r = real_vkQueuePresentKHR(q, &pi); FP_OUT;
            }
        }
        vka_guest_end_wsi();
        static int presents; if (presents < 3 || (r != VK_SUCCESS && r != VK_SUBOPTIMAL_KHR)) { if (presents < 50) VLOG("guest vkQueuePresentKHR #%d: %d (guest image %u, Android image %u, %u waits, swapchain %p)", presents, r, i, j, info->waitSemaphoreCount, (void *)s); } presents++;
        if (r == VK_ERROR_OUT_OF_DATE_KHR || r == VK_ERROR_SURFACE_LOST_KHR) {   // the window went: the next acquire waits for a new one
            static int n; if (n++ < 8) VLOG("guest swapchain: the Android present gave %d: made again on the next window", r);
            swap_drop_real(s);
        }
        // Android reports SUBOPTIMAL when the swapchain's transform or size differs from the window's; the VI layer has no such result and
        // Hades' renderer then tore its frame objects down (a dead command pool reset, SIGSEGV in Turnip). The image was presented
        if (r == VK_SUBOPTIMAL_KHR) { static int told; if (!told++) VLOG("guest vkQueuePresentKHR: SUBOPTIMAL reported to the game as SUCCESS (Android window transform/size differ)"); }
        if (r == VK_SUBOPTIMAL_KHR || r == VK_ERROR_OUT_OF_DATE_KHR || r == VK_ERROR_SURFACE_LOST_KHR) r = VK_SUCCESS;
    }
done:
    pthread_mutex_unlock(&present_mu);
    if (info->pResults) info->pResults[0] = r;
    if (r == VK_SUCCESS) {
        pthread_mutex_lock(&fps_mu);
        vka_fps_note(1, 0);
        guest_frame_times(now_ns());
        pthread_mutex_unlock(&fps_mu);
        dm_guest_frame_tick();
        if (peanuts_tick) peanuts_tick();
    }
    return r;
}

// PEANUTS (Hades): the guest's VkAllocationCallbacks never reach the driver. Hades passes its own allocator; Turnip then placed a command
// buffer over a live command pool's memory (vkResetCommandPool read a COMMAND_BUFFER object, SIGSEGV in libvulkan_freedreno.so, 2026-11-30).
// Every driver object is allocated by the driver itself. Create-shaped: (dispatchable, info, allocator, out); destroy-shaped: (dispatchable, handle, allocator).
// (vkCreateImage, vkCreateImageView, vkCreateQueryPool, vkFreeMemory, vkDestroyImage, vkDestroyQueryPool, vkDestroyShaderModule, vkCreateRenderPass, vkCreateFramebuffer,
// vkDestroyRenderPass, vkDestroyFramebuffer, vkDestroyImageView: vka_guest_fix.h, which drops the allocator too)
#define NA_CREATE(X) X(vkAllocateMemory) X(vkCreateBuffer) X(vkCreateBufferView) X(vkCreateSampler) \
    X(vkCreateFence) X(vkCreateSemaphore) X(vkCreateEvent) \
    X(vkCreatePipelineLayout) X(vkCreateDescriptorSetLayout) X(vkCreateDescriptorPool) \
    X(vkCreateDescriptorUpdateTemplate) X(vkCreateSamplerYcbcrConversion) X(vkCreateRenderPass2)
#define NA_DESTROY(X) X(vkDestroyBuffer) X(vkDestroyBufferView) X(vkDestroySampler) \
    X(vkDestroyFence) X(vkDestroySemaphore) X(vkDestroyEvent) \
    X(vkDestroyPipelineLayout) X(vkDestroyDescriptorSetLayout) X(vkDestroyDescriptorPool) \
    X(vkDestroyDescriptorUpdateTemplate) X(vkDestroySamplerYcbcrConversion) X(vkDestroyPipeline) X(vkDestroyPipelineCache)
#define NA_DESTROY_SELF(X) X(vkDestroyDevice) X(vkDestroyInstance)
typedef VkResult (*na_create_fn)(void *, const void *, const void *, void *);
typedef void (*na_destroy_fn)(void *, uint64_t, const void *);
typedef void (*na_self_fn)(void *, const void *);
#define NA_C(f) static na_create_fn na_real_##f; static VkResult na_##f(void *d, const void *ci, const void *a, void *o) { (void)a; return na_real_##f(d, ci, NULL, o); }
#define NA_D(f) static na_destroy_fn na_real_##f; static void na_##f(void *d, uint64_t h, const void *a) { (void)a; na_real_##f(d, h, NULL); }
#define NA_S(f) static na_self_fn na_real_##f; static void na_##f(void *d, const void *a) { (void)a; na_real_##f(d, NULL); }
NA_CREATE(NA_C) NA_DESTROY(NA_D) NA_DESTROY_SELF(NA_S)
// 3DECKER-NX: a device going takes nothing of the host's with it: the newest other one stands for it where no device is at hand, and gets the pipeline cache kept between runs
static void gone_vkDestroyDevice(void *d, const void *a) __attribute__((used));
static void gone_vkDestroyDevice(void *d, const void *a) {
    (void)a; if (!d) return;
    guest_dev left = guest_devs_drop(d);
    pthread_mutex_lock(&gpc_mu);
    if (GPC.pc && GPC.dev == d) {
        atomic_store_explicit(&GPC.dirty, 0, memory_order_relaxed);   // (no save here: an exit does not wait for one)
        PFN_vkDestroyPipelineCache drop = (PFN_vkDestroyPipelineCache)real_gdpa((VkDevice)d, "vkDestroyPipelineCache");
        if (drop) { FP_IN; drop((VkDevice)d, GPC.pc, NULL); FP_OUT; }
        GPC.pc = VK_NULL_HANDLE; GPC.dev = VK_NULL_HANDLE;
        if (left.dev) gpc_open((VkPhysicalDevice)left.phys, (VkDevice)left.dev);
    }
    pthread_mutex_unlock(&gpc_mu);
    if (last_device == (VkDevice)d) { last_device = (VkDevice)left.dev; last_physical = (VkPhysicalDevice)left.phys; }
    VLOG("guest vkDestroyDevice%s", left.dev ? ": another one is left" : "");
    na_real_vkDestroyDevice(d, NULL);
}
GUEST_BIGSTACK(gone_vkDestroyDevice)
// The guest's descriptor pools with VK_DESCRIPTOR_POOL_CREATE_FREE_DESCRIPTOR_SET_BIT (vka_guest_pool.h; DM_VK_GUEST_POOL_FREE=0: as asked)
static VkResult pool_vkCreateDescriptorPool(void *d, const void *ci, const void *a, void *o) {
    (void)a;
    if (!ci) return na_real_vkCreateDescriptorPool(d, ci, NULL, o);
    VkDescriptorPoolCreateInfo c = *(const VkDescriptorPoolCreateInfo *)ci; int added = 0;
    c.flags = guest_pool_flags(c.flags, VKA_ENV("DM_VK_GUEST_POOL_FREE", 1), &added);
    VkResult r = na_real_vkCreateDescriptorPool(d, &c, NULL, o);
    if (added && diag_first("note", "guest pool free", 0))
        VLOG("guest vkCreateDescriptorPool: %d, made with FREE_DESCRIPTOR_SET (the game frees sets of a pool without it, as Nintendo's driver allows; maxSets %u)", r, c.maxSets);
    return r;
}
#undef NA_C
#undef NA_D
#undef NA_S
// PEANUTS (Hades): Hades' renderer passes a VkCommandBuffer to vkResetCommandPool (after its first frames; NVIDIA's driver ignores it, Turnip
// dereferences it as a pool: SIGSEGV). Pools and command buffers are tracked; a command buffer given as a pool is reset on its own, an unknown handle is ignored.
typedef struct { uint64_t key; int kind; } track_slot;   // kind 1 = pool, 2 = command buffer
#define TRACK_N 65536
static track_slot track[TRACK_N];
static pthread_mutex_t track_mu = PTHREAD_MUTEX_INITIALIZER;
static unsigned track_at(uint64_t k) { return (unsigned)((k >> 4) * 0x9E3779B97F4A7C15ull >> 48) & (TRACK_N - 1); }
static void track_put(uint64_t k, int kind) {
    if (!k) return;
    pthread_mutex_lock(&track_mu);
    for (unsigned i = track_at(k), n = 0; n < TRACK_N; i = (i + 1) & (TRACK_N - 1), n++)
        if (track[i].key == k || track[i].key == 0 || track[i].kind == 0) { track[i].key = k; track[i].kind = kind; break; }
    pthread_mutex_unlock(&track_mu);
}
static int track_get(uint64_t k) {
    int kind = 0;
    pthread_mutex_lock(&track_mu);
    for (unsigned i = track_at(k), n = 0; n < TRACK_N && track[i].key; i = (i + 1) & (TRACK_N - 1), n++)
        if (track[i].key == k) { kind = track[i].kind; break; }
    pthread_mutex_unlock(&track_mu);
    return kind;
}
static void track_del(uint64_t k) {   // a tombstone (kind 0) keeps the probe chain
    pthread_mutex_lock(&track_mu);
    for (unsigned i = track_at(k), n = 0; n < TRACK_N && track[i].key; i = (i + 1) & (TRACK_N - 1), n++)
        if (track[i].key == k) { track[i].kind = 0; break; }
    pthread_mutex_unlock(&track_mu);
}
static void gx_pool_made(VkCommandPool p, uint32_t family); static void gx_pool_gone(VkCommandPool p);   // (vka_guest_fix.h: a command buffer's queue family)
static void gx_cbs_made(VkCommandPool p, int sec, uint32_t n, const VkCommandBuffer *cbs); static void gx_cbs_freed(uint32_t n, const VkCommandBuffer *cbs);
static PFN_vkCreateCommandPool tr_create_pool; static PFN_vkDestroyCommandPool tr_destroy_pool; static PFN_vkResetCommandPool tr_reset_pool;
static PFN_vkAllocateCommandBuffers tr_alloc_cbs; static PFN_vkFreeCommandBuffers tr_free_cbs; static PFN_vkResetCommandBuffer tr_reset_cb;
static VkResult tr_vkCreateCommandPool(VkDevice d, const VkCommandPoolCreateInfo *ci, const VkAllocationCallbacks *a, VkCommandPool *out) {
    (void)a; VkResult r = tr_create_pool(d, ci, NULL, out);
    if (r == VK_SUCCESS) { track_put((uint64_t)*out, 1); if (ci) gx_pool_made(*out, ci->queueFamilyIndex); }
    return r;
}
static void tr_vkDestroyCommandPool(VkDevice d, VkCommandPool p, const VkAllocationCallbacks *a) {
    (void)a; if (p) { track_del((uint64_t)p); gx_pool_gone(p); } tr_destroy_pool(d, p, NULL);   // (its command buffers stay in the table: a later lookup of a freed one is ignored by the driver's reuse only)
}
static VkResult tr_vkAllocateCommandBuffers(VkDevice d, const VkCommandBufferAllocateInfo *ai, VkCommandBuffer *out) {
    VkResult r = tr_alloc_cbs(d, ai, out);
    if (r == VK_SUCCESS) { for (uint32_t i = 0; i < ai->commandBufferCount; i++) track_put((uint64_t)(uintptr_t)out[i], 2); gx_cbs_made(ai->commandPool, ai->level == VK_COMMAND_BUFFER_LEVEL_SECONDARY, ai->commandBufferCount, out); }
    return r;
}
static void tr_vkFreeCommandBuffers(VkDevice d, VkCommandPool p, uint32_t n, const VkCommandBuffer *cbs) {
    for (uint32_t i = 0; i < n; i++) if (cbs[i]) track_del((uint64_t)(uintptr_t)cbs[i]);
    if (cbs) gx_cbs_freed(n, cbs);
    tr_free_cbs(d, p, n, cbs);
}
static VkResult tr_vkResetCommandPool(VkDevice d, VkCommandPool p, VkCommandPoolResetFlags f) {
    int kind = track_get((uint64_t)p);
    if (kind == 1) return tr_reset_pool(d, p, f);
    static int told[3];
    if (kind == 2) {
        if (told[2]++ < 3) VLOG("guest vkResetCommandPool: handle 0x%llx is a command buffer: reset as one", (unsigned long long)p);
        return tr_reset_cb((VkCommandBuffer)(uintptr_t)p, 0);
    }
    if (told[0]++ < 3) VLOG("guest vkResetCommandPool: unknown handle 0x%llx ignored", (unsigned long long)p);
    return VK_SUCCESS;
}
static void load_noalloc(void) {
    tr_create_pool = (PFN_vkCreateCommandPool)dlsym(loader, "vkCreateCommandPool"); tr_destroy_pool = (PFN_vkDestroyCommandPool)dlsym(loader, "vkDestroyCommandPool");
    tr_reset_pool = (PFN_vkResetCommandPool)dlsym(loader, "vkResetCommandPool"); tr_alloc_cbs = (PFN_vkAllocateCommandBuffers)dlsym(loader, "vkAllocateCommandBuffers");
    tr_free_cbs = (PFN_vkFreeCommandBuffers)dlsym(loader, "vkFreeCommandBuffers"); tr_reset_cb = (PFN_vkResetCommandBuffer)dlsym(loader, "vkResetCommandBuffer");
    if (!tr_create_pool || !tr_destroy_pool || !tr_reset_pool || !tr_alloc_cbs || !tr_free_cbs || !tr_reset_cb) die("[RED] guest Vulkan: selected loader lacks the command pool functions");
#define NA_L(f) na_real_##f = (__typeof__(na_real_##f))dlsym(loader, #f);
    NA_CREATE(NA_L) NA_DESTROY(NA_L) NA_DESTROY_SELF(NA_L)
#undef NA_L
}
#include "vka_guest_fix.h"

// PEANUTS (Hades): the WSI entries, the instance and the VI surface run on the big host stack too (loader and driver code, deep on a fiber).
#define BS_WSI(f) GUEST_BIGSTACK(guest_##f)
GUEST_WSI(BS_WSI)
#undef BS_WSI
GUEST_BIGSTACK(create)
GUEST_BIGSTACK(surface)
// The entries above name these functions only from assembly: keep them (and their names) at -O2.
#define KEEP_WSI(f) (void *)guest_##f,
static void *const keep_bigstack_targets[] __attribute__((used)) = { GUEST_WSI(KEEP_WSI) (void *)create, (void *)surface };
#undef KEEP_WSI

// The guest's Vulkan setup, logged. Nintendo 64 – Nintendo Switch Online (main imports its vk* functions) ended in a SIGSEGV at a null read 1 ms after
// "guest vkCreateInstance: 0" while it formatted a "Result failure [" message: some call between the instance and the device failed, and none of
// the physical-device calls a direct import reaches said anything. Each entry here (direct imports only: a vkGetInstanceProcAddr lookup gets what it
// got before) logs its first call, and every result other than VK_SUCCESS once per name and result. Setup calls only, none on a frame's path.
static pthread_mutex_t diag_mu = PTHREAD_MUTEX_INITIALIZER;
static uint64_t diag_seen[2048];
static int diag_first(const char *a, const char *b, long c) {   // 1 the first time (a, b, c) is seen; 0 after, or once the table is full
    uint64_t h = 1469598103934665603ull;
    for (const char *t = a; t && *t; t++) h = (h ^ (uint8_t)*t) * 1099511628211ull;
    h = (h ^ '/') * 1099511628211ull;
    for (const char *t = b; t && *t; t++) h = (h ^ (uint8_t)*t) * 1099511628211ull;
    h = (h ^ (uint64_t)c) * 1099511628211ull;
    if (!h) h = 1;
    int first = 0;
    pthread_mutex_lock(&diag_mu);
    for (unsigned i = (unsigned)h & 2047, n = 0; n < 2048; i = (i + 1) & 2047, n++) {
        if (diag_seen[i] == h) break;
        if (!diag_seen[i]) { diag_seen[i] = h; first = 1; break; }
    }
    pthread_mutex_unlock(&diag_mu);
    return first;
}
static void diag_result(const char *name, VkResult r, const char *what) {
    if (r != VK_SUCCESS && diag_first("result", name, r)) VRED("guest %s: %d%s%s (what the game gets)", name, r, what ? ", " : "", what ? what : "");
}
static const char *diag_chain(const void *pn, char *buf, size_t n) {   // the sTypes of a pNext chain, for the log
    size_t o = 0; buf[0] = 0; int k = 0;
    for (const VkBaseInStructure *t = pn; t && k < 24 && o + 16 < n; t = t->pNext, k++) {
        int w = snprintf(buf + o, n - o, "%s%d", k ? " " : "", (int)t->sType);
        if (w < 0) break;
        o += (size_t)w;
    }
    return k ? buf : "none";
}

#define DIAG_FNS(X) X(vkEnumerateInstanceVersion) X(vkEnumerateInstanceLayerProperties) X(vkEnumerateDeviceExtensionProperties) X(vkEnumerateDeviceLayerProperties) \
    X(vkGetPhysicalDeviceProperties) X(vkGetPhysicalDeviceFeatures) X(vkGetPhysicalDeviceQueueFamilyProperties) X(vkGetPhysicalDeviceMemoryProperties) \
    X(vkGetPhysicalDeviceFormatProperties) X(vkGetPhysicalDeviceImageFormatProperties) \
    X(vkGetPhysicalDeviceProperties2) X(vkGetPhysicalDeviceFeatures2) X(vkGetPhysicalDeviceQueueFamilyProperties2) X(vkGetPhysicalDeviceMemoryProperties2) \
    X(vkGetPhysicalDeviceFormatProperties2) X(vkGetPhysicalDeviceImageFormatProperties2) X(vkGetDeviceQueue2)
#define DG_DECL(f) static PFN_##f dg_real_##f;
DIAG_FNS(DG_DECL)
#undef DG_DECL
static void load_diag(void) {
#define DG_LOAD(f) dg_real_##f = (PFN_##f)dlsym(loader, #f);
    DIAG_FNS(DG_LOAD)
#undef DG_LOAD
}

static VkResult dg_vkEnumerateInstanceVersion(uint32_t *v) {
    VkResult r = dg_real_vkEnumerateInstanceVersion(v);
    if (diag_first("call", "vkEnumerateInstanceVersion", 0)) VLOG("guest vkEnumerateInstanceVersion: %d, %u.%u.%u", r, v ? VK_API_VERSION_MAJOR(*v) : 0, v ? VK_API_VERSION_MINOR(*v) : 0, v ? VK_API_VERSION_PATCH(*v) : 0);
    diag_result("vkEnumerateInstanceVersion", r, NULL);
    return r;
}
static VkResult dg_vkEnumerateInstanceLayerProperties(uint32_t *n, VkLayerProperties *p) {
    VkResult r;
    if (DM_GAME_VK_VI_LAYER && n) {   // 3DECKER-NX: the phone's layers and the Switch's own (vka_guest_layers.h guest_layer_add)
        uint32_t have = 0, at, got; r = dg_real_vkEnumerateInstanceLayerProperties(&have, NULL); if (r != VK_SUCCESS) have = 0;
        got = have < *n ? have : *n;
        if (p && got && (r = dg_real_vkEnumerateInstanceLayerProperties(&got, p)) != VK_SUCCESS && r != VK_INCOMPLETE) return r;
        r = guest_layer_add(have, n, p != NULL, &at) ? VK_SUCCESS : VK_INCOMPLETE;
        if (at != UINT32_MAX) p[at] = (VkLayerProperties){.layerName = GUEST_VI_LAYER, .specVersion = VK_API_VERSION_1_0, .implementationVersion = 1, .description = "NN VI swapchain"};
    } else r = dg_real_vkEnumerateInstanceLayerProperties(n, p);
    if (diag_first("call", "vkEnumerateInstanceLayerProperties", p != NULL)) VLOG("guest vkEnumerateInstanceLayerProperties (%s): %d, %u", p ? "list" : "count", r, n ? *n : 0);
    diag_result("vkEnumerateInstanceLayerProperties", r, NULL);
    return r;
}
static VkResult dg_vkEnumerateDeviceLayerProperties(VkPhysicalDevice d, uint32_t *n, VkLayerProperties *p) {
    VkResult r = dg_real_vkEnumerateDeviceLayerProperties(d, n, p);
    if (diag_first("call", "vkEnumerateDeviceLayerProperties", p != NULL)) VLOG("guest vkEnumerateDeviceLayerProperties (%s): %d, %u", p ? "list" : "count", r, n ? *n : 0);
    diag_result("vkEnumerateDeviceLayerProperties", r, NULL);
    return r;
}

// A guest that lists the device extensions into an array of its own size, without asking for the count first, gets VK_INCOMPLETE where the phone's driver has
// more extensions than the Switch's (Turnip: about 200). Such a guest is given its array filled with the extensions a Switch game asks for first, then the
// driver's others in its order, and VK_SUCCESS (logged): the extensions left out are ones the Switch's driver never had
static const char *const switch_dev_ext[] = {
    "VK_KHR_swapchain", "VK_KHR_push_descriptor", "VK_KHR_descriptor_update_template", "VK_KHR_maintenance1", "VK_KHR_maintenance2", "VK_KHR_maintenance3",
    "VK_KHR_get_memory_requirements2", "VK_KHR_dedicated_allocation", "VK_KHR_bind_memory2", "VK_KHR_image_format_list", "VK_KHR_create_renderpass2",
    "VK_KHR_sampler_mirror_clamp_to_edge", "VK_KHR_shader_draw_parameters", "VK_KHR_storage_buffer_storage_class", "VK_KHR_16bit_storage", "VK_KHR_8bit_storage",
    "VK_KHR_multiview", "VK_KHR_variable_pointers", "VK_KHR_relaxed_block_layout", "VK_KHR_driver_properties", "VK_KHR_timeline_semaphore",
    "VK_KHR_depth_stencil_resolve", "VK_KHR_imageless_framebuffer", "VK_KHR_draw_indirect_count", "VK_KHR_sampler_ycbcr_conversion",
    "VK_EXT_extended_dynamic_state", "VK_EXT_extended_dynamic_state2", "VK_EXT_4444_formats", "VK_EXT_custom_border_color", "VK_EXT_depth_clip_enable",
    "VK_EXT_vertex_attribute_divisor", "VK_EXT_index_type_uint8", "VK_EXT_line_rasterization", "VK_EXT_provoking_vertex", "VK_EXT_scalar_block_layout",
    "VK_EXT_descriptor_indexing", "VK_EXT_shader_viewport_index_layer", "VK_EXT_sampler_filter_minmax", "VK_EXT_robustness2", "VK_EXT_transform_feedback",
};
static VkResult dev_ext_fit(VkPhysicalDevice d, uint32_t *n, VkExtensionProperties *p) {   // the driver's list did not fit in the guest's n
    uint32_t room = *n, all = 0;
    if (dg_real_vkEnumerateDeviceExtensionProperties(d, NULL, &all, NULL) != VK_SUCCESS || !all) return VK_INCOMPLETE;
    VkExtensionProperties *full = calloc(all, sizeof *full);
    if (!full) return VK_INCOMPLETE;
    VkResult r = dg_real_vkEnumerateDeviceExtensionProperties(d, NULL, &all, full);
    if (r != VK_SUCCESS && r != VK_INCOMPLETE) { free(full); return VK_INCOMPLETE; }
    char *taken = calloc(all, 1);
    if (!taken) { free(full); return VK_INCOMPLETE; }
    uint32_t k = 0;
    for (size_t w = 0; w < sizeof switch_dev_ext / sizeof *switch_dev_ext && k < room; w++)
        for (uint32_t i = 0; i < all; i++) if (!taken[i] && !strcmp(full[i].extensionName, switch_dev_ext[w])) { p[k++] = full[i]; taken[i] = 1; break; }
    for (uint32_t i = 0; i < all && k < room; i++) if (!taken[i]) { p[k++] = full[i]; taken[i] = 1; }
    *n = k;
    free(taken); free(full);
    VRED_ONCE("guest vkEnumerateDeviceExtensionProperties: room for %u of the driver's %u extensions and no count asked first: the guest gets the %u a Switch game uses first, and VK_SUCCESS", room, all, k);
    return VK_SUCCESS;
}
static VkResult dg_vkEnumerateDeviceExtensionProperties(VkPhysicalDevice d, const char *layer, uint32_t *n, VkExtensionProperties *p) {
    uint32_t asked = n ? *n : 0;
    VkResult r = dg_real_vkEnumerateDeviceExtensionProperties(d, layer, n, p);
    if (r == VK_INCOMPLETE && p && !layer && n && *n == asked && asked) r = dev_ext_fit(d, n, p);
    if (diag_first("call", "vkEnumerateDeviceExtensionProperties", (layer ? 2 : 0) | (p != NULL)))
        VLOG("guest vkEnumerateDeviceExtensionProperties (%s%s%s): %d, %u (room for %u)", p ? "list" : "count", layer ? ", layer " : "", layer ? layer : "", r, n ? *n : 0, asked);
    diag_result("vkEnumerateDeviceExtensionProperties", r, layer);
    return r;
}
// 3DECKER-NX: with the profile's vk_row_align_one a guest is told an optimal row alignment of 1 byte for buffer to image copies, the Switch driver's own answer. The value is advice on speed: a copy of any row length is valid. Turnip
// says 128; The Forge's loader pads its copies to it while STAR WARS: Battlefront Classic Collection writes its rows without padding, so every picture came out slanted
// (igawa6/peanuts-native#4105, by Dooode). The other games keep the driver's value: a game that lays its copies out by it would change its rows and pay for unaligned ones
static void guest_limits(VkPhysicalDeviceLimits *l) { if (DM_GAME_VK_ROW_ALIGN_ONE) l->optimalBufferCopyRowPitchAlignment = 1; }
static void dg_vkGetPhysicalDeviceProperties(VkPhysicalDevice d, VkPhysicalDeviceProperties *o) {
    dg_real_vkGetPhysicalDeviceProperties(d, o);
    if (o) guest_limits(&o->limits);
    if (o && diag_first("call", "vkGetPhysicalDeviceProperties", 0))
        VLOG("guest vkGetPhysicalDeviceProperties: %s, vendor 0x%x device 0x%x, type %d, API %u.%u.%u", o->deviceName, o->vendorID, o->deviceID, o->deviceType,
             VK_API_VERSION_MAJOR(o->apiVersion), VK_API_VERSION_MINOR(o->apiVersion), VK_API_VERSION_PATCH(o->apiVersion));
}
static void dg_vkGetPhysicalDeviceFeatures(VkPhysicalDevice d, VkPhysicalDeviceFeatures *o) {
    dg_real_vkGetPhysicalDeviceFeatures(d, o);
    if (o && diag_first("call", "vkGetPhysicalDeviceFeatures", 0))
        VLOG("guest vkGetPhysicalDeviceFeatures: BC %u, ASTC %u, ETC2 %u, geometry %u, tessellation %u, dual source blend %u, logic op %u, depth clamp %u, wide lines %u, multi viewport %u",
             o->textureCompressionBC, o->textureCompressionASTC_LDR, o->textureCompressionETC2, o->geometryShader, o->tessellationShader, o->dualSrcBlend, o->logicOp, o->depthClamp,
             o->wideLines, o->multiViewport);
}
static void dg_qfam_log(const char *name, uint32_t n, const VkQueueFamilyProperties *real, const VkQueueFamilyProperties *told) {
    char b[512]; size_t o = 0; b[0] = 0;
    for (uint32_t i = 0; i < n && i < 8 && o + 64 < sizeof b; i++) {
        int w = snprintf(b + o, sizeof b - o, "%s#%u flags 0x%x queues %u (told %u), timestamp bits %u, granularity %ux%ux%u", i ? "; " : "", i, (unsigned)real[i].queueFlags, real[i].queueCount,
                         told[i].queueCount, real[i].timestampValidBits, real[i].minImageTransferGranularity.width, real[i].minImageTransferGranularity.height,
                         real[i].minImageTransferGranularity.depth);
        if (w < 0) break;
        o += (size_t)w;
    }
    VLOG("guest %s: %u families: %s", name, n, b);
}
static void dg_vkGetPhysicalDeviceQueueFamilyProperties(VkPhysicalDevice d, uint32_t *n, VkQueueFamilyProperties *o) {
    dg_real_vkGetPhysicalDeviceQueueFamilyProperties(d, n, o);
    if (!o || !n) { if (diag_first("call", "vkGetPhysicalDeviceQueueFamilyProperties", 0)) VLOG("guest vkGetPhysicalDeviceQueueFamilyProperties (count): %u", n ? *n : 0); return; }
    VkQueueFamilyProperties real[8]; uint32_t k = *n < 8 ? *n : 8; memcpy(real, o, k * sizeof *o);
    qfam_view(o, *n);
    if (diag_first("call", "vkGetPhysicalDeviceQueueFamilyProperties", 1)) dg_qfam_log("vkGetPhysicalDeviceQueueFamilyProperties", k, real, o);
}
static void dg_vkGetPhysicalDeviceQueueFamilyProperties2(VkPhysicalDevice d, uint32_t *n, VkQueueFamilyProperties2 *o) {
    dg_real_vkGetPhysicalDeviceQueueFamilyProperties2(d, n, o);
    if (!o || !n) { if (diag_first("call", "vkGetPhysicalDeviceQueueFamilyProperties2", 0)) VLOG("guest vkGetPhysicalDeviceQueueFamilyProperties2 (count): %u", n ? *n : 0); return; }
    VkQueueFamilyProperties real[8], told[8]; uint32_t k = *n < 8 ? *n : 8;
    for (uint32_t i = 0; i < k; i++) real[i] = o[i].queueFamilyProperties;
    for (uint32_t i = 0; i < *n; i++) qfam_view(&o[i].queueFamilyProperties, 1);
    for (uint32_t i = 0; i < k; i++) told[i] = o[i].queueFamilyProperties;
    if (diag_first("call", "vkGetPhysicalDeviceQueueFamilyProperties2", 1)) {
        char c[256]; VLOG("guest vkGetPhysicalDeviceQueueFamilyProperties2: chain of the first %s", diag_chain(k ? o[0].pNext : NULL, c, sizeof c));
        dg_qfam_log("vkGetPhysicalDeviceQueueFamilyProperties2", k, real, told);
    }
}
static void dg_vkGetDeviceQueue2(VkDevice d, const VkDeviceQueueInfo2 *in, VkQueue *q) {
    VkDeviceQueueInfo2 i = *in; i.queueIndex = qfam_index(in->queueFamilyIndex, in->queueIndex);
    dg_real_vkGetDeviceQueue2(d, &i, q);
    if (diag_first("call", "vkGetDeviceQueue2", (long)in->queueFamilyIndex << 16 | in->queueIndex))
        VLOG("guest vkGetDeviceQueue2: family %u queue %u (the driver's %u), flags 0x%x: %p", in->queueFamilyIndex, in->queueIndex, i.queueIndex, (unsigned)in->flags, q ? (void *)*q : NULL);
}
static void dg_vkGetPhysicalDeviceProperties2(VkPhysicalDevice d, VkPhysicalDeviceProperties2 *o) {
    dg_real_vkGetPhysicalDeviceProperties2(d, o);
    if (o) guest_limits(&o->properties.limits);
    if (o && diag_first("call", "vkGetPhysicalDeviceProperties2", 0)) { char c[256]; VLOG("guest vkGetPhysicalDeviceProperties2: chain %s", diag_chain(o->pNext, c, sizeof c)); }
}
static void dg_vkGetPhysicalDeviceFeatures2(VkPhysicalDevice d, VkPhysicalDeviceFeatures2 *o) {
    dg_real_vkGetPhysicalDeviceFeatures2(d, o);
    if (o && diag_first("call", "vkGetPhysicalDeviceFeatures2", 0)) { char c[256]; VLOG("guest vkGetPhysicalDeviceFeatures2: chain %s", diag_chain(o->pNext, c, sizeof c)); }
}
static void dg_mem_log(const char *name, const VkPhysicalDeviceMemoryProperties *m) {
    char b[512]; size_t o = 0; b[0] = 0;
    for (uint32_t i = 0; i < m->memoryTypeCount && i < 16 && o + 32 < sizeof b; i++) {
        int w = snprintf(b + o, sizeof b - o, "%s0x%x@%u", i ? " " : "", (unsigned)m->memoryTypes[i].propertyFlags, m->memoryTypes[i].heapIndex);
        if (w < 0) break;
        o += (size_t)w;
    }
    for (uint32_t i = 0; i < m->memoryHeapCount && i < 4 && o + 48 < sizeof b; i++) {
        int w = snprintf(b + o, sizeof b - o, "; heap %u %llu MiB flags 0x%x", i, (unsigned long long)(m->memoryHeaps[i].size >> 20), (unsigned)m->memoryHeaps[i].flags);
        if (w < 0) break;
        o += (size_t)w;
    }
    VLOG("guest %s: %u types (flags@heap) %s", name, m->memoryTypeCount, b);
}
static void dg_vkGetPhysicalDeviceMemoryProperties2(VkPhysicalDevice d, VkPhysicalDeviceMemoryProperties2 *o) {
    dg_real_vkGetPhysicalDeviceMemoryProperties2(d, o);
    if (o && diag_first("call", "vkGetPhysicalDeviceMemoryProperties2", 0)) dg_mem_log("vkGetPhysicalDeviceMemoryProperties2", &o->memoryProperties);
}
static _Atomic int dg_fmt2_told, dg_ifmt2_told;
static void dg_vkGetPhysicalDeviceFormatProperties2(VkPhysicalDevice d, VkFormat f, VkFormatProperties2 *o) {
    dg_real_vkGetPhysicalDeviceFormatProperties2(d, f, o);
    if (o) gx_fmt_props(d, f, &o->formatProperties);   // R4G4 where it gets a twin (vka_guest_fix.h)
    if (diag_first("call", "vkGetPhysicalDeviceFormatProperties2", 0)) VLOG("guest vkGetPhysicalDeviceFormatProperties2: format %d first", f);
    if (o && !o->formatProperties.optimalTilingFeatures && !o->formatProperties.linearTilingFeatures && !o->formatProperties.bufferFeatures &&
        diag_first("nofmt", "vkGetPhysicalDeviceFormatProperties2", f) && atomic_fetch_add(&dg_fmt2_told, 1) < 32)
        VLOG("guest vkGetPhysicalDeviceFormatProperties2: format %d has no features on this driver", f);
}
static VkResult dg_vkGetPhysicalDeviceImageFormatProperties2(VkPhysicalDevice d, const VkPhysicalDeviceImageFormatInfo2 *i, VkImageFormatProperties2 *o) {
    VkResult r = dg_real_vkGetPhysicalDeviceImageFormatProperties2(d, i, o);
    if (diag_first("call", "vkGetPhysicalDeviceImageFormatProperties2", 0)) VLOG("guest vkGetPhysicalDeviceImageFormatProperties2: first call (format %d): %d", i ? (int)i->format : -1, r);
    if (r != VK_SUCCESS && i && diag_first("ifmt", "vkGetPhysicalDeviceImageFormatProperties2", (long)i->format << 8 | r) && atomic_fetch_add(&dg_ifmt2_told, 1) < 32) {
        char c[256];
        VRED("guest vkGetPhysicalDeviceImageFormatProperties2: %d for format %d, type %d, tiling %d, usage 0x%x, flags 0x%x, chain %s", r, i->format, i->type, i->tiling, (unsigned)i->usage,
             (unsigned)i->flags, diag_chain(i->pNext, c, sizeof c));
    }
    return r;
}
static void dg_vkGetPhysicalDeviceMemoryProperties(VkPhysicalDevice d, VkPhysicalDeviceMemoryProperties *o) {
    dg_real_vkGetPhysicalDeviceMemoryProperties(d, o);
    if (o && diag_first("call", "vkGetPhysicalDeviceMemoryProperties", 0)) dg_mem_log("vkGetPhysicalDeviceMemoryProperties", o);
}
static _Atomic int dg_fmt_told;
static void dg_vkGetPhysicalDeviceFormatProperties(VkPhysicalDevice d, VkFormat f, VkFormatProperties *o) {
    dg_real_vkGetPhysicalDeviceFormatProperties(d, f, o);
    gx_fmt_props(d, f, o);   // R4G4 where it gets a twin (vka_guest_fix.h)
    if (diag_first("call", "vkGetPhysicalDeviceFormatProperties", 0)) VLOG("guest vkGetPhysicalDeviceFormatProperties: format %d first", f);
    if (o && !o->optimalTilingFeatures && !o->linearTilingFeatures && !o->bufferFeatures && diag_first("nofmt", "vkGetPhysicalDeviceFormatProperties", f) && atomic_fetch_add(&dg_fmt_told, 1) < 32)
        VLOG("guest vkGetPhysicalDeviceFormatProperties: format %d has no features on this driver", f);
}
static _Atomic int dg_ifmt_told;
static VkResult dg_vkGetPhysicalDeviceImageFormatProperties(VkPhysicalDevice d, VkFormat f, VkImageType t, VkImageTiling tl, VkImageUsageFlags u, VkImageCreateFlags fl, VkImageFormatProperties *o) {
    VkResult r = dg_real_vkGetPhysicalDeviceImageFormatProperties(d, f, t, tl, u, fl, o);
    if (r != VK_SUCCESS && f == VK_FORMAT_R4G4_UNORM_PACK8 && tl == VK_IMAGE_TILING_LINEAR && t == VK_IMAGE_TYPE_2D && gx_r4g4_twinned(d))   // its twin's (vka_guest_fix.h)
        r = dg_real_vkGetPhysicalDeviceImageFormatProperties(d, VK_FORMAT_R4G4B4A4_UNORM_PACK16, t, tl, u & ~VK_IMAGE_USAGE_STORAGE_BIT, fl & ~VK_IMAGE_CREATE_MUTABLE_FORMAT_BIT, o);
    if (r != VK_SUCCESS && diag_first("ifmt", "vkGetPhysicalDeviceImageFormatProperties", (long)f << 8 | r) && atomic_fetch_add(&dg_ifmt_told, 1) < 32)
        VRED("guest vkGetPhysicalDeviceImageFormatProperties: %d for format %d, type %d, tiling %d, usage 0x%x, flags 0x%x", r, f, t, tl, (unsigned)u, (unsigned)fl);
    return r;
}
static VkResult dg_vkEnumeratePhysicalDevices(VkInstance i, uint32_t *n, VkPhysicalDevice *out) {
    uint32_t asked = n ? *n : 0;
    FP_IN; VkResult r = fpreal_vkEnumeratePhysicalDevices(i, n, out); FP_OUT;
    if (diag_first("call", "vkEnumeratePhysicalDevices", out != NULL)) VLOG("guest vkEnumeratePhysicalDevices (%s): %d, %u (room for %u)", out ? "list" : "count", r, n ? *n : 0, asked);
    diag_result("vkEnumeratePhysicalDevices", r, NULL);
    return r;
}
#define DG_BS(f) GUEST_BIGSTACK(dg_##f)
DIAG_FNS(DG_BS)
DG_BS(vkEnumeratePhysicalDevices)
#undef DG_BS
#define DG_KEEP(f) (void *)dg_##f,
static void *const keep_diag_targets[] __attribute__((used)) = { DIAG_FNS(DG_KEEP) (void *)dg_vkEnumeratePhysicalDevices };
#undef DG_KEEP
static void *diag_import(const char *name) {
    if (!strcmp(name, "vkEnumeratePhysicalDevices")) return (void *)dg_vkEnumeratePhysicalDevices_bs;
#define DG_W(f) if (!strcmp(name, #f)) return dg_real_##f ? (void *)dg_##f##_bs : NULL;
    DIAG_FNS(DG_W)
#undef DG_W
    return NULL;
}

// Only these direct, platform-independent loader exports are exposed. Never resolve arbitrary
// guest strings with dlsym: a handle also searches dependencies. Loader trampolines dispatch on
// VkInstance/VkDevice/VkQueue etc.; no process-global guest instance or device is assumed.
static const char *const direct[] = {
    "vkAllocateCommandBuffers", "vkAllocateDescriptorSets", "vkAllocateMemory", "vkBeginCommandBuffer",
    "vkBindBufferMemory", "vkBindImageMemory", "vkCmdBeginRenderPass", "vkCmdBindDescriptorSets", "vkCmdBindIndexBuffer",
    "vkCmdBindPipeline", "vkCmdBindVertexBuffers", "vkCmdClearAttachments", "vkCmdCopyBufferToImage", "vkCmdCopyImage",
    "vkCmdCopyImageToBuffer", "vkCmdDraw", "vkCmdDrawIndexed", "vkCmdEndRenderPass", "vkCmdPipelineBarrier", "vkCmdResetQueryPool",
    "vkCmdResolveImage", "vkCmdSetBlendConstants", "vkCmdSetScissor", "vkCmdSetStencilReference", "vkCmdSetViewport", "vkCmdWriteTimestamp",
    "vkCreateBuffer", "vkCreateCommandPool", "vkCreateDescriptorPool", "vkCreateDescriptorSetLayout", "vkCreateFence",
    "vkCreateFramebuffer", "vkCreateImage", "vkCreateImageView", "vkCreatePipelineLayout", "vkCreateQueryPool",
    "vkCreateRenderPass", "vkCreateSampler", "vkCreateSemaphore", "vkDestroyBuffer",
    "vkDestroyCommandPool", "vkDestroyDescriptorPool", "vkDestroyDescriptorSetLayout", "vkDestroyDevice", "vkDestroyFence", "vkDestroyFramebuffer",
    "vkDestroyImage", "vkDestroyImageView", "vkDestroyInstance", "vkDestroyPipeline", "vkDestroyPipelineLayout", "vkDestroyQueryPool",
    "vkDestroyRenderPass", "vkDestroySampler", "vkDestroySemaphore", "vkDestroyShaderModule",
    "vkEndCommandBuffer", "vkEnumerateDeviceExtensionProperties", "vkFlushMappedMemoryRanges",
    "vkFreeCommandBuffers", "vkFreeDescriptorSets", "vkFreeMemory", "vkGetBufferMemoryRequirements", "vkGetDeviceQueue", "vkGetImageMemoryRequirements",
    "vkGetPhysicalDeviceFeatures", "vkGetPhysicalDeviceMemoryProperties", "vkGetPhysicalDeviceProperties", "vkGetPhysicalDeviceQueueFamilyProperties",
    "vkGetQueryPoolResults", "vkGetSwapchainImagesKHR", "vkMapMemory",
    "vkResetFences", "vkUnmapMemory", "vkUpdateDescriptorSets",
    // PEANUTS (Hades): the rest of the Vulkan 1.0 / 1.1 core the Android loader exports (Hades imports 100 vk* names, ~72 called in a minute).
    // vkQueueBindSparse and the sparse queries stay out: no Switch game is known to use them.
    "vkCreateBufferView", "vkDestroyBufferView", "vkEnumerateDeviceLayerProperties", "vkEnumerateInstanceLayerProperties", "vkEnumerateInstanceVersion",
    "vkGetFenceStatus", "vkResetCommandPool", "vkResetCommandBuffer", "vkResetDescriptorPool", "vkResetEvent", "vkSetEvent", "vkGetEventStatus",
    "vkCreateEvent", "vkDestroyEvent", "vkGetPhysicalDeviceFormatProperties", "vkGetPhysicalDeviceImageFormatProperties",
    "vkGetPhysicalDeviceFeatures2", "vkGetPhysicalDeviceProperties2", "vkGetPhysicalDeviceFormatProperties2", "vkGetPhysicalDeviceImageFormatProperties2",
    "vkGetPhysicalDeviceQueueFamilyProperties2", "vkGetPhysicalDeviceMemoryProperties2", "vkGetPhysicalDeviceExternalBufferProperties",
    "vkGetPhysicalDeviceExternalFenceProperties", "vkGetPhysicalDeviceExternalSemaphoreProperties", "vkEnumeratePhysicalDeviceGroups",
    "vkGetDeviceGroupPeerMemoryFeatures", "vkCmdSetDeviceMask", "vkCmdDispatchBase", "vkGetDeviceQueue2", "vkTrimCommandPool",
    "vkBindBufferMemory2", "vkBindImageMemory2", "vkGetBufferMemoryRequirements2", "vkGetImageMemoryRequirements2",
    "vkCreateDescriptorUpdateTemplate", "vkDestroyDescriptorUpdateTemplate", "vkUpdateDescriptorSetWithTemplate", "vkGetDescriptorSetLayoutSupport",
    "vkCreateSamplerYcbcrConversion", "vkDestroySamplerYcbcrConversion",
    "vkDestroyPipelineCache", "vkGetPipelineCacheData", "vkMergePipelineCaches", "vkInvalidateMappedMemoryRanges",
    "vkGetImageSubresourceLayout", "vkGetDeviceMemoryCommitment", "vkGetRenderAreaGranularity",
    "vkCmdBeginQuery", "vkCmdEndQuery", "vkCmdCopyQueryPoolResults", "vkCmdCopyBuffer", "vkCmdCopyBufferToImage", "vkCmdBlitImage",
    "vkCmdUpdateBuffer", "vkCmdFillBuffer", "vkCmdClearColorImage", "vkCmdClearDepthStencilImage", "vkCmdPushConstants",
    "vkCmdSetLineWidth", "vkCmdSetDepthBias", "vkCmdSetDepthBounds", "vkCmdSetStencilCompareMask", "vkCmdSetStencilWriteMask",
    "vkCmdDrawIndirect", "vkCmdDrawIndexedIndirect", "vkCmdDispatch", "vkCmdDispatchIndirect",
    "vkCmdSetEvent", "vkCmdResetEvent", "vkCmdWaitEvents", "vkCmdNextSubpass", "vkCmdExecuteCommands",
};

int vka_guest_enabled(void) {
    return guest_title_selected(getenv("DM_GUEST_VULKAN"), DM_GAME_ID);
}

// The host's own entry for a wrapped name (WSI, VI surface, instance, the FPCR / big-stack calls, the ProcAddr pair); NULL for a plain one
static void *guest_vkGetInstanceProcAddr(VkInstance instance, const char *name);
static void *guest_vkGetDeviceProcAddr(VkDevice device, const char *name);
static void *wrapped(const char *name) {
    if (!strcmp(name, "vkCreateInstance")) return (void *)create_bs;
    if (!strcmp(name, "vkEnumerateInstanceExtensionProperties")) return enumerate;
    if (!strcmp(name, "vkCreateViSurfaceNN")) return (void *)surface_bs;
    if (!strcmp(name, "vkCreateGraphicsPipelines")) return (void *)fp_vkCreateGraphicsPipelines_bs;
    if (!strcmp(name, "vkGetInstanceProcAddr")) return guest_vkGetInstanceProcAddr;
    if (!strcmp(name, "vkGetDeviceProcAddr")) return guest_vkGetDeviceProcAddr;
    void *gx = gx_wrapped(name); if (gx) return gx;   // vka_guest_fix.h
    if (DM_GAME_VK_ROW_ALIGN_ONE && !strcmp(name, "vkGetPhysicalDeviceProperties") && dg_real_vkGetPhysicalDeviceProperties) return (void *)dg_vkGetPhysicalDeviceProperties_bs;   // 3DECKER-NX: guest_limits
    if (DM_GAME_VK_ROW_ALIGN_ONE && !strcmp(name, "vkGetPhysicalDeviceProperties2") && dg_real_vkGetPhysicalDeviceProperties2) return (void *)dg_vkGetPhysicalDeviceProperties2_bs;
#define TR_W(f) if (!strcmp(name, #f)) return (void *)tr_##f;
    TR_W(vkCreateCommandPool) TR_W(vkDestroyCommandPool) TR_W(vkResetCommandPool) TR_W(vkAllocateCommandBuffers) TR_W(vkFreeCommandBuffers)
#undef TR_W
#define NA_W(f) if (!strcmp(name, #f)) return na_real_##f ? (void *)na_##f : NULL;
    if (!strcmp(name, "vkCreateDescriptorPool")) return na_real_vkCreateDescriptorPool ? (void *)pool_vkCreateDescriptorPool : NULL;
    if (devs_on() && !strcmp(name, "vkDestroyDevice")) return na_real_vkDestroyDevice ? (void *)gone_vkDestroyDevice_bs : NULL;   // 3DECKER-NX
    NA_CREATE(NA_W) NA_DESTROY(NA_W) NA_DESTROY_SELF(NA_W)
#undef NA_W
#define WRAPPED(f) if (!strcmp(name, #f)) return (void *)guest_##f##_bs;
    GUEST_WSI(WRAPPED)
#undef WRAPPED
#define WRAPPED_FP(f, ret, params, args) if (!strcmp(name, #f)) return (void *)fp_##f##_bs;
    GUEST_FP(WRAPPED_FP)
    WRAPPED_FP(vkCreateDevice, , , )
    WRAPPED_FP(vkQueueSubmit, , , )
    WRAPPED_FP(vkQueueWaitIdle, , , )
    WRAPPED_FP(vkCreateShaderModule, , , )
#undef WRAPPED_FP
    return NULL;
}

static int is_direct(const char *name) {
    for (size_t i = 0; i < sizeof direct / sizeof *direct; ++i) if (!strcmp(name, direct[i])) return 1;
    return 0;
}

// PEANUTS (Hades): the game looks functions up itself (26 vkGetInstanceProcAddr calls in Hades' first minute). Wrapped names get the host's
// entry; any other goes to the driver's own lookup, with a KHR name retried as its core 1.1 name. Each name is logged once per lookup kind.
static void *proc_lookup(const char *kind, const char *name, void *(*real)(const char *)) {
    if (!name) return NULL;
    void *fn = wrapped(name);
    const char *how = "wrapped";
    size_t n = strlen(name);
    if (!fn && n > 3 && n < 128 && !strcmp(name + n - 3, "KHR") && real(name)) {   // a promoted KHR alias of a wrapped core function: the wrapper
        char core[128]; memcpy(core, name, n - 3); core[n - 3] = 0;
        if ((fn = wrapped(core))) how = "wrapped core (alias)";
    }
    if (!fn) { fn = real(name); how = "driver"; }
    if (!fn && n > 3 && n < 128 && !strcmp(name + n - 3, "KHR")) {
        char core[128]; memcpy(core, name, n - 3); core[n - 3] = 0;
        fn = wrapped(core); how = "wrapped core";
        if (!fn) { fn = real(core); how = "driver core"; }
    }
    if (n < 160 && diag_first(kind, name, fn != NULL)) {   // once per name (and outcome)
        if (fn) VLOG("guest %s %s -> %s", kind, name, how);
        else VRED("guest %s %s -> NULL (the game gets no function)", kind, name);
    }
    return fn;
}
static __thread VkInstance lookup_instance;
static __thread VkDevice lookup_device;
static void *real_instance_lookup(const char *name) { return (void *)gipa(lookup_instance, name); }
static void *real_device_lookup(const char *name) { return real_gdpa ? (void *)real_gdpa(lookup_device, name) : NULL; }
static void *guest_vkGetInstanceProcAddr(VkInstance instance, const char *name) {
    lookup_instance = instance;
    return proc_lookup("vkGetInstanceProcAddr", name, real_instance_lookup);
}
static void *guest_vkGetDeviceProcAddr(VkDevice device, const char *name) {
    lookup_device = device;
    return proc_lookup("vkGetDeviceProcAddr", name, real_device_lookup);
}

void *vka_guest_import(const char *name) {
    if (name[0] != 'v' || name[1] != 'k') return NULL;
    if (!vka_guest_enabled()) return NULL;
    pthread_once(&once, open_loader);
    void *fn = diag_import(name);
    if (fn) return fn;
    fn = wrapped(name);
    if (fn) return fn;
    if (!is_direct(name)) { VLOG("guest Vulkan import %s: not on the list (named stub)", name); return NULL; }
    fn = dlsym(loader, name);
    if (!fn) VRED("guest Vulkan: the selected Android loader does not export %s (named stub)", name);
    return fn;
}
#endif
