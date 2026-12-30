// 3DECKER-NX: the shared host's game profile at run time (game_rt.h). The text is game.py host_profile(): "DM_GAME_<NAME><TAB><value>" per line, the value the C
// initializer a named host's game_profile.h has for it (integers with optional u / ull suffixes, string literals, brace lists), parsed here with C's rules for what
// an initializer leaves out (zero, NULL). Built into the shared host, and on a computer by dm/tools/tests/test_s2_generic_host.py (no Android, no host headers)
#include "game_rt.h"
#include <errno.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

struct dm_rt dm_rt;

// ---- the initializer text: numbers, strings, brace lists
typedef struct rt_node { int kind; uint64_t num; char *str; int n; struct rt_node *kid; } rt_node;   // kind: 0 number, 1 string, 2 list
enum { RT_NUM, RT_STR, RT_LIST };
typedef struct { const char *p, *end; const char *err; } rt_in;

static void rt_ws(rt_in *in) { while (in->p < in->end && (*in->p == ' ' || *in->p == '\t')) in->p++; }

static int rt_push(rt_node *list, rt_node *item) {
    rt_node *k = realloc(list->kid, (size_t)(list->n + 1) * sizeof *k);
    if (!k) return 0;
    list->kid = k; k[list->n++] = *item;
    return 1;
}

static int rt_value(rt_in *in, rt_node *out, int depth);

// Items separated by commas up to close (or the end of the text when close is 0); a trailing comma is allowed, as in C
static int rt_items(rt_in *in, rt_node *list, char close, int depth) {
    list->kind = RT_LIST; list->n = 0; list->kid = NULL;
    for (;;) {
        rt_ws(in);
        if (close ? (in->p < in->end && *in->p == close) : in->p == in->end) { if (close) in->p++; return 1; }
        rt_node v;
        if (!rt_value(in, &v, depth + 1)) return 0;
        if (!rt_push(list, &v)) { in->err = "out of memory"; return 0; }
        rt_ws(in);
        if (in->p < in->end && *in->p == ',') { in->p++; continue; }
        if (close ? (in->p < in->end && *in->p == close) : in->p == in->end) { if (close) in->p++; return 1; }
        in->err = "a value is not followed by a comma or the list's end"; return 0;
    }
}

static int rt_value(rt_in *in, rt_node *out, int depth) {
    memset(out, 0, sizeof *out);
    if (depth > 8) { in->err = "lists nested too deep"; return 0; }
    rt_ws(in);
    if (in->p == in->end) { in->err = "a value is missing"; return 0; }
    char c = *in->p;
    if (c == '{') { in->p++; return rt_items(in, out, '}', depth); }
    if (c == '"') {
        in->p++;
        size_t cap = 16, n = 0; char *s = malloc(cap);
        if (!s) { in->err = "out of memory"; return 0; }
        for (;;) {
            if (in->p == in->end) { free(s); in->err = "a string is not closed"; return 0; }
            char ch = *in->p++;
            if (ch == '"') break;
            if (ch == '\\') {
                if (in->p == in->end) { free(s); in->err = "a string ends in a backslash"; return 0; }
                ch = *in->p++;
                if (ch == 'n') ch = '\n'; else if (ch == 't') ch = '\t'; else if (ch != '\\' && ch != '"') { free(s); in->err = "an escape other than \\\\ \\\" \\n \\t"; return 0; }
            }
            if (n + 2 > cap) { char *t = realloc(s, cap *= 2); if (!t) { free(s); in->err = "out of memory"; return 0; } s = t; }
            s[n++] = ch;
        }
        s[n] = 0;
        out->kind = RT_STR; out->str = s;
        return 1;
    }
    int neg = 0;
    if (c == '-') { neg = 1; in->p++; }
    int hex = in->end - in->p > 2 && in->p[0] == '0' && (in->p[1] == 'x' || in->p[1] == 'X');
    if (hex) in->p += 2;
    const char *d = in->p;
    uint64_t v = 0;
    while (in->p < in->end) {
        char ch = *in->p; int k;
        if (ch >= '0' && ch <= '9') k = ch - '0';
        else if (hex && ch >= 'a' && ch <= 'f') k = ch - 'a' + 10;
        else if (hex && ch >= 'A' && ch <= 'F') k = ch - 'A' + 10;
        else break;
        uint64_t base = hex ? 16 : 10;
        if (v > (UINT64_MAX - (uint64_t)k) / base) { in->err = "a number too large"; return 0; }
        v = v * base + (uint64_t)k; in->p++;
    }
    if (in->p == d) { in->err = "not a number, a string or a list"; return 0; }
    while (in->p < in->end && (*in->p == 'u' || *in->p == 'U' || *in->p == 'l' || *in->p == 'L')) in->p++;
    out->kind = RT_NUM; out->num = neg ? (uint64_t)0 - v : v;
    return 1;
}

static void rt_free(rt_node *n) {
    if (n->kind == RT_LIST) { for (int i = 0; i < n->n; i++) rt_free(&n->kid[i]); free(n->kid); }
    else if (n->kind == RT_STR) free(n->str);
}

