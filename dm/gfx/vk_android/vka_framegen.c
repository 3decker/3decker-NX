// Frame generation in the present (Lossless Scaling's LSFG, ported from Eden in dm/gfx/vk_android/lsfg, GPL-3.0-or-later): the present thread hands each game frame here
// before it presents it (vka_fg_frame, one call in vka_present.c present_main). The frame's picture (the window texture's crop) is copied into the chain's input, the shared
// passes run, and the generated frames between the previous game frame and this one are written to images of their own, which the present shows before the game frame,
// each held for an equal share of the game's measured frame interval (display timing). The work is one command buffer per game frame on the replay's queue: it waits for the
// frame's own timeline value as the present does, and the presents after it read the outputs in queue order behind a full barrier. Off by default; the user's own
// Lossless.dll (the launcher finds it and passes DM_LSFG_DLL) is read once. Without NX_LSFG (a build without the GPL folder) every call reports "not in this build".
// Settings: DM_LSFG=1, DM_LSFG_MULT=2..4, DM_LSFG_TARGET=0|fps, DM_LSFG_FLOW=0 (auto: the optical flow at the game's own resolution) or 25..100 (%), changed while running by
// nxhost_framegen_set (the launcher's in-game settings)
// 3DECKER-NX: a second engine, ZeroFG (dm/peanuts/third_party/zerofg, Apache-2.0 OR GPL-2.0-or-later; the adapter vka_zerofg.cpp from the Mali engine), built in, so frame
// generation works without the user's Lossless.dll. DM_FG_ENGINE (live through nxhost_framegen_engine_set): 0 automatic (Lossless Scaling when a Lossless.dll is given and
// loads, else ZeroFG), 1 Lossless Scaling only, 2 ZeroFG only. Both share the pacer (lsfg_pacer, vka_fg_pace.h), the settings and the present's side (gen, hold, out_period)
#if defined(__ANDROID__)
#include "vka.h"
#include "vk_android.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <math.h>
#ifdef NX_LSFG
#include "lsfg/lsfg.h"
#include "vka_pace.h"   // 3DECKER-NX: vkpace_fgauto (DM_LSFG_AUTO_BELOW)
#include "vka_fg_pace.h"   // PEANUTS(upstream-candidate): closed-loop pacing math
#endif
#ifdef NX_ZEROFG
#ifndef NX_LSFG
#error "NX_ZEROFG uses the LSFG pacer (lsfg_pacer.c): build it with NX_LSFG"
#endif
#include "vka_zerofg.h"
#endif

static _Atomic int g_on = -1, g_mult = 2, g_target, g_flow = 75, g_state, g_engine;   // 3DECKER-NX: g_engine (DM_FG_ENGINE: 0 automatic, 1 Lossless Scaling, 2 ZeroFG)   // g_state: 0 off, 1 generating, 2 on and not generating, -1 unavailable
static char g_reason[256] = "off";
static _Atomic int g_running;   // 3DECKER-NX: the engine that runs now, for the overlay (nxhost_framegen_backend): 0 none, 1 Lossless Scaling, 2 ZeroFG
static pthread_mutex_t g_rmu = PTHREAD_MUTEX_INITIALIZER;
static void reason(const char *fmt, const char *a) { pthread_mutex_lock(&g_rmu); snprintf(g_reason, sizeof g_reason, fmt, a); pthread_mutex_unlock(&g_rmu); }

static void settings_init(void) {
    int exp = -1;
    if (atomic_load(&g_on) != -1) return;
    const char *e;
    if ((e = getenv("DM_LSFG_MULT"))) atomic_store(&g_mult, atoi(e));
    if ((e = getenv("DM_LSFG_TARGET"))) atomic_store(&g_target, atoi(e));
    if ((e = getenv("DM_LSFG_FLOW"))) atomic_store(&g_flow, atoi(e));
    if ((e = getenv("DM_FG_ENGINE"))) atomic_store(&g_engine, atoi(e) == 1 || atoi(e) == 2 ? atoi(e) : 0);   // 3DECKER-NX
    e = getenv("DM_LSFG");
    atomic_compare_exchange_strong(&g_on, &exp, e && atoi(e) ? 1 : 0);
}

// PEANUTS: let window display policy observe initialized requested FG state independently of rendering warm-up.
// 3DECKER-NX: not while DM_LSFG_AUTO_BELOW pauses it (the window then takes the game's own rate's mode: RunningDisplayMode's 60 Hz for a steady 60)
static _Atomic int g_auto_paused;
int vka_fg_auto_paused(void) { return atomic_load(&g_auto_paused); }
int nxhost_framegen_enabled(void) { settings_init(); return atomic_load(&g_on) > 0 && !atomic_load(&g_auto_paused); }

void nxhost_framegen_set(int on, int multiplier, int target_rate, int flow_pct) {
    atomic_store(&g_mult, multiplier < 2 ? 2 : multiplier > 4 ? 4 : multiplier);
    atomic_store(&g_target, target_rate < 0 ? 0 : target_rate);
    atomic_store(&g_flow, flow_pct <= 0 ? 0 : flow_pct < 25 ? 25 : flow_pct > 100 ? 100 : flow_pct);
    atomic_store(&g_on, on ? 1 : 0);
    VLOG("frame generation: %s, x%d, target %d fps, flow %d%%", on ? "on" : "off", atomic_load(&g_mult), atomic_load(&g_target), atomic_load(&g_flow));
}

// 3DECKER-NX: the engine (0 automatic, 1 Lossless Scaling, 2 ZeroFG), live; the next game frame changes over
void nxhost_framegen_engine_set(int engine) {
    settings_init();
    atomic_store(&g_engine, engine == 1 || engine == 2 ? engine : 0);
    VLOG("frame generation engine: %s", engine == 1 ? "Lossless Scaling" : engine == 2 ? "built-in (ZeroFG)" : "automatic");
}

int nxhost_framegen_status(char *buf, int n) {
    settings_init();
    int st = atomic_load(&g_state);
    if (buf && n > 0) { pthread_mutex_lock(&g_rmu); snprintf(buf, (size_t)n, "%s", g_reason); pthread_mutex_unlock(&g_rmu); }
    return st;
}

// 3DECKER-NX (as upstream #3591's nxhost_framegen_backend): the engine that runs now, by name, for the overlay and the stats pill: "lsfg", "zerofg", or "" (off,
// unavailable, or not made yet). The launcher reads it through Native.frameGenBackend (weak: an older host names none)
int nxhost_framegen_backend(char *buf, int n) {
    int e = atomic_load(&g_running);
    if (buf && n > 0) snprintf(buf, (size_t)n, "%s", e == 1 ? "lsfg" : e == 2 ? "zerofg" : "");
    return e;
}

// The same settings and status for a guest Vulkan game's frame generation (vka_guest_fg.c): its settings (1 = on), and its state and reason for the launcher's status
int vka_fg_settings(int *mult, int *target, int *flow) {
    settings_init();
    if (mult) *mult = atomic_load(&g_mult);
    if (target) *target = atomic_load(&g_target);
    if (flow) *flow = atomic_load(&g_flow);
    return atomic_load(&g_on) > 0;
}
void vka_fg_report(int state, const char *why) {
    atomic_store(&g_running, state > 0 ? 1 : 0);   // 3DECKER-NX: the guest path is Lossless Scaling's
    if (atomic_exchange(&g_state, state) == state && state != -1) return;
    reason("%s", why);
}

// The slot fence waits below are bounded in 100 ms steps that stop at a declared GPU hang (upstream #3581; the same fix as BananaNative 95b128e170, MIT)

#ifndef NX_LSFG
int vka_fg_frame(uint64_t serial, const int *crop, double period, uint64_t fence, int format,
                 double acq_s, double game_wait_s, vka_img **gen, double *hold, double *out_period, uint64_t *wait_ns) {   // PEANUTS(upstream-candidate)   // 3DECKER-NX: wait_ns (upstream #3581)
    (void)serial; (void)crop; (void)period; (void)fence; (void)format; (void)acq_s; (void)game_wait_s; (void)gen;
    settings_init(); *hold = 0; *out_period = 0; *wait_ns = 0;
    if (atomic_load(&g_on) > 0) { atomic_store(&g_state, -1); reason("%s", "not in this build (built without NX_LSFG)"); vka_fps_fg(-1, 1); }
    return 0;
}
#else
enum { NFG = 3 };
static struct {
    int state;                         // 0 not tried, 1 ready (modules loaded), -1 unavailable
    lsfg_modules mods;
    lsfg_chain *chain; VkExtent2D ext; int flow;
    vka_img *out[LSFG_MAX_GENERATIONS]; VkImageView out_view[LSFG_MAX_GENERATIONS];
    VkCommandPool pool; struct { VkCommandBuffer cb; VkFence fence; vka_img *held; int submitted; } fr[NFG]; unsigned fi;
    lsfg_pacer pacer; uint64_t count; uint32_t warm_streak; size_t prev_ng;   // PEANUTS(upstream-candidate): prev_ng
    double out_period, longer_since;   // the output period the window's frame rate is set for, and since when a longer one is wanted
    lsfg_watch *watch; vka_fg_caphold caphold; vka_fg_autoflow af;   // PEANUTS: GPU time and the still picture (lsfg_watch), the refresh cap held, the automatic flow
    char why[256];   // 3DECKER-NX: why it is unavailable (state -1), said again when it is picked again after Off or the other engine (fg_unavailable_again)
} F;

// The replay's device for the chain (lsfg.h lsfg_dev)
static uint32_t rd_mem_type(const lsfg_dev *d, uint32_t bits, VkMemoryPropertyFlags want) { (void)d; return vka_mem_type(bits, want, 0); }
static int rd_queue_idle(const lsfg_dev *d) { (void)d; return vka_queue_idle(); }
static lsfg_dev RD;
static const lsfg_dev *replay_dev(void) {
    RD = (lsfg_dev){V.dev, V.q, V.qf, &V.qmu, V.ub_align, &vk, rd_mem_type, rd_queue_idle, NULL};
    return &RD;
}

