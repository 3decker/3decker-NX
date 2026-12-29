// Live control of the replay while the game runs (android/TESTING.md "Live control"): the host's DM_CTL reader (hle_hid.c ctl_main, a thread polling the file every 100 ms;
// the launcher points DM_CTL at <app files>/ctl.txt) hands the Android-only lines to dm_gfx_ctl / dm_gfx_ctl_env here:
//   "env KEY=VALUE"   queued, applied at the next frame boundary: the first submission after the next present (vka_ctl_sub, under the host's submit lock, so no submission is
//                     being recorded). It sets the value in an override table that vka_env_str, VKA_ENV and VKA_ENV_STR read before the process environment, then bumps
//                     vka_env_gen: every such call site reads its switch again on its next call. "env KEY=" clears an override (the switch reads as unset). The process
//                     environment is left alone (no setenv: vka_ctlenv.h), so a switch read with getenv takes the line at the next start
//   "capture <n>"     the next n frames, one line each plus causes for skipped work: draws, skipped operations, render passes, full barriers, clears / copies, submissions, recording ms, GPU ms
//   "screenshot [p]"  the next presented game frame (the window texture, before the present's scaling) as a PNG, by default ctl-shot-<frame>.png beside the control file
//   "stats"           log lines now: the last 60 frames' averages, the frame rate, placed memory, pipelines, the switches set live, and the images by content and by why they stay
//   "switches [g]"    one log line a switch of vka_switches.h (or of group g; "log": the group log switches, "tmp": the hunt-only ones): its value now, default,
//                     kind and group
//   "logs <g> on|off" log group g's lines (dm/host/dm.h "Log groups"; "all": every group) and its log switches (vka_switches.h "on") to their on value, or to 0,
//                     queued as "env" lines; "logs" alone: which groups are on
// Every answer is a log line starting "[vk] ctl:" (android/tools/nxctl.sh waits for them)
#if defined(__ANDROID__)
#include "vka.h"
#include "vk_android.h"
#include "vka_switches.h"
#include "vka_buildset.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <zlib.h>
#include <math.h>
#include <sys/stat.h>

_Atomic uint32_t vka_env_gen = 1;   // 1: call sites' zeroed caches read their switch on the first call
// The launcher's environment set (nxlaunch.c, after its setenv lines): a switch read before it (the present thread starts with the window, before the game's environment:
// DM_VK_FSR was read as unset and FSR stayed off until a live change) is read again at its next call
static void sw_log_env(void);
__attribute__((visibility("default"))) void nxhost_env_changed(void) { sw_log_env(); atomic_fetch_add(&vka_env_gen, 1); }

// ---------- Switches ----------
// The switch table (vka_switches.h): the kind an "env" line's switch is, a warning for a DM_VK_* name nothing reads, the "switches" and "logs" commands, and a check of
// each VKA_ENV call site's default at its first read
#define VKS_ROW(n, d, k, g, on, tmp, s) {#n, #d, #k, #g, on, tmp},
static const struct { const char *name, *def, *kind, *group, *on; int tmp; } g_sw[] = {VKS_TABLE(VKS_ROW)};
#undef VKS_ROW
enum { NSW = (int)(sizeof g_sw / sizeof g_sw[0]) };
static int sw_find(const char *key) { for (int i = 0; i < NSW; i++) if (!strcmp(g_sw[i].name, key)) return i; return -1; }
static int sw_at_use(int i) { return !strcmp(g_sw[i].def, "VKS_AT_USE"); }
static double sw_def(int i) {   // row i's default as the call site computes it now (an expression of V: the driver's); NAN when the call site computes it from its own file
    int k = 0;
#define VKS_DEF(n, d, ...) if (i == k++) return (double)(d);
    VKS_TABLE(VKS_DEF)
#undef VKS_DEF
    return NAN;
}
static const char *sw_kind(int i) {
    return g_sw[i].kind[0] == 'r' ? "restart only: takes effect at the next start" : g_sw[i].kind[0] == 'l' ? "live"
         : g_sw[i].kind[0] == 'd' ? "a driver variable: the driver reads it when its first device is made (the next start)" : "set in the environment: live where its reader calls getenv at use";
}
static void sw_check(const char *key, double def) {   // a VKA_ENV call site's first read: silent while its switch has a line with this default
    int i = sw_find(key);
    if (i < 0) { VLOG("switch %s is read but has no line in vka_switches.h", key); return; }
    double t = sw_def(i);
    if (!sw_at_use(i) && t != def && !(isnan(t) && isnan(def))) VLOG("switch %s: default %g at a call site, %g (%s) in vka_switches.h", key, def, t, g_sw[i].def);
}
// The switches set to something else than their default that change what the driver compiles (vka_buildset.h), one NAME=value line each in the table's order; its length
size_t vka_build_switches(char *b, size_t n) {
    size_t m = 0; if (n) b[0] = 0;
    for (int i = 0; i < NSW; i++) {
        const char *v = vkbs_counts(g_sw[i].name, g_sw[i].kind, g_sw[i].group) ? getenv(g_sw[i].name) : NULL; char *e;
        if (!v || !*v || (!sw_at_use(i) && strtod(v, &e) == sw_def(i) && !*e)) continue;
        int w = snprintf(b + m, n - m, "%s=%s\n", g_sw[i].name, v);
        if (w < 0 || (size_t)w >= n - m) { b[m] = 0; break; }
        m += (size_t)w;
    }
    return m;
}
static vka_ctlenv_tab g_env = VKA_CTLENV_INIT;   // the switches set live and the lines queued by the control thread (vka_ctlenv.h)
static _Atomic int g_pending; static _Atomic uint64_t g_pend_frame;
uint64_t vka_frame(void);

