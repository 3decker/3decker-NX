// 3DECKER-NX: the shared host's game profile (libnxhost_generic.so, DM_GENERIC_HOST). A named host has its profile compiled in (dm/games/game.py header: DM_GAME_*
// constants); the shared host has the same names as fields of dm_rt, so the code that reads them is the same. dm_rt starts as game.py's defaults (DM_RT_DEFAULTS in the
// generated game_profile.h), then takes at launch, before the host starts:
//   - a named profile: dm_rt_load_named, the text dm/games/game.py hostprofile wrote from that game's header() (every #define as NAME<TAB>value, assets/hostprofile/<id>/
//     profile.tsv) and the profile's binary files (shader edits, prewarm seed), the Java side's Native.load (s2/android/app Native.java);
//   - a generated profile (an imported dump): its identity, memory and operation mode (generic_profile.c, Native.configure), the rest the defaults.
// dm/tools/tests/test_s2_generic_host.py compiles this loader and checks, for every named game, that it loads what the game's named host compiles in.
#pragma once
#include <stddef.h>
#include <stdint.h>
#include "game_rows.h"

#define DM_RT_MAX_MODULES 12   // main, subsdk0-9, sdk
#define DM_RT_MAX_STEPS 8      // fps_steps rows (hle_fpslock.c sizes its locks by it)

struct dm_rt {
    int named, generated;   // which profile it holds: a named one (dm_rt_load_named), a generated one (dm_rt_take_generic), or neither (the defaults)
    char id[17];
    const char *name, *romfs_marker;
    uint64_t program_id;
    const char *modules[DM_RT_MAX_MODULES]; int nmod;
    uint64_t mem_reserve, mem_alias, mem_stack, app_pool, mem_used, sys_resource, core_mask;
    const char *args, *env, *fastboot_env, *devtools;
    int mem_map_limit; uint64_t stdalloc_cap;
    const dm_version_row *versions; int nversions;
    int present_display, core_preempt, alloc_big_align, fps_target, fps_hold, fps_limit;
    const char *fps_profile_caps, *fps_profile_plan, *fps_profile_memory;
    int ue_texture_pool; const char *ue_fps_cvar;
    int present_snap, pso_mtl4, enc_thread;
    int has_shared_font_ttf, shared_font_ttf;   // DM_GAME_SHARED_FONT_TTF is defined only for a profile with the key
    int pad_layout, opmode, perf_boost; const char *languages;
    int tex_flush_upload; const char *tex_copy_staging_build; uint64_t tex_copy_staging_pc;
    int shader_key_skip_off, shader_key_skip_len;
    int render_cond, tex_dirty_upload, tex_dyn_slots, tex_mip_writeback, tex_soft, occlusion_split_pass, event_wait, display_slow, gpu_ts_segment, draw_barriers_game,
        vconv_range, av1_dav1d, video_stop_fences, swkbd_utf8, warp_shared_order, gpu_floor_fixed;
    int low_ram_place_part_mb, low_ram_img_cache_max_mb, low_ram_app_pool_mb;
    const char *romfs_subst;
    const dm_window_fn_row *window_fn; int nwindow_fn;
    const dm_shape_row *shape_table; int nshape_table;
    const uint64_t *subgroup_one_lane; int nsubgroup_one_lane;
    const uint64_t *fs_nan_zero; int nfs_nan_zero;
    const uint64_t *mesh_vegetation_cut; int nmesh_vegetation_cut;
    const uint64_t *mesh_occlusion; int nmesh_occlusion;
    const dm_prepass_cut_row *mesh_prepass_cut; int nmesh_prepass_cut;
    const steps_row_t *fps_steps; int nfps_steps;
    const half_row_t *fps_half_draw; int nfps_half_draw;
    const dm_drs_row *drs_ctl; int ndrs_ctl;
    const rcfg_row_t *render_cfg; int nrender_cfg;
    int render_quality[4]; const char *render_default_out;
    const rtpool_row_t *rt_pool; int nrt_pool;
    const dm_res_levels_row *res_levels; int nres_levels;
    int has_nvn_api, nvn_api_major, nvn_api_minor;   // DM_GAME_NVN_API_MAJOR / _MINOR are defined only for a profile with device_api
    // The profile's binary files, a named host's embedded data (android/host/CMakeLists.txt): vk_prewarm.bin, vk_progs.bin (vk_prewarm_seed.h), shader_edits.bin and
    // shader_edits_optional.bin (vka_shlib.c, NX_PROFILE_EDITS). NULL / 0: the profile has none
    const unsigned char *prewarm_seed, *progs_seed, *edits, *edits_optional, *known;   // known: vk_known.bin (game.py known_list; DM_VK_PREWARM_KNOWN)
    size_t prewarm_seed_len, progs_seed_len, edits_len, edits_optional_len, known_len;
};
extern struct dm_rt dm_rt;