static double mono_s(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec + t.tv_nsec / 1e9; }
static void unavailable(const char *why, const char *a) {
    F.state = -1; reason(why, a); atomic_store(&g_state, -1); VRED("frame generation unavailable: %s", g_reason);
    pthread_mutex_lock(&g_rmu); snprintf(F.why, sizeof F.why, "%s", g_reason); pthread_mutex_unlock(&g_rmu);   // 3DECKER-NX
}
// 3DECKER-NX: an engine that failed earlier in this run, picked again (after Off, which now reads "off", or after the other engine): its state and reason again
static void fg_unavailable_again(const char *why) { if (atomic_exchange(&g_state, -1) != -1 && why[0]) reason("%s", why); }

// The device must have what the shaders use (Float16, StorageImageExtendedFormats, StorageImageWriteWithoutFormat), null descriptors, and storage images of the chain's formats
#ifdef NX_VK_LEGACY
// 3DECKER-NX Legacy: frame generation on a Vulkan 1.1 / 1.2 driver, experimental (it was only ever run on 1.3). The device is asked only through the structures its version
// has (a 1.1 device is never handed VkPhysicalDeviceVulkan12Features), the features are the ones vka_dev.c turned on (shaderFloat16 on 1.1 through
// VK_KHR_shader_float16_int8), and once Lossless.dll is read every module's SPIR-V version and capabilities are held against them (legacy_modules_ok). What is missing
// turns frame generation off for the run: a [RED] line naming it, and the status "the GPU lacks ..." the launcher shows the player (PlayerWords.frameGen)
static lsfg_devcaps legacy_caps;
static int device_ok(void) {
    const uint32_t api = V.props.apiVersion; const int v12 = api >= VK_API_VERSION_1_2;
    VkPhysicalDeviceShaderFloat16Int8Features f168 = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_SHADER_FLOAT16_INT8_FEATURES};
    VkPhysicalDevice8BitStorageFeatures f8 = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_8BIT_STORAGE_FEATURES, .pNext = &f168};
    VkPhysicalDevice16BitStorageFeatures f16s = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_16BIT_STORAGE_FEATURES, .pNext = v12 ? (void *)&f8 : NULL};
    VkPhysicalDeviceFeatures2 f2 = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_FEATURES_2, .pNext = &f16s};
    vk.vkGetPhysicalDeviceFeatures2(V.pd, &f2);
    VkPhysicalDeviceSubgroupProperties sp = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_SUBGROUP_PROPERTIES};
    VkPhysicalDeviceProperties2 p2 = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_PROPERTIES_2, .pNext = &sp};
    vk.vkGetPhysicalDeviceProperties2(V.pd, &p2);
    const VkPhysicalDeviceFeatures *c = &f2.features;
    legacy_caps = (lsfg_devcaps){
        .spirv_max = api >= VK_API_VERSION_1_3 ? 0x10600u : v12 ? 0x10500u : 0x10300u,
        .fp16 = V.fp16, .int8 = V.int8, .int16 = !!c->shaderInt16, .fp64 = !!c->shaderFloat64, .int64 = !!c->shaderInt64,
        .ext_formats = !!c->shaderStorageImageExtendedFormats, .write_no_fmt = !!c->shaderStorageImageWriteWithoutFormat, .read_no_fmt = !!c->shaderStorageImageReadWithoutFormat,
        .sb16 = !!f16s.storageBuffer16BitAccess, .ubo16 = !!f16s.uniformAndStorageBuffer16BitAccess, .pc16 = !!f16s.storagePushConstant16, .io16 = !!f16s.storageInputOutput16,
        .sb8 = v12 && f8.storageBuffer8BitAccess, .ubo8 = v12 && f8.uniformAndStorageBuffer8BitAccess, .pc8 = v12 && f8.storagePushConstant8,   // (no 8-bit storage on 1.1: not turned on)
        .subgroup_ops = sp.supportedStages & VK_SHADER_STAGE_COMPUTE_BIT ? sp.supportedOperations : 0,
    };
    const char *miss = !V.fp16 ? (v12 ? "shaderFloat16" : "shaderFloat16 (VK_KHR_shader_float16_int8)") : !c->shaderStorageImageExtendedFormats ? "shaderStorageImageExtendedFormats"
                     : !c->shaderStorageImageWriteWithoutFormat ? "shaderStorageImageWriteWithoutFormat" : !V.null_desc ? "null descriptors (robustness2)" : NULL;
    VkFormat fmts[3] = {VK_FORMAT_R8G8B8A8_UNORM, VK_FORMAT_R8_UNORM, VK_FORMAT_R16G16B16A16_SFLOAT};
    for (int i = 0; i < 3 && !miss; i++) {
        VkFormatProperties fp; vk.vkGetPhysicalDeviceFormatProperties(V.pd, fmts[i], &fp);
        if (!(fp.optimalTilingFeatures & VK_FORMAT_FEATURE_STORAGE_IMAGE_BIT) || !(fp.optimalTilingFeatures & VK_FORMAT_FEATURE_SAMPLED_IMAGE_FILTER_LINEAR_BIT)) miss = "storage images of R8, RGBA8 or RGBA16F";
    }
    VLOG("frame generation (Legacy, experimental): Vulkan %u.%u device, SPIR-V up to 1.%u, shaderFloat16 %d, shaderInt8 %d, shaderInt16 %d, null descriptors %d, compute subgroup operations %#x",
         VK_API_VERSION_MAJOR(api), VK_API_VERSION_MINOR(api), legacy_caps.spirv_max >> 8 & 0xff, V.fp16, V.int8, legacy_caps.int16, V.null_desc, legacy_caps.subgroup_ops);
    if (miss) { unavailable("the GPU lacks %s", miss); return 0; }
    return 1;
}
// After Lossless.dll is read: what its modules declare, against the device (lsfg_modules_need)
static int legacy_modules_ok(void) {
    uint32_t ver, caps[64]; int nc; char list[400] = ""; size_t ln = 0;
    if (lsfg_modules_scan(&F.mods, &ver, caps, 64, &nc)) {
        for (int i = 0; i < nc && ln + 8 < sizeof list; i++) ln += (size_t)snprintf(list + ln, sizeof list - ln, "%s%u", i ? " " : "", caps[i]);
        VLOG("frame generation (Legacy): the shaders are SPIR-V %u.%u, capabilities %s", ver >> 16 & 0xff, ver >> 8 & 0xff, list);
    }
    char why[160], unknown[160];
    int r = lsfg_modules_need(&F.mods, &legacy_caps, why, sizeof why, unknown, sizeof unknown);
    if (unknown[0]) VLOG("frame generation (Legacy): capabilities this check does not know, not checked: %s", unknown);
    if (r) { lsfg_modules_free(&F.mods); unavailable("the GPU lacks %s", why); return 0; }
    return 1;
}
#else
static int device_ok(void) {
    VkPhysicalDeviceVulkan12Features f12 = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_2_FEATURES};
    VkPhysicalDeviceFeatures2 f2 = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_FEATURES_2, .pNext = &f12};
    vk.vkGetPhysicalDeviceFeatures2(V.pd, &f2);
    const char *miss = !f12.shaderFloat16 ? "shaderFloat16" : !f2.features.shaderStorageImageExtendedFormats ? "shaderStorageImageExtendedFormats"
                     : !f2.features.shaderStorageImageWriteWithoutFormat ? "shaderStorageImageWriteWithoutFormat" : !V.null_desc ? "null descriptors (robustness2)" : NULL;
    VkFormat fmts[3] = {VK_FORMAT_R8G8B8A8_UNORM, VK_FORMAT_R8_UNORM, VK_FORMAT_R16G16B16A16_SFLOAT};
    for (int i = 0; i < 3 && !miss; i++) {
        VkFormatProperties fp; vk.vkGetPhysicalDeviceFormatProperties(V.pd, fmts[i], &fp);
        if (!(fp.optimalTilingFeatures & VK_FORMAT_FEATURE_STORAGE_IMAGE_BIT) || !(fp.optimalTilingFeatures & VK_FORMAT_FEATURE_SAMPLED_IMAGE_FILTER_LINEAR_BIT)) miss = "storage images of R8, RGBA8 or RGBA16F";
    }
    if (miss) { unavailable("the GPU lacks %s", miss); return 0; }
    return 1;
}
#endif

static int load(void) {
    if (F.state) return F.state > 0;
    if (!device_ok()) return 0;
    const char *path = getenv("DM_LSFG_DLL");
    if (!path || !*path) { unavailable("%s", "no Lossless.dll (the launcher looks in Documents/Emulation/bios, Switch2 and the app's files; or pick it in the launcher)"); return 0; }
    uint64_t t0 = now_ns();
    int r = lsfg_dll_load(path, &F.mods);
    if (r) { char b[200]; snprintf(b, sizeof b, "%s: %s", path, lsfg_status_name(r)); unavailable("%s", b); return 0; }
    VLOG("frame generation: %d shaders from %s (%.1f ms)", F.mods.n, path, (now_ns() - t0) / 1e6);
#ifdef NX_VK_LEGACY
    if (!legacy_modules_ok()) return 0;
#endif
    F.state = 1;
    return 1;
}

static void teardown(void) {
    if (!F.chain && !F.out[0]) return;
    vka_queue_idle();   // (a CPU wait: a gate holding the queue opens, vka_dev.c)
    for (int i = 0; i < NFG; i++) if (F.fr[i].held) { vka_tex_drop_recorded(F.fr[i].held); F.fr[i].held = NULL; }
    lsfg_watch_free(F.watch); F.watch = NULL; memset(&F.caphold, 0, sizeof F.caphold);   // PEANUTS
    lsfg_chain_free(F.chain); F.chain = NULL;
    for (int i = 0; i < LSFG_MAX_GENERATIONS; i++) {
        if (F.out_view[i]) vk.vkDestroyImageView(V.dev, F.out_view[i], NULL);
        F.out_view[i] = VK_NULL_HANDLE;
        if (F.out[i]) vka_tex_drop(F.out[i]);   // the last reference: destroyed by vka_tex.c (with the views the present made of it)
        F.out[i] = NULL;
    }
    lsfg_pacer_reset(&F.pacer); F.count = 0; F.warm_streak = 0; F.prev_ng = 0; F.out_period = 0; F.longer_since = 0;   // PEANUTS(upstream-candidate)
}