static int str_get(const char *key, char *out, size_t n) { return vka_ctlenv_get(&g_env, key, out, n); }   // 1 = set (out holds the value)
int vka_env_str(const char *key, char *out, size_t n) { return str_get(key, out, n); }
const char *vka_env_str_slow(vka_ctlenv_strc *c, uint32_t gen, const char *key) { return vka_ctlenv_str(c, gen, &g_env, key); }   // VKA_ENV_STR (vka.h)
double vka_env_slow(vka_envc *c, const char *key, double def) {
    uint32_t g = atomic_load(&vka_env_gen);   // before the value: a change applied meanwhile makes the next call read again
    char b[256]; double v = str_get(key, b, sizeof b) ? strtod(b, NULL) : def;
    // Refresh the cache only to a newer generation, one thread at a time (gen UINT32_MAX while v is written: readers take this slow path meanwhile); a thread whose g is
    // older than the cache's, or that loses the race, returns its value uncached
    uint32_t cur = atomic_load_explicit(&c->gen, memory_order_relaxed);
    if (cur != UINT32_MAX && (int32_t)(g - cur) > 0 && atomic_compare_exchange_strong_explicit(&c->gen, &cur, UINT32_MAX, memory_order_acquire, memory_order_relaxed)) {
        atomic_store_explicit(&c->v, v, memory_order_relaxed); atomic_store_explicit(&c->gen, g, memory_order_release);
        if (!cur) sw_check(key, def);   // this call site's first read: its switch has a line in vka_switches.h, with this default
    }
    return v;
}


