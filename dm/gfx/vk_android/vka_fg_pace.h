// PEANUTS(upstream-candidate): pure-C frame-generation pacing math (used by vka_framegen.c and tested by dm/host/tests/t_android_fgpace.c).
// Breaks the positive feedback loop between lsfg_pacer's smoothed_interval, VK_GOOGLE_display_timing hold,
// and FIFO swapchain backpressure: when vkAcquireNextImageKHR blocks while the present thread spent no time
// waiting for the game (neither in the present queue nor on the game's GPU fence), the measured arrival interval
// is bounded by our own display pacing rather than the game's speed, so the pacer relaxes smoothed_interval
// back toward the game's unthrottled cadence.
#pragma once
#include "lsfg/lsfg.h"
#include <math.h>
#include <stddef.h>
#include <stdint.h>

// From upstream PR #3559: a dynamic-resolution crop still fills the same window. Keep an existing full-window chain for a smaller crop of the same aspect so the next
// frame has a previous input. A format alias needs a bitwise copy, which cannot scale.
static inline int vka_fg_scale_crop(uint32_t chain_w, uint32_t chain_h, uint32_t win_w, uint32_t win_h,
                                    uint32_t crop_w, uint32_t crop_h, int copy) {
    return !copy && chain_w == win_w && chain_h == win_h && crop_w < win_w && crop_h < win_h &&
           (uint64_t)crop_w * win_h == (uint64_t)crop_h * win_w;
}

typedef struct {
    int warm;
    size_t ng;
    int capped;
    int throttled;
    double interval;
    double hold;
} vka_fg_pace_out;

// PEANUTS (after Banana Native 0.3.54's DM_LSFG_CAP_HOLD): the refresh cap's verdict (how many generated frames fit in a game frame on the panel) held. A new verdict is
// taken once it held for hold_s, a lower one after a third of that: generating slows a game whose speed follows its rate, which lengthens its interval and lets more fit,
// and not generating speeds it up again, so without it the verdict (and the output rate, 120 <-> 60) flipped with the game's intervals. hold_s <= 0: taken at once
typedef struct { size_t held, pending; double since; int set; } vka_fg_caphold;
static inline size_t vka_fg_cap_hold(vka_fg_caphold *h, size_t fit, double now, double hold_s) {
    if (!h) return fit;
    if (!h->set || hold_s <= 0) { h->set = 1; h->held = h->pending = fit; h->since = 0; }
    else if (fit == h->held) { h->pending = fit; h->since = 0; }
    else if (fit != h->pending || !h->since) { h->pending = fit; h->since = now; }
    else if (now - h->since >= (fit < h->held ? hold_s / 3 : hold_s)) { h->held = fit; h->since = 0; }
    return h->held;
}

// PEANUTS (after Banana Native 0.3.54's DM_LSFG_AUTOFLOW): the flow resolution the setting allows (user_flow; 0 = the game's own, 100) is the most it uses. While frame
// generation's GPU time (fg_ms, at the flow in use, measured fg_age_s ago: less than a second) takes more than budget % of the game's frame interval for 2 s, the flow drops
// a step of 25 points (not under 25 %); while a step up would keep it under 0.8 of the budget (the time growing with the flow's area) for 10 s, it rises a step, never above
// the setting. Returns the flow to use; *from: the flow before a step (0: none this frame). budget <= 0: the setting's flow
typedef struct { int flow, user, dir; double since; } vka_fg_autoflow;
static inline int vka_fg_autoflow_step(vka_fg_autoflow *a, int user_flow, int budget, double fg_ms, double fg_age_s, double interval_s, double now, int *from) {
    int user = user_flow > 0 ? user_flow : 100;
    *from = 0;
    if (budget <= 0 || !a->flow || a->flow > user || a->user != user) { a->flow = user; a->user = user; a->dir = 0; }
    else if (fg_ms > 0 && fg_age_s < 1.0 && interval_s > 0) {
        double share = fg_ms / (interval_s * 1e3) * 100.0, up = a->flow + 25 > user ? user : a->flow + 25, g = up / (double)a->flow;
        int lo = a->flow - 25 < 25 ? 25 : a->flow - 25, hi = (int)up;
        int dir = share > budget && lo < a->flow ? -1 : hi > a->flow && share * g * g < budget * 0.8 ? 1 : 0;
        if (dir != a->dir) { a->dir = dir; a->since = now; }
        else if (dir && now - a->since >= (dir < 0 ? 2.0 : 10.0)) { *from = a->flow; a->flow = dir < 0 ? lo : hi; a->dir = 0; }
    } else a->dir = 0;
    return a->flow;
}

// vka_fg_pace_step with the refresh cap's verdict held (caphold, hold_s: vka_fg_cap_hold; NULL: taken at once, as vka_fg_pace_step)
static inline vka_fg_pace_out vka_fg_pace_step_h(lsfg_pacer *pacer, uint64_t *count, uint32_t *warm_streak,
                                                 size_t capacity, int mult, int target, double period, uint64_t rns,
                                                 double now, size_t prev_ng, double acq_s, double game_wait_s, vka_fg_caphold *caphold, double hold_s);