// An output as a vka_img, so the present shows it as it shows the window texture (blit or the rotated copy) and keeps it alive while it reads it
static vka_img *out_new_fmt(VkExtent2D e, int i, VkFormat fmt, VkImageView *view) {   // 3DECKER-NX: the format (ZeroFG's outputs may be A2B10G10R10)
    vka_img *im = calloc(1, sizeof *im);
    if (!im) return NULL;
    im->serial = 0xF6000000ull + (uint64_t)i; im->refs = 1; im->inited = 1; im->gpu_owned = 1;
    im->f = (vka_fmt){fmt, fmt, 0, 0, 4, 1, 1};
    im->d.target = NVN_TEXTURE_TARGET_2D; im->d.width = e.width; im->d.height = e.height;
    im->usage = VK_IMAGE_USAGE_STORAGE_BIT | VK_IMAGE_USAGE_SAMPLED_BIT | VK_IMAGE_USAGE_TRANSFER_SRC_BIT | VK_IMAGE_USAGE_TRANSFER_DST_BIT;
    im->aspect = VK_IMAGE_ASPECT_COLOR_BIT; im->w = e.width; im->h = e.height; im->depth = im->layers = im->levels = im->samples = 1;
    VkImageCreateInfo ci = {VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO, .imageType = VK_IMAGE_TYPE_2D, .format = im->f.vk, .extent = {e.width, e.height, 1}, .mipLevels = 1, .arrayLayers = 1,
        .samples = VK_SAMPLE_COUNT_1_BIT, .tiling = VK_IMAGE_TILING_OPTIMAL, .usage = im->usage};
    VkResult r = vk.vkCreateImage(V.dev, &ci, NULL, &im->img);
    VkMemoryRequirements mr = {0}; if (!r) vk.vkGetImageMemoryRequirements(V.dev, im->img, &mr);
    VkMemoryAllocateInfo ai = {VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO, .allocationSize = mr.size, .memoryTypeIndex = vka_mem_type(mr.memoryTypeBits, VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT, 0)};
    if (!r && ai.memoryTypeIndex == UINT32_MAX) r = VK_ERROR_OUT_OF_DEVICE_MEMORY;
    if (!r) r = vk.vkAllocateMemory(V.dev, &ai, NULL, &im->m.dm);   // its own allocation (vka_imem with no block; size 0: not in the image memory stats)
    if (!r) r = vk.vkBindImageMemory(V.dev, im->img, im->m.dm, 0);
    VkImageViewCreateInfo vi = {VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO, .image = im->img, .viewType = VK_IMAGE_VIEW_TYPE_2D, .format = im->f.vk, .subresourceRange = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, 1}};
    if (!r) r = vk.vkCreateImageView(V.dev, &vi, NULL, view);
    if (r) { VRED("frame generation: output image %ux%u: %d", e.width, e.height, r); vka_tex_drop(im); return NULL; }
    return im;
}
static vka_img *out_new(VkExtent2D e, int i, VkImageView *view) { return out_new_fmt(e, i, VK_FORMAT_R8G8B8A8_UNORM, view); }

static VkFormat raw_unorm_twin(VkFormat f) {   // as vka_present.c's
    switch (f) {
    case VK_FORMAT_R8G8B8A8_SRGB: return VK_FORMAT_R8G8B8A8_UNORM;
    case VK_FORMAT_B8G8R8A8_SRGB: return VK_FORMAT_B8G8R8A8_UNORM;
    case VK_FORMAT_A8B8G8R8_SRGB_PACK32: return VK_FORMAT_A8B8G8R8_UNORM_PACK32;
    default: return f;
    }
}
// The window texture's own format when it shares an image of another format (vka_tex.c same_shape; vka_present.c present_fmt presents it through a view in that format),
// else VK_FORMAT_UNDEFINED. Fire Emblem Fortune's Weave's RGBA8 window textures can lie over its A2B10G10R10 target's image when that image is still alive at their first
// use: a blit reads the image's format, the chain got the RGBA8 bits as 10:10:10:2, and every generated frame was blue/violet noise while the game's own frames were clean.
static VkFormat own_fmt(const vka_img *im, int format) {
    VkFormat own = raw_unorm_twin(im->f.vk); vka_fmt wf;
    if (!format || !vka_fmt_of(format, &wf)) return VK_FORMAT_UNDEFINED;
    VkFormat w = raw_unorm_twin(wf.vk);
    if (w == own || !(vkfl_has(&im->fl, im->f.vk, w) || vkfl_has(&im->fl, im->f.vk, wf.vk))) return VK_FORMAT_UNDEFINED;
    return w;
}

static int rebuild_now(VkExtent2D e, int flow);
// On the present thread, which the game's thread waits for: the gates' time stands still meanwhile (vka_gate_host_stall), or a GPU wait for the game's next signal
// ran out during the chain's 327 ms and banned its event for the rest of the run
static int rebuild(VkExtent2D e, int flow) { vka_gate_host_stall(1); int ok = rebuild_now(e, flow); vka_gate_host_stall(0); return ok; }
static int rebuild_now(VkExtent2D e, int flow) {
    teardown();
    VkImage imgs[LSFG_MAX_GENERATIONS];
    for (int i = 0; i < LSFG_MAX_GENERATIONS; i++) { if (!(F.out[i] = out_new(e, i, &F.out_view[i]))) { teardown(); return 0; } imgs[i] = F.out[i]->img; }
    uint64_t t0 = now_ns();
    F.chain = lsfg_chain_new(replay_dev(), &F.mods, e, flow ? flow / 100.0f : 1.0f, imgs, F.out_view);
    if (!F.chain) { teardown(); return 0; }
    F.ext = e; F.flow = flow;
    F.watch = lsfg_watch_new(replay_dev(), F.chain, NFG, V.props.limits.timestampPeriod);   // PEANUTS: GPU time and the still picture (without it both are off)
    VLOG("frame generation: chain for %ux%u, flow %d%%, made in %.1f ms", e.width, e.height, flow, (now_ns() - t0) / 1e6);
    return 1;
}

// DM_LSFG_DUMP=<n> (live; set it again to another value to dump again): the next n game frames that generate write their chain's images and their generated frames as
// PNGs into the DM_CTL folder (lsfg-<count>-<name>.png), after the frame generation's submission is done; the present waits for it (a diagnostic: the frame hitches).
// RGBA8 as it is, R8 as grey, RGBA16F (motion) channel by channel as grey around 128 scaled to the largest magnitude, logged
static float half_f(uint16_t h) {
    uint32_t s = h >> 15, e = h >> 10 & 31, m = h & 1023; float v = e == 0 ? m / 16777216.0f : e == 31 ? 65504.0f : (1.0f + m / 1024.0f) * (float)(1u << e) / 32768.0f;
    return s ? -v : v;
}
static void fg_dump(unsigned k, uint64_t count, size_t ng) {
    lsfg_dbg_img im[16]; int n = lsfg_chain_debug_images(F.chain, im, 12);
    for (size_t g = 0; g < ng && n < 16; g++) { static const char *gn[3] = {"gen0", "gen1", "gen2"}; im[n++] = (lsfg_dbg_img){F.out[g]->img, F.ext, VK_FORMAT_R8G8B8A8_UNORM, gn[g]}; }
    VkDeviceSize off[16], tot = 0;
    for (int i = 0; i < n; i++) { int bpp = im[i].fmt == VK_FORMAT_R8_UNORM ? 1 : im[i].fmt == VK_FORMAT_R16G16B16A16_SFLOAT ? 8 : 4; off[i] = tot; tot += ((VkDeviceSize)im[i].ext.width * im[i].ext.height * bpp + 255) & ~(VkDeviceSize)255; }
    vk.vkWaitForFences(V.dev, 1, &F.fr[k].fence, VK_TRUE, 2000000000ull);
    VkBuffer buf = VK_NULL_HANDLE; VkDeviceMemory mem = VK_NULL_HANDLE; void *map = NULL; VkCommandBuffer cb = VK_NULL_HANDLE; VkFence fe = VK_NULL_HANDLE;
    VkBufferCreateInfo bi = {VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO, .size = tot, .usage = VK_BUFFER_USAGE_TRANSFER_DST_BIT};
    VkResult r = vk.vkCreateBuffer(V.dev, &bi, NULL, &buf);
    VkMemoryRequirements mr = {0}; if (!r) vk.vkGetBufferMemoryRequirements(V.dev, buf, &mr);
    uint32_t t = vka_mem_type(mr.memoryTypeBits, VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT, 0);
    VkMemoryAllocateInfo ai = {VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO, .allocationSize = mr.size, .memoryTypeIndex = t};
    if (!r && t == UINT32_MAX) r = VK_ERROR_OUT_OF_DEVICE_MEMORY;
    if (!r) r = vk.vkAllocateMemory(V.dev, &ai, NULL, &mem);
    if (!r) r = vk.vkBindBufferMemory(V.dev, buf, mem, 0);
    if (!r) r = vk.vkMapMemory(V.dev, mem, 0, VK_WHOLE_SIZE, 0, &map);
    static VkCommandBuffer dcb;   // (one for every dump, from the frame generation's pool: the table has no vkFreeCommandBuffers)
    VkCommandBufferAllocateInfo ca = {VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO, .commandPool = F.pool, .level = VK_COMMAND_BUFFER_LEVEL_PRIMARY, .commandBufferCount = 1};
    if (!r && !dcb) r = vk.vkAllocateCommandBuffers(V.dev, &ca, &dcb);
    cb = dcb; if (!r) vk.vkResetCommandBuffer(cb, 0);
    VkFenceCreateInfo fi = {VK_STRUCTURE_TYPE_FENCE_CREATE_INFO};
    if (!r) r = vk.vkCreateFence(V.dev, &fi, NULL, &fe);
    if (!r) {
        VkCommandBufferBeginInfo cbi = {VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO, .flags = VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT};
        vk.vkBeginCommandBuffer(cb, &cbi); vka_barrier(cb);
        for (int i = 0; i < n; i++) { VkBufferImageCopy c = {off[i], 0, 0, {VK_IMAGE_ASPECT_COLOR_BIT, 0, 0, 1}, {0, 0, 0}, {im[i].ext.width, im[i].ext.height, 1}}; vk.vkCmdCopyImageToBuffer(cb, im[i].img, VK_IMAGE_LAYOUT_GENERAL, buf, 1, &c); }
        VkMemoryBarrier mb = {VK_STRUCTURE_TYPE_MEMORY_BARRIER, .srcAccessMask = VK_ACCESS_TRANSFER_WRITE_BIT, .dstAccessMask = VK_ACCESS_HOST_READ_BIT};
        vk.vkCmdPipelineBarrier(cb, VK_PIPELINE_STAGE_TRANSFER_BIT, VK_PIPELINE_STAGE_HOST_BIT, 0, 1, &mb, 0, NULL, 0, NULL);
        vk.vkEndCommandBuffer(cb);
        VkSubmitInfo si = {VK_STRUCTURE_TYPE_SUBMIT_INFO, .commandBufferCount = 1, .pCommandBuffers = &cb};
        pthread_mutex_lock(&V.qmu); r = vk.vkQueueSubmit(V.q, 1, &si, fe); pthread_mutex_unlock(&V.qmu);
        if (!r) r = vk.vkWaitForFences(V.dev, 1, &fe, VK_TRUE, 2000000000ull);
    }
    char line[600]; int o = snprintf(line, sizeof line, "frame generation: dump of game frame %llu (%zu generated, %ux%u, flow %d%%):", (unsigned long long)count, ng, F.ext.width, F.ext.height, F.flow);
    for (int i = 0; !r && i < n; i++) {
        int w = (int)im[i].ext.width, h = (int)im[i].ext.height; uint8_t *rgb = malloc((size_t)w * h * 3); if (!rgb) break;
        const uint8_t *s = (const uint8_t *)map + off[i]; float mx[3] = {0, 0, 0};
        if (im[i].fmt == VK_FORMAT_R16G16B16A16_SFLOAT) {
            const uint16_t *p = (const uint16_t *)s;
            for (size_t q = 0; q < (size_t)w * h; q++) for (int c = 0; c < 3; c++) { float v = fabsf(half_f(p[4 * q + c])); if (v > mx[c] && v < 65504.0f) mx[c] = v; }
            for (size_t q = 0; q < (size_t)w * h; q++) for (int c = 0; c < 3; c++) { float v = mx[c] > 0 ? half_f(p[4 * q + c]) / mx[c] : 0; if (v > 1) v = 1; if (v < -1) v = -1; rgb[3 * q + c] = (uint8_t)(128 + v * 127); }
        } else if (im[i].fmt == VK_FORMAT_R8_UNORM) { for (size_t q = 0; q < (size_t)w * h; q++) rgb[3 * q] = rgb[3 * q + 1] = rgb[3 * q + 2] = s[q]; }
        else { for (size_t q = 0; q < (size_t)w * h; q++) { rgb[3 * q] = s[4 * q]; rgb[3 * q + 1] = s[4 * q + 1]; rgb[3 * q + 2] = s[4 * q + 2]; } }
        char path[1200]; snprintf(path, sizeof path, "%s/lsfg-%llu-%s.png", vka_ctl_dir(), (unsigned long long)count, im[i].name);
        int ok = vka_png_rgb(path, rgb, w, h); free(rgb);
        if (o < (int)sizeof line) o += snprintf(line + o, sizeof line - (size_t)o, " %s %dx%d%s", im[i].name, w, h, ok ? "" : " (not written)");
        if (im[i].fmt == VK_FORMAT_R16G16B16A16_SFLOAT && o < (int)sizeof line) o += snprintf(line + o, sizeof line - (size_t)o, " [max %.3g %.3g %.3g]", mx[0], mx[1], mx[2]);
    }
    if (r) VLOG("frame generation: dump of game frame %llu failed (%d)", (unsigned long long)count, r); else VLOG("%s", line);
    if (fe) vk.vkDestroyFence(V.dev, fe, NULL);
    if (buf) vk.vkDestroyBuffer(V.dev, buf, NULL);
    if (mem) vk.vkFreeMemory(V.dev, mem, NULL);
}

