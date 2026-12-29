// SPDX-License-Identifier: MIT
// Mario Kart World's race for the companion screen (KartCompanionView.java), from Alpine 2.0.840 (its mkw_map.c and mkw_hud.c; android/NOTICE.md). Two things are read, nothing is written:
//   the map: its place in the picture and every icon's place on it, from the panes the 2D layer draws (mkw_map.h);
//   the HUD: the place, lap, coins, items, a time trial's clock and the racers' faces, from the same panes (mkw_hud.h). A picture is told by its texture's name only.
// Both come from the gate sead_wide.c already has before each pane's draw (kind 1), so the rewriter's patches are the ones every prepared game has. While no companion asks
// (nxhost_kart_map within the last 2 s) a pane costs one read of g_asked. The pane being drawn is read by its address: its matrix and size are the ones the game is reading in that
// very call, on this thread. Everything reached from it goes through plat_mem_read (mkm_get), which answers "not there" where a plain read would end the game.
// The course itself: the game opens the course's own map picture, one Layout/MiniMap_<course> file each, as a race loads; the last few names are kept (hle_fs.c's opens, dm_fs_opened) and
// the companion reads that file from the player's own game (nxhost_kart_maps, nxhost_kart_picture).
#include "hle.h"
#include "mkw_hud.h"
#include "mkw_pic.h"
#include <pthread.h>
#include <stdatomic.h>
#include <time.h>

static pthread_mutex_t g_mu = PTHREAD_MUTEX_INITIALIZER;   // over g_map, g_hud and the notes
static mkm_state g_map;
static mkh_state g_hud;
static _Atomic uint64_t g_asked;
static uint64_t ns(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (uint64_t)t.tv_sec * 1000000000ull + (uint64_t)t.tv_nsec; }
static int rd(uint64_t a, void *o, size_t n) { return plat_mem_read(a, o, n); }

// ---- The log: what a later build can use, once each ----
static const char *const KIND[MKH_KINDS] = {"?", "place", "lap", "laps", "coins", "item", "time", "face", "another number"};
static void hud_note(const mkm_node *p, int kind, const char *says) {   // g_mu held
    static uint64_t seen[96]; static int n, first[MKH_KINDS]; if (n >= 96) return;
    uint64_t h = 1469598103934665603ull + (uint64_t)kind; const char *s[2] = {p->name, p->name[0] == 'P' || says[0] == '(' ? says : ""};
    for (int k = 0; k < 2; k++) for (int i = 0; s[k][i] && i < 24; i++) h = (h ^ (uint8_t)s[k][i]) * 1099511628211ull;
    for (int i = 0; i < n; i++) if (seen[i] == h) return;
    seen[n++] = h;
    if (says[0] != '(' && !first[kind]) { first[kind] = 1; LOG("race companion: %s read: \"%s\" from '%s'", KIND[kind], says, p->name); }
    else LOGQ(misc, "race companion: %s: '%s' (%.0f x %.0f) at %.0f,%.0f: \"%s\"", KIND[kind], p->name, p->size[0], p->size[1], p->g[3], p->g[7], says);
}
static void map_note(int k, int was, const mkm_node *p, uint64_t now) {   // g_mu held
    static int nmap[3], most; const mkm_state *s = &g_map;
    if (k == 1 && was != s->mode && nmap[s->mode]++ < 1)
        LOG("race companion: the %s map is drawn at %.1f,%.1f to %.1f,%.1f, its picture across %.2f,%.2f down %.2f,%.2f", s->mode == MKM_RACE ? "race's" : "free roam", s->x0, s->y0, s->x1, s->y1, s->m[0], s->m[2], s->m[1], s->m[3]);
    if (k == 1 && s->most > most) {
        most = s->most; int r = 0, y = 0, m = 0;
        for (int i = 0; i < MKM_ICONS; i++) if (s->ic[i].at && now - s->ic[i].at < 100000000ull) { r += s->ic[i].kind != MKM_ITEM; y += s->ic[i].kind == MKM_YOU; m += s->ic[i].kind == MKM_ITEM; }
        LOG("race companion: %d icons in a frame: %d racers (%d with the player's arrow), %d other", most, r, y, m);
    }
    if (k == 2 && LOG_ON(misc)) {
        static int n; static char seen[48][25];
        int i = 0; while (i < n && strcmp(seen[i], p->name)) i++;
        if (i == n && n < 48) { memcpy(seen[n++], p->name, 25); LOGQ(misc, "race companion: icon picture '%s', %.1f x %.1f, scale %.2f", p->name, p->size[0], p->size[1], p->g[0]); }
    }
}

