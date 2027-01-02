// The pace line (vka_perf.c, DM_VK_PACE_LOG): one log line every few seconds with what decides a dynamic present interval's frame rate, so a log tells which limit
// holds it: the game's intervals in that window, its frame rate, the GPU's busy time and the span (recording start to GPU end) a frame, the replay's recording and its
// CPU time a frame, draws a frame, the GPU clock floor, the ADPF session, the window's rate and the panel's refresh, the thermal status and the CPU clocks. The parts
// here are free of Android and Vulkan so the Mac's unit test (dm/host/tests/t_android_pace.c) can check them
#ifndef VKA_PACE_H
#define VKA_PACE_H
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

enum { VKP_MAXITV = 6, VKP_N = 1024 };
typedef struct {
    uint64_t t0;                    // window start (ns, 0 = not started)
    uint32_t itv[VKP_MAXITV + 1];   // frames at each present interval (60 Hz vsyncs; [0] other)
    uint32_t gpu_us[VKP_N], span_us[VKP_N]; int ng, ns;
    uint32_t gap_us[VKP_N]; int nd; uint64_t last;   // 3DECKER-NX: the time from each present to the next (vkpace_gap)
    uint64_t f0, draws0, rec0, cpu0;   // frame, draws, replay recording and its CPU time (ns) at the window's start
} vkpace;