// 3DECKER-NX (from upstream #3581): one step of a slot's fence wait, 100 ms; vka_fg_wait_bounded (vka_fg_pace.h) repeats it until the fence is signalled or a GPU hang is
// declared, as present_one's loop does (a hung GPU on these drivers may never signal the fence nor report a lost device)
static int fence_step(void *f) { return (int)vk.vkWaitForFences(V.dev, 1, (VkFence *)f, VK_TRUE, 100000000ull); }

#ifdef NX_ZEROFG
// 3DECKER-NX: ZeroFG, the built-in engine (from the Mali engine's vka_framegen.c, reworked for this replay): each game frame's picture is copied into one of two inputs,
// and the generated frames between the previous input and this one are recorded by ZeroFG (vka_zerofg.cpp) into the same kind of command buffer as the chain's, at the
// phases (g + 1) / (ng + 1). The pacer, the refresh cap, the holds and the window's frame rate are the Lossless Scaling path's. Off unless frame generation is on and
// the engine is ZeroFG (or automatic without a Lossless.dll). DM_ZEROFG_BACKEND=1: ZeroFG's compatible backend; DM_ZEROFG_RGBA8_OUT=1: RGBA8 outputs
static struct {
    int state;                         // 0 not made, 1 made (vka_zfg_create), -1 unavailable
    VkExtent2D ext; VkFormat out_fmt; int fresh;   // fresh: the images are new (UNDEFINED): the next command buffer moves them to GENERAL
    vka_img *in[2], *out[VKA_FG_MAX]; VkImageView in_view[2], out_view[VKA_FG_MAX];
    int cur; uint64_t seq;             // in[cur] holds the last game frame's picture, sequence seq (0 = none yet)
    VkCommandPool pool; struct { VkCommandBuffer cb; VkFence fence; vka_img *held; int submitted; } fr[NFG]; unsigned fi;
    lsfg_pacer pacer; uint64_t count; uint32_t warm_streak; size_t prev_ng; vka_fg_caphold caphold;
    double out_period, longer_since;
    char why[256];   // why it is unavailable (state -1), as F.why
} Z;

static void zfg_unavailable(const char *why) {
    Z.state = -1;
    reason("built-in frame generation (ZeroFG) unavailable: %s", why);
    pthread_mutex_lock(&g_rmu); snprintf(Z.why, sizeof Z.why, "%s", g_reason); pthread_mutex_unlock(&g_rmu);   // 3DECKER-NX
    atomic_store(&g_state, -1);
    VRED("frame generation: %s", g_reason);
}

static void zfg_free_images(void) {
    if (!Z.in[0] && !Z.in[1] && !Z.out[0]) return;
    vka_queue_idle();
    for (int i = 0; i < NFG; i++) if (Z.fr[i].held) { vka_tex_drop_recorded(Z.fr[i].held); Z.fr[i].held = NULL; }
    for (int i = 0; i < 2; i++) {
        if (Z.in_view[i]) vk.vkDestroyImageView(V.dev, Z.in_view[i], NULL);
        Z.in_view[i] = VK_NULL_HANDLE;
        if (Z.in[i]) vka_tex_drop(Z.in[i]);
        Z.in[i] = NULL;
    }
    for (int i = 0; i < VKA_FG_MAX; i++) {
        if (Z.out_view[i]) vk.vkDestroyImageView(V.dev, Z.out_view[i], NULL);
        Z.out_view[i] = VK_NULL_HANDLE;
        if (Z.out[i]) vka_tex_drop(Z.out[i]);
        Z.out[i] = NULL;
    }
    Z.ext = (VkExtent2D){0, 0}; Z.seq = 0; Z.cur = 0;
    lsfg_pacer_reset(&Z.pacer); Z.count = 0; Z.warm_streak = 0; Z.prev_ng = 0; Z.out_period = 0; Z.longer_since = 0; memset(&Z.caphold, 0, sizeof Z.caphold);
}

// Off, or the other engine: the images and ZeroFG's own resources go (made again when it is next used)
static void zfg_teardown(void) {
    if (!Z.in[0] && !Z.out[0] && Z.state <= 0) return;
    zfg_free_images();
    vka_zfg_destroy();
    if (Z.state > 0) Z.state = 0;
}

static int zfg_load(void) {
    if (Z.state) return Z.state > 0;
    static const VkFormat need[3] = {VK_FORMAT_R16_SFLOAT, VK_FORMAT_R16G16B16A16_SFLOAT, VK_FORMAT_R8G8B8A8_UNORM};
    for (int i = 0; i < 3; i++) {
        VkFormatProperties fp = {0}; vk.vkGetPhysicalDeviceFormatProperties(V.pd, need[i], &fp);
        if (!(fp.optimalTilingFeatures & VK_FORMAT_FEATURE_STORAGE_IMAGE_BIT) || !(fp.optimalTilingFeatures & VK_FORMAT_FEATURE_SAMPLED_IMAGE_BIT)) {
            zfg_unavailable("the GPU lacks storage images of R16F, RGBA16F or RGBA8"); return 0;
        }
    }
    vka_zfg_init_t zi = {
        .inst = V.inst, .pd = V.pd, .dev = V.dev, .gipa = vka_gipa(),
        .api_version = V.props.apiVersion < VK_API_VERSION_1_3 ? V.props.apiVersion : VK_API_VERSION_1_3,   // (the instance asks for 1.3 or 1.4)
        .sync2 = V.sync2, .ext_img_fmt = V.ext_img_fmt, .fp16 = V.fp16, .maint4 = V.maint4,
        .subgroup_size = V.subgroup_size, .subgroup_min = V.subgroup_min, .subgroup_max = V.subgroup_max, .subgroup_stages = V.subgroup_stages, .subgroup_ops = V.subgroup_ops,
        .mode = 0, .backend = VKA_ENV("DM_ZEROFG_BACKEND", 0) == 1 ? 1 : 0,
    };
    char err[160] = {0};
    uint64_t t0 = now_ns();
    if (!vka_zfg_create(&zi, err, sizeof err)) { zfg_unavailable(err[0] ? err : "it could not be made"); return 0; }
    Z.state = 1;
    VLOG("frame generation: ZeroFG made in %.1f ms (backend %s)", (now_ns() - t0) / 1e6, zi.backend ? "compatible" : "automatic");
    return 1;
}