// ---- The gate ----
static void number(const mkm_node *p, int kind, uint64_t now) {   // a text box beside a plate. g_mu held
    char s[MKH_TEXT]; uint32_t raw[MKH_RAW]; int n = mkh_text(p->at, rd, s, raw);
    if (s[0]) { mkh_ent *e = mkh_put(&g_hud, p, kind, now); memcpy(e->text, s, sizeof e->text); hud_note(p, kind, s); return; }
    char x[96] = "(no digits:"; int o = 11; for (int i = 0; i < n && i < 8; i++) o += snprintf(x + o, sizeof x - (size_t)o, " %x", raw[i]);
    snprintf(x + o, sizeof x - (size_t)o, ")"); hud_note(p, kind, x);
}
static void hud_pane(const mkm_node *p, int icon, uint64_t now) {   // g_mu held. icon: this is the picture of an icon on the map
    int kind = icon ? MKH_FACE : mkh_kind(p, NULL);
    if (!kind && mkh_plate(p)) {
        mkm_node up, q[12]; int what[12]; if (!mkm_get(p->parent, rd, &up)) return;
        int n = mkh_boxes(&up, rd, q, what, 12, 0); for (int i = 0; i < n; i++) number(&q[i], what[i], now);
        return;
    }
    if (kind != MKH_FACE && kind != MKH_ITEM && kind != MKH_RANK) return;
    char nm[MKH_NAME]; int ok = mkh_tex(p->at, kind, rd, nm);
    if (!ok) { hud_note(p, kind, "(not one of its pictures)"); return; }
    if (kind == MKH_FACE) { mkm_icon *e = mkm_last(&g_map); if (e) snprintf(e->face, sizeof e->face, "%s", nm); }
    else snprintf(mkh_put(&g_hud, p, kind, now)->name, MKH_NAME, "%s", nm);
    hud_note(p, kind, nm);
}
// Before a pane's draw: x23 its global matrix, x22 its size (they belong together: size == matrix - 0x20)
void mkw_map_pane(uint64_t mtx, uint64_t size) {
    uint64_t asked = atomic_load_explicit(&g_asked, memory_order_relaxed);
    if (!asked || size != mtx - 0x20 || mtx < 0x10070 || (mtx & 7)) return;
    uint64_t now = ns();
    if (now > asked && now - asked > 2000000000ull) { atomic_compare_exchange_strong_explicit(&g_asked, &asked, 0, memory_order_relaxed, memory_order_relaxed); return; }
    mkm_node p; mkm_take(&p, mtx - 0x70, (const unsigned char *)(uintptr_t)(mtx - 0x70 + MKM_FROM));
    pthread_mutex_lock(&g_mu);
    int was = g_map.mode, k = mkm_pane(&g_map, &p, rd, now);
    if (k) map_note(k, was, &p, now);
    hud_pane(&p, k == 2 && mkm_is(&p, "P_Icon_00"), now);
    pthread_mutex_unlock(&g_mu);
}

// ---- For the companion ----
// On its screen's thread, so neither waits for a game thread that has the lock (the game may be stopped there: paused, in the background): nothing new then, and it asks again
// mkm_read's numbers; 0 when there are none to give
__attribute__((visibility("default"))) int nxhost_kart_map(float *out, int max) {
    atomic_store_explicit(&g_asked, ns(), memory_order_relaxed);
    if (pthread_mutex_trylock(&g_mu)) return 0;
    uint64_t now = ns(); int n = mkm_read(&g_map, now, out, max); pthread_mutex_unlock(&g_mu);
    return n;
}
// "place=5 lap=2/3 coins=12 items=IconItem.005^w,… behind=IconItem.002^w time=1:02.345 faces=<icon>:<texture>,…" (a part only when it is known; the icons numbered as in mkm_read); the length
__attribute__((visibility("default"))) int nxhost_kart_hud(char *out, int max) {
    const char *it[2]; char s[16]; int o = 0; if (max < 1) return 0;
    out[0] = 0;
    #define ADD(...) do { if (o < max - 1) { int w_ = snprintf(out + o, (size_t)(max - o), __VA_ARGS__); o += w_ < 0 ? 0 : w_ < max - o ? w_ : max - 1 - o; } } while (0)
    if (pthread_mutex_trylock(&g_mu)) return 0;
    uint64_t now = ns();
    int r = mkh_rank(&g_hud, now), l = mkh_number(&g_hud, MKH_LAP, now), z = mkh_number(&g_hud, MKH_LAPS, now), c = mkh_number(&g_hud, MKH_COIN, now);
    if (r) ADD("place=%d ", r);
    if (l >= 0) { if (z > 0) ADD("lap=%d/%d ", l, z); else ADD("lap=%d ", l); }
    if (c >= 0) ADD("coins=%d ", c);
    int n = mkh_items(&g_hud, now, 0, it, 2); for (int i = 0; i < n; i++) ADD("%s%s%s", i ? "," : "items=", it[i], i == n - 1 ? " " : "");
    if (mkh_items(&g_hud, now, 1, it, 1)) ADD("behind=%s ", it[0]);
    if (mkh_time(&g_hud, now, s)) ADD("time=%s ", s);
    int first = 1;
    for (int i = 0; i < MKM_ICONS && o < max - 64; i++) {
        const mkm_icon *e = &g_map.ic[i]; if (!e->face[0] || !e->at || now - e->at >= 1000000000ull) continue;
        ADD("%s%d:%s", first ? "faces=" : ",", i, e->face); first = 0;
    }
    pthread_mutex_unlock(&g_mu);
    #undef ADD
    return o;
}