void dm_gfx_ctl_env(const char *key, const char *val) {   // the control thread
    // Only the launcher checks DSP readiness. Live control must never start an unapproved session.
    if (!strcmp(key, "DM_VK_FSR4_NPU") || !strcmp(key, "DM_LSFG_NPU") || !strcmp(key, "DM_FG_ENGINE")) {
        VLOG("ctl: %s requires an accelerator check at game start", key);
        return;
    }
    if (!strncmp(key, "DM_VK_", 6) && sw_find(key) < 0) VLOG("ctl: env %s: warning: no such switch (not in vka_switches.h): nothing reads it, a typo?", key);
    int q = vka_ctlenv_queue(&g_env, key, val);
    if (q < 0) { VLOG("ctl: env %s: key or value too long", key); return; }
    if (!q) { VRED("ctl: env %s=%s dropped: %d other switches are queued for the next frame already (frame %llu now)", key, val, VKA_CTLENV_N, (unsigned long long)vka_frame()); return; }
    atomic_store(&g_pend_frame, vka_frame()); atomic_store(&g_pending, 1);
    VLOG("ctl: env %s=%s queued for the next frame (frame %llu now)", key, val, (unsigned long long)vka_frame());
}
// 3DECKER-NX: frame generation's settings as last asked for, by the in-game panel (nxhost_framegen_request) or a control line; at first the start's. A control line changes
// only the settings it names (AutoTune's DM_LSFG_AUTO_BELOW line put the start's settings back over what the player had picked in the panel). Peanuts Native #3572
static struct { int init, on, mult, target, flow; } g_fg; static pthread_mutex_t g_fgmu = PTHREAD_MUTEX_INITIALIZER;
static int fg_num(const char *k, int def) { char b[64]; return str_get(k, b, sizeof b) ? atoi(b) : def; }
static void fg_init_locked(void) {
    if (g_fg.init) return;
    g_fg.init = 1; g_fg.on = fg_num("DM_LSFG", 0) != 0; g_fg.mult = fg_num("DM_LSFG_MULT", 2); g_fg.target = fg_num("DM_LSFG_TARGET", 0); g_fg.flow = fg_num("DM_LSFG_FLOW", 75);
}
__attribute__((visibility("default"))) void nxhost_framegen_request(int on, int multiplier, int target_rate, int flow_pct) {   // the in-game panel (nxlaunch.c frameGenSet)
    pthread_mutex_lock(&g_fgmu); fg_init_locked(); g_fg.on = on != 0; g_fg.mult = multiplier; g_fg.target = target_rate; g_fg.flow = flow_pct;
    nxhost_framegen_set(on, multiplier, target_rate, flow_pct);   // under g_fgmu, as apply: the two set in the order they took the lock
    pthread_mutex_unlock(&g_fgmu);
}
static int fg_line(const vka_ctlenv_line *l) {   // under g_fgmu: 1 = a frame generation setting, taken into g_fg ("env KEY=": the setting's default)
    int *f = !strcmp(l->key, "DM_LSFG") ? &g_fg.on : !strcmp(l->key, "DM_LSFG_MULT") ? &g_fg.mult : !strcmp(l->key, "DM_LSFG_TARGET") ? &g_fg.target
           : !strcmp(l->key, "DM_LSFG_FLOW") ? &g_fg.flow : NULL;
    if (!f) return 0;
    *f = l->val[0] ? atoi(l->val) : f == &g_fg.mult ? 2 : f == &g_fg.flow ? 75 : 0;
    if (f == &g_fg.on) *f = *f != 0;
    return 1;
}
static void apply(void) {
    static vka_ctlenv_line p[VKA_CTLENV_N]; static int st[VKA_CTLENV_N];   // apply's callers come one at a time
    pthread_mutex_lock(&g_fgmu); fg_init_locked();   // before the lines are applied: the start's settings
    int n = vka_ctlenv_apply(&g_env, p, st), lsfg = 0;   // the override table only: the process environment is not changed (vka_ctlenv.h)
    for (int i = 0; i < n; i++) {
        if (!st[i]) { VRED("ctl: env %s=%s dropped: %d switches are set live already", p[i].key, p[i].val, VKA_CTLENV_N); continue; }
        lsfg |= fg_line(&p[i]);
        if (st[i] && !strcmp(p[i].key, "DM_LSFG_QUALITY")) nxhost_framegen_quality(atoi(p[i].val) != 0);
        int s = sw_find(p[i].key);
        const char *kind = s >= 0 ? sw_kind(s) : !strncmp(p[i].key, "DM_VK_", 6) ? "not in vka_switches.h: nothing reads it"
                         : "live where its reader uses the switch table; a getenv reader takes it at the next start";
        VLOG("ctl: env %s=%s applied at frame %llu (%s)", p[i].key, p[i].val, (unsigned long long)vka_frame(), kind);
    }
    if (lsfg) nxhost_framegen_set(g_fg.on, g_fg.mult, g_fg.target, g_fg.flow);   // under g_fgmu: a panel request in between would be overwritten with these older settings
    pthread_mutex_unlock(&g_fgmu);
    atomic_fetch_add(&vka_env_gen, 1);   // the present reads DM_VK_PRETRANSFORM through VKA_ENV and makes a new swapchain when it changed (vka_present.c)
}
void vka_ctl_sub(void) {   // mtl_sub_begin: the submit lock is held, no submission is being recorded
    if (!atomic_load_explicit(&g_pending, memory_order_relaxed) || vka_frame() == atomic_load(&g_pend_frame)) return;
    atomic_store(&g_pending, 0);
    apply();
}