static int zfg_rebuild(VkExtent2D e) {
    vka_gate_host_stall(1);   // (as rebuild: the present thread's long work)
    zfg_free_images();
    int ok = 0;
    VkFormat out_fmt = VK_FORMAT_A2B10G10R10_UNORM_PACK32;   // the engine's own output format: no blit of its own into RGBA8
    VkFormatProperties fp10 = {0}; vk.vkGetPhysicalDeviceFormatProperties(V.pd, out_fmt, &fp10);
    VkFormatFeatureFlags want = VK_FORMAT_FEATURE_STORAGE_IMAGE_BIT | VK_FORMAT_FEATURE_BLIT_SRC_BIT;
    if ((fp10.optimalTilingFeatures & want) != want || VKA_ENV("DM_ZEROFG_RGBA8_OUT", 0)) out_fmt = VK_FORMAT_R8G8B8A8_UNORM;
    int made = 1;
    for (int i = 0; i < 2; i++) if (!(Z.in[i] = out_new(e, 8 + i, &Z.in_view[i]))) made = 0;
    for (int i = 0; i < VKA_FG_MAX; i++) if (!(Z.out[i] = out_new_fmt(e, 10 + i, out_fmt, &Z.out_view[i]))) made = 0;
    char err[160] = {0};
    uint64_t t0 = now_ns();
    if (made && vka_zfg_resize(e.width, e.height, VK_FORMAT_R8G8B8A8_UNORM, out_fmt, err, sizeof err)) {
        Z.ext = e; Z.out_fmt = out_fmt; Z.fresh = 1; ok = 1;
        VLOG("frame generation: ZeroFG for %ux%u, output VkFormat %d, made in %.1f ms", e.width, e.height, (int)out_fmt, (now_ns() - t0) / 1e6);
    } else {
        if (err[0]) VRED("frame generation: %s", err);
        zfg_free_images();
    }
    vka_gate_host_stall(0);
    return ok;
}

static vka_zfg_img_t zfg_img(vka_img *im, VkImageView view, VkFormat fmt, VkExtent2D e, uint64_t seq) {
    return (vka_zfg_img_t){im->img, view, VK_IMAGE_LAYOUT_GENERAL, fmt, e.width, e.height, im->usage, seq};
}

static int zfg_frame(uint64_t serial, const int *crop, double period, uint64_t fence, int format, double acq_s, double game_wait_s, int mult, int target,
                     vka_img **gen, double *hold, double *out_period, uint64_t *wait_ns) {
    if (!zfg_load()) { if (Z.state < 0) fg_unavailable_again(Z.why); vka_fps_fg(-1, 1); return 0; }
    int nxhost_fps_limit_get(void) __attribute__((weak)), nxhost_fps_decoupled(void) __attribute__((weak));
    { int lim = &nxhost_fps_limit_get ? nxhost_fps_limit_get() : 0; if (lim > 0 && period < 1.0 / lim) period = 1.0 / lim; }   // (as the Lossless Scaling path)
    double want = target > 0 ? 1.0 / target : period / (mult < 2 ? 2 : mult > 4 ? 4 : mult), tnow = mono_s();
    if (Z.out_period <= 0 || want < Z.out_period - 1e-4) { Z.out_period = want; Z.longer_since = 0; }
    else if (want > Z.out_period + 1e-4) { if (!Z.longer_since) Z.longer_since = tnow; else if (tnow - Z.longer_since >= 2.0) { Z.out_period = want; Z.longer_since = 0; } }
    else Z.longer_since = 0;
    *out_period = Z.out_period;
    vka_img *im = vka_tex_acquire(serial);
    if (!im) return 0;
    int cx = 0, cy = 0, cw = (int)im->w, ch = (int)im->h;
    if (crop && crop[2] > 0 && crop[3] > 0) { cx = crop[0]; cy = crop[1]; cw = crop[2]; ch = crop[3]; }
    if (im->rsc && crop && crop[2] > 0 && crop[3] > 0 && !vka_rs_rect(im, &cx, &cy, &cw, &ch)) { cx = cy = 0; cw = (int)im->w; ch = (int)im->h; }
    VkFormatProperties fp = {0}; vk.vkGetPhysicalDeviceFormatProperties(V.pd, im->f.vk, &fp);
    // (ZeroFG works on blocks: a picture under 64 x 64 is not generated for)
    if (!im->inited || im->aspect != VK_IMAGE_ASPECT_COLOR_BIT || im->f.kind || im->samples != 1 || !(fp.optimalTilingFeatures & VK_FORMAT_FEATURE_BLIT_SRC_BIT) || cw < 64 || ch < 64) {
        VRED_ONCE("frame generation: window texture serial %llu (format %#x, %dx%d) cannot be copied into ZeroFG's input: not generating", (unsigned long long)im->serial, im->d.format, cw, ch);
        vka_tex_drop(im); Z.warm_streak = 0; Z.seq = 0; atomic_store(&g_state, 2); vka_fps_fg(2, 1); return 0;
    }
    VkFormat wv = own_fmt(im, format);
    if (wv && (wv != VK_FORMAT_R8G8B8A8_UNORM || !(fp.optimalTilingFeatures & VK_FORMAT_FEATURE_TRANSFER_SRC_BIT) || !(im->usage & VK_IMAGE_USAGE_TRANSFER_SRC_BIT))) {
        VRED_ONCE("frame generation: window texture serial %llu (NVN format %#x, VkFormat %d) shares an image of VkFormat %d and cannot be copied into ZeroFG's input: not generating",
                  (unsigned long long)serial, format, wv, im->f.vk);
        vka_tex_drop(im); Z.warm_streak = 0; Z.seq = 0; atomic_store(&g_state, 2); vka_fps_fg(2, 1); return 0;
    }
    VkExtent2D e = {(uint32_t)cw, (uint32_t)ch};
    if (Z.in[0] && vka_fg_scale_crop(Z.ext.width, Z.ext.height, im->w, im->h, e.width, e.height, wv != VK_FORMAT_UNDEFINED)) e = Z.ext;   // (upstream PR #3559, as the chain)
    if (!Z.in[0] || Z.ext.width != e.width || Z.ext.height != e.height) {
        if (!zfg_rebuild(e)) { vka_tex_drop(im); zfg_unavailable("its images could not be made (see the [RED] lines)"); vka_fps_fg(-1, 1); return 0; }
    }
    Z.pacer.decoupled = &nxhost_fps_decoupled && nxhost_fps_decoupled();
    Z.pacer.min_base = (float)VKA_ENV("DM_LSFG_MIN_FPS", 30);
    uint64_t rns = VKA_ENV("DM_VK_FG_REFRESH_CAP", 1) ? vka_refresh_ns() : 0;
    uint64_t count = Z.count;
    vka_fg_pace_out po = vka_fg_pace_step_h(&Z.pacer, &Z.count, &Z.warm_streak, VKA_FG_MAX, mult, target, period, rns, mono_s(), Z.prev_ng, acq_s, game_wait_s,
                                            &Z.caphold, VKA_ENV("DM_LSFG_CAP_HOLD", 3000) / 1000.0);
    int capped = po.capped;
    size_t ng = Z.seq ? po.ng : 0;   // a previous picture is needed (the first frame, and after a resize, only fill the input)
    int dm_movie_playing(void);
    int movie = ng && VKA_ENV("DM_LSFG_MOVIE", 0) && dm_movie_playing();   // (as the Lossless Scaling path: DM_LSFG_MOVIE)
    if (movie) { ng = 0; Z.pacer.issued = 0; }

    unsigned k = Z.fi++ % NFG;
    if (!Z.fr[k].cb) {
        if (!Z.pool) { VkCommandPoolCreateInfo pi = {VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO, .flags = VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT, .queueFamilyIndex = V.qf}; vk.vkCreateCommandPool(V.dev, &pi, NULL, &Z.pool); }
        VkCommandBufferAllocateInfo ai = {VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO, .commandPool = Z.pool, .level = VK_COMMAND_BUFFER_LEVEL_PRIMARY, .commandBufferCount = 1};
        VkFenceCreateInfo fi = {VK_STRUCTURE_TYPE_FENCE_CREATE_INFO, .flags = VK_FENCE_CREATE_SIGNALED_BIT};
        vk.vkAllocateCommandBuffers(V.dev, &ai, &Z.fr[k].cb); vk.vkCreateFence(V.dev, &fi, NULL, &Z.fr[k].fence);
    }
    if (Z.fr[k].submitted) {
        VkResult w = (VkResult)vka_fg_wait_bounded(fence_step, vka_hung, &Z.fr[k].fence, VK_TIMEOUT);   // 3DECKER-NX: 100 ms steps until a GPU hang (upstream #3581)
        if (w != VK_SUCCESS) {
            if (w == VK_ERROR_DEVICE_LOST) vka_device_lost("vkWaitForFences on a frame generation submission");
            vka_tex_drop(im); Z.count = count; Z.warm_streak = 0; Z.pacer.issued = 0; Z.prev_ng = 0;
            return 0;
        }
    }
    if (Z.fr[k].held) { vka_tex_drop_recorded(Z.fr[k].held); Z.fr[k].held = NULL; }
    vk.vkResetFences(V.dev, 1, &Z.fr[k].fence);
    VkCommandBuffer cb = Z.fr[k].cb; vk.vkResetCommandBuffer(cb, 0);
    VkCommandBufferBeginInfo bi = {VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO, .flags = VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT};
    vk.vkBeginCommandBuffer(cb, &bi);
    if (Z.fresh) {   // the new images: UNDEFINED -> GENERAL, as everything below reads and writes them
        VkImageMemoryBarrier b[2 + VKA_FG_MAX]; uint32_t nb = 0;
        vka_img *all[2 + VKA_FG_MAX] = {Z.in[0], Z.in[1]};
        for (int i = 0; i < VKA_FG_MAX; i++) all[2 + i] = Z.out[i];
        for (int i = 0; i < 2 + VKA_FG_MAX; i++) if (all[i])
            b[nb++] = (VkImageMemoryBarrier){VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER, .srcAccessMask = 0, .dstAccessMask = VK_ACCESS_MEMORY_READ_BIT | VK_ACCESS_MEMORY_WRITE_BIT,
                .oldLayout = VK_IMAGE_LAYOUT_UNDEFINED, .newLayout = VK_IMAGE_LAYOUT_GENERAL, .srcQueueFamilyIndex = VK_QUEUE_FAMILY_IGNORED, .dstQueueFamilyIndex = VK_QUEUE_FAMILY_IGNORED,
                .image = all[i]->img, .subresourceRange = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, 1}};
        vk.vkCmdPipelineBarrier(cb, VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT, VK_PIPELINE_STAGE_ALL_COMMANDS_BIT, 0, 0, NULL, 0, NULL, nb, b);
        Z.fresh = 0;
    }
    vka_barrier(cb);   // the replay's writes to the window texture, and the presents still reading the outputs (earlier submissions)
    int cur = 1 - Z.cur, prev = Z.cur;   // this frame goes into the other input; the previous frame's stays where it is
    if (wv) {
        VkImageCopy c = {{VK_IMAGE_ASPECT_COLOR_BIT, 0, 0, 1}, {cx, cy, 0}, {VK_IMAGE_ASPECT_COLOR_BIT, 0, 0, 1}, {0, 0, 0}, {(uint32_t)cw, (uint32_t)ch, 1}};
        vk.vkCmdCopyImage(cb, im->img, VK_IMAGE_LAYOUT_GENERAL, Z.in[cur]->img, VK_IMAGE_LAYOUT_GENERAL, 1, &c);
    } else {
        VkImageBlit b = {{VK_IMAGE_ASPECT_COLOR_BIT, 0, 0, 1}, {{cx, cy, 0}, {cx + cw, cy + ch, 1}}, {VK_IMAGE_ASPECT_COLOR_BIT, 0, 0, 1}, {{0, 0, 0}, {(int32_t)e.width, (int32_t)e.height, 1}}};
        vk.vkCmdBlitImage(cb, im->img, VK_IMAGE_LAYOUT_GENERAL, Z.in[cur]->img, VK_IMAGE_LAYOUT_GENERAL, 1, &b, VK_FILTER_NEAREST);
    }
    vka_barrier(cb);   // the input for ZeroFG's passes
    uint64_t seq = Z.seq + 1;
    if (ng) {
        vka_zfg_img_t zp = zfg_img(Z.in[prev], Z.in_view[prev], VK_FORMAT_R8G8B8A8_UNORM, e, Z.seq), zc = zfg_img(Z.in[cur], Z.in_view[cur], VK_FORMAT_R8G8B8A8_UNORM, e, seq);
        size_t made = 0;
        for (size_t g = 0; g < ng; g++) {
            vka_zfg_img_t zo = zfg_img(Z.out[g], Z.out_view[g], Z.out_fmt, e, 0);
            // A context per frame slot and generated frame: slot k's fence was waited above, so its own contexts are free. ZeroFG 1.3 takes at most 8 contexts
            // (VKA_ZFG_CONTEXTS) and NFG slots x VKA_FG_MAX frames need 9 at x4: the one index past 8 wraps onto another slot's, whose submission is waited first
            uint32_t ci = (uint32_t)(k * VKA_FG_MAX + g), owner = (ci % VKA_ZFG_CONTEXTS) / VKA_FG_MAX;
            if (ci >= VKA_ZFG_CONTEXTS && owner != k && Z.fr[owner].submitted && vk.vkWaitForFences(V.dev, 1, &Z.fr[owner].fence, VK_TRUE, 2000000000ull) != VK_SUCCESS) break;
            if (!vka_zfg_interpolate(cb, ci % VKA_ZFG_CONTEXTS, &zp, &zc, (float)(g + 1) / (float)(ng + 1), &zo)) break;
            made++;
        }
        if (made < ng) { VRED_ONCE("frame generation: ZeroFG did not record a generated frame (%zu of %zu)", made, ng); ng = made; Z.pacer.issued = ng; }
    }
    vka_barrier(cb);   // the outputs for the presents after this
    vk.vkEndCommandBuffer(cb);
    VkPipelineStageFlags st = VK_PIPELINE_STAGE_ALL_COMMANDS_BIT;
    VkTimelineSemaphoreSubmitInfo ti = {VK_STRUCTURE_TYPE_TIMELINE_SEMAPHORE_SUBMIT_INFO, .waitSemaphoreValueCount = 1, .pWaitSemaphoreValues = &fence};
    VkSubmitInfo si = {VK_STRUCTURE_TYPE_SUBMIT_INFO, .pNext = &ti, .waitSemaphoreCount = fence ? 1 : 0, .pWaitSemaphores = &V.tl, .pWaitDstStageMask = &st,
                       .commandBufferCount = 1, .pCommandBuffers = &cb};
    // 3DECKER-NX (from upstream #3581): the game frame done on the GPU before the queue lock is taken, as the present's own pre-wait (vka_present.c present_one): on
    // Turnip/KGSL a submission that waits for a timeline value still pending can block inside vkQueueSubmit with the lock held. The time is the game's GPU wait for the
    // pacer (*wait_ns, present_main). DM_VK_PRESENT_PREWAIT=0 turns this off too
    if (fence && !vka_hung() && VKA_ENV("DM_VK_PRESENT_PREWAIT", -1) != 0 && fence <= __atomic_load_n(&V.tl_queued, __ATOMIC_ACQUIRE)) {
        uint64_t t0 = now_ns(); VkResult vka_tl_wait(VkSemaphore s, uint64_t v, uint64_t timeout_ns); vka_tl_wait(V.tl, fence, vka_hang_ns()); *wait_ns = now_ns() - t0;
    }
    // A hang declared during that wait: no submit that waits for a value never signalled while holding the lock. The frame is dropped as a failed submit is
    if (vka_hung()) { vka_tex_drop(im); Z.fr[k].submitted = 0; Z.count = count; Z.warm_streak = 0; Z.pacer.issued = 0; Z.prev_ng = 0; return 0; }
    pthread_mutex_lock(&V.qmu); VkResult r = vk.vkQueueSubmit(V.q, 1, &si, Z.fr[k].fence); pthread_mutex_unlock(&V.qmu);
    Z.fr[k].submitted = r == VK_SUCCESS;
    Z.fr[k].held = im; vka_tex_hold_recorded(im);
    if (r == VK_ERROR_DEVICE_LOST) { vka_device_lost("a frame generation submission"); return 0; }
    if (r) {
        static _Atomic int n; if (atomic_fetch_add(&n, 1) < 8) VRED("frame generation submission %d", r);
        vka_tex_drop_recorded(im); Z.fr[k].held = NULL;
        Z.count = count; Z.warm_streak = 0; Z.pacer.issued = 0; Z.prev_ng = 0;
        return 0;   // (the inputs and seq unchanged: the next frame pairs with the last picture that was copied)
    }
    Z.cur = cur; Z.seq = seq;
    for (size_t g = 0; g < ng; g++) gen[g] = Z.out[g];
    Z.prev_ng = ng;
    if (ng) *hold = po.hold;
    int st2 = ng ? 1 : 2;
    static int was_capped, was_mv;
    if (atomic_exchange(&g_state, st2) != st2 || (st2 == 2 && (capped != was_capped || movie != was_mv))) {
        char why[96]; snprintf(why, sizeof why, "on, the display runs at %.0f Hz: no refresh left for a generated frame", rns ? 1e9 / (double)rns : 0.0);
        reason("%s", st2 == 1 ? "generating (built-in, ZeroFG)" : movie ? "on, paused while a movie plays" : capped ? why : "on, waiting for a steady frame rate");
        static int logged; if (st2 == 1 && !logged) { logged = 1; VLOG("frame generation: ZeroFG, first %zu generated frame(s), game frame interval %.1f ms", ng, po.interval * 1e3); }
    }
    was_capped = st2 == 2 && capped; was_mv = st2 == 2 && movie;
    vka_fps_fg(st2, (int)ng + 1);
    return (int)ng;
}
#endif