// The present interval of a period in 60 Hz vsyncs (1 = 16.7 ms), 0 when it is none of 1..VKP_MAXITV
static inline int vkpace_interval(double period_s) {
    if (!(period_s > 0.004) || !(period_s < (VKP_MAXITV + 0.5) / 60.0)) return 0;   // (NaN, negative and huge periods stay out of the cast)
    long k = lround(period_s * 60.0);
    return k >= 1 && k <= VKP_MAXITV ? (int)k : 0;
}
static inline void vkpace_frame(vkpace *p, double period_s) { p->itv[vkpace_interval(period_s)]++; }
// A time in ms as whole us, clamped to 0..1000 s (a bogus time cannot overflow the cast)
static inline uint32_t vkpace_us(double ms) { return ms >= 1e6 ? 1000000000u : (uint32_t)lround(ms * 1000.0); }
static inline void vkpace_gpu(vkpace *p, double gpu_ms, double span_ms) {   // a time <= 0 or NaN is not in yet: not counted
    if (gpu_ms > 0 && p->ng < VKP_N) p->gpu_us[p->ng++] = vkpace_us(gpu_ms);
    if (span_ms > 0 && p->ns < VKP_N) p->span_us[p->ns++] = vkpace_us(span_ms);
}
// 3DECKER-NX: a present at now (ns): the time since the one before it, in any window
static inline void vkpace_gap(vkpace *p, uint64_t now) {
    if (p->last && now > p->last && p->nd < VKP_N) p->gap_us[p->nd++] = vkpace_us((double)(now - p->last) / 1e6);
    p->last = now;
}
// The pct-th percentile (0-100) of v[0..n) in ms; sorts v. -1 when n is 0
static inline double vkpace_pct(uint32_t *v, int n, int pct) {
    if (n <= 0) return -1;
    for (int i = 1; i < n; i++) { uint32_t x = v[i]; int j = i; while (j > 0 && v[j - 1] > x) { v[j] = v[j - 1]; j--; } v[j] = x; }
    int k = (int)((int64_t)n * pct / 100); if (k >= n) k = n - 1;
    return v[k] / 1000.0;
}
// "1 40 %, 2 60 %" (frames at each interval, the share of the window); "none" with no frames
static inline void vkpace_intervals(const vkpace *p, char *b, size_t n) {
    uint32_t t = 0; for (int i = 0; i <= VKP_MAXITV; i++) t += p->itv[i];
    size_t o = 0; if (n) b[0] = 0;
    if (!t) { snprintf(b, n, "none"); return; }
    for (int i = 1; i <= VKP_MAXITV + 1 && o < n; i++) {
        int k = i <= VKP_MAXITV ? i : 0; if (!p->itv[k]) continue;
        int w = k ? snprintf(b + o, n - o, "%s%d %.0f %%", o ? ", " : "", k, 100.0 * p->itv[k] / t) : snprintf(b + o, n - o, "%sother %.0f %%", o ? ", " : "", 100.0 * p->itv[k] / t);
        if (w < 0) break; o += (size_t)w;
    }
}
// A thread's scheduling counters (the pace line's second line: where the replay and the encoder threads' wall time goes): /proc/<pid>/task/<tid>/schedstat is
// "<ns on a core> <ns runnable, waiting for a core> <timeslices>", status has "voluntary_ctxt_switches:" (the thread blocked: a lock, a futex, a fence) and
// "nonvoluntary_ctxt_switches:" (it was preempted). 1 = parsed
typedef struct { uint64_t run_ns, wait_ns, vol, invol; } vkpace_thr;
static inline int vkpace_schedstat(const char *t, vkpace_thr *o) {
    unsigned long long r, w;
    if (!t || sscanf(t, "%llu %llu", &r, &w) != 2) return 0;
    o->run_ns = r; o->wait_ns = w; return 1;
}
static inline int vkpace_status(const char *t, vkpace_thr *o) {
    const char *v = t ? strstr(t, "\nvoluntary_ctxt_switches:") : NULL, *n = t ? strstr(t, "nonvoluntary_ctxt_switches:") : NULL;
    unsigned long long a, b;
    if (!v || !n || sscanf(v + 25, "%llu", &a) != 1 || sscanf(n + 27, "%llu", &b) != 1) return 0;
    o->vol = a; o->invol = b; return 1;
}
// The counters' change from a to b (a counter that went back, a new thread under the same slot, reads as 0)
static inline vkpace_thr vkpace_thr_delta(const vkpace_thr *a, const vkpace_thr *b) {
    vkpace_thr d;
    d.run_ns = b->run_ns >= a->run_ns ? b->run_ns - a->run_ns : 0; d.wait_ns = b->wait_ns >= a->wait_ns ? b->wait_ns - a->wait_ns : 0;
    d.vol = b->vol >= a->vol ? b->vol - a->vol : 0; d.invol = b->invol >= a->invol ? b->invol - a->invol : 0;
    return d;
}
// 3DECKER-NX: the share of the game's shortest period the ADPF reports aim at (vka_perf.c span_pct; 0 = the old reports, the present period against itself with the GPU
// time): set, the DM_VK_ADPF_SPAN value (-1 unset) wins, clamped to 0..100; unset, 100 with floor_on (the ADPF floor; under DM_VK_POWER_SAVE any GPU clock
// floor: the queue hint or KGSL too), 0 without
static inline int vkpace_span_pct(int set, int floor_on) {
    int p = set >= 0 ? set : floor_on ? 100 : 0;
    return p <= 0 ? 0 : p > 100 ? 100 : p;
}
// 3DECKER-NX: the battery's part of the pace line (DM_VK_PACE_POWER): the raw sysfs numbers of /sys/class/power_supply/battery (current_now, voltage_now, temp; status
// as text, NULL when unreadable). Units differ between kernels: a current above 20000 in size is in uA (most kernels), else in mA (Samsung); a voltage above 100000 in uV,
// above 1000 in mV; the temperature in tenths of a degree. The sign is the kernel's (Samsung: negative while discharging). have_* 0: that file was unreadable. Without the
// current or the voltage nothing is written (b[0] = 0); the power (W) is |mA| x V. Returns the power in W (-1 when none)
static inline double vkpace_battery(int have_cur, long cur, int have_volt, long volt, int have_temp, long temp, const char *status, char *b, size_t n) {
    if (!n) return -1;
    b[0] = 0;
    if (!have_cur || !have_volt) return -1;
    double ma = (cur > 20000 || cur < -20000) ? cur / 1000.0 : (double)cur;
    double v = volt > 100000 ? volt / 1e6 : volt > 1000 ? volt / 1e3 : (double)volt;
    if (!(v > 1.0 && v < 30.0)) return -1;   // (not a battery's voltage in any unit we know)
    double w = (ma < 0 ? -ma : ma) * v / 1000.0;
    size_t o = (size_t)snprintf(b, n, "; battery %.0f mA %.2f V %.2f W", ma, v, w);
    if (o < n && status && *status) { char s[24]; size_t k = 0; for (; status[k] && status[k] != '\n' && k + 1 < sizeof s; k++) s[k] = (char)(status[k] >= 'A' && status[k] <= 'Z' ? status[k] + 32 : status[k]); s[k] = 0;
                                      o += (size_t)snprintf(b + o, n - o, " %s", s); }
    if (o < n && have_temp && temp > -400 && temp < 1500) snprintf(b + o, n - o, ", %.1f C", temp / 10.0);
    return w;
}
// 3DECKER-NX: DM_LSFG_AUTO_BELOW's pause (vka_framegen.c): frame generation pauses while the game itself holds at least `below` fps, and comes back once it falls under
// it. One step a second with that second's game frames: pausing needs 3 seconds in a row at or above `below`; resuming 2 seconds in a row under 90 % of it (the
// hysteresis: a game at 58-62 fps with 60 does not flip every second). Each resume doubles the seconds the next pause needs (3, 6, … 48): frame generation's chain is made
// again at each resume, and a game going between both rates would pay for it every few seconds. below <= 0: never paused (and a pause ends at once). Returns the new state (1 paused)
typedef struct { int paused, run, need; } vkpace_fgauto;   // need: the seconds a pause needs now (0: 3)
static inline int vkpace_fgauto_step(vkpace_fgauto *a, int below, double fps) {
    if (below <= 0) { a->paused = 0; a->run = 0; return 0; }
    if (!a->paused) { a->run = fps >= below ? a->run + 1 : 0; if (a->run >= (a->need ? a->need : 3)) { a->paused = 1; a->run = 0; } }
    else { a->run = fps < 0.9 * below ? a->run + 1 : 0; if (a->run >= 2) { a->paused = 0; a->run = 0; a->need = a->need ? (a->need < 24 ? a->need * 2 : 48) : 6; } }
    return a->paused;
}
// Start the next window: the counters at its start, and nothing counted yet
static inline void vkpace_reset(vkpace *p, uint64_t now, uint64_t f, uint64_t draws, uint64_t rec, uint64_t cpu) {
    memset(p->itv, 0, sizeof p->itv); p->ng = p->ns = p->nd = 0;
    p->t0 = now; p->f0 = f; p->draws0 = draws; p->rec0 = rec; p->cpu0 = cpu;
}
#endif
