// 3DECKER-NX: the shared host loads what a named host compiles in (game_rt.h). Built per game by dm/tools/tests/test_s2_generic_host.py with that game's named
// game_profile.h and vk_prewarm_seed.h (dm/games/game.py header / seed) on the include path: the reference is the named host's own constants, filled into a
// struct dm_rt the way each part of the host reads them; the other side is dm_rt_load_named on the folder game.py hostprofile wrote (the APK's assets/hostprofile/<id>).
// Usage: t_game_rt <hostprofile folder> [<named host's shader_edits.bin> [<shader_edits_optional.bin>]]   (the files android/host/CMakeLists.txt embeds; "-" none)
// Exit 0 and "same" when every value and file is the same; 1 and the first DM_GAME_* that differs otherwise
#include "game_profile.h"
#include "vk_prewarm_seed.h"
#include "game_rt.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static void slurp(const char *path, const unsigned char **data, size_t *len) {
    *data = NULL; *len = 0;
    if (!path || !strcmp(path, "-")) return;
    FILE *f = fopen(path, "rb");
    if (!f) { fprintf(stderr, "cannot open %s\n", path); exit(2); }
    fseek(f, 0, SEEK_END); long n = ftell(f); fseek(f, 0, SEEK_SET);
    unsigned char *b = malloc(n > 0 ? (size_t)n : 1);
    if (!b || fread(b, 1, (size_t)n, f) != (size_t)n) { fprintf(stderr, "cannot read %s\n", path); exit(2); }
    fclose(f);
    *data = b; *len = (size_t)n;
}