// ---- reading a node as C would initialize from it. A missing element is 0 / NULL; another kind than the field's is an error (*bad set)
static uint64_t rt_num(const rt_node *l, int i, const char **bad) {
    if (!l || i >= l->n) return 0;
    if (l->kid[i].kind != RT_NUM) { *bad = "a number was expected"; return 0; }
    return l->kid[i].num;
}
static const char *rt_str(const rt_node *l, int i, const char **bad) {
    if (!l || i >= l->n) return NULL;
    if (l->kid[i].kind != RT_STR) { *bad = "a string was expected"; return NULL; }
    char *s = strdup(l->kid[i].str);   // kept for the process's life (dm_rt points at it)
    if (!s) *bad = "out of memory";
    return s;
}
static const rt_node *rt_list(const rt_node *l, int i, const char **bad) {
    if (!l || i >= l->n) return NULL;
    if (l->kid[i].kind != RT_LIST) { *bad = "a list was expected"; return NULL; }
    return &l->kid[i];
}
static void *rt_rows(const rt_node *rows, size_t size, const char **bad) {   // at least one row, as the named host's array (game.py writes a zero row for none)
    void *p = calloc(rows && rows->n ? (size_t)rows->n : 1, size);
    if (!p) *bad = "out of memory";
    return p;
}

// The scalar keys: a field of one kind each
enum { F_INT, F_U64, F_STR, F_ID };
static const struct { const char *key; int kind; size_t off; } k_scalar[] = {
#define S(k, kind, f) {"DM_GAME_" k, kind, offsetof(struct dm_rt, f)}
    S("ID", F_ID, id), S("NAME", F_STR, name), S("PROGRAM_ID", F_U64, program_id), S("ROMFS_MARKER", F_STR, romfs_marker),
    S("MEM_RESERVE", F_U64, mem_reserve), S("MEM_ALIAS", F_U64, mem_alias), S("MEM_STACK", F_U64, mem_stack), S("APP_POOL", F_U64, app_pool),
    S("MEM_USED", F_U64, mem_used), S("SYS_RESOURCE", F_U64, sys_resource), S("CORE_MASK", F_U64, core_mask),
    S("ARGS", F_STR, args), S("ENV", F_STR, env), S("FASTBOOT_ENV", F_STR, fastboot_env), S("DEVTOOLS", F_STR, devtools),
    S("MEM_MAP_LIMIT", F_INT, mem_map_limit), S("STDALLOC_CAP", F_U64, stdalloc_cap),
    S("PRESENT_DISPLAY", F_INT, present_display), S("CORE_PREEMPT", F_INT, core_preempt), S("ALLOC_BIG_ALIGN", F_INT, alloc_big_align),
    S("FPS_TARGET", F_INT, fps_target), S("FPS_HOLD", F_INT, fps_hold), S("FPS_LIMIT", F_INT, fps_limit),
    S("FPS_PROFILE_CAPS", F_STR, fps_profile_caps), S("FPS_PROFILE_PLAN", F_STR, fps_profile_plan), S("FPS_PROFILE_MEMORY", F_STR, fps_profile_memory),
    S("UE_TEXTURE_POOL", F_INT, ue_texture_pool), S("UE_FPS_CVAR", F_STR, ue_fps_cvar),
    S("PRESENT_SNAP", F_INT, present_snap), S("PSO_MTL4", F_INT, pso_mtl4), S("ENC_THREAD", F_INT, enc_thread),
    S("SHARED_FONT_TTF", F_INT, shared_font_ttf),
    S("PAD_LAYOUT", F_INT, pad_layout), S("OPMODE", F_INT, opmode), S("PERF_BOOST", F_INT, perf_boost), S("LANGUAGES", F_STR, languages),
    S("TEX_FLUSH_UPLOAD", F_INT, tex_flush_upload), S("TEX_COPY_STAGING_BUILD", F_STR, tex_copy_staging_build), S("TEX_COPY_STAGING_PC", F_U64, tex_copy_staging_pc),
    S("SHADER_KEY_SKIP_OFF", F_INT, shader_key_skip_off), S("SHADER_KEY_SKIP_LEN", F_INT, shader_key_skip_len),
    S("RENDER_COND", F_INT, render_cond), S("TEX_DIRTY_UPLOAD", F_INT, tex_dirty_upload), S("TEX_DYN_SLOTS", F_INT, tex_dyn_slots),
    S("TEX_MIP_WRITEBACK", F_INT, tex_mip_writeback), S("TEX_SOFT", F_INT, tex_soft), S("OCCLUSION_SPLIT_PASS", F_INT, occlusion_split_pass),
    S("EVENT_WAIT", F_INT, event_wait), S("DISPLAY_SLOW", F_INT, display_slow), S("GPU_TS_SEGMENT", F_INT, gpu_ts_segment), S("DRAW_BARRIERS_GAME", F_INT, draw_barriers_game),
    S("VCONV_RANGE", F_INT, vconv_range), S("AV1_DAV1D", F_INT, av1_dav1d), S("VIDEO_STOP_FENCES", F_INT, video_stop_fences),
    S("SWKBD_UTF8", F_INT, swkbd_utf8), S("WARP_SHARED_ORDER", F_INT, warp_shared_order), S("GPU_FLOOR_FIXED", F_INT, gpu_floor_fixed),
    S("LOW_RAM_PLACE_PART_MB", F_INT, low_ram_place_part_mb), S("LOW_RAM_IMG_CACHE_MAX_MB", F_INT, low_ram_img_cache_max_mb),
    S("LOW_RAM_APP_POOL_MB", F_INT, low_ram_app_pool_mb), S("ROMFS_SUBST", F_STR, romfs_subst),
    S("NMOD", F_INT, nmod), S("NWINDOW_FN", F_INT, nwindow_fn), S("NSHAPE_TABLE", F_INT, nshape_table), S("NSUBGROUP_ONE_LANE", F_INT, nsubgroup_one_lane),
    S("NFS_NAN_ZERO", F_INT, nfs_nan_zero), S("NMESH_VEGETATION_CUT", F_INT, nmesh_vegetation_cut), S("NMESH_OCCLUSION", F_INT, nmesh_occlusion),
    S("NMESH_PREPASS_CUT", F_INT, nmesh_prepass_cut), S("NFPS_STEPS", F_INT, nfps_steps), S("NFPS_HALF_DRAW", F_INT, nfps_half_draw),
    S("NDRS_CTL", F_INT, ndrs_ctl), S("NRENDER_CFG", F_INT, nrender_cfg), S("RENDER_DEFAULT_OUT", F_STR, render_default_out),
    S("NRT_POOL", F_INT, nrt_pool), S("NRES_LEVELS", F_INT, nres_levels),
    S("NVN_API_MAJOR", F_INT, nvn_api_major), S("NVN_API_MINOR", F_INT, nvn_api_minor),
#undef S
};
// The table keys, after the scalars in one numbering (the seen bits)
static const char *const k_table[] = {"DM_GAME_MODULES", "DM_GAME_DISPLAY_VERSIONS", "DM_GAME_WINDOW_FN", "DM_GAME_SHAPE_TABLE", "DM_GAME_SUBGROUP_ONE_LANE",
    "DM_GAME_FS_NAN_ZERO", "DM_GAME_MESH_VEGETATION_CUT", "DM_GAME_MESH_OCCLUSION", "DM_GAME_MESH_PREPASS_CUT", "DM_GAME_FPS_STEPS", "DM_GAME_FPS_HALF_DRAW",
    "DM_GAME_DRS_CTL", "DM_GAME_RENDER_CFG", "DM_GAME_RENDER_QUALITY", "DM_GAME_RT_POOL", "DM_GAME_RES_LEVELS"};