// ---------- Frame statistics: capture and stats ----------
extern uint64_t vka_n_rp, vka_n_bar;   // vka_draw.c, vka_tex.c
void vka_exec_counts(uint64_t *ops, uint64_t *subs, uint64_t *rec_ns);   // vka_exec.c
double mtl_gpu_ms(uint64_t f);
enum { NREC = 128 };
typedef struct { uint64_t frame, t, draws, skipped, disp, rp, bar, ops, subs, rec_ns; } frec;   // counters at the start of frame
static frec g_rec[NREC];
static vka_skip_counts g_reasons[NREC];
static _Atomic long g_capture; static uint64_t g_cap_from, g_cap_to; static _Atomic int g_stats;
static void snap(frec *r, uint64_t f) {
    r->frame = f; r->t = now_ns(); uint64_t pipes; vka_draw_stats(&r->draws, &r->skipped, &r->disp, &pipes);
    r->rp = vka_n_rp; r->bar = vka_n_bar; vka_exec_counts(&r->ops, &r->subs, &r->rec_ns);
}
static void cap_skips(uint64_t f) {
    static const char *const names[] = {"unbound-shader", "missing-shader", "refused-shader", "compiling", "no-pipeline", "bindings", "render-pass", "state", "other"};
    _Static_assert(sizeof names / sizeof names[0] == VKS_REASONS, "skip reason names");
    const vka_skip_counts *a = &g_reasons[f % NREC], *b = &g_reasons[(f + 1) % NREC];
    for (int op = 0; op < 2; op++) {
        char msg[384]; size_t used = 0;
        for (int i = 0; i < VKS_REASONS && used < sizeof msg; i++) {
            uint64_t n = b->count[op][i] - a->count[op][i];
            if (n) used += (size_t)snprintf(msg + used, sizeof msg - used, " %s=%llu", names[i], (unsigned long long)n);
        }
        if (used) VLOG("ctl: skips frame %llu %s%s", (unsigned long long)f, op ? "dispatch" : "draw", msg);
    }
}
static void cap_line(uint64_t f) {   // frame f, once its GPU time is in (8 frames on)
    const frec *a = &g_rec[f % NREC], *b = &g_rec[(f + 1) % NREC];
    if (a->frame != f || b->frame != f + 1) return;
    VLOG("ctl: capture frame %llu: %.2f ms, %llu draws (%llu skipped), %llu dispatches, %llu render passes, %llu full barriers, %llu clears / copies, %llu submissions; recording %.2f ms, GPU %.2f ms",
         (unsigned long long)f, (b->t - a->t) / 1e6, (unsigned long long)(b->draws - a->draws), (unsigned long long)(b->skipped - a->skipped), (unsigned long long)(b->disp - a->disp),
         (unsigned long long)(b->rp - a->rp), (unsigned long long)(b->bar - a->bar), (unsigned long long)(b->ops - a->ops), (unsigned long long)(b->subs - a->subs),
         (b->rec_ns - a->rec_ns) / 1e6, mtl_gpu_ms(f));
    if (b->skipped != a->skipped) cap_skips(f);
}
static void stats_line(uint64_t f) {
    int n = 60; while (n > 1 && g_rec[(f - (uint64_t)n) % NREC].frame != f - (uint64_t)n) n--;
    const frec *a = &g_rec[(f - (uint64_t)n) % NREC], *b = &g_rec[f % NREC];
    double k = n, gpu = 0; int ng = 0;
    for (uint64_t i = f - (uint64_t)n; i < f; i++) { double g = mtl_gpu_ms(i); if (g >= 0) { gpu += g; ng++; } }
    float fps[5] = {0}; nxhost_fps(fps, 5); uint64_t peak, placed = vka_mem_placed_bytes(&peak), img_gw; int img_n; uint64_t img = vka_tex_mem(&img_n, &img_gw);
    char sw[600] = ""; size_t sn = 0;
    pthread_mutex_lock(&g_env.mu);
    for (int i = 0; i < g_env.novr && sn < sizeof sw; i++) sn += (size_t)snprintf(sw + sn, sizeof sw - sn, " %s=%s", g_env.ovr[i].key, g_env.ovr[i].set ? g_env.ovr[i].val : "(unset)");
    pthread_mutex_unlock(&g_env.mu);
    VLOG("ctl: stats at frame %llu, last %d frames: %.1f fps (%.1f presented), %.2f ms a frame; per frame %.0f draws (%.0f skipped), %.0f dispatches, %.0f render passes, %.0f full barriers, "
         "%.0f clears / copies, %.1f submissions, recording %.2f ms, GPU %.2f ms (%d frames); placed memory %.0f MB (peak %.0f); images %.0f MB (%d; GPU-written %.0f MB, from storage %.0f MB); switches set live:%s",
         (unsigned long long)f, n, fps[0], fps[1], (b->t - a->t) / 1e6 / k, (b->draws - a->draws) / k, (b->skipped - a->skipped) / k, (b->disp - a->disp) / k, (b->rp - a->rp) / k,
         (b->bar - a->bar) / k, (b->ops - a->ops) / k, (b->subs - a->subs) / k, (b->rec_ns - a->rec_ns) / 1e6 / k, ng ? gpu / ng : -1.0, ng, placed / 1e6, peak / 1e6, img / 1e6, img_n, img_gw / 1e6, (img - img_gw) / 1e6, sn ? sw : " none");
    { char ab[400]; vka_tex_alias_stats(ab, sizeof ab); VLOG("ctl: %s", ab); }
    { char cb[700]; vka_tex_cache_stats(cb, sizeof cb); VLOG("ctl: %s", cb); }
    { char im[900]; vka_imem_stats(im, sizeof im); VLOG("ctl: %s", im); }
    { char bs[1000]; vka_tex_big_stats(bs, sizeof bs); if (bs[0]) VLOG("ctl: %s", bs); }
    { char ss[300]; vka_tex_soft_stats(ss, sizeof ss); VLOG("ctl: %s", ss); }
    vka_tex_kind_log();
}
void vka_ctl_frame(uint64_t f) {   // mtl_set_frame: frame f begins
    snap(&g_rec[f % NREC], f);
    long c = atomic_load_explicit(&g_capture, memory_order_relaxed);
    if (c > 0) { if (!g_cap_from) { g_cap_from = f; g_cap_to = f + (uint64_t)c; VLOG("ctl: capture of frames %llu-%llu begins", (unsigned long long)f, (unsigned long long)(g_cap_to - 1)); } atomic_store(&g_capture, 0); }
    if (g_cap_from && f <= g_cap_to) g_rec[f % NREC].skipped = vka_draw_skip_counts(&g_reasons[f % NREC]);
    if (g_cap_from && f >= 9 && f - 9 >= g_cap_from) {   // GPU time is in 8 frames late
        cap_line(f - 9);
        if (f - 9 + 1 >= g_cap_to) { VLOG("ctl: capture done"); g_cap_from = g_cap_to = 0; }
    }
    if (atomic_exchange_explicit(&g_stats, 0, memory_order_relaxed)) stats_line(f);
}

