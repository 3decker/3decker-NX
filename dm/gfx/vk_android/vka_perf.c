// CPU scheduling for the replay on Android: what Apple's time-constraint policy does for nvn_mtl.m's present thread (hle_nvn.c set_time_constraint_comp), here an ADPF
// performance hint session (APerformanceHint_*, Android 13): the threads that carry a frame (the game's submitting and presenting threads, the replay's present and completion
// threads) are in one session whose target is the present period, and each frame reports how long the submitting thread worked on it (its CPU time between two presents).
// The system then keeps the clocks those threads need, and moves them to faster cores, instead of ramping down between frames and back up late (the frame-to-frame swings on the
// SM8850 phone). The replay's own threads also run at THREAD_PRIORITY_URGENT_DISPLAY (nice -8). DM_VK_ADPF=0 turns the session off.
// The entry points are looked up at run time: libandroid has them from API 33, setThreads from 34.
// From API 35 the report also carries the frame's GPU time (APerformanceHint_reportActualWorkDuration2, AWorkDuration_setActualGpuDurationNanos): the GPU's governor sees
// the frame's GPU work against the target instead of only its busy percentage (on the SM8850 phone the same replayed frame took 35 ms of GPU time right after a busy
// stretch and 94-98 ms after 2.6 s of idle GPU: its clock follows load). DM_VK_ADPF_GPU=0 (live) reports CPU time only
#if defined(__ANDROID__)
#include "vka.h"
#include "vka_rectime.h"
#include "vka_lfwait.h"
#include <dlfcn.h>
#include <stdlib.h>
#include <sys/resource.h>
#include <time.h>
#include <stdio.h>
#include <unistd.h>
#include <dirent.h>
#include <string.h>
#include <pthread.h>
#include "../../host/off_frame.h"
#include <sched.h>
#include <stdatomic.h>
#include <android/api-level.h>
#include "vka_pace.h"   // 3DECKER-NX: vkpace_span_pct (span_pct below; the pace line's parts further down)
uint64_t vka_frame(void); double mtl_gpu_ms(uint64_t f);

typedef struct APerformanceHintManager APerformanceHintManager;
typedef struct APerformanceHintSession APerformanceHintSession;
static struct {
    APerformanceHintManager *(*get)(void);
    APerformanceHintSession *(*create)(APerformanceHintManager *, const int32_t *, size_t, int64_t);
    int (*target)(APerformanceHintSession *, int64_t);
    int (*report)(APerformanceHintSession *, int64_t);
    int (*threads)(APerformanceHintSession *, const int32_t *, size_t);
    void (*close)(APerformanceHintSession *);
    void *(*wd_create)(void); void (*wd_release)(void *); void (*wd_start)(void *, int64_t); void (*wd_total)(void *, int64_t); void (*wd_cpu)(void *, int64_t);
    void (*wd_gpu)(void *, int64_t); int (*report2)(APerformanceHintSession *, void *);
    // API 36: a session made from a creation config, marked as part of the graphics pipeline (the frame's work, CPU and GPU, rather than any thread's); the feature query
    void *(*cfg_create)(void); void (*cfg_release)(void *); void (*cfg_tids)(void *, const int32_t *, size_t); void (*cfg_target)(void *, int64_t); void (*cfg_pipeline)(void *, _Bool);
    int (*create_cfg)(APerformanceHintManager *, void *, APerformanceHintSession **); _Bool (*feature)(int);
    int (*pe)(APerformanceHintSession *, _Bool);   // 3DECKER-NX: APerformanceHint_setPreferPowerEfficiency (API 35), DM_VK_ADPF_EFFICIENT
} H;
static pthread_mutex_t g_mu = PTHREAD_MUTEX_INITIALIZER;
static APerformanceHintSession *g_s; static int g_state;   // 0 not tried, 1 usable, -1 not available / off
enum { MAXT = 16 };
static int32_t g_tid[MAXT]; static int g_nt, g_dirty;
static int64_t g_target = 16666667;
static int rd_long_bg(const char *p, long *v) { FILE *f = fopen(p, "re"); if (!f) return 0; int ok = fscanf(f, "%ld", v) == 1; fclose(f); return ok; }