enum { T_MODULES, T_VERSIONS, T_WINDOW_FN, T_SHAPE, T_ONE_LANE, T_NAN_ZERO, T_VEGETATION, T_OCCLUSION, T_PREPASS, T_STEPS, T_HALF, T_DRS, T_RCFG, T_RQ, T_RTPOOL, T_RES_LEVELS };
#define NSCALAR ((int)(sizeof k_scalar / sizeof *k_scalar))
#define NTABLE ((int)(sizeof k_table / sizeof *k_table))
#define NKEYS (NSCALAR + NTABLE)

static const uint64_t *rt_u64s(const rt_node *v, const char **bad) {   // {k, k, ...}
    const rt_node *l = rt_list(v, 0, bad);
    uint64_t *p = rt_rows(l, sizeof *p, bad);
    for (int i = 0; p && l && i < l->n; i++) p[i] = rt_num(l, i, bad);
    return p;
}

static const char *rt_table(struct dm_rt *r, int t, const rt_node *v, int *nrows) {
    const char *bad = NULL;
    const rt_node *rows = t == T_VERSIONS ? v : rt_list(v, 0, &bad);   // DM_GAME_DISPLAY_VERSIONS is the inside of a list (hle_sdk16.c: {DM_GAME_DISPLAY_VERSIONS})
    if (t != T_VERSIONS && v->n > 1) return "one list was expected";
    if (bad) return bad;
    int n = rows ? rows->n : 0;
    *nrows = n;
    switch (t) {
    case T_MODULES:
        if (n > DM_RT_MAX_MODULES) return "more modules than the host loads";
        memset(r->modules, 0, sizeof r->modules);
        for (int i = 0; i < n; i++) r->modules[i] = rt_str(rows, i, &bad);
        break;
    case T_VERSIONS: {
        dm_version_row *p = rt_rows(rows, sizeof *p, &bad);
        for (int i = 0; p && i < n; i++) { const rt_node *w = rt_list(rows, i, &bad); p[i].build = rt_str(w, 0, &bad); p[i].ver = rt_str(w, 1, &bad); }
        r->versions = p; r->nversions = n;
        break;
    }
    case T_WINDOW_FN: {
        dm_window_fn_row *p = rt_rows(rows, sizeof *p, &bad);
        for (int i = 0; p && i < n; i++) {
            const rt_node *w = rt_list(rows, i, &bad);
            p[i].build = rt_str(w, 0, &bad); p[i].wfn = rt_num(w, 1, &bad); p[i].hfn = rt_num(w, 2, &bad);
            p[i].w = (unsigned)rt_num(w, 3, &bad); p[i].h = (unsigned)rt_num(w, 4, &bad);
        }
        r->window_fn = p;
        break;
    }
    case T_SHAPE: {
        dm_shape_row *p = rt_rows(rows, sizeof *p, &bad);
        for (int i = 0; p && i < n; i++) {
            const rt_node *w = rt_list(rows, i, &bad), *o = rt_list(w, 2, &bad);
            p[i].build = rt_str(w, 0, &bad); p[i].variant = rt_str(w, 1, &bad);
            if (o && o->n > 7) bad = "shape_table: more than 7 offsets";
            for (int k = 0; k < 7; k++) p[i].off[k] = rt_num(o, k, &bad);
        }
        r->shape_table = p;
        break;
    }
    case T_ONE_LANE: r->subgroup_one_lane = rt_u64s(v, &bad); break;
    case T_NAN_ZERO: r->fs_nan_zero = rt_u64s(v, &bad); break;
    case T_VEGETATION: r->mesh_vegetation_cut = rt_u64s(v, &bad); break;
    case T_OCCLUSION: r->mesh_occlusion = rt_u64s(v, &bad); break;
    case T_PREPASS: {
        uint64_t (*p)[4] = rt_rows(rows, sizeof *p, &bad);
        for (int i = 0; p && i < n; i++) { const rt_node *w = rt_list(rows, i, &bad); if (w && w->n > 4) bad = "mesh_prepass_cut: more than 4 words"; for (int k = 0; k < 4; k++) p[i][k] = rt_num(w, k, &bad); }
        r->mesh_prepass_cut = (const uint64_t (*)[4])p;
        break;
    }
    case T_STEPS: {
        if (n > DM_RT_MAX_STEPS) return "more fps_steps rows than the host takes (DM_RT_MAX_STEPS)";
        steps_row_t *p = rt_rows(rows, sizeof *p, &bad);
        for (int i = 0; p && i < n; i++) {
            const rt_node *w = rt_list(rows, i, &bad), *d = rt_list(w, 5, &bad);
            p[i].build = rt_str(w, 0, &bad); p[i].ptr_off = rt_num(w, 1, &bad); p[i].mode = (uint32_t)rt_num(w, 2, &bad); p[i].count = (uint32_t)rt_num(w, 3, &bad);
            p[i].nderef = (uint8_t)rt_num(w, 4, &bad);
            if (d && d->n > 3) bad = "fps_steps: more than 3 members";
            for (int k = 0; k < 3; k++) p[i].deref[k] = (uint16_t)rt_num(d, k, &bad);
        }
        r->fps_steps = p;
        break;
    }
    case T_HALF: {
        half_row_t *p = rt_rows(rows, sizeof *p, &bad);
        for (int i = 0; p && i < n; i++) {
            const rt_node *w = rt_list(rows, i, &bad);
            p[i].module = rt_str(w, 0, &bad); p[i].build = rt_str(w, 1, &bad); p[i].off = rt_num(w, 2, &bad); p[i].mask = (uint8_t)rt_num(w, 3, &bad);
        }
        r->fps_half_draw = p;
        break;
    }
    case T_DRS: {
        dm_drs_row *p = rt_rows(rows, sizeof *p, &bad);
        for (int i = 0; p && i < n; i++) {
            const rt_node *w = rt_list(rows, i, &bad);
            p[i].build = rt_str(w, 0, &bad); p[i].params = rt_num(w, 1, &bad); p[i].pick = rt_num(w, 2, &bad); p[i].budget = rt_num(w, 3, &bad); p[i].preset = rt_num(w, 4, &bad);
        }
        r->drs_ctl = p;
        break;
    }
    case T_RCFG: {
        rcfg_row_t *p = rt_rows(rows, sizeof *p, &bad);
        for (int i = 0; p && i < n; i++) {
            const rt_node *w = rt_list(rows, i, &bad), *sz = rt_list(w, 6, &bad);
            p[i].build = rt_str(w, 0, &bad); p[i].table = rt_num(w, 1, &bad); p[i].n = (unsigned)rt_num(w, 2, &bad); p[i].stride = (unsigned)rt_num(w, 3, &bad);
            p[i].out_off = (unsigned)rt_num(w, 4, &bad); p[i].ren_off = (unsigned)rt_num(w, 5, &bad);
            if (sz && sz->n > RCFG_MAX) bad = "render_cfg: more configurations than RCFG_MAX";
            for (int k = 0; sz && k < sz->n && k < RCFG_MAX; k++) {
                const rt_node *e = rt_list(sz, k, &bad);
                if (e && e->n > 4) bad = "render_cfg: a size has 4 numbers";
                for (int j = 0; j < 4; j++) p[i].sz[k][j] = (unsigned)rt_num(e, j, &bad);
            }
            p[i].orig_w = (unsigned)rt_num(w, 7, &bad); p[i].orig_h = (unsigned)rt_num(w, 8, &bad); p[i].max_w = (unsigned)rt_num(w, 9, &bad);
            p[i].max_h = (unsigned)rt_num(w, 10, &bad); p[i].min_h = (unsigned)rt_num(w, 11, &bad);
        }
        r->render_cfg = p;
        break;
    }
    case T_RQ:
        if (n > 4) return "render_quality: 4 numbers";
        for (int k = 0; k < 4; k++) r->render_quality[k] = (int)rt_num(rows, k, &bad);
        break;
    case T_RTPOOL: {
        rtpool_row_t *p = rt_rows(rows, sizeof *p, &bad);
        for (int i = 0; p && i < n; i++) {
            const rt_node *w = rt_list(rows, i, &bad), *a[3] = {rt_list(w, 6, &bad), rt_list(w, 7, &bad), rt_list(w, 8, &bad)};
            p[i].build = rt_str(w, 0, &bad); p[i].module = rt_str(w, 1, &bad); p[i].off = rt_num(w, 2, &bad); p[i].word = (uint32_t)rt_num(w, 3, &bad);
            p[i].base_mb = (unsigned)rt_num(w, 4, &bad); p[i].nt = (unsigned)rt_num(w, 5, &bad);
            for (int j = 0; j < 3; j++) if (a[j] && a[j]->n > RTP_TIERS) bad = "rt_pool: more sizes than RTP_TIERS";
            for (int k = 0; k < RTP_TIERS; k++) { p[i].mb[k] = (unsigned)rt_num(a[0], k, &bad); p[i].max_w[k] = (unsigned)rt_num(a[1], k, &bad); p[i].max_h[k] = (unsigned)rt_num(a[2], k, &bad); }
            p[i].out_h = (unsigned)rt_num(w, 9, &bad);
        }
        r->rt_pool = p;
        break;
    }
    case T_RES_LEVELS: {
        dm_res_levels_row *p = rt_rows(rows, sizeof *p, &bad);
        for (int i = 0; p && i < n; i++) {
            const rt_node *w = rt_list(rows, i, &bad), *ls = rt_list(w, 4, &bad);
            p[i].build = rt_str(w, 0, &bad); p[i].table = rt_num(w, 1, &bad); p[i].n = (unsigned)rt_num(w, 2, &bad); p[i].nl = (unsigned)rt_num(w, 3, &bad);
            if (ls && ls->n > 12) bad = "res_levels: more than 12 lists";
            for (int k = 0; ls && k < ls->n && k < 12; k++) { const rt_node *e = rt_list(ls, k, &bad); p[i].l[k].off = rt_num(e, 0, &bad); p[i].l[k].len = (unsigned)rt_num(e, 1, &bad); }
        }
        r->res_levels = p;
        break;
    }
    }
    return bad;
}

