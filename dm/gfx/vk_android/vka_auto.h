// Automatic defaults by driver: the DM_VK_* switches whose unset value depends on what the driver reports (driverID, its version, features), never on its name.
// Each call site keeps its own default expression (VKA_ENV(..., V.driver_id == ...)); this table restates those that differ from the general default, so that
// vka_dev.c can print one line per switch that Auto set at device creation:
//   [auto] KEY=value because driver_id=<n> (<driver name as reported>)[, <what else it keys on>]
// The switch is left out when it is set (env.txt, the launcher's Advanced page, Extra environment). A digest or an issue log then shows which defaults this driver took.
// dm/tools/tests/test_auto_defaults.py checks that every VKA_ENV / getenv default in dm/gfx/vk_android that reads driver_id or qcom_old has a rule here and that its
// peanuts-docs/reference/advanced_settings.tsv row says so in its `default` text. android/README.md "Custom GPU drivers" (Per-driver defaults) lists them.
// Header only, no Vulkan headers: dm/host/tests/t_android_auto.c tests it.
#ifndef VKA_AUTO_H
#define VKA_AUTO_H
#include <stdio.h>
#include <string.h>
#include "vka_psogate.h"

enum { VKA_DRV_QCOM = 8, VKA_DRV_TURNIP = 18, VKA_DRV_RADV = 3, VKA_DRV_SAMSUNG = 21 };   // VK_DRIVER_ID_QUALCOMM_PROPRIETARY, VK_DRIVER_ID_MESA_TURNIP, VK_DRIVER_ID_MESA_RADV, VK_DRIVER_ID_SAMSUNG_PROPRIETARY (vka_dev.c checks them against the Vulkan header)

// PEANUTS begin: Qualcomm's own driver before 512.800 (V.qcom_old), from what the driver reports, never its name: driverID 8 and a driverVersion of 512.x with x below
// 800. Qualcomm packs the version as major << 22 | minor << 12 | patch (0x802a4000 = 512.676.0 on the AYN Thor's Adreno 740, 0x802fa029 = 512.762.41 on a
// Snapdragon 8 Gen 3); another major (a later branch) or another driver ID never counts. vka_dev.c sets V.qcom_old from it; t_android_auto tests it
static inline int vka_qcom_old(int driver_id, unsigned driver_version) {
    return driver_id == VKA_DRV_QCOM && (driver_version >> 22) == 512 && (driver_version >> 12 & 0x3ff) < 800;
}
// Turnip on an Adreno 735 or 750 reads wrong 16x4 blocks from an R8G8B8A8_UINT image it made with UBWC (Trails in the Sky 1st Chapter's G-buffer: white blocks on the
// ground, measured on the 750; players report the same on the 735). device is VkPhysicalDeviceProperties.deviceName. The images are made without it: vka_tex.c img_create_
static inline int vka_rgba8ui_ubwc_bad(int driver_id, const char *device) {
    return driver_id == VKA_DRV_TURNIP && (strstr(device, "Adreno (TM) 735") || strstr(device, "Adreno (TM) 750"));
}
// The same version as Qualcomm writes it (512.676.53), for the log
static inline void vka_qcom_version(unsigned driver_version, char *b, size_t n) {
    snprintf(b, n, "%u.%u.%u", driver_version >> 22, driver_version >> 12 & 0x3ff, driver_version & 0xfff);
}
// PEANUTS end