// ---------- Screenshot ----------
// The present thread copies the window texture's crop into a host-visible buffer in the present's command buffer (vka_ctl_shot_record), waits for that submission and hands the
// texels to a thread that writes the PNG (zlib, the NDK's)
static pthread_mutex_t g_smu = PTHREAD_MUTEX_INITIALIZER;
static char g_shot_path[1024]; static _Atomic int g_shot_want;
static VkBuffer g_sbuf; static VkDeviceMemory g_smem; static void *g_smap; static VkDeviceSize g_ssize;
static struct { int on, w, h, fmt, flip; uint64_t frame; } g_rec_shot;
static char g_ctl_dir[1024];
static void ctl_dir(void) {
    if (g_ctl_dir[0]) return;
    const char *c = getenv("DM_CTL"); snprintf(g_ctl_dir, sizeof g_ctl_dir, "%s", c && *c ? c : getenv("HOME") ? getenv("HOME") : "/data/local/tmp/x");
    char *s = strrchr(g_ctl_dir, '/'); if (s) *s = 0;
}
void dm_gfx_shot_at(long k, const char *path) {   // the Mac's "shot <path>" too (k: frames ahead; the next frame here)
    (void)k; pthread_mutex_lock(&g_smu); snprintf(g_shot_path, sizeof g_shot_path, "%s", path ? path : ""); pthread_mutex_unlock(&g_smu); atomic_store(&g_shot_want, 1);
}
static int shot_buf(VkDeviceSize n) {
    if (g_ssize >= n) return 1;
    if (g_sbuf) { vk.vkDestroyBuffer(V.dev, g_sbuf, NULL); vk.vkFreeMemory(V.dev, g_smem, NULL); g_sbuf = VK_NULL_HANDLE; g_smem = VK_NULL_HANDLE; g_ssize = 0; }
    VkBufferCreateInfo bi = {VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO, .size = n, .usage = VK_BUFFER_USAGE_TRANSFER_DST_BIT};
    if (vk.vkCreateBuffer(V.dev, &bi, NULL, &g_sbuf)) return 0;
    VkMemoryRequirements mr; vk.vkGetBufferMemoryRequirements(V.dev, g_sbuf, &mr);
    uint32_t t = vka_mem_type(mr.memoryTypeBits, VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT | VK_MEMORY_PROPERTY_HOST_CACHED_BIT, 0);
    if (t == UINT32_MAX) t = vka_mem_type(mr.memoryTypeBits, VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT, 0);
    VkMemoryAllocateInfo ai = {VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO, .allocationSize = mr.size, .memoryTypeIndex = t};
    if (t == UINT32_MAX || vk.vkAllocateMemory(V.dev, &ai, NULL, &g_smem) || vk.vkBindBufferMemory(V.dev, g_sbuf, g_smem, 0) || vk.vkMapMemory(V.dev, g_smem, 0, VK_WHOLE_SIZE, 0, &g_smap)) {
        if (g_smem) vk.vkFreeMemory(V.dev, g_smem, NULL);
        vk.vkDestroyBuffer(V.dev, g_sbuf, NULL); g_sbuf = VK_NULL_HANDLE; g_smem = VK_NULL_HANDLE; return 0;
    }
    g_ssize = n; return 1;
}
static int shot_bpp(VkFormat f) {
    switch (f) {
    case VK_FORMAT_R8G8B8A8_UNORM: case VK_FORMAT_R8G8B8A8_SRGB: case VK_FORMAT_B8G8R8A8_UNORM: case VK_FORMAT_B8G8R8A8_SRGB: case VK_FORMAT_A2B10G10R10_UNORM_PACK32: return 4;
    case VK_FORMAT_R16G16B16A16_SFLOAT: return 8;
    default: return 0;
    }
}
void vka_ctl_shot_record(VkCommandBuffer cb, vka_img *im, VkFormat fmt, int cx, int cy, int cw, int ch) {   // present thread, before vkEndCommandBuffer
    g_rec_shot.on = 0;
    if (!atomic_load_explicit(&g_shot_want, memory_order_relaxed) || !im || !im->inited) return;
    atomic_store(&g_shot_want, 0);
    if (!fmt) fmt = im->f.vk;   // the window texture's format (vka_present.c present_fmt): the copy gives the bits, read in that format
    int bpp = shot_bpp(fmt);
    if (!bpp || im->samples != 1 || im->aspect != VK_IMAGE_ASPECT_COLOR_BIT) { VLOG("ctl: screenshot: the window texture's format %d is not one the writer takes (RGBA8, BGRA8, RGB10A2, RGBA16F)", im->f.vk); return; }
    if (cx < 0 || cy < 0 || cw <= 0 || ch <= 0 || (uint32_t)(cx + cw) > im->w || (uint32_t)(cy + ch) > im->h) { cx = cy = 0; cw = (int)im->w; ch = (int)im->h; }
    if (!shot_buf((VkDeviceSize)cw * ch * bpp)) { VLOG("ctl: screenshot: no host-visible buffer of %d x %d", cw, ch); return; }
    vka_barrier(cb);
    VkBufferImageCopy r = {0, 0, 0, {VK_IMAGE_ASPECT_COLOR_BIT, 0, 0, 1}, {cx, cy, 0}, {(uint32_t)cw, (uint32_t)ch, 1}};
    vk.vkCmdCopyImageToBuffer(cb, im->img, VK_IMAGE_LAYOUT_GENERAL, g_sbuf, 1, &r);
    VkMemoryBarrier mb = {VK_STRUCTURE_TYPE_MEMORY_BARRIER, .srcAccessMask = VK_ACCESS_TRANSFER_WRITE_BIT, .dstAccessMask = VK_ACCESS_HOST_READ_BIT};
    vk.vkCmdPipelineBarrier(cb, VK_PIPELINE_STAGE_TRANSFER_BIT, VK_PIPELINE_STAGE_HOST_BIT, 0, 1, &mb, 0, NULL, 0, NULL);
    g_rec_shot.on = 1; g_rec_shot.w = cw; g_rec_shot.h = ch; g_rec_shot.fmt = fmt; g_rec_shot.flip = vka_origin_ll(); g_rec_shot.frame = vka_frame();
}
typedef struct { uint8_t *rgb; int w, h; char path[1100]; uint64_t frame; } shot_job;
static void put32(uint8_t *p, uint32_t v) { p[0] = v >> 24; p[1] = v >> 16; p[2] = v >> 8; p[3] = v; }
static void chunk(FILE *f, const char *type, const uint8_t *d, uint32_t n) {
    uint8_t h[8]; put32(h, n); memcpy(h + 4, type, 4); fwrite(h, 1, 8, f); if (n) fwrite(d, 1, n, f);
    uLong c = crc32(0, (const Bytef *)type, 4); if (n) c = crc32(c, d, n); uint8_t cc[4]; put32(cc, (uint32_t)c); fwrite(cc, 1, 4, f);
}
static void *shot_main(void *arg) {
    shot_job *j = arg; pthread_setname_np(pthread_self(), "vk-shot");
    size_t row = (size_t)j->w * 3 + 1, raw = row * (size_t)j->h; uLongf zn = compressBound((uLong)raw);
    uint8_t *flt = malloc(raw), *z = malloc(zn); FILE *f = NULL;
    if (flt && z) {
        for (int y = 0; y < j->h; y++) { flt[row * y] = 0; memcpy(flt + row * y + 1, j->rgb + (size_t)y * j->w * 3, (size_t)j->w * 3); }
        if (compress2(z, &zn, flt, (uLong)raw, 3) == Z_OK && (f = fopen(j->path, "wb"))) {
            static const uint8_t sig[8] = {0x89, 'P', 'N', 'G', '\r', '\n', 0x1a, '\n'}; fwrite(sig, 1, 8, f);
            uint8_t ih[13]; put32(ih, (uint32_t)j->w); put32(ih + 4, (uint32_t)j->h); ih[8] = 8; ih[9] = 2; ih[10] = ih[11] = ih[12] = 0;
            chunk(f, "IHDR", ih, 13); chunk(f, "IDAT", z, (uint32_t)zn); chunk(f, "IEND", NULL, 0);
            fclose(f); chmod(j->path, 0644);
            VLOG("ctl: screenshot of frame %llu, %dx%d → %s", (unsigned long long)j->frame, j->w, j->h, j->path);
        } else VLOG("ctl: screenshot: cannot write %s", j->path);
    }
    free(flt); free(z); free(j->rgb); free(j); return NULL;
}
static uint8_t half8(uint16_t h) {   // an RGBA16F channel, clamped to [0, 1] and sRGB-encoded roughly (gamma 1/2.2)
    uint32_t e = h >> 10 & 31, m = h & 1023; if (h & 0x8000) return 0;
    float v = e == 0 ? m / 16777216.0f : e == 31 ? 1.0f : (1.0f + m / 1024.0f) * (float)(1u << e) / 32768.0f;
    if (!(v > 0)) return 0; if (v >= 1) return 255;
    return (uint8_t)(powf(v, 1 / 2.2f) * 255 + 0.5f);
}
void vka_ctl_shot_done(VkFence fence) {   // present thread, after the present's submission
    if (!g_rec_shot.on) return;
    g_rec_shot.on = 0;
    if (vk.vkWaitForFences(V.dev, 1, &fence, VK_TRUE, 2000000000ull)) { VLOG("ctl: screenshot: the present's copy did not finish in 2 s"); return; }
    int w = g_rec_shot.w, h = g_rec_shot.h, fmt = g_rec_shot.fmt, swap_rb = vka_swap_rb();
    shot_job *j = calloc(1, sizeof *j); uint8_t *rgb = j ? malloc((size_t)w * h * 3) : NULL;
    if (!rgb) { free(j); return; }
    for (int y = 0; y < h; y++) {
        int sy = g_rec_shot.flip ? h - 1 - y : y; uint8_t *d = rgb + (size_t)y * w * 3;
        if (fmt == VK_FORMAT_R16G16B16A16_SFLOAT) {
            const uint16_t *s = (const uint16_t *)g_smap + (size_t)sy * w * 4;
            for (int x = 0; x < w; x++) {
                uint8_t r = half8(s[4 * x]), g = half8(s[4 * x + 1]), b = half8(s[4 * x + 2]);
                d[3 * x] = swap_rb ? b : r; d[3 * x + 1] = g; d[3 * x + 2] = swap_rb ? r : b;
            }
        } else {
            const uint8_t *s = (const uint8_t *)g_smap + (size_t)sy * w * 4;
            for (int x = 0; x < w; x++, s += 4) {
                if (fmt == VK_FORMAT_A2B10G10R10_UNORM_PACK32) {
                    uint32_t p; memcpy(&p, s, 4);
                    uint8_t r = (uint8_t)((p & 1023) >> 2), g = (uint8_t)((p >> 10 & 1023) >> 2), b = (uint8_t)((p >> 20 & 1023) >> 2);
                    d[3 * x] = swap_rb ? b : r; d[3 * x + 1] = g; d[3 * x + 2] = swap_rb ? r : b;
                } else if (fmt == VK_FORMAT_B8G8R8A8_UNORM || fmt == VK_FORMAT_B8G8R8A8_SRGB) {
                    d[3 * x] = swap_rb ? s[0] : s[2]; d[3 * x + 1] = s[1]; d[3 * x + 2] = swap_rb ? s[2] : s[0];
                } else {
                    d[3 * x] = swap_rb ? s[2] : s[0]; d[3 * x + 1] = s[1]; d[3 * x + 2] = swap_rb ? s[0] : s[2];
                }
            }
        }
    }
    j->rgb = rgb; j->w = w; j->h = h; j->frame = g_rec_shot.frame;
    pthread_mutex_lock(&g_smu);
    if (g_shot_path[0]) snprintf(j->path, sizeof j->path, "%s", g_shot_path);
    else { ctl_dir(); snprintf(j->path, sizeof j->path, "%s/ctl-shot-%llu.png", g_ctl_dir, (unsigned long long)j->frame); }
    pthread_mutex_unlock(&g_smu);
    pthread_t th; if (pthread_create(&th, NULL, shot_main, j)) { free(rgb); free(j); return; }
    pthread_detach(th);
}