static const char *rt_scalar(struct dm_rt *r, int k, const rt_node *v) {
    const char *bad = NULL;
    if (v->n != 1) return "one value was expected";
    char *f = (char *)r + k_scalar[k].off;
    switch (k_scalar[k].kind) {
    case F_INT: *(int *)f = (int)rt_num(v, 0, &bad); break;
    case F_U64: *(uint64_t *)f = rt_num(v, 0, &bad); break;
    case F_STR: *(const char **)f = rt_str(v, 0, &bad); break;
    case F_ID: {
        const char *s = rt_str(v, 0, &bad);
        if (!bad && (!s || strlen(s) != 16)) bad = "the title ID must be 16 characters";
        if (!bad) memcpy(f, s, 17);
        free((void *)s);
        break;
    }
    }
    return bad;
}

static char g_rt_err[256];
static const char *rt_fail(int line, const char *key, const char *why) {
    snprintf(g_rt_err, sizeof g_rt_err, "profile line %d%s%s: %s", line, key ? " " : "", key ? key : "", why);
    return g_rt_err;
}

// Every key it sets (seen, at most NKEYS bits); a key twice is an error
static const char *rt_parse(struct dm_rt *r, const char *text, size_t len, unsigned char *seen) {
    struct dm_rt t = *r;
    int nrows[NTABLE]; for (int i = 0; i < NTABLE; i++) nrows[i] = -1;   // the rows each table key gave (-1: not given here)
    const char *p = text, *end = text + len;
    for (int line = 1; p < end; line++) {
        const char *nl = memchr(p, '\n', (size_t)(end - p)), *le = nl ? nl : end;
        const char *ve = le; if (ve > p && ve[-1] == '\r') ve--;
        const char *tab = memchr(p, '\t', (size_t)(ve - p));
        if (ve > p && *p != '#') {
            if (!tab) return rt_fail(line, NULL, "no tab after the name");
            size_t kn = (size_t)(tab - p);
            int k = 0;
            for (; k < NKEYS; k++) { const char *name = k < NSCALAR ? k_scalar[k].key : k_table[k - NSCALAR]; if (strlen(name) == kn && !memcmp(name, p, kn)) break; }
            char key[64]; snprintf(key, sizeof key, "%.*s", (int)(kn < 63 ? kn : 63), p);
            if (k == NKEYS) return rt_fail(line, key, "a name this host does not know (an older host: the APK's own profiles are made with it)");
            if (seen[k / 8] & (1u << (k % 8))) return rt_fail(line, key, "given twice");
            seen[k / 8] |= (unsigned char)(1u << (k % 8));
            rt_in in = {tab + 1, ve, NULL};
            rt_node v;
            if (!rt_items(&in, &v, 0, 0)) { rt_free(&v); return rt_fail(line, key, in.err); }
            const char *bad = k < NSCALAR ? rt_scalar(&t, k, &v) : rt_table(&t, k - NSCALAR, &v, &nrows[k - NSCALAR]);
            rt_free(&v);
            if (bad) return rt_fail(line, key, bad);
        }
        p = nl ? nl + 1 : end;
    }
    // A count past its rows would read past them (the named host's arrays have exactly their rows, or one zero row)
    struct { int k, n; } chk[] = {{T_WINDOW_FN, t.nwindow_fn}, {T_SHAPE, t.nshape_table}, {T_ONE_LANE, t.nsubgroup_one_lane}, {T_NAN_ZERO, t.nfs_nan_zero},
        {T_VEGETATION, t.nmesh_vegetation_cut}, {T_OCCLUSION, t.nmesh_occlusion}, {T_PREPASS, t.nmesh_prepass_cut}, {T_STEPS, t.nfps_steps}, {T_HALF, t.nfps_half_draw},
        {T_DRS, t.ndrs_ctl}, {T_RCFG, t.nrender_cfg}, {T_RTPOOL, t.nrt_pool}, {T_RES_LEVELS, t.nres_levels}};
    for (size_t i = 0; i < sizeof chk / sizeof *chk; i++) {
        if (chk[i].n < 0) return rt_fail(0, k_table[chk[i].k], "a negative count");
        if (nrows[chk[i].k] >= 0 && chk[i].n > nrows[chk[i].k]) return rt_fail(0, k_table[chk[i].k], "its count is past its rows");
    }
    if (nrows[T_MODULES] >= 0 && t.nmod > nrows[T_MODULES]) return rt_fail(0, "DM_GAME_NMOD", "past DM_GAME_MODULES");
    if (t.nmod < 0 || t.nmod > DM_RT_MAX_MODULES) return rt_fail(0, "DM_GAME_NMOD", "out of range");
    if (t.nfps_steps > DM_RT_MAX_STEPS) return rt_fail(0, "DM_GAME_NFPS_STEPS", "more than DM_RT_MAX_STEPS");
    *r = t;
    return NULL;
}