// Parses profile text (game.py host_profile: NAME<TAB>value lines; # comments) into r, over what r holds. NULL, or what is wrong (r is then unchanged)
const char *dm_rt_parse(struct dm_rt *r, const char *text, size_t len);
// The named profile of title, from its folder's files (profile.tsv and the HOST_FILES it has), into dm_rt. NULL, or what is wrong
const char *dm_rt_load_named(const char *title, const char *dir);
// Field by field: NULL when a and b hold the same values, else the first DM_GAME_* name that differs (the equivalence test)
const char *dm_rt_diff(const struct dm_rt *a, const struct dm_rt *b);
// The defaults dm_rt starts with (DM_RT_DEFAULTS), into r
void dm_rt_defaults(struct dm_rt *r);

// Every DM_GAME_* a named host's game_profile.h defines, as dm_rt's fields. The tables (DM_GAME_WINDOW_FN, …) are not initializers here: the code reads dm_rt's rows
// under #ifdef DM_GENERIC_HOST
#ifdef DM_GENERIC_HOST
#define DM_GAME_ID dm_rt.id
#define DM_GAME_NAME dm_rt.name
#define DM_GAME_PROGRAM_ID dm_rt.program_id
#define DM_GAME_NMOD dm_rt.nmod
#define DM_GAME_ROMFS_MARKER dm_rt.romfs_marker
#define DM_GAME_MEM_RESERVE dm_rt.mem_reserve
#define DM_GAME_MEM_ALIAS dm_rt.mem_alias
#define DM_GAME_MEM_STACK dm_rt.mem_stack
#define DM_GAME_APP_POOL dm_rt.app_pool
#define DM_GAME_MEM_USED dm_rt.mem_used
#define DM_GAME_SYS_RESOURCE dm_rt.sys_resource
#define DM_GAME_CORE_MASK dm_rt.core_mask
#define DM_GAME_ARGS dm_rt.args
#define DM_GAME_ENV dm_rt.env
#define DM_GAME_FASTBOOT_ENV dm_rt.fastboot_env
#define DM_GAME_DEVTOOLS dm_rt.devtools
#define DM_GAME_MEM_MAP_LIMIT dm_rt.mem_map_limit
#define DM_GAME_STDALLOC_CAP dm_rt.stdalloc_cap
#define DM_GAME_PRESENT_DISPLAY dm_rt.present_display
#define DM_GAME_CORE_PREEMPT dm_rt.core_preempt
#define DM_GAME_ALLOC_BIG_ALIGN dm_rt.alloc_big_align
#define DM_GAME_FPS_TARGET dm_rt.fps_target
#define DM_GAME_FPS_HOLD dm_rt.fps_hold
#define DM_GAME_FPS_LIMIT dm_rt.fps_limit
#define DM_GAME_FPS_PROFILE_CAPS dm_rt.fps_profile_caps
#define DM_GAME_FPS_PROFILE_PLAN dm_rt.fps_profile_plan
#define DM_GAME_FPS_PROFILE_MEMORY dm_rt.fps_profile_memory
#define DM_GAME_UE_TEXTURE_POOL dm_rt.ue_texture_pool
#define DM_GAME_UE_FPS_CVAR dm_rt.ue_fps_cvar
#define DM_GAME_PRESENT_SNAP dm_rt.present_snap
#define DM_GAME_PSO_MTL4 dm_rt.pso_mtl4
#define DM_GAME_ENC_THREAD dm_rt.enc_thread
#define DM_GAME_PAD_LAYOUT dm_rt.pad_layout
#define DM_GAME_OPMODE dm_rt.opmode
#define DM_GAME_PERF_BOOST dm_rt.perf_boost
#define DM_GAME_LANGUAGES dm_rt.languages
#define DM_GAME_TEX_FLUSH_UPLOAD dm_rt.tex_flush_upload
#define DM_GAME_TEX_COPY_STAGING_BUILD dm_rt.tex_copy_staging_build
#define DM_GAME_TEX_COPY_STAGING_PC dm_rt.tex_copy_staging_pc
#define DM_GAME_SHADER_KEY_SKIP_OFF dm_rt.shader_key_skip_off
#define DM_GAME_SHADER_KEY_SKIP_LEN dm_rt.shader_key_skip_len
#define DM_GAME_RENDER_COND dm_rt.render_cond
#define DM_GAME_TEX_DIRTY_UPLOAD dm_rt.tex_dirty_upload
#define DM_GAME_TEX_DYN_SLOTS dm_rt.tex_dyn_slots
#define DM_GAME_TEX_MIP_WRITEBACK dm_rt.tex_mip_writeback
#define DM_GAME_TEX_SOFT dm_rt.tex_soft
#define DM_GAME_OCCLUSION_SPLIT_PASS dm_rt.occlusion_split_pass
#define DM_GAME_EVENT_WAIT dm_rt.event_wait
#define DM_GAME_DISPLAY_SLOW dm_rt.display_slow
#define DM_GAME_GPU_TS_SEGMENT dm_rt.gpu_ts_segment
#define DM_GAME_DRAW_BARRIERS_GAME dm_rt.draw_barriers_game
#define DM_GAME_VCONV_RANGE dm_rt.vconv_range
#define DM_GAME_AV1_DAV1D dm_rt.av1_dav1d
#define DM_GAME_VIDEO_STOP_FENCES dm_rt.video_stop_fences
#define DM_GAME_SWKBD_UTF8 dm_rt.swkbd_utf8
#define DM_GAME_WARP_SHARED_ORDER dm_rt.warp_shared_order
#define DM_GAME_GPU_FLOOR_FIXED dm_rt.gpu_floor_fixed
#define DM_GAME_LOW_RAM_PLACE_PART_MB dm_rt.low_ram_place_part_mb
#define DM_GAME_LOW_RAM_IMG_CACHE_MAX_MB dm_rt.low_ram_img_cache_max_mb
#define DM_GAME_LOW_RAM_APP_POOL_MB dm_rt.low_ram_app_pool_mb
#define DM_GAME_ROMFS_SUBST dm_rt.romfs_subst
#define DM_GAME_NWINDOW_FN dm_rt.nwindow_fn
#define DM_GAME_NSHAPE_TABLE dm_rt.nshape_table
#define DM_GAME_NSUBGROUP_ONE_LANE dm_rt.nsubgroup_one_lane
#define DM_GAME_NFS_NAN_ZERO dm_rt.nfs_nan_zero
#define DM_GAME_NMESH_VEGETATION_CUT dm_rt.nmesh_vegetation_cut
#define DM_GAME_NMESH_OCCLUSION dm_rt.nmesh_occlusion
#define DM_GAME_NMESH_PREPASS_CUT dm_rt.nmesh_prepass_cut
#define DM_GAME_NFPS_STEPS dm_rt.nfps_steps
#define DM_GAME_NFPS_HALF_DRAW dm_rt.nfps_half_draw
#define DM_GAME_NDRS_CTL dm_rt.ndrs_ctl
#define DM_GAME_NRENDER_CFG dm_rt.nrender_cfg
#define DM_GAME_RENDER_DEFAULT_OUT dm_rt.render_default_out
#define DM_GAME_NRT_POOL dm_rt.nrt_pool
#define DM_GAME_NRES_LEVELS dm_rt.nres_levels
#endif
