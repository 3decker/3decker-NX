// SPDX-FileCopyrightText: Copyright 2026 Eden Emulator Project
// SPDX-License-Identifier: GPL-3.0-or-later

// SPDX-FileCopyrightText: Copyright 2025 lsfg-vk
// SPDX-License-Identifier: GPL-3.0-or-later

// Lossless Scaling frame generation (LSFG) for the Vulkan replay, ported to C for Banana Native from Eden (src/video_core/frame_gen, src/video_core/renderer_vulkan/present/
// frame_gen*, lsfg_*), which builds on lsfg-vk. This folder is GPL-3.0-or-later (LICENSE.md here); an APK built with it (NX_LSFG, the default) is GPL-3.0-or-later as a whole.
// The shaders come from the user's own Lossless.dll at run time: never bundled.
#pragma once
#include <stddef.h>
#include <stdint.h>

// ---------- The DLL (lsfg_dll.c) ----------
enum { LSFG_OK, LSFG_NOT_INSTALLED, LSFG_UNREADABLE, LSFG_NOT_PE, LSFG_MISSING_SHADERS, LSFG_TRANSLATION_FAILED };
enum { LSFG_SH_MIPMAPS = 255, LSFG_SH_GENERATE = 256, LSFG_NATIVE_FP16_OFFSET = 49, LSFG_NMODULES = 25 };
// The performance shader set (the only one Eden uses): alpha 290..293, beta 298..302, gamma 280, 282..285, delta 280, 286..289, 281, 294..297
typedef struct { uint32_t id, nwords; uint32_t *words; } lsfg_module;
typedef struct { int n; lsfg_module m[LSFG_NMODULES]; } lsfg_modules;
int lsfg_dll_load(const char *path, lsfg_modules *out);   // LSFG_OK: out holds the 25 modules, bindings renumbered (lsfg_modules_free)
int lsfg_dll_validate(const char *path);
void lsfg_modules_free(lsfg_modules *m);
const lsfg_module *lsfg_module_get(const lsfg_modules *m, uint32_t id);
const char *lsfg_status_name(int status);

// ---------- What the modules ask of the device (lsfg_dll.c; the Legacy flavor's check, vka_framegen.c) ----------
// 3DECKER-NX: the Legacy APK runs on Vulkan 1.1 / 1.2 drivers, where LSFG was never tried: before the chain is made, every module's SPIR-V version and OpCapability
// declarations are held against what the device has turned on. Plain C, no Vulkan (dm/tools/tests/test_lsfg_legacy_needs.py runs it on a host)
typedef struct {
    uint32_t spirv_max;      // the highest SPIR-V version the device takes: 0x10300 on Vulkan 1.1, 0x10500 on 1.2, 0x10600 on 1.3 and up
    int fp16, int16, int8, fp64, int64;                     // shaderFloat16, shaderInt16, shaderInt8, shaderFloat64, shaderInt64 (on in the device)
    int ext_formats, write_no_fmt, read_no_fmt;             // shaderStorageImageExtendedFormats, ...WriteWithoutFormat, ...ReadWithoutFormat
    int sb16, ubo16, pc16, io16, sb8, ubo8, pc8;            // 16-bit and 8-bit storage features
    uint32_t subgroup_ops;   // VkSubgroupFeatureFlags in the compute stage (0: none)
} lsfg_devcaps;
// The highest SPIR-V version of the modules, and up to max distinct capabilities they declare (*ncaps, sorted). 0: a module is not SPIR-V
int lsfg_modules_scan(const lsfg_modules *m, uint32_t *version, uint32_t *caps, int max, int *ncaps);
// 0: the device has everything the modules ask for (a capability this check does not know is written to unknown, when given, and not held against the device);
// else 1 with why (n bytes) naming the first thing missing, e.g. "SPIR-V 1.5 (the device takes up to 1.3)" or "shaderFloat16 (SPIR-V capability Float16)"
int lsfg_modules_need(const lsfg_modules *m, const lsfg_devcaps *d, char *why, size_t n, char *unknown, size_t un);

// ---------- The pacer (lsfg_pacer.c): how many frames to generate for the next game frame ----------
typedef struct {
    double last_frame, stable_until, probe_until, next_probe, deficit_since;   // seconds (CLOCK_MONOTONIC); 0 = unset
    float smoothed_interval, output_credit, probe_base_rate, unloaded_base_rate;
    size_t issued, probe_previous_limit, limit; uint32_t probe_failures, burst_streak;   // PEANUTS(upstream-candidate): sustained rate recovery across burst filter
    double below_since;   // decoupled: since when the base has been under min_base while generating (0 = not)
    float min_base;   // set by the caller with decoupled: the floor (DM_LSFG_MIN_FPS, default 30; 0 = none)
    int decoupled;   // set by the caller: the game's speed follows its measured rate (the host's frame limiter), so a slower base does not slow the game down
} lsfg_pacer;
typedef struct { size_t generations; int warm; } lsfg_plan;
// multiplier 2..4 (images per game frame with target_rate 0), target_rate 0 or the output rate to hold (the multiplier then follows it)
lsfg_plan lsfg_pacer_plan(lsfg_pacer *p, size_t capacity, int multiplier, int target_rate, double now);
// PEANUTS(upstream-candidate): sample_interval > 0 overrides a longer wall-clock interval for smoothed_interval when display/FIFO backpressure throttled arrival
lsfg_plan lsfg_pacer_plan_paced(lsfg_pacer *p, size_t capacity, int multiplier, int target_rate, double now, float sample_interval);
void lsfg_pacer_reset(lsfg_pacer *p);