const char *dm_rt_parse(struct dm_rt *r, const char *text, size_t len) {
    unsigned char seen[(NKEYS + 7) / 8] = {0};
    return rt_parse(r, text, len, seen);
}

static int rt_key_index(const char *key) {
    for (int k = 0; k < NKEYS; k++) if (!strcmp(key, k < NSCALAR ? k_scalar[k].key : k_table[k - NSCALAR])) return k;
    return -1;
}

static const char *rt_read(const char *path, unsigned char **out, size_t *len, int optional) {
    *out = NULL; *len = 0;
    FILE *f = fopen(path, "rb");
    if (!f) { if (optional && errno == ENOENT) return NULL; snprintf(g_rt_err, sizeof g_rt_err, "cannot open %s (errno %d)", path, errno); return g_rt_err; }
    size_t cap = 1 << 16, n = 0; unsigned char *b = malloc(cap + 1);
    while (b) {
        size_t got = fread(b + n, 1, cap - n, f); n += got;
        if (n < cap) break;
        unsigned char *t = cap > ((size_t)64 << 20) ? NULL : realloc(b, cap * 2 + 1);
        if (!t) { free(b); b = NULL; break; }
        b = t; cap *= 2;
    }
    int err = ferror(f); fclose(f);
    if (!b || err) { free(b); snprintf(g_rt_err, sizeof g_rt_err, "cannot read %s", path); return g_rt_err; }
    b[n] = 0; *out = b; *len = n;
    return NULL;
}