// 3DECKER-NX: the engine for this frame: 1 Lossless Scaling, 2 ZeroFG. Automatic: Lossless Scaling with a Lossless.dll that loads (and a device it works on), else ZeroFG
static int engine_now(void) {
#ifdef NX_ZEROFG
    int e = atomic_load(&g_engine);
    if (e) return e;
    const char *dll = getenv("DM_LSFG_DLL");
    return dll && *dll && F.state >= 0 ? 1 : 2;
#else
    return 1;
#endif
}

// 3DECKER-NX: DM_LSFG_AUTO_BELOW=<fps> (live; default 0 = off; the launcher passes 50 under Battery saver and while AutoTune runs): while the game itself holds at least
// that many fps (its frames a second, counted here a second at a time: 3 seconds in a row at or above it), frame generation pauses: no generated frames, the chain
// released, nxhost_framegen_enabled 0 so the launcher's window takes the game's own rate (RunningDisplayMode: 60 Hz for a steady 60, DM_DISPLAY_SLOW); it resumes after
// 2 seconds in a row under 90 % of it (vka_pace.h vkpace_fgauto_step). A 30 fps game with a 50 never pauses. Lines "frame generation: paused, the game holds 60 ≥ 50
// (auto)" and "frame generation: resumed, the game at 41 < 45 (auto)". Not measured on a phone
static vkpace_fgauto g_fga; static double g_fga_t0; static int g_fga_n;
static void fg_auto_reset(void) { g_fga.paused = g_fga.run = g_fga.need = 0; g_fga_t0 = 0; g_fga_n = 0; atomic_store(&g_auto_paused, 0); }
static int fg_auto_pause(void) {
    int below = VKA_ENV("DM_LSFG_AUTO_BELOW", 0);
    if (below <= 0) { if (g_fga.paused) VLOG("frame generation: resumed (DM_LSFG_AUTO_BELOW=0)"); fg_auto_reset(); return 0; }
    double t = mono_s(); g_fga_n++;
    if (!g_fga_t0) { g_fga_t0 = t; return g_fga.paused; }
    if (t - g_fga_t0 >= 1.0) {
        double fps = g_fga_n / (t - g_fga_t0); int was = g_fga.paused;
        vkpace_fgauto_step(&g_fga, below, fps);
        g_fga_t0 = t; g_fga_n = 0;
        if (g_fga.paused && !was) VLOG("frame generation: paused, the game holds %.0f ≥ %d (auto)", fps, below);
        else if (!g_fga.paused && was) VLOG("frame generation: resumed, the game at %.0f < %.0f (auto)", fps, 0.9 * below);
        atomic_store(&g_auto_paused, g_fga.paused);
    }
    return g_fga.paused;
}