// Swap2 721e0c3c (seedds, GPL-3.0): Qualcomm's own driver before 512.891 writes nothing for a vkCmdFillBuffer below 64 KiB whose offset in its buffer is a multiple of 64 KiB
// other than 0 (measured there on 512.800.75, an Adreno 830; 512.891.14 and .17 write them all). vka_dev.c fill_install writes those with vkCmdUpdateBuffer
static inline int vka_qcom_fill_lost(int driver_id, unsigned driver_version) { return driver_id == VKA_DRV_QCOM && driver_version < (512u << 22 | 891u << 12); }
typedef struct {
    int driver_id;          // VkPhysicalDeviceDriverProperties.driverID
    int qcom_old;           // Qualcomm's own driver before 512.800 (V.qcom_old)
    int qcom_fill_lost;     // Qualcomm's own driver before 512.891 (vka_qcom_fill_lost)
    int rgba8ui_ubwc_bad;   // vka_rgba8ui_ubwc_bad: Turnip on an Adreno 735 or 750
    int mesh_ext;           // the device lists VK_EXT_mesh_shader
    int memu;               // NVN2 mesh draws through compute (V.memu)
    int vin_dyn_ext;        // the device has vertex input dynamic state (before DM_VK_VIN_DYN)
    int prof_one_lane;      // the profile's subgroup_one_lane keys (DM_GAME_NSUBGROUP_ONE_LANE)
    int prof_prepass_cut;   // the profile's mesh_prepass_cut rows (DM_GAME_NMESH_PREPASS_CUT)
    int prof_push_desc_off; // the profile's push_desc_qcom_old off (DM_GAME_PUSH_DESC_QCOM_OLD_OFF); PEANUTS
    int a8xx;               // the GPU is an Adreno 8xx (deviceID); 3DECKER-NX
} vka_auto_in;

typedef struct { const char *key, *why; char val[8]; } vka_auto_rule;   // why: NULL or what else the rule keys on, besides the driver ID