static void avail_init(void) {
    g_state = -1;
    const char *e = getenv("DM_VK_ADPF"); if (e && !atoi(e)) { VLOG("DM_VK_ADPF=0: no performance hint session"); return; }
    void *h = dlopen("libandroid.so", RTLD_NOW);
    if (!h) return;
    H.get = dlsym(h, "APerformanceHint_getManager"); H.create = dlsym(h, "APerformanceHint_createSession"); H.target = dlsym(h, "APerformanceHint_updateTargetWorkDuration");
    H.report = dlsym(h, "APerformanceHint_reportActualWorkDuration"); H.threads = dlsym(h, "APerformanceHint_setThreads"); H.close = dlsym(h, "APerformanceHint_closeSession");
    H.wd_create = dlsym(h, "AWorkDuration_create"); H.wd_release = dlsym(h, "AWorkDuration_release"); H.wd_start = dlsym(h, "AWorkDuration_setWorkPeriodStartTimestampNanos");
    H.wd_total = dlsym(h, "AWorkDuration_setActualTotalDurationNanos"); H.wd_cpu = dlsym(h, "AWorkDuration_setActualCpuDurationNanos");
    H.wd_gpu = dlsym(h, "AWorkDuration_setActualGpuDurationNanos"); H.report2 = dlsym(h, "APerformanceHint_reportActualWorkDuration2");
    if (!H.get || !H.create || !H.target || !H.report || !H.get()) { VRED("no ADPF performance hint manager: the frame's threads run on the default governor"); return; }
    H.cfg_create = dlsym(h, "ASessionCreationConfig_create"); H.cfg_release = dlsym(h, "ASessionCreationConfig_release"); H.cfg_tids = dlsym(h, "ASessionCreationConfig_setTids");
    H.cfg_target = dlsym(h, "ASessionCreationConfig_setTargetWorkDurationNanos"); H.cfg_pipeline = dlsym(h, "ASessionCreationConfig_setGraphicsPipeline");
    H.create_cfg = dlsym(h, "APerformanceHint_createSessionUsingConfig"); H.feature = dlsym(h, "APerformanceHint_isFeatureSupported");
    H.pe = dlsym(h, "APerformanceHint_setPreferPowerEfficiency");   // 3DECKER-NX
    if (H.feature) {   // APerformanceHintFeature in the NDK's order: sessions, power efficiency, surface binding, graphics pipeline, auto CPU, auto GPU
        static const char *const nm[] = {"sessions", "power efficiency", "surface binding", "graphics pipeline", "auto CPU", "auto GPU"};
        char b[160]; size_t o = 0; for (int i = 0; i < 6 && o < sizeof b; i++) o += (size_t)snprintf(b + o, sizeof b - o, "%s%s %d", i ? "," : "", nm[i], (int)H.feature(i));
        VLOG("ADPF features: %s; report with GPU time %s", b, H.report2 && H.wd_gpu ? "yes" : "no");
    }
    g_state = 1;
}
// Looked up once: a thread that came while another was still looking returned with nothing and never joined the session; pthread_once also publishes H to every caller
static int avail(void) { static pthread_once_t once = PTHREAD_ONCE_INIT; pthread_once(&once, avail_init); return g_state > 0; }
static void session_update(void) {   // g_mu held
    if (!g_dirty || !g_nt) return;
    g_dirty = 0;
    if (g_s && H.threads && !H.threads(g_s, g_tid, (size_t)g_nt)) return;
    if (g_s && H.close) H.close(g_s);
    g_s = NULL; int pipe = 0;
    // DM_VK_ADPF_PIPELINE=0 (restart with the session; default 1): a plain session. With 1 (API 36) the session is made as part of the graphics pipeline, whose reported
    // GPU time is the platform's input for the GPU's clock as well; a session the platform refuses as one (it limits graphics pipeline threads) is made plainly
    if (H.cfg_create && H.cfg_tids && H.cfg_target && H.cfg_pipeline && H.create_cfg && VKA_ENV("DM_VK_ADPF_PIPELINE", 1)) {
        void *c = H.cfg_create();
        if (c) { H.cfg_tids(c, g_tid, (size_t)g_nt); H.cfg_target(c, g_target); H.cfg_pipeline(c, 1);
                 // PEANUTS(upstream-candidate): plain ADPF fallback is expected when the platform refuses the graphics-pipeline flag; real session creation failure still logs VRED below
                 int r = H.create_cfg(H.get(), c, &g_s); if (r || !g_s) { static int n; if (n++ < 2) VLOG("ADPF graphics pipeline session of %d threads not made (%d): a plain one", g_nt, r); g_s = NULL; } else pipe = 1;
                 if (H.cfg_release) H.cfg_release(c); }
    }
    if (!g_s) g_s = H.create(H.get(), g_tid, (size_t)g_nt, g_target);
    if (!g_s) { static int n; if (n++ < 2) VRED("ADPF session of %d threads not made", g_nt); }
    else VLOG("ADPF session%s: %d threads, target %.2f ms", pipe ? " (graphics pipeline)" : "", g_nt, g_target / 1e6);
    if (g_s && VKA_ENV("DM_VK_ADPF_EFFICIENT", 0)) {   // 3DECKER-NX: Battery saver (the launcher passes 1): the session's threads prefer power efficiency (API 35)
        static int said; int r = H.pe ? H.pe(g_s, 1) : -1;
        if (!said++) { if (H.pe) VLOG("ADPF: the session prefers power efficiency (DM_VK_ADPF_EFFICIENT=1): %d", r); else VLOG("ADPF: DM_VK_ADPF_EFFICIENT=1, but this Android has no APerformanceHint_setPreferPowerEfficiency (API 35)"); }
    }
}
// The calling thread takes part in frames: into the session (once)
void vka_perf_thread(int nice) {
    static __thread int in;   // 1: in the session (or there is none), 2: priority set, the session was full
    if (in == 1) return;
    if (nice && !in) setpriority(PRIO_PROCESS, 0, nice);
    in = avail() ? 2 : 1;
    if (in == 1) return;
    int32_t t = (int32_t)gettid();
    pthread_mutex_lock(&g_mu);
    int k = 0; while (k < g_nt && g_tid[k] != t) k++;
    if (k == g_nt && g_nt < MAXT) { g_tid[g_nt++] = t; g_dirty = 1; }
    if (k < g_nt) in = 1;
    session_update();
    pthread_mutex_unlock(&g_mu);
}
// 3DECKER-NX: DM_VK_ADPF_BG (restart; default 0; 1 under DM_VK_POWER_SAVE=1 on Android 15+ / API 35): the background shader threads (the optimizer vk-psopt, the prewarm vk-prewarm and
// vk-cswarm, the asynchronous vk-psoasync, vk-psopre and vk-cslane; not the start-up "Preparing shaders" vk-psoprep the player waits for) join a second ADPF session that
// prefers power efficiency (APerformanceHint_setPreferPowerEfficiency): the system may run them on efficient cores at lower clocks, so a burst of compiles warms the phone less
// and leaves the frame's threads their cores. That session reports no work, and is told of no
// burst (APerformanceHint_notifyWorkloadSpike asks for higher clocks, the opposite of what it is for). The price: a missing pipeline can take longer to come. Where it cannot be made (below API 35, no ADPF, DM_VK_ADPF=0) the threads are pinned to the cores
// below the fastest cluster instead, as the Mali engine's DM_VK_COMPILER_BG_CORES. DM_VK_ADPF_BG=0: neither (the threads as before: nice 10, any core). One line
// "ADPF background session: N threads, power efficiency 1" whenever a thread joins (the first 8). Not measured on a phone
static pthread_mutex_t g_bgmu = PTHREAD_MUTEX_INITIALIZER;
static APerformanceHintSession *g_bg; static int32_t g_bgtid[MAXT]; static int g_bgn, g_bgstate;   // g_bgstate 0 not tried, 1 session, 2 pinning, -1 off
static uint32_t g_bgcores;
static void bg_cores_init(void) {   // the cores whose top clock is below the fastest one's
    int top = -1, mf[32];
    for (int c = 0; c < 32; c++) { char p[96]; long v = -1; snprintf(p, sizeof p, "/sys/devices/system/cpu/cpu%d/cpufreq/cpuinfo_max_freq", c); mf[c] = rd_long_bg(p, &v) ? (int)v : -1; if (mf[c] > top) top = mf[c]; }
    if (top > 0) for (int c = 0; c < 32; c++) if (mf[c] > 0 && mf[c] < top) g_bgcores |= 1u << c;
}
static int bg_alive(int32_t t) { char p[48]; snprintf(p, sizeof p, "/proc/self/task/%d", (int)t); return access(p, F_OK) == 0; }
void vka_perf_bg_thread(void) {
    static __thread int in; if (in) return; in = 1;
    pthread_mutex_lock(&g_bgmu);
    if (!g_bgstate) {
        int api = android_get_device_api_level();
        if (!VKA_ENV("DM_VK_ADPF_BG", api >= 35 && VKA_ENV("DM_VK_POWER_SAVE", 0) > 0)) g_bgstate = -1;
        else if (avail() && H.pe && H.create) g_bgstate = 1;
        else { bg_cores_init(); g_bgstate = g_bgcores ? 2 : -1; VLOG("ADPF background session: not on this phone (API %d%s): background compiles pinned to cpus %#x", api, avail() ? ", no power efficiency" : ", no ADPF", g_bgcores); }
    }
    int32_t me = (int32_t)gettid();
    if (g_bgstate == 2) { cpu_set_t cs; CPU_ZERO(&cs); for (int c = 0; c < 32; c++) if (g_bgcores >> c & 1) CPU_SET(c, &cs); sched_setaffinity(0, sizeof cs, &cs); }
    else if (g_bgstate == 1) {
        int k = 0; for (int i = 0; i < g_bgn; i++) if (g_bgtid[i] != me && bg_alive(g_bgtid[i])) g_bgtid[k++] = g_bgtid[i];   // (threads that ended leave)
        g_bgn = k; if (g_bgn < MAXT) g_bgtid[g_bgn++] = me;
        int ok = 0;
        if (g_bg && H.threads) ok = !H.threads(g_bg, g_bgtid, (size_t)g_bgn);
        if (!ok) { if (g_bg && H.close) H.close(g_bg); g_bg = H.create(H.get(), g_bgtid, (size_t)g_bgn, 33333333); ok = g_bg != NULL; }
        int pe = ok ? H.pe(g_bg, 1) : -1;
        static int said; if (said < 8) { said++; if (ok) VLOG("ADPF background session: %d threads, power efficiency %d", g_bgn, pe == 0); else VRED("ADPF background session of %d threads not made", g_bgn); }
    }
    pthread_mutex_unlock(&g_bgmu);
}
// Once per frame, on the thread that presents (mtl_present): the present period the game asked for, and this thread's CPU time since its last present as the work done
// DM_VK_ADPF_SPAN=p (live; default 0 = off): the reports with GPU time say how long the frame's work took, not how long the frame was shown. Without it the total
// duration of each report is the wall time between two presents, which is the present period itself: every report reads "exactly on target" whatever the work took
// (DKB's 20 ms of recording at 30 fps, or 36 ms at a 2 GHz cap that put it at 20 fps), so the session can neither see slack to give back nor a frame it is about to
// miss. With p > 0 the report is the newest frame whose GPU work is done: its start the replay's start of recording its first submission, its total that start to
// the GPU end of its last submission (vka_exec.c, the same span as the adaptive GPU clock floor; the game's frame-rate controller measures about the same), CPU the
// replay thread's time, GPU its busy time; the target p % of the period, at most 33.3 ms (so a game the controller dropped to 20 fps still aims at 30: with the 50 ms
// period as target the session would lower the clocks until the frame took 50 ms and keep it there). Each frame is reported once. Not phone-checked (STUTTER-TEST.md)
// Since 2026-11-05 the period is the game's shortest (vka_dev.c vka_floor_period_ns: 16.7 ms unless the game asked for less, or DM_VK_GPU_FLOOR_PERIOD), not the current
// one capped at 33.3 ms: at 30 fps a frame the controller could only take back to 60 fps once it fits in a vsync. Unset (-1), DM_VK_ADPF_SPAN is 100 when the session is
// the GPU clock floor (vka_floor_adpf: neither VK_QCOM_queue_perf_hint nor the KGSL constraint) and 0 otherwise. With the queue hint or KGSL as the floor the session still
// sets the CPU clocks and cores of the replay's threads, and the old reports read a frame recorded in 30 ms at 20 fps as on target against the 50 ms period; whether that
// holds the frame rate low after the phone cools is open (peanuts-docs/reference/frame-rate.md "A dynamic interval that does not step back up after the phone cools on the Vulkan
// replay"): DM_VK_ADPF_SPAN=100 was that A/B arm (DM_VK_POWER_SAVE=1 takes it with any floor, below)
int64_t vka_cap_period_clamp(int64_t ns);   // PEANUTS: the active frame cap's period as the shortest (vka_dev.c, the GPU floor's rule too)
// 3DECKER-NX: under DM_VK_POWER_SAVE=1 (off by default) the span is the default whenever a GPU clock floor is on (vka_floor_on: the queue hint and KGSL too, not only the ADPF floor; vkpace_span_pct), so
// a light frame reads as the slack it has and the session can lower the clocks of the frame's CPU threads; 0 with no floor (DM_VK_GPU_FLOOR=0: Settings' Off, Battery saver).
// Not measured on a phone. The Switch 2 engine made the same choice opt-in again (Keep GPU clock up, DM_VK_ADPF_SPAN_ANY) after it held the GPU clock higher in menus on an
// Adreno 830 with the system driver (572 -> 986 MHz, s2 vka_perf.c): watch the GPU MHz of the pace line in menus. DM_VK_ADPF_SPAN=0 gives the old reports
// 3DECKER-NX: unset, it is 100 as well while a frame cap the player chose holds the game below its own rate (vka_dev.c vka_cap_holds, DM_VK_ADPF_CAP): the target is then the cap's
// whole period, and the session sees the time the cap leaves. Not measured here (the author of the idea: 10.2 -> 8.6 W at 30 fps, one game, an Adreno 840 tablet)
static int span_pct(void) { int vka_floor_on(void), vka_floor_adpf(void), vka_cap_holds(void); return vkpace_span_pct(VKA_ENV("DM_VK_ADPF_SPAN", -1), (VKA_ENV("DM_VK_POWER_SAVE", 0) > 0 ? vka_floor_on() : vka_floor_adpf()) || vka_cap_holds()); }
static int64_t span_target(double period_s, int pct) { (void)period_s; int64_t vka_floor_period_ns(void); return vka_floor_period_ns() * pct / 100; }
uint64_t vka_floor_span_of(uint64_t f); uint64_t vka_frame_start_ns(uint64_t f); uint64_t now_ns(void);
static void pace_tick(double period_s);
void vka_perf_frame(double period_s) {
    pace_tick(period_s);
    if (period_s > 0.004 && period_s < 0.2) {   // the shortest period the game asked for (vka_dev.c vka_floor_period_ns)
        // PEANUTS: a period counts once 60 presents in a row asked for it (within 2 %): a single present at one vsync of a 120 Hz tick (8.3 ms) during a menu or a load
        // had set the GPU floor's period for the rest of the session, so DM_VK_GPU_FLOOR_AUTO aimed at 8.3 ms in a game presenting every 16.7 ms (Super Mario Bros.
        // Wonder on the Thor, 2026-11-30); a game that steps between intervals holds each for far longer than 60 presents
        static int64_t cand; static int run;
        extern _Atomic int64_t vka_period_min_ns, vka_period_now_ns; int64_t p = (int64_t)(period_s * 1e9), m = atomic_load_explicit(&vka_period_min_ns, memory_order_relaxed);
        if (cand && p >= cand - cand / 50 && p <= cand + cand / 50) run++; else { cand = p; run = 1; }
        if (run >= 60 && (!m || cand < m)) atomic_store_explicit(&vka_period_min_ns, cand, memory_order_relaxed);
        if (run >= 60) atomic_store_explicit(&vka_period_now_ns, cand, memory_order_relaxed);   // 3DECKER-NX: vka_cap_holds
    }
    if (!avail()) return;
    vka_perf_thread(0);
    static __thread int64_t last; struct timespec ts; clock_gettime(CLOCK_THREAD_CPUTIME_ID, &ts);
    int64_t c = (int64_t)ts.tv_sec * 1000000000ll + ts.tv_nsec, work = last ? c - last : 0; last = c;
    static __thread int64_t wlast; clock_gettime(CLOCK_MONOTONIC, &ts); int64_t w = (int64_t)ts.tv_sec * 1000000000ll + ts.tv_nsec, w0 = wlast; wlast = w;
    int64_t gpu = 0;   // the newest frame whose GPU time is in (it comes in a few frames late)
    int64_t s_start = 0, s_total = 0;   // DM_VK_ADPF_SPAN: that frame's start (CLOCK_MONOTONIC) and its span
    int with_gpu = H.report2 && H.wd_create && H.wd_gpu && VKA_ENV("DM_VK_ADPF_GPU", 1), pct = with_gpu ? span_pct() : 0;   // (the span goes in the reports with GPU time only)
    if (with_gpu) {
        static __thread uint64_t reported; uint64_t f = vka_frame();
        for (uint64_t k = 2; k < 14 && k < f; k++) {
            uint64_t g = f - k; double gm = mtl_gpu_ms(g); if (!(gm > 0)) continue;
            if (!pct) { gpu = (int64_t)(gm * 1e6); break; }
            if (g <= reported) break;   // reported already: nothing newer is in
            uint64_t sp = vka_floor_span_of(g), st = vka_frame_start_ns(g), now = now_ns();
            if (!sp || !st || st > now || now - st > 2000000000ull) continue;
            gpu = (int64_t)(gm * 1e6); s_total = (int64_t)sp; s_start = w - (int64_t)(now - st); reported = g;
            break;
        }
    }
    int64_t tgt = pct ? span_target(period_s, pct) : vka_cap_period_clamp(period_s > 0.004 && period_s < 0.2 ? (int64_t)(period_s * 1e9) : 16666667);   // PEANUTS: the frame cap's period for the GPU floor and ADPF (0.1.8)
    pthread_mutex_lock(&g_mu);
    session_update();
    if (g_s && tgt != g_target) { g_target = tgt; H.target(g_s, tgt); VLOG("ADPF target %.2f ms", tgt / 1e6); }
    if (g_s && pct) {
        if (gpu > 0 && s_total > 0 && s_start > 0) {
            static void *wd; if (!wd) wd = H.wd_create();
            if (wd) { H.wd_start(wd, s_start); H.wd_total(wd, s_total); H.wd_cpu(wd, work > 0 ? work : 0); H.wd_gpu(wd, gpu);
                      int r = H.report2(g_s, wd); static int nl; if (r && nl++ < 3) VRED("ADPF report of the frame's span: %d", r); else if (!r && !nl++) VLOG("ADPF: frames report their span (%.2f ms, GPU %.2f ms) against %.2f ms (DM_VK_ADPF_SPAN=%d)", s_total / 1e6, gpu / 1e6, tgt / 1e6, pct); }
        }
    } else if (g_s && gpu > 0 && w0 && w > w0) {
        static void *wd; if (!wd) wd = H.wd_create();
        if (wd) { H.wd_start(wd, w0); H.wd_total(wd, w - w0); H.wd_cpu(wd, work > 0 ? work : 0); H.wd_gpu(wd, gpu);
                  int r = H.report2(g_s, wd); static int nl; if (r && nl++ < 3) VRED("ADPF report with GPU time: %d", r); else if (!r && !nl++) VLOG("ADPF: frames report their GPU time (%.2f ms)", gpu / 1e6); }
    } else if (g_s && work > 0) H.report(g_s, work);
    pthread_mutex_unlock(&g_mu);
}
// ---------- The pace line (vka_pace.h) ----------
// DM_VK_PACE_LOG=<ms> (live; default 5000, 0 off): every that many ms, on the replay thread at a present, one line with what decides a dynamic interval's frame rate:
//   [vk] pace up to frame F (5.0 s): interval 2 60 %, 3 40 %; 24.1 fps; GPU busy p50/p90 31.2/40.3 ms, recording start to GPU end p50/p90 48.0/60.1 ms; replay recording
//   32.0 ms a frame (its CPU 21.0), 21000 draws; GPU clock floor KGSL 100 % (0); ADPF span against 16.7 ms; window 30 fps, panel 30.00 Hz; thermal 3, headroom nan; CPU MHz 2745/3628 3129/4608; GPU MHz 680/680
// The game's controller (DKB main+0x204a18) steps up only once its measure of a frame (start to GPU end, about the span here) fits the faster interval, so the line tells
// a frame that cannot fit (the span, the recording or the GPU time over the period of the next faster interval) from one held by the clocks: the floor, ADPF, the thermal
// status (AThermal_getCurrentThermalStatus: 0 none, 1 light, 2 moderate, 3 severe, 4 critical) and the CPU and GPU clocks (cpufreq policies, KGSL: now / cap). The window's rate and the
// panel's refresh show whether the panel runs below the game's rate (vka_present.c frame_rate, DM_VK_FRAME_RATE_HOLD)
#include "vka_pace.h"
void vka_worker_waits(uint64_t *room_ns, uint64_t *sub_ns); uint64_t vka_worker_sub_cpu(void); void mtl_stats(uint64_t *passes, uint64_t *draws);
const char *vka_floor_state(int *pct, int *res); void vka_present_rates(int *fps, double *hz);
static void *th_mgr; static int (*th_st)(void *); static float (*th_hr)(void *, int);   // PEANUTS: the thermal manager, looked up once (th_status)
static void th_look(void) { void *h = dlopen("libandroid.so", RTLD_NOW); void *(*acq)(void) = h ? (void *(*)(void))dlsym(h, "AThermal_acquireManager") : NULL;
    if (acq) { th_mgr = acq(); th_st = (int (*)(void *))dlsym(h, "AThermal_getCurrentThermalStatus"); th_hr = (float (*)(void *, int))dlsym(h, "AThermal_getThermalHeadroom"); } }