static inline vka_fg_pace_out vka_fg_pace_step(lsfg_pacer *pacer, uint64_t *count, uint32_t *warm_streak,
                                               size_t capacity, int mult, int target, double period, uint64_t rns,
                                               double now, size_t prev_ng, double acq_s, double game_wait_s) {
    return vka_fg_pace_step_h(pacer, count, warm_streak, capacity, mult, target, period, rns, now, prev_ng, acq_s, game_wait_s, NULL, 0);
}
static inline vka_fg_pace_out vka_fg_pace_step_h(lsfg_pacer *pacer, uint64_t *count, uint32_t *warm_streak,
                                                 size_t capacity, int mult, int target, double period, uint64_t rns,
                                                 double now, size_t prev_ng, double acq_s, double game_wait_s, vka_fg_caphold *caphold, double hold_s) {
    vka_fg_pace_out o = {0};
    double acq_thresh = rns ? 0.5 * ((double)rns / 1e9) : 0.004;
    o.throttled = prev_ng > 0 && acq_s >= acq_thresh && game_wait_s < 0.002;
    double raw_iv = pacer->last_frame > 0 ? now - pacer->last_frame : 0.0;
    double deblocked = raw_iv > acq_s ? raw_iv - acq_s : 0.0;
    double cand = period > deblocked ? period : deblocked;
    // In uncapped display-interval mode (decoupled, or <=1.05 refreshes on >100 Hz panels where period is the host tick),
    // never pull smoothed_interval below 2.0 refreshes or generation will flip on/off around 1.9 refreshes (e.g. 61-62 fps / 120 Hz or 31 fps / 60 Hz).
    if (rns && (pacer->decoupled || (rns < 10000000ull && period * 1e9 <= 1.05 * (double)rns)) && period * 1e9 < 1.9 * (double)rns) {
        double floor_iv = 2.0 * (double)rns / 1e9;
        if (cand < floor_iv) cand = floor_iv;
    }
    float sample_iv = o.throttled && cand > 0 ? (float)cand : 0.0f;
    lsfg_plan plan = lsfg_pacer_plan_paced(pacer, capacity, mult, target, now, sample_iv);
    uint64_t c = (*count)++;
    o.warm = plan.warm && c + 1 >= 2;
    *warm_streak = o.warm ? *warm_streak + 1 : 0;
    size_t ng = o.warm && *warm_streak >= 2 ? plan.generations : 0;
    if (ng > capacity) ng = capacity;
    if (ng && rns && period > 0) {
        double gp = pacer->smoothed_interval > period ? pacer->smoothed_interval : period;
        double n = gp * 1e9 / (double)rns;   // refreshes in a game frame (60 fps on 120.46 Hz: 2.01; on 60.00 Hz: 1.00)
        size_t fit = n < 1.9 ? 0 : (size_t)(n + 0.1) - 1;
        fit = vka_fg_cap_hold(caphold, fit, now, hold_s);   // PEANUTS: the verdict held (DM_LSFG_CAP_HOLD)
        if (ng > fit) { ng = fit; o.capped = 1; pacer->issued = ng; }   // the pacer counts what was generated (its unloaded rate is measured on frames without)
    }
    o.ng = ng;
    double interval = pacer->smoothed_interval > 0 ? pacer->smoothed_interval : period;
    if (interval < period) interval = period;
    o.interval = interval;
    if (ng) o.hold = interval / (double)(ng + 1);
    // Snap a hold slightly above a whole number of refreshes down to that whole number (e.g. 34 ms at a 30 fps frame step -> 33.3 ms),
    // and snap up only within 0.02 refresh for off-nominal panels (119.88 / 59.94 Hz) without lengthening shorter intervals (e.g. 1.86 -> 2.0).
    if (ng && rns) {
        double r = o.hold * 1e9 / (double)rns, w = floor(r), n = round(r);
        if (w >= 1.0 && r - w <= 0.15) o.hold = w * (double)rns / 1e9;
        else if (n >= 1.0 && n > r && n - r <= 0.02) o.hold = n * (double)rns / 1e9;
    }
    return o;
}

// 3DECKER-NX (from upstream #3581): a fence wait in steps that stops once the GPU is hung (vka_framegen.c, as vka_present.c present_one's loop): a hung GPU on these
// drivers may never signal the fence nor report a lost device. wait(arg) is one step (vkWaitForFences with a 100 ms timeout); the result is its last one, `timeout`
// when the wait gave up on a hang
static inline int vka_fg_wait_bounded(int (*wait)(void *), int (*hung)(void), void *arg, int timeout) {
    int r;
    while ((r = wait(arg)) == timeout && !hung()) {}
    return r;
}
