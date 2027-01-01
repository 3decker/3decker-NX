// SPDX-License-Identifier: GPL-3.0-or-later
// Ocarina of Time's map page for the second screen (OcarinaMapView.java): the host's side of oot_map.h. Nothing runs until the page asks, on the page's own threads; the game's memory is read
// through plat_mem_read and never written, and nothing at all is read on another main than the one the places were found in.
#include "wide_shape.h"
#include "oot_map.h"
#include "mkw_pic.h"
#include <time.h>

static pthread_mutex_t g_mu = PTHREAD_MUTEX_INITIALIZER;   // over the two below
static oot_maps *g_maps;
static uint64_t g_mgr;   // the manager the flags' places were looked up in
static int rd(uint64_t a, void *o, size_t n) { return plat_mem_read(a, o, n); }
static int known(void) { return !strcmp(dm_main_build(), OOT_MAP_BUILD); }
static uint64_t manager(void) { uint8_t *b = ws_main_base(); uint64_t m = 0; return b && oot_get(rd, (uint64_t)(uintptr_t)b + OOT_MAP_MGR, &m, 8) ? m : 0; }

// "other": another version of the game; "none": no save is loaded; else "<area> <has a place> <x> <y> <z> <has a direction> <yaw>". The length; 0: the game is not loaded yet
__attribute__((visibility("default"))) int nxhost_oot_live(char *out, int max) {
    if (max < 1) return 0;
    out[0] = 0; if (!ws_main_base()) return 0;
    int n; oot_live v;
    if (!known()) n = snprintf(out, (size_t)max, "other");
    else { uint64_t m = manager(); if (m) oot_look(rd, m, &v); if (!m || !v.area[0]) n = snprintf(out, (size_t)max, "none"); else n = snprintf(out, (size_t)max, "%s %d %.3f %.3f %.3f %d %.4f", v.area, v.pos, v.at[0], v.at[1], v.at[2], v.dir, v.yaw); }
    return n < 0 || n >= max ? 0 : n;
}
static void load(oot_maps *m) {
    size_t a = 0, b = 0, c = 0;
    uint8_t *menu = dm_fs_read_own("Game/MapMenuInfo/MapMenuInfo.game__ui__MapMenuInfo.bgyml", &a), *cap = dm_fs_read_own("Game/MapCaptureInfo/MapCaptureInfo.game__MapCaptureInfo.bgyml", &b);
    uint8_t *par = dm_fs_read_own("Banc/BancBasedResource/MapParam.byml.zs", &c);
    if (menu && cap) oot_measures(m, menu, a, cap, b);
    if (par) oot_places(m, par, c);
    LOG("Ocarina map: %d areas and %d places read from the game's files (%zu, %zu, %zu bytes)", m->nareas, m->npins, a, b, c);
    free(menu); free(cap); free(par);
}
// An area of the game and what the player has of it (oot_text); the length, 0: not an area with a map. The first call reads files: not on the main thread
__attribute__((visibility("default"))) int nxhost_oot_area(const char *name, char *out, int max) {
    if (max < 1) return 0;
    out[0] = 0; if (!name || !known() || !ws_main_base()) return 0;
    pthread_mutex_lock(&g_mu);
    static int failed; static time_t next; struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t);   // nothing could be read: the next asks try again, after three of them once in 30 s
    if (!g_maps && t.tv_sec >= next && (g_maps = calloc(1, sizeof *g_maps))) { load(g_maps); if (!g_maps->nareas) { free(g_maps); g_maps = NULL; if (++failed >= 3) next = t.tv_sec + 30; } }
    int n = 0;
    if (g_maps) {
        uint64_t m = manager(); oot_live v = {0}; if (m) oot_look(rd, m, &v);
        if (m != g_mgr) { g_mgr = m; for (int i = 0; i < g_maps->npins; i++) g_maps->p[i].f.at = 0; }   // (the game made its tables anew)
        n = oot_text(g_maps, oot_find(g_maps, name), rd, v.area[0] ? m : 0, out, max);   // before a save is loaded every flag is at its first value: nothing is said then
    }
    pthread_mutex_unlock(&g_mu);
    return n;
}
// One of the game's map pictures, written to out_path for the page's decoder (mkw_pic.h KART_PIC); 0, or below 0 when it cannot be had. Not on the main thread
__attribute__((visibility("default"))) int nxhost_oot_picture(const char *rel, const char *out_path) {
    if (!rel || strncmp(rel, "UI/CustomTex/Map/", 17) || strstr(rel, "..") || !out_path || !*out_path || !ws_main_base()) return -1;
    size_t n = 0; uint8_t *d = dm_fs_read_own(rel, &n); if (!d) return -2;
    int r = kart_pic_write(d, n, NULL, NULL, out_path); free(d); return r;
}
