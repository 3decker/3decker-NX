// 3DECKER-NX: DM_AUDIO_GAPS=1 (off by default): a log line for each short hole in the audio renderer's sound, with what the game and the host did around it.
// The Android track's own counters cannot show such a hole: the host's callback always hands over frames, silence when it has none, and a hole the game itself renders
// is sound like any other. Two kinds, told apart here:
//   - "the output ran dry": the callback found no block queued and played silence. The render thread was late (render gap, waits for the locks);
//   - "the game's sound fell": the rendered blocks themselves go quiet for 20 ms to 2 s between loud ones. The counts from 0.2 s before the hole to its end say why:
//       voices paused and restarted, game pace under 1      the game puts its sound back in step with its frames (audio_sync.h)
//       a decoder stopped, flushed or ended                 a movie starts over
//       video packets refused, no movie sound or Opus       the player cannot feed its sound past a full video queue
//       slow file reads                                     a stream waits for the storage
//       fewer commands than before                          the voices were stopped or dropped; the same number: they play on without data, or at volume 0
// At most one line every 0.4 s, and a summary every 10 s, so a log without holes says so. The counters are weak, as dm_log_mask is: every program that includes this shares them
#pragma once
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum { AG_UPDATE, AG_PAUSE, AG_RESTART, AG_OPUS, AG_MSOUND, AG_VIN, AG_VREFUSED, AG_VPIC, AG_VSTOP, AG_VEND, AG_SLOWREAD, AG_DRY, AG_DRYFRAMES, AG_DRY2, AG_N };   // AG_DRY2: an output the game opened itself
__attribute__((weak)) _Atomic uint64_t ag_count[AG_N];
__attribute__((weak)) _Atomic int ag_state = -1;   // -1: DM_AUDIO_GAPS not read yet
static inline int ag_on(void) {
    int s = atomic_load_explicit(&ag_state, memory_order_relaxed);
    if (s < 0) { const char *e = getenv("DM_AUDIO_GAPS"); s = e && atoi(e) > 0; atomic_store_explicit(&ag_state, s, memory_order_relaxed); }
    return s;
}
static inline void ag_add(int k, uint64_t n) { if (ag_on()) atomic_fetch_add_explicit(&ag_count[k], n, memory_order_relaxed); }
static inline void ag_hit(int k) { ag_add(k, 1); }

enum { AG_RING = 64, AG_BACK = 40 };   // blocks of 5 ms: the counts start AG_BACK blocks (0.2 s) before the hole
#define AG_SHORT_NS 20000000ull        // a rest this short is in the sound
#define AG_LONG_NS 2000000000ull       // and one this long is the sound's own end
#define AG_LINE_NS 400000000ull
#define AG_SUMMARY_NS 10000000000ull
#define AG_SLOWREAD_NS 50000000ull
#define AG_LOUD 600                    // the level under which a sound is not followed (of 32767)
typedef struct { uint64_t t, n[AG_N]; uint32_t cmds; float gap_ms, lock_ms; } ag_snap;
typedef struct {
    ag_snap ring[AG_RING]; unsigned head; uint64_t last_t;   // one snapshot a block
    float level; int quiet, low; uint64_t quiet_t, last_gap_t, last_line_t, sum_t; ag_snap from; float from_level; float gap_ms, lock_ms;   // from: 0.2 s before the hole; gap_ms, lock_ms: the longest since
    unsigned gaps, dry, skipped, sum_gaps, sum_dry; int sum_peak;
} ag_t;
static inline const ag_snap *ag_back(const ag_t *g, unsigned blocks) { unsigned have = g->head < AG_RING ? g->head : AG_RING; if (blocks > have) blocks = have; return &g->ring[(g->head - blocks) % AG_RING]; }