// The rules that hold for in, in a fixed order; returns how many (at most max)
static inline int vka_auto_rules(const vka_auto_in *in, vka_auto_rule *o, int max) {
    int n = 0, q = in->driver_id == VKA_DRV_QCOM, t = in->driver_id == VKA_DRV_TURNIP, xc = in->driver_id == VKA_DRV_RADV || in->driver_id == VKA_DRV_SAMSUNG;   // xc: the drivers of an Xclipse GPU
#define VKA_AUTO_ADD(c, k, v, w) do { if ((c) && n < max) { o[n].key = (k); o[n].why = (w); snprintf(o[n].val, sizeof o[n].val, "%d", (int)(v)); n++; } } while (0)
    VKA_AUTO_ADD(q && in->mesh_ext, "DM_VK_MESH", 0, "mesh draws through compute");                          // vka_dev.c mesh_qcom
    VKA_AUTO_ADD(in->qcom_old && in->vin_dyn_ext, "DM_VK_VIN_DYN", 0, "driver version before 512.800");     // vka_dev.c
    VKA_AUTO_ADD(in->qcom_old, "DM_VK_PREWARM", 0, "driver version before 512.800");                         // vka_pso.c prewarm
    VKA_AUTO_ADD(q && in->qcom_fill_lost, "DM_VK_FILL_UPDATE", 1, "driver version before 512.891");          // vka_dev.c fill_install
    VKA_AUTO_ADD(in->qcom_old, "DM_VK_DYN_FILTER", 0, "driver version before 512.800");                      // vka_draw.c; PEANUTS(upstream-candidate)
    VKA_AUTO_ADD(in->qcom_old, "DM_VK_DEPTH_ONLY_BLEND", 1, "driver version before 512.800");                // vka_pso.c pstate_fill, vka_zonly.h (PEANUTS)
    VKA_AUTO_ADD(in->qcom_old, "DM_VK_DESC_LOCK", 1, "driver version before 512.800");                       // vka_dev.c desc_lock_install (PEANUTS)
    VKA_AUTO_ADD(t, "DM_VK_PSO_SLOTS", vkpg_cap_default(1), NULL);                                           // vka_pso.c gate_cap
    VKA_AUTO_ADD(t, "DM_VK_PRESENT_GATE_WAIT", 30, NULL);                                                    // vka_present.c
    VKA_AUTO_ADD(t, "DM_VK_ZSHARE_MAX_MB", 0, NULL);                                                         // vka_tex.c, vka_zshare.h vkz_max
    VKA_AUTO_ADD(t, "DM_VK_FSR3_WAVE", 1, NULL);                                                             // vka_fsr3.c
    VKA_AUTO_ADD(t, "DM_VK_SUBGROUP_GS", 0, NULL);                                                           // vka_shader.c sg_plan
    VKA_AUTO_ADD(t, "DM_VK_SHUFFLE_LDS", 1, NULL);                                                           // vka_shader.c shuffle_plan
    VKA_AUTO_ADD(t, "DM_VK_QUAD_SHFL", 1, NULL);                                                             // vka_shader.c quad shuffles (PEANUTS)
    VKA_AUTO_ADD(t, "DM_VK_CS_WARM", 1, NULL);                                                               // vka_pso.c cw_start (PEANUTS)
    VKA_AUTO_ADD(t, "DM_VK_DEV_ALLOC", 1, NULL);                                                             // vka_dev.c g_dev_alloc, vka_devalloc.h
    VKA_AUTO_ADD(t, "DM_VK_CB_RENEW", 32, NULL);                                                             // vka_exec.c vka_rp_sub_begin
    VKA_AUTO_ADD(t && in->rgba8ui_ubwc_bad, "DM_VK_RGBA8UI_PLAIN", 1, "Adreno 735 or 750");                  // vka_tex.c img_create_
    VKA_AUTO_ADD(t || q, "DM_VK_PUSH_DELTA", 1, NULL);                                                    // vka_draw.c partial pushes (PEANUTS: #503)
    VKA_AUTO_ADD(q, "DM_VK_PUSH_SPLIT", 1, NULL);                                                            // vka_dev.c push_split_install, vka_pushsplit.h (3DECKER-NX)
    VKA_AUTO_ADD(t && in->a8xx, "DM_VK_KGSL_PRIO", 1, "Adreno 8xx");                                         // vka_dev.c kg_ioctl (3DECKER-NX; Cherry Native PR #50)
    VKA_AUTO_ADD(q && in->prof_one_lane, "DM_VK_ONE_LANE", 1, "the profile's subgroup_one_lane");            // vka_shader.c one_lane_env
    VKA_AUTO_ADD(q, "DM_VK_GS_FILL", 1, NULL);                                                               // vka_shader.c gs_fill
    VKA_AUTO_ADD(q, "DM_VK_DS_CLEAR_PASS", 1, NULL);                                                         // vka_exec.c vka_clear_outside (from BananaNative 08fe97be1)
    VKA_AUTO_ADD(q, "DM_VK_IMG_DECL", 0, NULL);                                                              // vka_shader.c, vka_imgdecl.h (PEANUTS)
    VKA_AUTO_ADD(q, "DM_VK_VIN_SCALED_CVT", 1, NULL);                                                        // vka_dev.c, vka_draw.c vin_format (PEANUTS)
    VKA_AUTO_ADD(q, "DM_VK_SUBGROUP_PIN", 0, NULL);                                                          // vka_shader.c sg_plan (PEANUTS)
    VKA_AUTO_ADD(q && !in->memu && in->prof_prepass_cut, "DM_VK_MESH_PREPASS_SKIP", 1, "the profile's mesh_prepass_cut, mesh shaders on");   // vka_draw.c mesh_cut
    VKA_AUTO_ADD(in->qcom_old && in->prof_push_desc_off, "DM_VK_PUSH_DESC", 0, "driver version before 512.800, the profile's push_desc_qcom_old off");   // vka_pso.c layout_slow; PEANUTS
    VKA_AUTO_ADD(xc, "DM_VK_POOL_SLOT_RETIRE", 1, NULL);                                                     // vka_tex.c slot_retire (3DECKER-NX)
#undef VKA_AUTO_ADD
    return n;
}

// The log line for one rule (no prefix, no newline); name is the driver's name as reported, printed only
static inline void vka_auto_line(char *b, size_t n, const vka_auto_rule *r, int driver_id, const char *name) {
    snprintf(b, n, "[auto] %s=%s because driver_id=%d (%s)%s%s", r->key, r->val, driver_id, name && *name ? name : "?", r->why ? ", " : "", r->why ? r->why : "");
}
#endif