int main(int argc, char **argv) {
    if (argc < 2) { fprintf(stderr, "usage: t_game_rt <hostprofile folder> [<shader_edits.bin> [<shader_edits_optional.bin>]]\n"); return 2; }
    struct dm_rt ref;
    memset(&ref, 0, sizeof ref);
    ref.named = 1;
    snprintf(ref.id, sizeof ref.id, "%s", DM_GAME_ID);
    ref.name = DM_GAME_NAME; ref.romfs_marker = DM_GAME_ROMFS_MARKER; ref.program_id = DM_GAME_PROGRAM_ID;
    static const char *mods[] = DM_GAME_MODULES;
    ref.nmod = DM_GAME_NMOD;
    for (int i = 0; i < DM_GAME_NMOD; i++) ref.modules[i] = mods[i];
    ref.mem_reserve = DM_GAME_MEM_RESERVE; ref.mem_alias = DM_GAME_MEM_ALIAS; ref.mem_stack = DM_GAME_MEM_STACK; ref.app_pool = DM_GAME_APP_POOL;
    ref.mem_used = DM_GAME_MEM_USED; ref.sys_resource = DM_GAME_SYS_RESOURCE; ref.core_mask = DM_GAME_CORE_MASK;
    ref.args = DM_GAME_ARGS; ref.env = DM_GAME_ENV; ref.fastboot_env = DM_GAME_FASTBOOT_ENV; ref.devtools = DM_GAME_DEVTOOLS;
    ref.mem_map_limit = DM_GAME_MEM_MAP_LIMIT; ref.stdalloc_cap = DM_GAME_STDALLOC_CAP;
    static const dm_version_row vers[] = {DM_GAME_DISPLAY_VERSIONS};
    ref.versions = vers; ref.nversions = (int)(sizeof vers / sizeof *vers);
    ref.present_display = DM_GAME_PRESENT_DISPLAY; ref.core_preempt = DM_GAME_CORE_PREEMPT; ref.alloc_big_align = DM_GAME_ALLOC_BIG_ALIGN;
    ref.fps_target = DM_GAME_FPS_TARGET; ref.fps_hold = DM_GAME_FPS_HOLD; ref.fps_limit = DM_GAME_FPS_LIMIT;
    ref.fps_profile_caps = DM_GAME_FPS_PROFILE_CAPS; ref.fps_profile_plan = DM_GAME_FPS_PROFILE_PLAN; ref.fps_profile_memory = DM_GAME_FPS_PROFILE_MEMORY;
    ref.ue_texture_pool = DM_GAME_UE_TEXTURE_POOL; ref.ue_fps_cvar = DM_GAME_UE_FPS_CVAR;
    ref.present_snap = DM_GAME_PRESENT_SNAP; ref.pso_mtl4 = DM_GAME_PSO_MTL4; ref.enc_thread = DM_GAME_ENC_THREAD;
#ifdef DM_GAME_SHARED_FONT_TTF
    ref.has_shared_font_ttf = 1; ref.shared_font_ttf = DM_GAME_SHARED_FONT_TTF;
#endif
    ref.pad_layout = DM_GAME_PAD_LAYOUT; ref.opmode = DM_GAME_OPMODE; ref.perf_boost = DM_GAME_PERF_BOOST; ref.languages = DM_GAME_LANGUAGES;
    ref.tex_flush_upload = DM_GAME_TEX_FLUSH_UPLOAD; ref.tex_copy_staging_build = DM_GAME_TEX_COPY_STAGING_BUILD; ref.tex_copy_staging_pc = DM_GAME_TEX_COPY_STAGING_PC;
    ref.shader_key_skip_off = DM_GAME_SHADER_KEY_SKIP_OFF; ref.shader_key_skip_len = DM_GAME_SHADER_KEY_SKIP_LEN;
    ref.render_cond = DM_GAME_RENDER_COND; ref.tex_dirty_upload = DM_GAME_TEX_DIRTY_UPLOAD; ref.tex_dyn_slots = DM_GAME_TEX_DYN_SLOTS;
    ref.tex_mip_writeback = DM_GAME_TEX_MIP_WRITEBACK; ref.tex_soft = DM_GAME_TEX_SOFT; ref.occlusion_split_pass = DM_GAME_OCCLUSION_SPLIT_PASS;
    ref.event_wait = DM_GAME_EVENT_WAIT; ref.display_slow = DM_GAME_DISPLAY_SLOW; ref.gpu_ts_segment = DM_GAME_GPU_TS_SEGMENT; ref.draw_barriers_game = DM_GAME_DRAW_BARRIERS_GAME;
    ref.vconv_range = DM_GAME_VCONV_RANGE; ref.av1_dav1d = DM_GAME_AV1_DAV1D; ref.video_stop_fences = DM_GAME_VIDEO_STOP_FENCES;
    ref.swkbd_utf8 = DM_GAME_SWKBD_UTF8; ref.warp_shared_order = DM_GAME_WARP_SHARED_ORDER; ref.gpu_floor_fixed = DM_GAME_GPU_FLOOR_FIXED;
    ref.low_ram_place_part_mb = DM_GAME_LOW_RAM_PLACE_PART_MB; ref.low_ram_img_cache_max_mb = DM_GAME_LOW_RAM_IMG_CACHE_MAX_MB; ref.low_ram_app_pool_mb = DM_GAME_LOW_RAM_APP_POOL_MB;
    ref.romfs_subst = DM_GAME_ROMFS_SUBST;
    // The tables, declared as the host's code declares them (loader.c, probe.c, hle_fpslock.c, hle_render.c, vka_draw.c, vka_shader.c, vka_memu_draw.inc)
    static const dm_window_fn_row wfn[] = DM_GAME_WINDOW_FN; ref.window_fn = wfn; ref.nwindow_fn = DM_GAME_NWINDOW_FN;
    static const dm_shape_row shp[] = DM_GAME_SHAPE_TABLE; ref.shape_table = shp; ref.nshape_table = DM_GAME_NSHAPE_TABLE;
    static const uint64_t sol[] = DM_GAME_SUBGROUP_ONE_LANE; ref.subgroup_one_lane = sol; ref.nsubgroup_one_lane = DM_GAME_NSUBGROUP_ONE_LANE;
    static const uint64_t fnz[] = DM_GAME_FS_NAN_ZERO; ref.fs_nan_zero = fnz; ref.nfs_nan_zero = DM_GAME_NFS_NAN_ZERO;
    static const uint64_t veg[] = DM_GAME_MESH_VEGETATION_CUT; ref.mesh_vegetation_cut = veg; ref.nmesh_vegetation_cut = DM_GAME_NMESH_VEGETATION_CUT;
    static const uint64_t occ[] = DM_GAME_MESH_OCCLUSION; ref.mesh_occlusion = occ; ref.nmesh_occlusion = DM_GAME_NMESH_OCCLUSION;
    static const uint64_t cut[][4] = DM_GAME_MESH_PREPASS_CUT; ref.mesh_prepass_cut = cut; ref.nmesh_prepass_cut = DM_GAME_NMESH_PREPASS_CUT;
    static const steps_row_t stp[] = DM_GAME_FPS_STEPS; ref.fps_steps = stp; ref.nfps_steps = DM_GAME_NFPS_STEPS;
    static const half_row_t hlf[] = DM_GAME_FPS_HALF_DRAW; ref.fps_half_draw = hlf; ref.nfps_half_draw = DM_GAME_NFPS_HALF_DRAW;
    static const dm_drs_row drs[] = DM_GAME_DRS_CTL; ref.drs_ctl = drs; ref.ndrs_ctl = DM_GAME_NDRS_CTL;
    static const rcfg_row_t rcf[] = DM_GAME_RENDER_CFG; ref.render_cfg = rcf; ref.nrender_cfg = DM_GAME_NRENDER_CFG;
    static const int rq[4] = DM_GAME_RENDER_QUALITY; memcpy(ref.render_quality, rq, sizeof rq);
    ref.render_default_out = DM_GAME_RENDER_DEFAULT_OUT;
    static const rtpool_row_t rtp[] = DM_GAME_RT_POOL; ref.rt_pool = rtp; ref.nrt_pool = DM_GAME_NRT_POOL;
    static const dm_res_levels_row rlv[] = DM_GAME_RES_LEVELS; ref.res_levels = rlv; ref.nres_levels = DM_GAME_NRES_LEVELS;
#ifdef DM_GAME_NVN_API_MAJOR
    ref.has_nvn_api = 1; ref.nvn_api_major = DM_GAME_NVN_API_MAJOR; ref.nvn_api_minor = DM_GAME_NVN_API_MINOR;
#endif
    ref.prewarm_seed = dm_vk_prewarm_seed_len ? dm_vk_prewarm_seed : NULL; ref.prewarm_seed_len = dm_vk_prewarm_seed_len;
    ref.progs_seed = dm_vk_progs_seed_len ? dm_vk_progs_seed : NULL; ref.progs_seed_len = dm_vk_progs_seed_len;
    ref.known = dm_vk_known_len ? dm_vk_known : NULL; ref.known_len = dm_vk_known_len;
    slurp(argc > 2 ? argv[2] : NULL, &ref.edits, &ref.edits_len);
    slurp(argc > 3 ? argv[3] : NULL, &ref.edits_optional, &ref.edits_optional_len);

    // The shared host: its defaults, then the named profile over them
    dm_rt_defaults(&dm_rt);
    const char *e = dm_rt_load_named(DM_GAME_ID, argv[1]);
    if (e) { printf("load failed: %s\n", e); return 1; }
    const char *d = dm_rt_diff(&ref, &dm_rt);
    if (d) { printf("differs: %s\n", d); return 1; }
    printf("same: %s, %d modules, %d builds, edits %zu+%zu bytes, seed %zu, progs %zu\n", DM_GAME_ID, dm_rt.nmod, dm_rt.nversions, dm_rt.edits_len,
           dm_rt.edits_optional_len, dm_rt.prewarm_seed_len, dm_rt.progs_seed_len);
    return 0;
}