// An RGB8 picture to a PNG, on the caller's thread (frame generation's DM_LSFG_DUMP); 1 = written
int vka_png_rgb(const char *path, const uint8_t *rgb, int w, int h) {
    size_t row = (size_t)w * 3 + 1, raw = row * (size_t)h; uLongf zn = compressBound((uLong)raw);
    uint8_t *flt = malloc(raw), *z = malloc(zn); FILE *f = NULL; int ok = 0;
    if (flt && z) {
        for (int y = 0; y < h; y++) { flt[row * y] = 0; memcpy(flt + row * y + 1, rgb + (size_t)y * w * 3, (size_t)w * 3); }
        if (compress2(z, &zn, flt, (uLong)raw, 1) == Z_OK && (f = fopen(path, "wb"))) {
            static const uint8_t sig[8] = {0x89, 'P', 'N', 'G', '\r', '\n', 0x1a, '\n'}; fwrite(sig, 1, 8, f);
            uint8_t ih[13]; put32(ih, (uint32_t)w); put32(ih + 4, (uint32_t)h); ih[8] = 8; ih[9] = 2; ih[10] = ih[11] = ih[12] = 0;
            chunk(f, "IHDR", ih, 13); chunk(f, "IDAT", z, (uint32_t)zn); chunk(f, "IEND", NULL, 0);
            ok = !ferror(f); if (fclose(f)) ok = 0; chmod(path, 0644);
        }
    }
    free(flt); free(z); return ok;
}
const char *vka_ctl_dir(void) { ctl_dir(); return g_ctl_dir; }   // the folder of DM_CTL's file (the app's external files folder on Android)