// ---------- The chain (lsfg_chain.c), Vulkan; needs vka.h (vka_fns) ----------
#ifdef VK_VERSION_1_0
#include <pthread.h>
enum { LSFG_MAX_GENERATIONS = 3, LSFG_GENERATION_SLOTS = LSFG_MAX_GENERATIONS * (LSFG_MAX_GENERATIONS + 1) / 2 };
typedef struct lsfg_chain lsfg_chain;
// The device a chain is made on: the replay's (vka_framegen.c) or a guest Vulkan game's own (vka_guest_fg.c). fn holds the device-level entry points the chain calls
// (vkGetDeviceProcAddr among them); mem_type picks a memory type of bits with want (UINT32_MAX: none); queue_idle waits until q has run everything submitted (0: it did not)
typedef struct lsfg_dev {
    VkDevice dev; VkQueue q; uint32_t qf; pthread_mutex_t *qmu; VkDeviceSize ub_align;
    const vka_fns *fn;
    uint32_t (*mem_type)(const struct lsfg_dev *d, uint32_t bits, VkMemoryPropertyFlags want);
    int (*queue_idle)(const struct lsfg_dev *d);
    void *user;
} lsfg_dev;
// The chain for frames of extent ext (RGBA8 UNORM inputs) on device d (which must outlive the chain); flow_scale 0.25..1 is the optical flow's resolution. outs[g] are the
// images generation g writes (storage, RGBA8)
lsfg_chain *lsfg_chain_new(const lsfg_dev *d, const lsfg_modules *mods, VkExtent2D ext, float flow_scale, VkImage outs[LSFG_MAX_GENERATIONS], VkImageView out_views[LSFG_MAX_GENERATIONS]);
void lsfg_chain_free(lsfg_chain *c);   // the GPU must be done with it
VkImage lsfg_chain_input(lsfg_chain *c, uint64_t count);   // the image game frame count is copied into (GENERAL layout)
void lsfg_chain_shared(lsfg_chain *c, VkCommandBuffer cb, uint64_t count);                            // after the copy: mipmaps, alpha, beta of frame count
void lsfg_chain_generate(lsfg_chain *c, VkCommandBuffer cb, uint64_t count, size_t ngen, size_t gen);  // generation gen of ngen between frames count - 1 and count, into outs[gen]
// Diagnostics (DM_LSFG_DUMP, vka_framegen.c): the chain's images worth looking at, in GENERAL layout: the inputs, the flow input, the motion fields. The count returned
typedef struct { VkImage img; VkExtent2D ext; VkFormat fmt; const char *name; } lsfg_dbg_img;
int lsfg_chain_debug_images(lsfg_chain *c, lsfg_dbg_img *out, int max);

// PEANUTS: what a frame generation submission measured, for both callers (after Banana Native 0.3.54's vka_framegen.c, GPU time and the still-picture check). One per
// chain, slots submissions in turn. lsfg_watch_begin and lsfg_watch_end bracket a submission's commands in slot (begin after its first barrier; end with probe set when
// the shared passes ran, behind a barrier after them); lsfg_watch_take once the slot's fence is signalled, in the order of the submissions (each slot is taken before
// it is used again). ts_period_ns <= 0: no GPU time
typedef struct lsfg_watch lsfg_watch;
lsfg_watch *lsfg_watch_new(const lsfg_dev *d, lsfg_chain *c, int slots, double ts_period_ns);
void lsfg_watch_free(lsfg_watch *w);   // the GPU must be done with it
void lsfg_watch_begin(lsfg_watch *w, VkCommandBuffer cb, int slot);
void lsfg_watch_end(lsfg_watch *w, VkCommandBuffer cb, int slot, int probe, size_t ng, int flow);
void lsfg_watch_take(lsfg_watch *w, int slot);
// The average GPU time (ms) of the submissions that generated at flow (0: none yet), and how long ago the last was taken (s); identical probes in a row
double lsfg_watch_ms(const lsfg_watch *w, int flow, double *age_s);
void lsfg_watch_forget_ms(lsfg_watch *w);
uint32_t lsfg_watch_still(const lsfg_watch *w);
#endif