int vka_fg_frame(uint64_t serial, const int *crop, double period, uint64_t fence, int format,
                 double acq_s, double game_wait_s, vka_img **gen, double *hold, double *out_period, uint64_t *wait_ns) {   // PEANUTS(upstream-candidate)   // 3DECKER-NX: wait_ns (upstream #3581)
    settings_init();
    *hold = 0; *out_period = 0; *wait_ns = 0;
    if (vka_hung()) return 0;
    int on = atomic_load(&g_on) > 0, mult = atomic_load(&g_mult), target = atomic_load(&g_target), flow = atomic_load(&g_flow);
    if (!on) {
        atomic_store(&g_running, 0);   // 3DECKER-NX
        if (F.chain) { teardown(); VLOG("frame generation off"); }
#ifdef NX_ZEROFG
        if (Z.in[0] || Z.state > 0) { zfg_teardown(); VLOG("frame generation off (ZeroFG)"); }
#endif
        // 3DECKER-NX (as upstream #3591): off reads off, also after the chosen engine failed (the overlay said "no LSFG" and the panel the reason while it was off);
        // picked again, the engine says its failure again (fg_unavailable_again)
        if (atomic_exchange(&g_state, 0) != 0) reason("%s", "off");
        vka_fps_fg(0, 1);
        fg_auto_reset();
        return 0;
    }
    if (fg_auto_pause()) {   // 3DECKER-NX: DM_LSFG_AUTO_BELOW: the game holds the rate by itself, nothing generated (and no chain kept) until it falls under it
        atomic_store(&g_running, 0);
        if (F.chain) teardown();
#ifdef NX_ZEROFG
        if (Z.in[0] || Z.state > 0) zfg_teardown();
#endif
        if (atomic_exchange(&g_state, 2) != 2) reason("%s", "paused: the game holds the rate by itself (DM_LSFG_AUTO_BELOW)");
        vka_fps_fg(2, 1);
        return 0;
    }
#ifdef NX_ZEROFG
    if (engine_now() == 2) {   // 3DECKER-NX: the built-in engine
        if (F.chain) { teardown(); VLOG("frame generation: Lossless Scaling's chain released (ZeroFG)"); }
        int zr = zfg_frame(serial, crop, period, fence, format, acq_s, game_wait_s, mult, target, gen, hold, out_period, wait_ns);
        atomic_store(&g_running, Z.state > 0 ? 2 : 0);
        return zr;
    }
    if (Z.in[0] || Z.state > 0) { zfg_teardown(); VLOG("frame generation: ZeroFG released (Lossless Scaling)"); }
#endif
    if (!load()) { if (F.state < 0) fg_unavailable_again(F.why); atomic_store(&g_running, 0); vka_fps_fg(-1, 1); return 0; }
    atomic_store(&g_running, 1);   // 3DECKER-NX
    // The game's frame period is never shorter than the host's frame limit allows (hle_fpslock.c): a game that asks for interval 1 (16.7 ms) but is held to 30 fps has two
    // refreshes of a 60 Hz panel a frame, room for one generated frame, and its output rate is 60, not 120. Donkey Kong Bananza's presents ride the host's tick
    // (DM_PRESENT_INTERVAL=display, 8.3 ms at 120 Hz) whatever its limit
    int nxhost_fps_limit_get(void) __attribute__((weak)), nxhost_fps_decoupled(void) __attribute__((weak));
    { int lim = &nxhost_fps_limit_get ? nxhost_fps_limit_get() : 0; if (lim > 0 && period < 1.0 / lim) period = 1.0 / lim; }
    // The window's frame rate: a shorter output period at once, a longer one only after it held for 2 s. DKB switches its own present interval between 1 and 2 (60 and
    // 30 fps) many times a minute, and each switch would change the panel's mode (120 <-> 60 Hz); the generated frames are paced by hold, not by the panel's rate
    double want = target > 0 ? 1.0 / target : period / (mult < 2 ? 2 : mult > 4 ? 4 : mult), tnow = mono_s();
    if (F.out_period <= 0 || want < F.out_period - 1e-4) { F.out_period = want; F.longer_since = 0; }
    else if (want > F.out_period + 1e-4) { if (!F.longer_since) F.longer_since = tnow; else if (tnow - F.longer_since >= 2.0) { F.out_period = want; F.longer_since = 0; } }
    else F.longer_since = 0;
    *out_period = F.out_period;
    vka_img *im = vka_tex_acquire(serial);
    if (!im) return 0;
    int cx = 0, cy = 0, cw = (int)im->w, ch = (int)im->h;
    if (crop && crop[2] > 0 && crop[3] > 0) { cx = crop[0]; cy = crop[1]; cw = crop[2]; ch = crop[3]; }
    if (im->rsc && crop && crop[2] > 0 && crop[3] > 0 && !vka_rs_rect(im, &cx, &cy, &cw, &ch)) { cx = cy = 0; cw = (int)im->w; ch = (int)im->h; }   // PEANUTS: DM_RES_SCALE: the crop in a scaled window texture's pixels (the chain is then made at that size, as the present reads it)
    VkFormatProperties fp = {0}; vk.vkGetPhysicalDeviceFormatProperties(V.pd, im->f.vk, &fp);
    if (!im->inited || im->aspect != VK_IMAGE_ASPECT_COLOR_BIT || im->f.kind || im->samples != 1 || !(fp.optimalTilingFeatures & VK_FORMAT_FEATURE_BLIT_SRC_BIT) || cw <= 0 || ch <= 0) {
        VRED_ONCE("frame generation: window texture serial %llu (format %#x) cannot be copied into the chain: not generating", (unsigned long long)im->serial, im->d.format);
        vka_tex_drop(im); F.warm_streak = 0; atomic_store(&g_state, 2); vka_fps_fg(2, 1); return 0;
    }
    // A window texture over an image of another format: copied bit for bit (both 32-bit formats, one sample) into the RGBA8 input (lsfg_chain.c LSFG_FORMAT), so the chain reads it in its own format.
    // Any other format has no such copy into the input: no frame generated
    VkFormat wv = own_fmt(im, format);
    if (wv && (wv != VK_FORMAT_R8G8B8A8_UNORM || !(fp.optimalTilingFeatures & VK_FORMAT_FEATURE_TRANSFER_SRC_BIT) || !(im->usage & VK_IMAGE_USAGE_TRANSFER_SRC_BIT))) {
        VRED_ONCE("frame generation: window texture serial %llu (NVN format %#x, VkFormat %d) shares an image of VkFormat %d (owner serial %llu) and cannot be copied into the chain in its own format: not generating",
                  (unsigned long long)serial, format, wv, im->f.vk, (unsigned long long)im->serial);
        vka_tex_drop(im); F.warm_streak = 0; atomic_store(&g_state, 2); vka_fps_fg(2, 1); return 0;
    }
    if (wv) { static int told; if (!told++) VLOG("frame generation: window texture serial %llu (NVN format %#x, VkFormat %d) shares an image of VkFormat %d (owner serial %llu): copied in its own format",
                                                (unsigned long long)serial, format, wv, im->f.vk, (unsigned long long)im->serial); }
    VkExtent2D e = {(uint32_t)cw, (uint32_t)ch};
    // PEANUTS: the automatic flow (DM_LSFG_AUTOFLOW=<% of the game's frame interval>, live, default 25; 0 = off): the setting's flow is the most it uses; each step makes
    // the chain again, its pipelines from the cache (vka_fg_pace.h vka_fg_autoflow_step)
    { double age = 1e9, ms = F.chain ? lsfg_watch_ms(F.watch, F.flow, &age) : 0; int from = 0, budget = VKA_ENV("DM_LSFG_AUTOFLOW", 25);
      flow = vka_fg_autoflow_step(&F.af, flow, budget, ms, age, F.pacer.smoothed_interval, mono_s(), &from);
      if (from) VLOG("frame generation: flow %d%% -> %d%% (automatic: GPU %.2f ms a game frame, %.0f%% of the %.1f ms game frame interval, DM_LSFG_AUTOFLOW=%d%%; the setting is %d%%)",
                     from, flow, ms, ms / (F.pacer.smoothed_interval * 1e3) * 100.0, F.pacer.smoothed_interval * 1e3, budget, F.af.user); }
    // From upstream PR #3559: a dynamic-resolution crop of the same aspect is blitted into the whole window-sized input, so the chain (and the previous input) is kept
    if (F.chain && F.flow == flow && vka_fg_scale_crop(F.ext.width, F.ext.height, im->w, im->h, e.width, e.height, wv != VK_FORMAT_UNDEFINED)) e = F.ext;
    if (!F.chain || F.ext.width != e.width || F.ext.height != e.height || F.flow != flow) {
        if (!rebuild(e, flow)) { vka_tex_drop(im); unavailable("%s", "the frame generation chain could not be made (see the [RED] lines)"); vka_fps_fg(-1, 1); return 0; }
    }
    F.pacer.decoupled = &nxhost_fps_decoupled && nxhost_fps_decoupled();   // the game's speed follows its measured rate (hle_fpslock.c sead_rate), not only held by the limiter
    F.pacer.min_base = (float)VKA_ENV("DM_LSFG_MIN_FPS", 30);   // its floor (live)
    // DM_VK_FG_REFRESH_CAP=0: no cap (a driver whose display timing reports a refresh the panel does not run at)
    uint64_t rns = VKA_ENV("DM_VK_FG_REFRESH_CAP", 1) ? vka_refresh_ns() : 0;
    uint64_t count = F.count;
    // PEANUTS(upstream-candidate): break FIFO/display_timing slowdown feedback loop in vka_fg_pace_step
    vka_fg_pace_out po = vka_fg_pace_step_h(&F.pacer, &F.count, &F.warm_streak, LSFG_MAX_GENERATIONS, mult, target, period, rns, mono_s(), F.prev_ng, acq_s, game_wait_s,
                                            &F.caphold, VKA_ENV("DM_LSFG_CAP_HOLD", 3000) / 1000.0);   // PEANUTS: the refresh cap's verdict held
    int warm = po.warm, capped = po.capped;
    size_t ng = po.ng;
    // PEANUTS: the still picture (DM_LSFG_STILL=0: off, live): after three identical game frames (lsfg_watch's probe), nothing is generated until one differs
    int still = ng && lsfg_watch_still(F.watch) >= 2 && VKA_ENV("DM_LSFG_STILL", 1);
    if (still) { ng = 0; F.pacer.issued = 0; }
    // PEANUTS: pause during movies (DM_LSFG_MOVIE=1, the player's choice; off by default, live): a player that takes one picture per game frame (Super Mario RPG's
    // theater scenes) slows with the game, and frame generation's GPU work held the game at 38-41 fps there, so the picture fell seconds behind the sound
    int dm_movie_playing(void);   // hle_movie.c (vka_tex.c has the weak fallback)
    int movie_on = VKA_ENV("DM_LSFG_MOVIE", 0) && dm_movie_playing(), movie = ng && movie_on;   // logged on movie_on: ng is 0 on some frames of its own
    if (movie) { ng = 0; F.pacer.issued = 0; still = 0; }
    { static int was_movie; if (movie_on != was_movie) { was_movie = movie_on; VLOG("frame generation: %s (DM_LSFG_MOVIE)", movie_on ? "paused while a movie plays" : "resumed after the movie"); } }
    { static int was_thr, nthr;
      if (po.throttled && (!was_thr || nthr < 4) && nthr < 16) {
          nthr++;
          VLOG("frame generation: display backpressure detected (acq %.1f ms, game wait %.1f ms, smoothed %.1f ms -> %.1f ms, period %.1f ms)",
               acq_s * 1e3, game_wait_s * 1e3, F.pacer.smoothed_interval * 1e3, po.interval * 1e3, period * 1e3);
      }
      was_thr = po.throttled; }

    unsigned k = F.fi++ % NFG;
    if (!F.fr[k].cb) {
        if (!F.pool) { VkCommandPoolCreateInfo pi = {VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO, .flags = VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT, .queueFamilyIndex = V.qf}; vk.vkCreateCommandPool(V.dev, &pi, NULL, &F.pool); }
        VkCommandBufferAllocateInfo ai = {VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO, .commandPool = F.pool, .level = VK_COMMAND_BUFFER_LEVEL_PRIMARY, .commandBufferCount = 1};
        VkFenceCreateInfo fi = {VK_STRUCTURE_TYPE_FENCE_CREATE_INFO, .flags = VK_FENCE_CREATE_SIGNALED_BIT};
        vk.vkAllocateCommandBuffers(V.dev, &ai, &F.fr[k].cb); vk.vkCreateFence(V.dev, &fi, NULL, &F.fr[k].fence);
    }
    if (F.fr[k].submitted) {
        VkResult wait = (VkResult)vka_fg_wait_bounded(fence_step, vka_hung, &F.fr[k].fence, VK_TIMEOUT);   // 3DECKER-NX: 100 ms steps until a GPU hang (upstream #3581)
        if (wait != VK_SUCCESS) {
            if (wait == VK_ERROR_DEVICE_LOST) vka_device_lost("vkWaitForFences on a frame generation submission");
            // The old input can still be in use. Skip the new one and leave the fence and command buffer for a later wait.
            vka_tex_drop(im); F.count = count; F.warm_streak = 0; F.pacer.issued = 0; F.prev_ng = 0;
            return 0;
        }
        lsfg_watch_take(F.watch, (int)k);   // PEANUTS: its GPU time and probe
    }
    if (F.fr[k].held) { vka_tex_drop_recorded(F.fr[k].held); F.fr[k].held = NULL; }
    vk.vkResetFences(V.dev, 1, &F.fr[k].fence);
    VkCommandBuffer cb = F.fr[k].cb; vk.vkResetCommandBuffer(cb, 0);
    VkCommandBufferBeginInfo bi = {VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO, .flags = VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT};
    vk.vkBeginCommandBuffer(cb, &bi);
    vka_barrier(cb);   // the replay's writes to the window texture, and the presents still reading the outputs (earlier submissions)
    lsfg_watch_begin(F.watch, cb, (int)k);   // PEANUTS
    if (wv) {   // the same rectangle as the blit (1:1, no flip), without the read in the image's format
        VkImageCopy c = {{VK_IMAGE_ASPECT_COLOR_BIT, 0, 0, 1}, {cx, cy, 0}, {VK_IMAGE_ASPECT_COLOR_BIT, 0, 0, 1}, {0, 0, 0}, {(uint32_t)cw, (uint32_t)ch, 1}};
        vk.vkCmdCopyImage(cb, im->img, VK_IMAGE_LAYOUT_GENERAL, lsfg_chain_input(F.chain, count), VK_IMAGE_LAYOUT_GENERAL, 1, &c);
    } else {
        VkImageBlit b = {{VK_IMAGE_ASPECT_COLOR_BIT, 0, 0, 1}, {{cx, cy, 0}, {cx + cw, cy + ch, 1}}, {VK_IMAGE_ASPECT_COLOR_BIT, 0, 0, 1}, {{0, 0, 0}, {(int32_t)e.width, (int32_t)e.height, 1}}};   // (#3559: e may be larger than the crop)
        vk.vkCmdBlitImage(cb, im->img, VK_IMAGE_LAYOUT_GENERAL, lsfg_chain_input(F.chain, count), VK_IMAGE_LAYOUT_GENERAL, 1, &b, VK_FILTER_NEAREST);
    }
    if (warm) lsfg_chain_shared(F.chain, cb, count);
    for (size_t g = 0; g < ng; g++) lsfg_chain_generate(F.chain, cb, count, ng, g);
    lsfg_watch_end(F.watch, cb, (int)k, warm, ng, F.flow);   // PEANUTS: GPU time, and the probe of the frame the shared passes took
    vka_barrier(cb);   // the outputs for the presents after this
    vk.vkEndCommandBuffer(cb);
    VkPipelineStageFlags st = VK_PIPELINE_STAGE_ALL_COMMANDS_BIT;
    VkTimelineSemaphoreSubmitInfo ti = {VK_STRUCTURE_TYPE_TIMELINE_SEMAPHORE_SUBMIT_INFO, .waitSemaphoreValueCount = 1, .pWaitSemaphoreValues = &fence};
    VkSubmitInfo si = {VK_STRUCTURE_TYPE_SUBMIT_INFO, .pNext = &ti, .waitSemaphoreCount = fence ? 1 : 0, .pWaitSemaphores = &V.tl, .pWaitDstStageMask = &st,
                       .commandBufferCount = 1, .pCommandBuffers = &cb};
    // 3DECKER-NX (from upstream #3581): the game frame done on the GPU before the queue lock is taken, as the present's own pre-wait (vka_present.c present_one): on
    // Turnip/KGSL a submission that waits for a timeline value still pending can block inside vkQueueSubmit with the lock held. The time is the game's GPU wait for the
    // pacer (*wait_ns, present_main). DM_VK_PRESENT_PREWAIT=0 turns this off too
    if (fence && !vka_hung() && VKA_ENV("DM_VK_PRESENT_PREWAIT", -1) != 0 && fence <= __atomic_load_n(&V.tl_queued, __ATOMIC_ACQUIRE)) {
        uint64_t t0 = now_ns(); VkResult vka_tl_wait(VkSemaphore s, uint64_t v, uint64_t timeout_ns); vka_tl_wait(V.tl, fence, vka_hang_ns()); *wait_ns = now_ns() - t0;
    }
    // A hang declared during that wait: no submit that waits for a value never signalled while holding the lock. The frame is dropped as a failed submit is
    if (vka_hung()) { vka_tex_drop(im); F.fr[k].submitted = 0; F.count = count; F.warm_streak = 0; F.pacer.issued = 0; F.prev_ng = 0; return 0; }
    pthread_mutex_lock(&V.qmu); VkResult r = vk.vkQueueSubmit(V.q, 1, &si, F.fr[k].fence); pthread_mutex_unlock(&V.qmu);
    F.fr[k].submitted = r == VK_SUCCESS;   // teardown can release the held image without changing the fence
    F.fr[k].held = im; vka_tex_hold_recorded(im);   // the window texture stays alive until this submission is done
    if (r == VK_ERROR_DEVICE_LOST) { vka_device_lost("a frame generation submission"); return 0; }
    if (r) {
        static _Atomic int n; if (atomic_fetch_add(&n, 1) < 8) VRED("frame generation submission %d", r);
        // No work will signal the reset fence or fill this input. Leave the slot idle and retry the same input index on the next game frame.
        vka_tex_drop_recorded(im); F.fr[k].held = NULL;
        F.count = count; F.warm_streak = 0; F.pacer.issued = 0; ng = 0;
    }
    { static int last, left; int d = VKA_ENV("DM_LSFG_DUMP", 0);   // (see fg_dump)
      if (d != last) { last = d; left = d > 0 ? d : 0; }
      if (left > 0 && ng) { left--; fg_dump(k, count, ng); } }
    for (size_t g = 0; g < ng; g++) gen[g] = F.out[g];
    F.prev_ng = ng;   // PEANUTS(upstream-candidate)
    double interval = po.interval;
    if (ng) *hold = po.hold;
    int st2 = ng ? 1 : 2;
    static int was_capped, was_still, was_mv;
    if (atomic_exchange(&g_state, st2) != st2 || (st2 == 2 && (capped != was_capped || still != was_still || movie != was_mv))) {
        char why[96]; snprintf(why, sizeof why, "on, the display runs at %.0f Hz: no refresh left for a generated frame", rns ? 1e9 / (double)rns : 0.0);
        reason("%s", st2 == 1 ? "generating" : movie ? "on, paused while a movie plays" : still ? "on, the picture is still: nothing to generate" : capped ? why : "on, waiting for a steady frame rate");
        { static double last; double tn = mono_s(); if (st2 == 2 && still && tn - last >= 10.0) { last = tn; VLOG("frame generation: the picture is still: not generating until it changes (at most a line in 10 s)"); } }
        static int ncap; if (st2 == 2 && capped && ncap++ < 4) VLOG("frame generation: not generating, %s (game frame period %.1f ms, measured %.1f ms)", why + 4, period * 1e3, F.pacer.smoothed_interval * 1e3);
        static int logged; if (st2 == 1 && !logged) { logged = 1; VLOG("frame generation: first %zu generated frame(s), game frame interval %.1f ms", ng, interval * 1e3); }
    }
    was_capped = st2 == 2 && capped; was_still = st2 == 2 && still; was_mv = st2 == 2 && movie;
    vka_fps_fg(st2, (int)ng + 1);
    return (int)ng;
}
#endif
#endif
