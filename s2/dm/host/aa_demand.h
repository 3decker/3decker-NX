// 3DECKER-NX: how much sound an AAudio stream asks for ahead of the time it plays, measured in its callback, and the feeder ring (hle_audio.c) that needs. Free of AAudio, so a
// host test can play a phone's pattern through it (dm/host/tests/t_audio_demand.c). The burst a stream reports does not say it: a vivo phone calls back three times in a row for
// 64 to 384 frames and then not at all for about 17 ms, so a ring of the burst and 5 ms (1.8.2) ran dry in each round while the game had three blocks queued (reports #997, #1075:
// 2,963 ms of silence per 2,000 callbacks before the ring, 2,952 with it).
// The measure is a bucket the callbacks fill and the played time empties: its height is what was asked ahead of time, its highest point in a round (from empty to empty) what
// must be ready when the round begins. The ring is only started or made larger when rounds come up short although the game had sound queued as they began; a phone that plays
// well never gets there, and a game that is late with its sound (loading) does not count. Integers only; one writer, the callback
#ifndef AA_DEMAND_H
#define AA_DEMAND_H
#include <stdint.h>

enum { AAD_STEP = 64, AAD_NB = 40,        // the rounds' heights are counted in steps of 64 frames, to 2560
       AAD_WINDOW_MS = 1000,              // the rounds of one second decide ...
       AAD_SHORT_MIN = 8,                 // ... when this many came up short, and at least a quarter of all
       AAD_MIN = 480,                     // a ring is not started for rounds under 10 ms
       AAD_SPARE = 240,                   // 5 ms over the round, as the ring keeps over a burst
       AAD_MAX = 2400 };                  // 50 ms: the most a ring grows to
typedef struct {
    uint64_t t, win_t0;                   // the last callback; the window's start (ns)
    uint64_t level;                       // frames asked ahead of time, in 1/1024
    uint32_t peak; int open, fed, miss;   // the round: its height; one is open, its first callback got sound, one came up short
    uint32_t rounds, shorts; uint16_t h[AAD_NB];   // the window: rounds, those short though fed, their heights
    uint32_t most;                        // the largest height since aad_most took it (the log's)
} aa_demand;

static inline uint32_t aad_most(aa_demand *m) { uint32_t v = m->most; m->most = 0; return v; }
// A callback at now for frames (48 kHz), of which missing were silence. The ring's size this second's rounds ask for, when it is over have (0: no ring); else 0
static inline uint32_t aad_note(aa_demand *m, uint64_t now, uint32_t frames, uint32_t missing, uint32_t have) {
    uint32_t want = 0;
    uint64_t dt = m->t && now > m->t ? now - m->t : 0; if (dt > 1000000000ull) dt = 1000000000ull;
    uint64_t gone = dt * 48 * 1024 / 1000000; gone += gone / 32;   // (3 % more: the card's clock and ours differ, and what is left must not add up)
    m->t = now; if (!m->win_t0) m->win_t0 = now;
    if (gone >= m->level) {   // the round before is over
        if (m->open) {
            m->rounds++;
            if (m->fed && m->miss) { uint32_t b = (m->peak + AAD_STEP - 1) / AAD_STEP; m->shorts++; m->h[b < AAD_NB ? b : AAD_NB - 1]++; }
        }
        m->level = 0; m->peak = 0; m->open = 1; m->miss = 0; m->fed = missing < frames;
        if (now - m->win_t0 >= AAD_WINDOW_MS * 1000000ull) {
            if (m->shorts >= AAD_SHORT_MIN && m->shorts * 4 >= m->rounds) {
                uint32_t n = 0, b = 0; while (b < AAD_NB - 1 && (n += m->h[b]) * 10 < m->shorts * 9) b++;   // nine in ten of them: one late round does not size it
                uint32_t need = b * AAD_STEP; want = need + AAD_SPARE; if (want > AAD_MAX) want = AAD_MAX;
                if (need < AAD_MIN || want <= have) want = 0;
            }
            m->win_t0 = now; m->rounds = m->shorts = 0; for (int i = 0; i < AAD_NB; i++) m->h[i] = 0;
        }
    } else m->level -= gone;
    m->level += (uint64_t)frames * 1024;
    uint32_t l = (uint32_t)((m->level + 1023) / 1024); if (l > m->peak) m->peak = l; if (l > m->most) m->most = l;
    if (missing) m->miss = 1;
    return want;
}
#endif