const char *dm_rt_load_named(const char *title, const char *dir) {
    char path[1024];
    unsigned char *text; size_t len;
    snprintf(path, sizeof path, "%s/profile.tsv", dir);
    const char *e = rt_read(path, &text, &len, 0);
    if (e) return e;
    static const char magic[] = "# nxhost profile 1 ";
    if (len < sizeof magic - 1 || memcmp(text, magic, sizeof magic - 1)) { free(text); return "profile.tsv is not a host profile of this format (# nxhost profile 1)"; }
    struct dm_rt t = dm_rt;
    unsigned char seen[(NKEYS + 7) / 8] = {0};
    e = rt_parse(&t, (const char *)text, len, seen);
    free(text);
    if (e) return e;
    // Every key a named host's header always has: a profile that lacks one would run on a default the named host never had
    for (int k = 0; k < NKEYS; k++) {
        const char *name = k < NSCALAR ? k_scalar[k].key : k_table[k - NSCALAR];
        int optional = !strcmp(name, "DM_GAME_SHARED_FONT_TTF") || !strcmp(name, "DM_GAME_NVN_API_MAJOR") || !strcmp(name, "DM_GAME_NVN_API_MINOR");
        if (!optional && !(seen[k / 8] & (1u << (k % 8)))) { snprintf(g_rt_err, sizeof g_rt_err, "profile.tsv lacks %s", name); return g_rt_err; }
    }
    int a = rt_key_index("DM_GAME_NVN_API_MAJOR"), b = rt_key_index("DM_GAME_NVN_API_MINOR"), s = rt_key_index("DM_GAME_SHARED_FONT_TTF");
    int has_a = !!(seen[a / 8] & (1u << (a % 8))), has_b = !!(seen[b / 8] & (1u << (b % 8)));
    if (has_a != has_b) return "profile.tsv has one of DM_GAME_NVN_API_MAJOR / _MINOR without the other";
    t.has_nvn_api = has_a;
    t.has_shared_font_ttf = !!(seen[s / 8] & (1u << (s % 8)));
    if (strcmp(t.id, title)) { snprintf(g_rt_err, sizeof g_rt_err, "profile.tsv is of %s, not %s", t.id, title); return g_rt_err; }
    // The profile's binary files (game.py HOST_FILES), each only when the profile has it
    static const struct { const char *name; size_t data, len; } files[] = {
        {"vk_prewarm.bin", offsetof(struct dm_rt, prewarm_seed), offsetof(struct dm_rt, prewarm_seed_len)},
        {"vk_progs.bin", offsetof(struct dm_rt, progs_seed), offsetof(struct dm_rt, progs_seed_len)},
        {"vk_known.bin", offsetof(struct dm_rt, known), offsetof(struct dm_rt, known_len)},
        {"shader_edits.bin", offsetof(struct dm_rt, edits), offsetof(struct dm_rt, edits_len)},
        {"shader_edits_optional.bin", offsetof(struct dm_rt, edits_optional), offsetof(struct dm_rt, edits_optional_len)}};
    for (size_t i = 0; i < sizeof files / sizeof *files; i++) {
        unsigned char *d; size_t n;
        snprintf(path, sizeof path, "%s/%s", dir, files[i].name);
        if ((e = rt_read(path, &d, &n, 1))) return e;
        if (d && !n) { free(d); d = NULL; }
        *(const unsigned char **)((char *)&t + files[i].data) = d;
        *(size_t *)((char *)&t + files[i].len) = n;
    }
    t.named = 1; t.generated = 0;
    dm_rt = t;
    return NULL;
}