// ---------- The switch table's commands ----------
static void sw_groups(char *b, size_t n, int logs) {   // the table's groups (with a group log switch, for logs), each after a space
    size_t m = 0; b[0] = 0;
    for (int i = 0; i < NSW; i++) {
        if (logs && !g_sw[i].on[0]) continue;
        int seen = 0; for (int j = 0; j < i && !seen; j++) seen = (!logs || g_sw[j].on[0]) && !strcmp(g_sw[j].group, g_sw[i].group);
        if (!seen && m < n) m += (size_t)snprintf(b + m, n - m, " %s", g_sw[i].group);
    }
}
static void sw_print(const char *f) {   // "switches [f]": every switch, group f's, the group log switches ("log") or the hunt-only ones ("tmp")
    int n = 0;
    for (int i = 0; i < NSW; i++) {
        const typeof(g_sw[0]) *r = &g_sw[i];
        if (*f && strcmp(f, r->group) && !(!strcmp(f, "log") && r->on[0]) && !(!strcmp(f, "tmp") && r->tmp)) continue;
        char v[256], d[32] = "at use"; int at = sw_at_use(i), set = str_get(r->name, v, sizeof v);
        if (!at) snprintf(d, sizeof d, "%g", sw_def(i));
        int x = !at && strcmp(d, r->def);   // an expression (or a literal written otherwise): shown after its value
        VLOG("ctl: switch %s = %s, default %s%s%s%s, %s, %s%s%s%s", r->name, set ? v : "unset", d, x ? " (" : "", x ? r->def : "", x ? ")" : "", r->kind, r->group,
             r->on[0] ? ", log on=" : "", r->on, r->tmp ? ", temporary" : "");
        n++;
    }
    char g[300] = ""; if (!n) sw_groups(g, sizeof g, 0);
    VLOG("ctl: switches: %d listed%s%s%s%s", n, *f ? " in " : "", f, n ? "" : "; groups:", g);
}
// "logs <g|all> on|off": log group g's lines (dm.h "Log groups") at once, and its log switches here to their "on" value, or to 0, queued as "env" lines
static void sw_logs(const char *g, int on) {
    int all = !strcmp(g, "all"), lg = all ? DM_LG_N : dm_log_group(g, strlen(g)), n = 0;
    if (lg >= 0) {
        uint32_t b = all ? (1u << DM_LG_N) - 1 : 1u << lg; dm_log_on(0);   // (DM_LOG read first, so it cannot overwrite this change later)
        if (on) __atomic_fetch_or(&dm_log_mask, b, __ATOMIC_RELAXED); else __atomic_fetch_and(&dm_log_mask, ~b, __ATOMIC_RELAXED);
    }
    for (int i = 0; i < NSW; i++) if (g_sw[i].on[0] && (all || !strcmp(g_sw[i].group, g))) { dm_gfx_ctl_env(g_sw[i].name, on ? g_sw[i].on : "0"); n++; }
    if (lg < 0 && !n) { VLOG("ctl: logs: no log group %s (\"logs\" lists them)", g); return; }
    VLOG("ctl: logs %s %s: its lines %s, %d log switches queued", g, on ? "on" : "off", lg >= 0 ? (on ? "on" : "off") : "(not a log group)", n);
}
static void sw_logs_list(void) {   // "logs": which log groups are on
    char b[2][300]; size_t m[2] = {0, 0}; b[0][0] = b[1][0] = 0; dm_log_on(0);
#define DM_LG_SHOW(g) { int k = !LOG_ON(g); if (m[k] < sizeof b[k]) m[k] += (size_t)snprintf(b[k] + m[k], sizeof b[k] - m[k], " %s", #g); }
    DM_LOG_GROUPS(DM_LG_SHOW)
#undef DM_LG_SHOW
    VLOG("ctl: logs: on:%s; off:%s", m[0] ? b[0] : " none", m[1] ? b[1] : " none");
}
// The launcher's environment is set (nxhost_env_changed): DM_LOG read again. It gives only the groups' always-on lines (DM_LOG=all: the log a run wrote before log
// groups), not their log switches, so a measured run with it costs what it did; "logs <group> on" while the game runs adds those
static void sw_log_env(void) { dm_log_init(); }