static int th_status(void) { static pthread_once_t once = PTHREAD_ONCE_INIT; pthread_once(&once, th_look); return th_mgr && th_st ? th_st(th_mgr) : -1; }   // PEANUTS: once, from any thread
// 3DECKER-NX: the thermal status (AThermal_getCurrentThermalStatus, Android 11+: 0 none, 1 light, 2 moderate, 3 severe, 4 critical; -1 not available) for the
// background compiles' thermal guard (vka_pso.c DM_VK_THERMAL_BG), read at most once a second (a binder call) by whichever thread asks
int vka_thermal_status(void) {
    static _Atomic int cached = -1; static _Atomic uint64_t at;
    struct timespec ts; clock_gettime(CLOCK_MONOTONIC, &ts); uint64_t t = (uint64_t)ts.tv_sec * 1000000000ull + (uint64_t)ts.tv_nsec + 1, a = atomic_load_explicit(&at, memory_order_relaxed);
    if (!a || t - a >= 1000000000ull) { atomic_store_explicit(&at, t, memory_order_relaxed); atomic_store_explicit(&cached, th_status(), memory_order_relaxed); }
    return atomic_load_explicit(&cached, memory_order_relaxed);
}
static int pace_thermal(float *headroom) {   // the thermal status (-1: not available) and the headroom (NaN when the platform has none)
    int s = th_status();
    *headroom = th_mgr && th_hr ? th_hr(th_mgr, 0) : __builtin_nanf("");
    return s;
}
// PEANUTS: the thermal state on iOS's scale (0 nominal, 1 fair, 2 serious, 3 critical) for hle_nvn.c's thermal cap (frame rates above 30 hold 30 while serious or worse) and
// its probes' gates. Opt-in on Android: only with DM_THERMAL_CAP set and not 0 (the launcher sets 1 for a profile with thermal_cap 1, Hogwarts Legacy), else -1 (none) as
// before, so every other game runs as it did. Light and moderate are fair, severe serious, critical and above critical. The status is a binder call: read at most once a
// second (callers ask once a second, and the probe gates on every frame). A Galaxy S24 Ultra at severe (skin 45 C) had its GPU capped at 231 of 1,000 MHz (kgsl
// max_gpuclk) while Hogwarts Legacy ran uncapped at 24-37 fps (2026-11-24)
int dm_thermal_now(void) {
    static _Atomic int on = -1, cached = -1; static _Atomic uint64_t at;
    int o = atomic_load_explicit(&on, memory_order_relaxed);
    if (o < 0) { const char *e = getenv("DM_THERMAL_CAP"); o = e && *e && strcmp(e, "0") != 0; atomic_store_explicit(&on, o, memory_order_relaxed); }
    if (!o) return -1;
    struct timespec ts; clock_gettime(CLOCK_MONOTONIC, &ts); uint64_t t = (uint64_t)ts.tv_sec * 1000000000ull + (uint64_t)ts.tv_nsec + 1, a = atomic_load_explicit(&at, memory_order_relaxed);
    if (!a || t - a >= 1000000000ull) {   // two threads may both read it at the turn of a second: harmless
        int s = th_status();
        atomic_store_explicit(&cached, s < 0 ? -1 : s >= 4 ? 3 : s == 3 ? 2 : s >= 1 ? 1 : 0, memory_order_relaxed); atomic_store_explicit(&at, t, memory_order_relaxed);
    }
    return atomic_load_explicit(&cached, memory_order_relaxed);
}
static void pace_cpu(char *b, size_t n) {   // "now/cap" MHz of each cpufreq policy
    size_t o = 0; b[0] = 0;
    for (int k = 0; k < 16 && o < n; k++) {
        char p[96]; unsigned long cur = 0, max = 0; FILE *f;
        snprintf(p, sizeof p, "/sys/devices/system/cpu/cpufreq/policy%d/scaling_cur_freq", k); if (!(f = fopen(p, "r"))) continue; if (fscanf(f, "%lu", &cur) != 1) cur = 0; fclose(f);
        snprintf(p, sizeof p, "/sys/devices/system/cpu/cpufreq/policy%d/scaling_max_freq", k); if ((f = fopen(p, "r"))) { if (fscanf(f, "%lu", &max) != 1) max = 0; fclose(f); }
        int w = snprintf(b + o, n - o, "%s%lu/%lu", o ? " " : "", cur / 1000, max / 1000); if (w < 0) break; o += (size_t)w;
    }
    if (!b[0]) snprintf(b, n, "not readable");
}
// "now/cap" MHz of the GPU (KGSL: gpuclk and max_gpuclk in Hz, the cap lowered by thermal limits; else devfreq's cur_freq / max_freq), "not readable" where neither is.
// With the CPU's it tells a frame held by a clock cap (Forgejo #224, #248, #264: CPU caps of 1.7-2.0 GHz on a Galaxy S25 with Qualcomm's driver while the GPU clock floor
// asked for its highest clock) from one that is not
static void pace_gpu(char *b, size_t n) {
    static const char *const pp[2][2] = {{"/sys/class/kgsl/kgsl-3d0/gpuclk", "/sys/class/kgsl/kgsl-3d0/max_gpuclk"}, {"/sys/class/kgsl/kgsl-3d0/devfreq/cur_freq", "/sys/class/kgsl/kgsl-3d0/devfreq/max_freq"}};
    for (int k = 0; k < 2; k++) {
        unsigned long cur = 0, max = 0; FILE *f;
        if (!(f = fopen(pp[k][0], "re"))) continue;
        int ok = fscanf(f, "%lu", &cur) == 1; fclose(f);
        if (!ok || !cur) continue;
        if ((f = fopen(pp[k][1], "re"))) { if (fscanf(f, "%lu", &max) != 1) max = 0; fclose(f); }
        snprintf(b, n, "%lu/%lu", cur / 1000000, max / 1000000); return;
    }
    snprintf(b, n, "not readable");
}
// 3DECKER-NX: DM_VK_PACE_POWER=1 (live; default 0; read with the clocks on the vk-pace thread, as some fuel gauges answer in milliseconds) adds the battery to the pace line: it ends with what the battery gives right now, from
// /sys/class/power_supply/battery (current_now, voltage_now, status, temp; units in vka_pace.h vkpace_battery): "; battery -1085 mA 3.86 V 4.19 W discharging, 36.5 C".
// A phone whose files the app cannot read (SELinux) or that has no such node prints nothing. While USB charges the phone the current is the charger's balance, not the
// game's draw: read it unplugged (or with charging held off, dumpsys battery unplug)
static int rd_long(const char *p, long *v) { FILE *f = fopen(p, "re"); if (!f) return 0; int ok = fscanf(f, "%ld", v) == 1; fclose(f); return ok; }
static void pace_battery(char *b, size_t n) {
    long cur = 0, volt = 0, temp = 0; char st[32] = ""; FILE *f;
    int hc = rd_long("/sys/class/power_supply/battery/current_now", &cur), hv = rd_long("/sys/class/power_supply/battery/voltage_now", &volt);
    int ht = rd_long("/sys/class/power_supply/battery/temp", &temp);
    if ((f = fopen("/sys/class/power_supply/battery/status", "re"))) { if (!fgets(st, sizeof st, f)) st[0] = 0; fclose(f); }
    vkpace_battery(hc, cur, hv, volt, ht, temp, st[0] ? st : NULL, b, n);
}
// 3DECKER-NX: the fastest cluster's clock now, its cap and its hardware top (MHz): the policy with the highest cpuinfo_max_freq; 0 where unreadable
static void pace_cpu_top(int *cur, int *max, int *hw) {
    long best = 0;
    for (int k = 0; k < 16; k++) {
        char p[96]; long hwk = 0, c = 0, m = 0;
        snprintf(p, sizeof p, "/sys/devices/system/cpu/cpufreq/policy%d/cpuinfo_max_freq", k); if (!rd_long(p, &hwk) || hwk <= best) continue;
        snprintf(p, sizeof p, "/sys/devices/system/cpu/cpufreq/policy%d/scaling_cur_freq", k); rd_long(p, &c);
        snprintf(p, sizeof p, "/sys/devices/system/cpu/cpufreq/policy%d/scaling_max_freq", k); rd_long(p, &m);
        best = hwk; *hw = (int)(hwk / 1000); *cur = (int)(c / 1000); *max = (int)(m / 1000);
    }
}
// 3DECKER-NX: the last pace window's numbers for the launcher's AutoTune (Native.perfStatus, nxhost_perf_status): one line of key=value, "age=-1" before the first window
// (or with DM_VK_PACE_LOG=0, which computes none). fg_paused: frame generation paused by DM_LSFG_AUTO_BELOW (vka_framegen.c). For Automatic tuning (AutoAdjust.java) also: slow99, the
// time between two presents that 1 % of the window's frames took or more; draws and rec, the draw calls and the recording time (ms) a frame; gpu_mhz, the GPU's clock (0: not
// readable); floor, the GPU clock floor in effect in % (100 for the ADPF one, 0 none). Only the launcher reads them, on the phone
static pthread_mutex_t g_psmu = PTHREAD_MUTEX_INITIALIZER;
static struct { uint64_t at; double fps, period_ms, gpu50, gpu90, span90, gap99, draws, rec; int thermal, mhz; float head; } g_ps;
int vka_fg_auto_paused(void) __attribute__((weak));
static int floor_now(void) { int vka_floor_on(void), vka_floor_adpf(void), pct = -1, res = 0; vka_floor_state(&pct, &res); return !vka_floor_on() ? 0 : vka_floor_adpf() ? 100 : pct > 0 ? pct : 0; }
__attribute__((visibility("default"))) int nxhost_perf_status(char *buf, int n) {
    if (!buf || n <= 0) return -1;
    pthread_mutex_lock(&g_psmu); __typeof__(g_ps) c = g_ps; pthread_mutex_unlock(&g_psmu);
    int ccur = 0, cmax = 0, chw = 0; pace_cpu_top(&ccur, &cmax, &chw);   // (on the caller's thread, not the presenting one)
    long age = c.at ? (long)((now_ns() - c.at) / 1000000ull) : -1;
    return snprintf(buf, (size_t)n, "age=%ld fps=%.1f period=%.2f gpu50=%.2f gpu90=%.2f span90=%.2f cpu_cur=%d cpu_max=%d cpu_hw=%d thermal=%d head=%.3f fg_paused=%d auto_below=%d auto_tune=%d slow99=%.2f draws=%.0f rec=%.2f gpu_mhz=%d floor=%d",
                    age, c.fps, c.period_ms, c.gpu50, c.gpu90, c.span90, ccur, cmax, chw, c.thermal, (double)c.head,
                    &vka_fg_auto_paused ? vka_fg_auto_paused() : 0, VKA_ENV("DM_LSFG_AUTO_BELOW", 0), VKA_ENV("DM_AUTO_TUNE", -1),
                    c.gap99, c.draws, c.rec, c.mhz, floor_now());   // (DM_AUTO_TUNE: the launcher's AutoTune reads the run's line itself; -1 unset)
}
// The second pace line: where the recording's time goes. Its parts a frame: the draws (the timed sample's mean per draw, vka_draw.c, times the draws), the texture work at each
// submission's start (vka_tex_prepare), the rest of the start, the commit; the remainder is the walk of the other records (passes, clears, copies, barriers, state). The
// start is split (vka_exec_begin_parts) into the wait for a command buffer slot's fence (the GPU's work, not the replay thread's), the segment joins with their queue-idle
// wait (vka_mem_join_stats) and the rest: a replay that waits for the GPU there would otherwise read as CPU work at the start. Then
// the replay thread's and the encoder's scheduling: time on a core, time runnable but waiting for one (another thread had it), and their switches (voluntary: blocked
// on a lock, a futex or a fence; involuntary: preempted); then the encoder's time by kind of call and the draw path by phase
void vka_draw_pace(char *b, size_t n, double *draw_us); void vka_enc_pace(char *b, size_t n, double frames); void vka_exec_phases(uint64_t *begin, uint64_t *prep, uint64_t *commit); void vka_exec_commit_parts(uint64_t *enc, uint64_t *up, uint64_t *sub); void vka_exec_begin_parts(uint64_t *slot, uint64_t *join); void vka_mem_join_stats(uint64_t *idle_ns); void vka_submit_stats(uint64_t *lock_ns, uint64_t *call_ns, uint64_t *n); void vka_qhold_stats(uint64_t *v);
int vka_rec_tid(void); int vka_enc_tid(void);
static int pace_thr(int tid, vkpace_thr *o) {
    if (tid <= 0) return 0;
    char p[64], b[2048]; FILE *f; int ok = 0;
    snprintf(p, sizeof p, "/proc/self/task/%d/schedstat", tid);
    if ((f = fopen(p, "re"))) { size_t k = fread(b, 1, sizeof b - 1, f); b[k] = 0; fclose(f); ok = vkpace_schedstat(b, o); }
    snprintf(p, sizeof p, "/proc/self/task/%d/status", tid);
    if (ok && (f = fopen(p, "re"))) { size_t k = fread(b, 1, sizeof b - 1, f); b[k] = 0; fclose(f); if (!vkpace_status(b, o)) o->vol = o->invol = 0; }
    return ok;
}
void vka_rec_times(vka_rct_sum *o);   // vka_exec.c: the time by kind of record
static void pace_cost(uint64_t f, double nf, uint64_t draws, double rec_ms) {
    static int rtid, etid; static vkpace_thr r0, e0; static uint64_t b0, p0, c0, ce0, cu0, cs0, ql0, qc0, qn0, qh0[4], sl0, jn0, ji0;
    uint64_t bg, pr, cm, ce, cu, cs, ql, qc, qn, qh[4], sl, jn, ji; vka_qhold_stats(qh); vka_exec_phases(&bg, &pr, &cm); vka_exec_commit_parts(&ce, &cu, &cs); vka_submit_stats(&ql, &qc, &qn);
    vka_exec_begin_parts(&sl, &jn); vka_mem_join_stats(&ji);
    int rt = vka_rec_tid(), et = vka_enc_tid(); vkpace_thr r1 = {0}, e1 = {0};
    int rok = pace_thr(rt, &r1), eok = pace_thr(et, &e1);
    int rfirst = rt != rtid, efirst = et != etid;   // (a new thread: its counters from the next window)
    vkpace_thr rd = vkpace_thr_delta(&r0, &r1), ed = vkpace_thr_delta(&e0, &e1);
    char dp[700], ep[400]; double dus = 0; vka_draw_pace(dp, sizeof dp, &dus); vka_enc_pace(ep, sizeof ep, nf);
    double dms = nf ? dus * (double)draws / nf / 1e3 : 0, pms = nf ? (pr - p0) / 1e6 / nf : 0, bms = nf ? (bg - b0) / 1e6 / nf - pms : 0, cms = nf ? (cm - c0) / 1e6 / nf : 0;
    double sms = nf ? (sl - sl0) / 1e6 / nf : 0, jms = nf ? (jn - jn0) / 1e6 / nf : 0, ims = nf ? (ji - ji0) / 1e6 / nf : 0;
    char rs[160], es[160];
    if (rok && !rfirst && nf) snprintf(rs, sizeof rs, "on a core %.1f ms, waited for a core %.1f ms, %.0f blocked / %.0f preempted switches", rd.run_ns / 1e6 / nf, rd.wait_ns / 1e6 / nf, rd.vol / nf, rd.invol / nf);
    else snprintf(rs, sizeof rs, "%s", rok ? "from the next line" : "not readable");
    if (eok && !efirst && nf) snprintf(es, sizeof es, "on a core %.1f ms, waited for a core %.1f ms, %.0f blocked / %.0f preempted switches", ed.run_ns / 1e6 / nf, ed.wait_ns / 1e6 / nf, ed.vol / nf, ed.invol / nf);
    else snprintf(es, sizeof es, "%s", eok ? "from the next line" : et ? "not readable" : "off");
    static vka_rct_sum k0; vka_rct_sum k1; vka_rec_times(&k1); char ks[420]; rct_text(ks, sizeof ks, &k1, &k0, nf, RCT_TOP, 0.05);
    double oms = rec_ms - dms - pms - bms - cms;
    if (nf) VLOG("pace cost up to frame %llu, a frame: recording %.1f ms = draws %.1f + texture prepare %.1f + submission start %.1f (waiting for a command buffer slot's GPU work %.1f, segment joins %.1f (queue idle %.1f), the rest %.1f) + commit %.1f (encoder drain %.1f, uploads %.1f, queue submit %.1f) + other records %.1f (%s%sthe rest, state and what the draws took over their mean, %.1f); all queue submits %.1f a frame: their lock %.1f ms, the driver %.1f ms; the lock held by the present %.1f ms (its submit %.1f, vkQueuePresentKHR %.1f) and the GPU clock floor %.1f; replay thread %s; encoder %s; "
                 "encoder calls ms (count): %s; %s", (unsigned long long)f, rec_ms, dms, pms, bms, sms, jms, ims, bms - sms - jms, cms, (ce - ce0) / 1e6 / nf, (cu - cu0) / 1e6 / nf, (cs - cs0) / 1e6 / nf,
                 oms, ks, ks[0] ? "; " : "", oms - rct_top_ms(&k1, &k0) / nf, (qn - qn0) / nf, (ql - ql0) / 1e6 / nf, (qc - qc0) / 1e6 / nf,
                 (qh[0] - qh0[0] + qh[1] - qh0[1]) / 1e6 / nf, (qh[0] - qh0[0]) / 1e6 / nf, (qh[1] - qh0[1]) / 1e6 / nf, (qh[2] - qh0[2]) / 1e6 / nf, rs, es, ep[0] ? ep : "none", dp[0] ? dp : "no draws timed");
    k0 = k1; rtid = rt; etid = et; if (rok) r0 = r1; if (eok) e0 = e1; b0 = bg; p0 = pr; c0 = cm; sl0 = sl; jn0 = jn; ji0 = ji; ce0 = ce; cu0 = cu; cs0 = cs; ql0 = ql; qc0 = qc; qn0 = qn; for (int i = 0; i < 4; i++) qh0[i] = qh[i];
}
// The line's end: the clocks, the thermal status and the battery are read on a thread of its own (vk-pace), as a sysfs file, the thermal call or a fuel gauge can take
// milliseconds and pace_tick runs on the presenting thread. The line can then follow the same window's pace cost line. AutoTune's values (g_ps) are set there too, with
// the thermal reading that belongs to them
typedef struct { char text[1024]; int inline_, power; uint64_t at; double fps, period_ms, gpu50, gpu90, span90, gap99, draws, rec; } pace_job;
static void pace_write(const void *p) {
    const pace_job *j = p;
    if (!j->inline_) pthread_setname_np(pthread_self(), "vk-pace");
    char cpus[160], gpus[48]; pace_cpu(cpus, sizeof cpus); pace_gpu(gpus, sizeof gpus);
    float head; int th = pace_thermal(&head);
    char bat[128]; bat[0] = 0; if (j->power) pace_battery(bat, sizeof bat);   // 3DECKER-NX: the battery's draw (empty when unreadable)
    VLOG("%s; thermal %d, headroom %.2f; CPU MHz %s; GPU MHz %s%s", j->text, th, (double)head, cpus, gpus, bat);
    pthread_mutex_lock(&g_psmu);   // 3DECKER-NX: what AutoTune reads (nxhost_perf_status)
    g_ps.at = j->at; g_ps.fps = j->fps; g_ps.period_ms = j->period_ms; g_ps.gpu50 = j->gpu50; g_ps.gpu90 = j->gpu90; g_ps.span90 = j->span90;
    g_ps.head = head; g_ps.thermal = th; g_ps.gap99 = j->gap99; g_ps.draws = j->draws; g_ps.rec = j->rec; g_ps.mhz = atoi(gpus);   // ("now/cap"; 0 for "not readable")
    pthread_mutex_unlock(&g_psmu);
}
static void pace_publish(pace_job *j) {
    static pace_job waiting, running; static off_frame O = OFF_FRAME_INIT(pace_write, waiting, running);
    j->inline_ = 0;
    if (!off_frame_post(&O, j)) { j->inline_ = 1; pace_write(j); }
}
#include "vka_headroom.h"   // 3DECKER-NX: Android 16's CPU and GPU headroom, a log line after each pace line
static void headroom_say(const char *t) { VLOG("%s", t); }
static void pace_tick(double period_s) {
    static vkpace P; static uint64_t sampled;
    int ms = VKA_ENV("DM_VK_PACE_LOG", 5000); if (ms <= 0) return;
    uint64_t now = now_ns(), f = vka_frame(), draws = 0, rec = 0, cpu = vka_worker_sub_cpu(); mtl_stats(NULL, &draws); vka_worker_waits(NULL, &rec);
    if (!P.t0) { vkpace_reset(&P, now, f, draws, rec, cpu); sampled = f > 10 ? f - 10 : 0; return; }   // (sampled <= f - 10 from here on: the catch-up below cannot wrap)
    vkpace_frame(&P, period_s); vkpace_gap(&P, now);
    if (f > 10 + 64 && f - 10 - sampled > 64) sampled = f - 10 - 64;   // (the rings keep 64 frames)
    for (uint64_t g = sampled + 1; f > 10 && g <= f - 10; g++) { double sp = vka_floor_span_of(g) / 1e6; vkpace_gpu(&P, mtl_gpu_ms(g), sp); }   // GPU times come in a few frames late
    if (f > 10 && f - 10 > sampled) sampled = f - 10;
    if (now - P.t0 < (uint64_t)ms * 1000000ull) return;
    double s = (now - P.t0) / 1e9, nf = f > P.f0 ? (double)(f - P.f0) : 0;
    char itv[96]; vkpace_intervals(&P, itv, sizeof itv);
    int fl = -1, flr = 0; const char *fk = vka_floor_state(&fl, &flr); int wfps = 0; double hz = 0; vka_present_rates(&wfps, &hz);
    int pct = H.report2 && H.wd_create && H.wd_gpu && VKA_ENV("DM_VK_ADPF_GPU", 1) ? span_pct() : 0;
    pthread_mutex_lock(&g_mu); int have = g_state > 0 && g_s; int64_t tg = g_target; pthread_mutex_unlock(&g_mu);   // (other threads join the session under g_mu)
    char adpf[64]; if (!have) snprintf(adpf, sizeof adpf, "no session"); else if (pct) snprintf(adpf, sizeof adpf, "span against %.1f ms", tg / 1e6); else snprintf(adpf, sizeof adpf, "present period against %.1f ms", tg / 1e6);
    char flb[48]; if (fl < 0) snprintf(flb, sizeof flb, "%s", fk); else snprintf(flb, sizeof flb, "%s %d %% (%d)", fk, fl, flr);
    double g50 = vkpace_pct(P.gpu_us, P.ng, 50), g90 = vkpace_pct(P.gpu_us, P.ng, 90), s90 = vkpace_pct(P.span_us, P.ns, 90);
    pace_job j = {0};
    snprintf(j.text, sizeof j.text, "pace up to frame %llu (%.1f s): interval %s; %.1f fps; GPU busy p50/p90 %.1f/%.1f ms, recording start to GPU end p50/p90 %.1f/%.1f ms; replay recording %.1f ms a frame (its CPU %.1f), %.0f draws; "
         "GPU clock floor %s; ADPF %s; window %d fps, panel %.2f Hz",
         (unsigned long long)f, s, itv, nf / s, g50, g90, vkpace_pct(P.span_us, P.ns, 50), s90,
         nf ? (rec - P.rec0) / 1e6 / nf : 0.0, nf ? (cpu - P.cpu0) / 1e6 / nf : 0.0, nf ? (draws - P.draws0) / nf : 0.0, flb, adpf, wfps, hz);
    j.power = VKA_ENV("DM_VK_PACE_POWER", 0) != 0; j.at = now; j.fps = nf / s; j.period_ms = period_s > 0.004 && period_s < 0.2 ? period_s * 1e3 : 0; j.gpu50 = g50; j.gpu90 = g90; j.span90 = s90;
    j.gap99 = vkpace_pct(P.gap_us, P.nd, 99); j.draws = nf ? (draws - P.draws0) / nf : 0; j.rec = nf ? (rec - P.rec0) / 1e6 / nf : 0;   // 3DECKER-NX
    pace_publish(&j);
    static vkhr HR; vkhr_ask(&HR, f, headroom_say);   // 3DECKER-NX: on a thread of its own
    pace_cost(f, nf, draws - P.draws0, nf ? (rec - P.rec0) / 1e6 / nf : 0.0);
    vkpace_reset(&P, now, f, draws, rec, cpu);
}
// hle_nvn.c's time-constraint request for its acquire / present thread (Apple's THREAD_TIME_CONSTRAINT_POLICY): that thread joins the session, at display priority
void dm_perf_time_constraint(uint64_t period_ns, uint64_t comp_ns) {
    (void)comp_ns;
    vka_perf_thread(-8);
    if (!avail()) return;
    pthread_mutex_lock(&g_mu);
    int64_t c_ns = vka_cap_period_clamp((int64_t)period_ns);   // PEANUTS: the frame cap's period for the GPU floor and ADPF (0.1.8)
    if (!(H.report2 && span_pct()) && period_ns >= 4000000 && period_ns <= 200000000 && c_ns != g_target) { g_target = c_ns; if (g_s) H.target(g_s, g_target); }   // (with DM_VK_ADPF_SPAN vka_perf_frame sets it)
    pthread_mutex_unlock(&g_mu);
}
// ---------- The [longframe] line's attribution on the Vulkan replay (hle_nvn.c lf_attr's hooks) ----------
// mtl_frame_extra, at the end of each game frame on the game's presenting thread: what the replay side spent or waited since the last frame (in mtl_frame_head, at the line's start, what stalls name first). "game waited for the replay
// worker" is the game's submit blocked on a full job queue (vka_worker.c push: the replay is a frame behind and still recording); "replay recording" the worker's time in
// submissions; "replay waited for the encoder" the replay thread blocked on the command encoder's ring (vka_enc.c); "cache save" the saver thread's time writing the
// pipeline cache (off the frame path since 2026-11-03, listed to rule it out); "waited for prewarm" the frame path waiting for a prewarm thread that was making the same
// pipeline; "pool placement" the time memory pools took to become placed Vulkan memory on any thread (vka_mem.c; the work only, not the wait for another placement),
// "give-back" the time finalized pools took to become anonymous memory again (with the wait for the GPU to be done with them), and "the pool table's lock waited for"
// the lookups that waited for the segment table meanwhile, on the replay thread and on the others (the game's NVN calls). mtl_gpu_extra, when the line is printed (8 frames later): the GPU's span against its busy time (vka_exec.c): a span far above the busy time is GPU time spent
// waiting for the recording, i.e. a CPU stall on the replay thread, not GPU work
void vka_worker_waits(uint64_t *room_ns, uint64_t *sub_ns); uint64_t vka_enc_waits(void); uint64_t vka_worker_sub_cpu(void);
void vka_mem_waits(uint64_t *place_ns, uint64_t *place_bytes, uint64_t *place_n, uint64_t *give_ns, uint64_t *wait_rec_ns, uint64_t *wait_other_ns);
void vka_tex_new_stats(uint64_t *n, uint64_t *ns);   // vka_tex.c: new images and the time they took on the replay thread (with their first content), for "new images" below
void vka_pso_frame_waits(uint64_t *kept_ns, uint64_t *skips, uint64_t *fill_ns);   // PEANUTS: vka_pso.c: "kept-result pipelines", "skipped draws", "pipeline states" below
void vka_tex_waits(uint64_t *present_ns, uint64_t *reg_ns, vka_lfw_sum *prep);   // vka_tex.c: the game's waits for the texture lock, and the texture prepare
uint64_t vka_present_queue_waits(void);   // vka_present.c
// The busiest threads of a long frame. A sampler thread (dm-lfthreads) reads every thread's run time (/proc/self/task/<tid>/schedstat, ns; else stat's utime + stime in
// clock ticks) every DM_LONGFRAME_THREADS ms (250; 0 = off, restart) into a ring. A frame of at least 100 ms posts a request at its end; the sampler takes a fresh reading
// and names the 3 threads that ran most since the newest reading older than the frame's start (the window is the frame plus at most one period, and the moment the sampler
// took it). The line is printed 8 frames later (mtl_frame_threads), by when the answer is in; the presenting thread never scans /proc itself. Names are /proc's comm: the guest
// threads carry "<handle> <guest name>" (hle_thread.c), the replay's "vk-…". A loading hitch whose own thread is idle then says who ran: the game's loader, a vk- thread, nobody
enum { TS_MAX = 192, TS_RING = 16, TS_REQ = 16 };
typedef struct { uint64_t t; int n; struct { int tid; uint64_t ns; } e[TS_MAX]; } tsnap;
static tsnap g_ts[TS_RING]; static unsigned g_tsn;
static struct { uint64_t f, since; int state; char s[220]; } g_tsq[TS_REQ];   // state 1 = asked, 2 = answered (under g_tsmu)
static pthread_mutex_t g_tsmu = PTHREAD_MUTEX_INITIALIZER; static pthread_cond_t g_tscv = PTHREAD_COND_INITIALIZER;
static uint64_t ts_now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (uint64_t)t.tv_sec * 1000000000ull + (uint64_t)t.tv_nsec; }
static int ts_read(tsnap *s) {
    DIR *d = opendir("/proc/self/task"); if (!d) return 0;
    static long hz; if (!hz) { hz = sysconf(_SC_CLK_TCK); if (hz <= 0) hz = 100; }
    struct dirent *de; s->n = 0; s->t = ts_now(); char path[64], b[512];
    while ((de = readdir(d)) && s->n < TS_MAX) {
        int tid = atoi(de->d_name); if (tid <= 0) continue;
        uint64_t ns = 0; int ok = 0;
        snprintf(path, sizeof path, "/proc/self/task/%d/schedstat", tid);
        FILE *f = fopen(path, "re");
        if (f) { unsigned long long r; ok = fscanf(f, "%llu", &r) == 1; fclose(f); ns = ok ? r : 0; }
        if (!ok) {
            snprintf(path, sizeof path, "/proc/self/task/%d/stat", tid);
            if ((f = fopen(path, "re"))) {
                size_t k = fread(b, 1, sizeof b - 1, f); fclose(f); b[k] = 0;
                char *q = strrchr(b, ')'); unsigned long long ut, st;
                if (q && sscanf(q + 2, "%*c %*d %*d %*d %*d %*d %*u %*u %*u %*u %*u %llu %llu", &ut, &st) == 2) { ns = (ut + st) * (1000000000ull / (uint64_t)hz); ok = 1; }
            }
        }
        if (ok) { s->e[s->n].tid = tid; s->e[s->n].ns = ns; s->n++; }
    }
    closedir(d);
    return s->n;
}
static int ts_period_ms(void) { static int v = -1; if (v < 0) { const char *e = getenv("DM_LONGFRAME_THREADS"); v = e ? atoi(e) : 250; if (v < 0) v = 0; } return v; }
static void ts_busiest(const tsnap *base, const tsnap *now, char *out, size_t n) {   // "busiest threads over <ms>: '<name>' <ms>, …" between two readings
    struct { int tid; uint64_t d; } top[3] = {{0}};
    for (int i = 0; i < now->n; i++) {
        uint64_t prev = 0; for (int j = 0; j < base->n; j++) if (base->e[j].tid == now->e[i].tid) { prev = base->e[j].ns; break; }   // a thread born since: all of its time
        uint64_t d = now->e[i].ns > prev ? now->e[i].ns - prev : 0;
        for (int k = 0; k < 3; k++) if (d > top[k].d) { for (int m = 2; m > k; m--) top[m] = top[m - 1]; top[k].tid = now->e[i].tid; top[k].d = d; break; }
    }
    size_t o = (size_t)snprintf(out, n, "busiest threads over %.0f ms:", (now->t - base->t) / 1e6);
    for (int k = 0; k < 3 && top[k].d && o < n; k++) {
        char path[64], nm[32] = "?"; snprintf(path, sizeof path, "/proc/self/task/%d/comm", top[k].tid);
        FILE *f = fopen(path, "re"); if (f) { if (fgets(nm, sizeof nm, f)) nm[strcspn(nm, "\n")] = 0; fclose(f); }
        o += (size_t)snprintf(out + o, n - o, "%s '%s' %.0f", k ? "," : "", nm, top[k].d / 1e6);
    }
}
static void *ts_main(void *a) {
    (void)a; pthread_setname_np(pthread_self(), "dm-lfthreads");
    tsnap *tmp = malloc(sizeof *tmp), *base = malloc(sizeof *base); if (!tmp || !base) return NULL;
    uint64_t next = 0;
    pthread_mutex_lock(&g_tsmu);
    for (;;) {
        int q = -1; for (int i = 0; i < TS_REQ; i++) if (g_tsq[i].state == 1) { q = i; break; }
        uint64_t now = ts_now();
        if (q < 0 && now < next) {   // nothing asked and not yet time for a reading: wait for either
            uint64_t dl = next - now; struct timespec ts; clock_gettime(CLOCK_REALTIME, &ts);
            ts.tv_sec += (time_t)(dl / 1000000000ull); ts.tv_nsec += (long)(dl % 1000000000ull); if (ts.tv_nsec >= 1000000000l) { ts.tv_sec++; ts.tv_nsec -= 1000000000l; }
            pthread_cond_timedwait(&g_tscv, &g_tsmu, &ts); continue;
        }
        uint64_t since = q >= 0 ? g_tsq[q].since : 0, fq = q >= 0 ? g_tsq[q].f : 0;
        pthread_mutex_unlock(&g_tsmu);
        int ok = ts_read(tmp);
        pthread_mutex_lock(&g_tsmu);
        if (q >= 0) {
            int got = 0;
            for (unsigned k = 0; k < TS_RING && k < g_tsn; k++) { const tsnap *s = &g_ts[(g_tsn - 1 - k) % TS_RING]; if (s->t <= since) { *base = *s; got = 1; break; } }
            g_tsq[q].s[0] = 0;
            char b[220] = "";
            if (got && ok) { pthread_mutex_unlock(&g_tsmu); ts_busiest(base, tmp, b, sizeof b); pthread_mutex_lock(&g_tsmu); }
            if (g_tsq[q].f == fq && g_tsq[q].state == 1) { memcpy(g_tsq[q].s, b, sizeof b); g_tsq[q].state = 2; }   // (else a newer frame took the slot meanwhile: asked again)
        }
        if (ok) { g_ts[g_tsn++ % TS_RING] = *tmp; next = ts_now() + (uint64_t)ts_period_ms() * 1000000ull; }
    }
    return NULL;
}
// The line's start (vka_lfwait.h): the game's waits at its submits and its present, the replay's texture prepare up to now, the new images. Called with mtl_frame_extra
void mtl_frame_head(char *out, size_t n) {
    static vka_lfw_tot was; static vka_rct_sum kwas; static int init; vka_lfw_tot a = {0}; vka_rct_sum k; vka_rec_times(&k);
    vka_worker_waits(&a.room, NULL); vka_tex_new_stats(&a.nimg, &a.img_ns); vka_tex_waits(&a.lock, &a.reg, &a.prep); a.pq = vka_present_queue_waits();
    if (init) { lfw_head(out, n, &a, &was); rct_head(out, n, &k, &kwas); } else if (n) out[0] = 0;
    was = a; kwas = k; init = 1;
}
void mtl_frame_extra(uint64_t f, char *out, size_t n) {
    static uint64_t psub, penc, psave, ppw, ppl, pplb, ppln, pgv, pwr, pwo, pt, psc; static int init;
    static uint64_t pkept, pskip, pfill; uint64_t kept = 0, skip = 0, fill = 0; vka_pso_frame_waits(&kept, &skip, &fill);   // PEANUTS
    uint64_t sub = 0, enc = vka_enc_waits(), save = 0, pw = 0, pl = 0, plb = 0, pln = 0, gv = 0, wr = 0, wo = 0, t = ts_now(), sc = vka_worker_sub_cpu(); vka_worker_waits(NULL, &sub); vka_pso_waits(&save, &pw);
    vka_mem_waits(&pl, &plb, &pln, &gv, &wr, &wo);
    static int ts_on = -1; if (ts_on < 0) { ts_on = ts_period_ms() > 0; if (ts_on) { pthread_t th; if (pthread_create(&th, NULL, ts_main, NULL)) ts_on = 0; else pthread_detach(th); } }
    if (init && n) {
        snprintf(out, n, "replay recording %.1f (its CPU %.1f), replay waited for the encoder %.1f, cache save %.1f, waited for prewarm %.1f; "
                         "pool placement %.1f ms (%llu pools, %.1f MB), give-back %.1f ms, the pool table's lock waited for: replay %.1f, others %.1f",
                 (sub - psub) / 1e6, (sc - psc) / 1e6, (enc - penc) / 1e6, (save - psave) / 1e6, (pw - ppw) / 1e6,
                 (pl - ppl) / 1e6, (unsigned long long)(pln - ppln), (plb - pplb) / 1048576.0, (gv - pgv) / 1e6, (wr - pwr) / 1e6, (wo - pwo) / 1e6);
        size_t o = strlen(out);   // PEANUTS: the pipelines' share the replay recording holds: kept-result draws' pipelines waited for, pipeline states filled, draws skipped
        if (o < n) snprintf(out + o, n - o, "; kept-result pipelines waited for %.1f ms, pipeline states filled %.1f ms, skipped draws %llu",
                            (kept - pkept) / 1e6, (fill - pfill) / 1e6, (unsigned long long)(skip - pskip));
        if (ts_on && t - pt >= 100000000ull) {   // a long frame: the sampler names its busiest threads (read back at print time, mtl_frame_threads)
            pthread_mutex_lock(&g_tsmu);
            int q = (int)(f % TS_REQ); g_tsq[q].f = f; g_tsq[q].since = pt; g_tsq[q].state = 1; g_tsq[q].s[0] = 0;
            pthread_cond_signal(&g_tscv);
            pthread_mutex_unlock(&g_tsmu);
        }
    } else if (n) out[0] = 0;
    psub = sub; penc = enc; psave = save; ppw = pw; ppl = pl; pplb = plb; ppln = pln; pgv = gv; pwr = wr; pwo = wo; pt = t; psc = sc; init = 1;
    pkept = kept; pskip = skip; pfill = fill;   // PEANUTS
}
void mtl_gpu_extra(uint64_t f, char *out, size_t n) {
    double s = vka_gpu_span_ms(f), b = mtl_gpu_ms(f);
    if (!n) return;
    out[0] = 0;
    if (s >= 0 && b >= 0) snprintf(out, n, " (busy; span %.1f ms, %.1f waiting for the recording)", s, s > b ? s - b : 0.0);
}
void mtl_frame_threads(uint64_t f, char *out, size_t n) {
    if (!n) return;
    out[0] = 0;
    pthread_mutex_lock(&g_tsmu);
    int q = (int)(f % TS_REQ);
    if (g_tsq[q].f == f && g_tsq[q].state == 2 && g_tsq[q].s[0]) snprintf(out, n, "; %s", g_tsq[q].s);
    else if (g_tsq[q].f == f && g_tsq[q].state == 1) snprintf(out, n, "; busiest threads: not read yet");
    pthread_mutex_unlock(&g_tsmu);
}
#endif