// ---- comparing two profiles (the equivalence test; also a cheap check a caller can log)
static int rt_streq(const char *a, const char *b) { return a == b || (a && b && !strcmp(a, b)); }

const char *dm_rt_diff(const struct dm_rt *a, const struct dm_rt *b) {
    for (int k = 0; k < NSCALAR; k++) {
        const char *fa = (const char *)a + k_scalar[k].off, *fb = (const char *)b + k_scalar[k].off;
        int same = 1;
        switch (k_scalar[k].kind) {
        case F_INT: same = *(const int *)fa == *(const int *)fb; break;
        case F_U64: same = *(const uint64_t *)fa == *(const uint64_t *)fb; break;
        case F_STR: same = rt_streq(*(const char *const *)fa, *(const char *const *)fb); break;
        case F_ID: same = !strcmp(fa, fb); break;
        }
        if (!same) return k_scalar[k].key;
    }
    if (a->has_nvn_api != b->has_nvn_api) return "DM_GAME_NVN_API_MAJOR (defined)";
    if (a->has_shared_font_ttf != b->has_shared_font_ttf) return "DM_GAME_SHARED_FONT_TTF (defined)";
    for (int i = 0; i < a->nmod; i++) if (!rt_streq(a->modules[i], b->modules[i])) return "DM_GAME_MODULES";
    if (a->nversions != b->nversions) return "DM_GAME_DISPLAY_VERSIONS (count)";
    for (int i = 0; i < a->nversions; i++) if (!rt_streq(a->versions[i].build, b->versions[i].build) || !rt_streq(a->versions[i].ver, b->versions[i].ver)) return "DM_GAME_DISPLAY_VERSIONS";
    for (int i = 0; i < a->nwindow_fn; i++) {
        const dm_window_fn_row *x = &a->window_fn[i], *y = &b->window_fn[i];
        if (!rt_streq(x->build, y->build) || x->wfn != y->wfn || x->hfn != y->hfn || x->w != y->w || x->h != y->h) return "DM_GAME_WINDOW_FN";
    }
    for (int i = 0; i < a->nshape_table; i++) {
        const dm_shape_row *x = &a->shape_table[i], *y = &b->shape_table[i];
        if (!rt_streq(x->build, y->build) || !rt_streq(x->variant, y->variant) || memcmp(x->off, y->off, sizeof x->off)) return "DM_GAME_SHAPE_TABLE";
    }
#define U64S(f, name) for (int i = 0; i < a->n##f; i++) if (a->f[i] != b->f[i]) return name;
    U64S(subgroup_one_lane, "DM_GAME_SUBGROUP_ONE_LANE") U64S(fs_nan_zero, "DM_GAME_FS_NAN_ZERO") U64S(mesh_vegetation_cut, "DM_GAME_MESH_VEGETATION_CUT")
    U64S(mesh_occlusion, "DM_GAME_MESH_OCCLUSION")
#undef U64S
    for (int i = 0; i < a->nmesh_prepass_cut; i++) if (memcmp(a->mesh_prepass_cut[i], b->mesh_prepass_cut[i], sizeof a->mesh_prepass_cut[i])) return "DM_GAME_MESH_PREPASS_CUT";
    for (int i = 0; i < a->nfps_steps; i++) {
        const steps_row_t *x = &a->fps_steps[i], *y = &b->fps_steps[i];
        if (!rt_streq(x->build, y->build) || x->ptr_off != y->ptr_off || x->mode != y->mode || x->count != y->count || x->nderef != y->nderef || memcmp(x->deref, y->deref, sizeof x->deref)) return "DM_GAME_FPS_STEPS";
    }
    for (int i = 0; i < a->nfps_half_draw; i++) {
        const half_row_t *x = &a->fps_half_draw[i], *y = &b->fps_half_draw[i];
        if (!rt_streq(x->module, y->module) || !rt_streq(x->build, y->build) || x->off != y->off || x->mask != y->mask) return "DM_GAME_FPS_HALF_DRAW";
    }
    for (int i = 0; i < a->ndrs_ctl; i++) {
        const dm_drs_row *x = &a->drs_ctl[i], *y = &b->drs_ctl[i];
        if (!rt_streq(x->build, y->build) || x->params != y->params || x->pick != y->pick || x->budget != y->budget || x->preset != y->preset) return "DM_GAME_DRS_CTL";
    }
    for (int i = 0; i < a->nrender_cfg; i++) {
        const rcfg_row_t *x = &a->render_cfg[i], *y = &b->render_cfg[i];
        if (!rt_streq(x->build, y->build) || x->table != y->table || x->n != y->n || x->stride != y->stride || x->out_off != y->out_off || x->ren_off != y->ren_off ||
            memcmp(x->sz, y->sz, sizeof x->sz) || x->orig_w != y->orig_w || x->orig_h != y->orig_h || x->max_w != y->max_w || x->max_h != y->max_h || x->min_h != y->min_h)
            return "DM_GAME_RENDER_CFG";
    }
    if (memcmp(a->render_quality, b->render_quality, sizeof a->render_quality)) return "DM_GAME_RENDER_QUALITY";
    for (int i = 0; i < a->nrt_pool; i++) {
        const rtpool_row_t *x = &a->rt_pool[i], *y = &b->rt_pool[i];
        if (!rt_streq(x->build, y->build) || !rt_streq(x->module, y->module) || x->off != y->off || x->word != y->word || x->base_mb != y->base_mb || x->nt != y->nt ||
            memcmp(x->mb, y->mb, sizeof x->mb) || memcmp(x->max_w, y->max_w, sizeof x->max_w) || memcmp(x->max_h, y->max_h, sizeof x->max_h) || x->out_h != y->out_h)
            return "DM_GAME_RT_POOL";
    }
    for (int i = 0; i < a->nres_levels; i++) {
        const dm_res_levels_row *x = &a->res_levels[i], *y = &b->res_levels[i];
        if (!rt_streq(x->build, y->build) || x->table != y->table || x->n != y->n || x->nl != y->nl) return "DM_GAME_RES_LEVELS";
        for (int k = 0; k < 12; k++) if (x->l[k].off != y->l[k].off || x->l[k].len != y->l[k].len) return "DM_GAME_RES_LEVELS";
    }
    if (a->prewarm_seed_len != b->prewarm_seed_len || (a->prewarm_seed_len && memcmp(a->prewarm_seed, b->prewarm_seed, a->prewarm_seed_len))) return "vk_prewarm.bin";
    if (a->progs_seed_len != b->progs_seed_len || (a->progs_seed_len && memcmp(a->progs_seed, b->progs_seed, a->progs_seed_len))) return "vk_progs.bin";
    if (a->known_len != b->known_len || (a->known_len && memcmp(a->known, b->known, a->known_len))) return "vk_known.bin";
    if (a->edits_len != b->edits_len || (a->edits_len && memcmp(a->edits, b->edits, a->edits_len))) return "shader_edits.bin";
    if (a->edits_optional_len != b->edits_optional_len || (a->edits_optional_len && memcmp(a->edits_optional, b->edits_optional, a->edits_optional_len))) return "shader_edits_optional.bin";
    return NULL;
}

// ---- the defaults, before any profile (in the shared host: game.py generic-header's DM_RT_DEFAULTS)
#ifdef DM_GENERIC_HOST
#include "game_profile.h"
#endif
#ifndef DM_RT_DEFAULTS
#define DM_RT_DEFAULTS ""
#endif
void dm_rt_defaults(struct dm_rt *r) {
    memset(r, 0, sizeof *r);
    r->core_mask = 7; r->mem_used = UINT64_C(64) << 20;   // game.py's core_mask and mem_used defaults: the identity part is not in DM_RT_DEFAULTS
    static const char d[] = DM_RT_DEFAULTS;
    const char *e = dm_rt_parse(r, d, sizeof d - 1);
    if (e) { fprintf(stderr, "[dm] [RED] the shared host's built-in profile defaults: %s\n", e); abort(); }
}

#ifdef DM_GENERIC_HOST
// Before every other constructor of the host (the gates', the replay's): the code reads DM_GAME_* as constants from the start
__attribute__((constructor(101))) static void dm_rt_init(void) { dm_rt_defaults(&dm_rt); }
#endif