// One rendered block: its time, peak, the commands of its list, the wait for the locks before it and the game's pace. 1: `line` holds something to log
static inline int ag_block(ag_t *g, uint64_t now, int peak, uint32_t cmds, uint64_t lock_ns, double pace, char *line, size_t cap) {
    ag_snap s = {.t = now, .cmds = cmds, .gap_ms = g->last_t ? (float)((now - g->last_t) / 1e6) : 0, .lock_ms = (float)(lock_ns / 1e6)};
    for (int i = 0; i < AG_N; i++) s.n[i] = atomic_load_explicit(&ag_count[i], memory_order_relaxed);
    if (!g->last_t) { g->sum_t = now; g->ring[g->head++ % AG_RING] = s; g->last_t = now; g->level = (float)peak; return 0; }
    const ag_snap prev = *ag_back(g, 1);
    int kind = 0; uint64_t t0 = now; ag_snap from = {0}; float before = g->level;
    if (peak > g->sum_peak) g->sum_peak = peak;
    int is_quiet = g->level >= AG_LOUD && (float)peak * 32 < g->level;
    if (is_quiet && !g->quiet) { g->quiet = 1; g->quiet_t = now; g->low = peak; g->from = *ag_back(g, AG_BACK); g->from_level = g->level; g->gap_ms = g->lock_ms = 0;
        for (unsigned i = 1; i <= AG_BACK && i <= g->head; i++) { const ag_snap *b = ag_back(g, i); if (b->gap_ms > g->gap_ms) g->gap_ms = b->gap_ms; if (b->lock_ms > g->lock_ms) g->lock_ms = b->lock_ms; } }
    if (g->quiet) {
        if (s.gap_ms > g->gap_ms) g->gap_ms = s.gap_ms;
        if (s.lock_ms > g->lock_ms) g->lock_ms = s.lock_ms;
        if (!is_quiet) { g->quiet = 0; if (now - g->quiet_t >= AG_SHORT_NS) { kind = 1; t0 = g->quiet_t; from = g->from; before = g->from_level; } }
        else { if (peak > g->low) g->low = peak; if (now - g->quiet_t > AG_LONG_NS) { g->quiet = 0; g->level = 0; } }
    }
    if (!g->quiet) g->level = (float)peak > g->level ? (float)peak : g->level * 0.9975f;   // held through a hole, half gone in 1.4 s otherwise
    if (!kind && (s.n[AG_DRY] != prev.n[AG_DRY] || s.n[AG_DRY2] != prev.n[AG_DRY2])) {
        kind = 2; from = *ag_back(g, AG_BACK); g->gap_ms = s.gap_ms; g->lock_ms = s.lock_ms;
        for (unsigned i = 1; i <= AG_BACK && i <= g->head; i++) { const ag_snap *b = ag_back(g, i); if (b->gap_ms > g->gap_ms) g->gap_ms = b->gap_ms; if (b->lock_ms > g->lock_ms) g->lock_ms = b->lock_ms; }
    }
    g->ring[g->head++ % AG_RING] = s; g->last_t = now;
    if (kind == 1) { g->gaps++; g->sum_gaps++; } else if (kind == 2) { g->dry++; g->sum_dry++; }
    if (kind && g->last_line_t && now - g->last_line_t < AG_LINE_NS) { g->skipped++; if (kind == 1) g->last_gap_t = t0; kind = 0; }
    if (kind) {
        #define AG_D(k) (unsigned long long)(s.n[k] - from.n[k])
        char what[160];
        if (kind == 1) snprintf(what, sizeof what, "the game's sound fell from %.0f to %d of 32767 for %.0f ms, %.2f s after the last time", before, g->low, (now - t0) / 1e6, g->last_gap_t ? (t0 - g->last_gap_t) / 1e9 : 0.0);
        else snprintf(what, sizeof what, "the output ran dry%s", s.n[AG_DRY] != prev.n[AG_DRY] ? "" : " (one the game opened itself)");
        snprintf(line, cap, "audio gap %u: %s. From 0.2 s before: %u to %u commands, %llu updates, voices %llu paused %llu restarted, sound packets %llu Opus %llu movie, "
                 "video %llu packets %llu refused %llu pictures %llu stops %llu ends, %llu slow reads, dry %llu times %.1f ms, longest render gap %.1f ms, lock wait %.1f ms, game pace %.3f (%u more not logged)",
                 kind == 1 ? g->gaps : g->dry, what, from.cmds, prev.cmds, AG_D(AG_UPDATE), AG_D(AG_PAUSE), AG_D(AG_RESTART), AG_D(AG_OPUS), AG_D(AG_MSOUND), AG_D(AG_VIN), AG_D(AG_VREFUSED), AG_D(AG_VPIC),
                 AG_D(AG_VSTOP), AG_D(AG_VEND), AG_D(AG_SLOWREAD), AG_D(AG_DRY) + AG_D(AG_DRY2), (double)AG_D(AG_DRYFRAMES) / 48.0, g->gap_ms, g->lock_ms, pace, g->skipped);
        #undef AG_D
        if (kind == 1) g->last_gap_t = t0;
        g->last_line_t = now; g->skipped = 0;
        return 1;
    }
    if (now - g->sum_t >= AG_SUMMARY_NS) {
        snprintf(line, cap, "audio gaps: %u in the game's sound and %u in the output in the last %.0f s, peak %d of 32767, game pace %.3f", g->sum_gaps, g->sum_dry, (now - g->sum_t) / 1e9, g->sum_peak, pace);
        g->sum_t = now; g->sum_gaps = g->sum_dry = 0; g->sum_peak = 0;
        return 1;
    }
    return 0;
}
#ifdef LOG
static inline void ag_note(ag_t *g, uint64_t now, const int16_t *pcm, int n, uint32_t cmds, uint64_t lock_ns, double pace) {
    int peak = 0; char line[768];
    for (int i = 0; i < n; i++) { int v = pcm[i] < 0 ? -pcm[i] : pcm[i]; if (v > peak) peak = v; }
    if (ag_block(g, now, peak, cmds, lock_ns, pace, line, sizeof line)) LOG("%s", line);
}
#endif