// ---- The course's picture ----
enum { FILES = 8 };
static struct { char name[120]; uint64_t at; } g_file[FILES];   // under g_fmu
static char g_mount[32] = "content:/";   // what the game puts before Layout/
static pthread_mutex_t g_fmu = PTHREAD_MUTEX_INITIALIZER;
// The game opened a file (hle_fs.c)
static void opened(const char *path) {
    const char *p = strstr(path, "Layout/MiniMap_");
    if (!p || !strstr(p, ".bntx") || strlen(p) >= sizeof g_file[0].name) return;   // (MiniMap_01's own layout is no picture)
    for (const char *c = p; *c; c++) if (*c <= ' ' || *c > '~' || *c == '#') return;
    pthread_mutex_lock(&g_fmu);
    if (p > path && (size_t)(p - path) < sizeof g_mount) { memcpy(g_mount, path, (size_t)(p - path)); g_mount[p - path] = 0; }
    int k = 0; for (int i = 0; i < FILES; i++) { if (!strcmp(g_file[i].name, p)) { k = i; break; } if (g_file[i].at < g_file[k].at) k = i; }
    int again = !strcmp(g_file[k].name, p);
    if (!again) snprintf(g_file[k].name, sizeof g_file[k].name, "%s", p);
    g_file[k].at = ns();
    pthread_mutex_unlock(&g_fmu);
    if (!again) LOGQ(misc, "race companion: the game opens %s", p);
}
// Their names, the last opened first, a line each. Returns the length
__attribute__((visibility("default"))) int nxhost_kart_maps(char *out, int max) {
    int o = 0; uint64_t below = UINT64_MAX; if (max < 1) return 0;
    pthread_mutex_lock(&g_fmu);
    for (;;) {
        int k = -1; for (int i = 0; i < FILES; i++) if (g_file[i].at && g_file[i].at < below && (k < 0 || g_file[i].at > g_file[k].at)) k = i;
        if (k < 0 || o + (int)strlen(g_file[k].name) + 2 > max) break;
        below = g_file[k].at; o += snprintf(out + o, (size_t)(max - o), "%s\n", g_file[k].name);
    }
    pthread_mutex_unlock(&g_fmu);
    out[o] = 0; return o;
}
// A picture of the player's own game file, written to out_path for the companion's decoder (mkw_pic.h KART_PIC): rel is "<file>", its first texture, or "<archive>#<file in it>#<texture>".
// 0, or below 0 when it cannot be had. Not on a game thread
__attribute__((visibility("default"))) int nxhost_kart_picture(const char *rel, const char *out_path) {
    char path[320]; if (!rel || strncmp(rel, "Layout/", 7) || strstr(rel, "..") || !out_path || !*out_path) return -1;
    pthread_mutex_lock(&g_fmu); int n = snprintf(path, sizeof path, "%s%s", g_mount, rel); pthread_mutex_unlock(&g_fmu);
    if (n < 0 || n >= (int)sizeof path) return -1;
    char *part = strchr(path, '#'), *tex = NULL; if (part) { *part++ = 0; if ((tex = strchr(part, '#'))) *tex++ = 0; }
    size_t sz = 0; uint8_t *d = dm_fs_read_game(path, &sz); if (!d) return -2;
    int r = kart_pic_write(d, sz, part, tex, out_path); free(d);
    LOGQ(misc, "race companion: picture %s: %s (%d)", rel, r ? "not read" : "read", r);
    return r;
}

__attribute__((constructor)) static void mkw_map_attach(void) { dm_fs_opened = opened; }