// ---------- Commands ----------
int dm_gfx_ctl(const char *line) {   // the control thread (hle_hid.c ctl_main): 1 = a replay command, taken
    if (!strncmp(line, "capture", 7) && (!line[7] || line[7] == ' ')) {
        long n = line[7] ? atol(line + 8) : 60; if (n <= 0) n = 60; if (n > NREC - 16) n = NREC - 16;
        if (g_cap_from) { VLOG("ctl: capture: one is running (frames %llu-%llu)", (unsigned long long)g_cap_from, (unsigned long long)(g_cap_to - 1)); return 1; }
        atomic_store(&g_capture, n); VLOG("ctl: capture of the next %ld frames queued", n); return 1;
    }
    if (!strncmp(line, "screenshot", 10) && (!line[10] || line[10] == ' ')) {
        const char *p = line[10] ? line + 11 : ""; while (*p == ' ') p++;
        dm_gfx_shot_at(1, p); VLOG("ctl: screenshot of the next frame queued%s%s", *p ? " → " : "", p); return 1;
    }
    if (!strncmp(line, "switches", 8) && (!line[8] || line[8] == ' ')) { const char *f = line + 8; while (*f == ' ') f++; sw_print(f); return 1; }
    if (!strcmp(line, "logs")) { sw_logs_list(); return 1; }
    if (!strncmp(line, "logs ", 5)) {
        char g[32], v[8];
        if (sscanf(line + 5, "%31s %7s", g, v) == 2 && (!strcmp(v, "on") || !strcmp(v, "off"))) sw_logs(g, v[1] == 'n');
        else VLOG("ctl: logs: want \"logs <group|all> on|off\" (\"logs\" lists the groups)");
        return 1;
    }
    if (!strcmp(line, "stats")) { atomic_store(&g_stats, 1); return 1; }
    return 0;
}
#endif
