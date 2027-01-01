// PEANUTS: a Peanuts test file (the feeder ring in hle_audio.c, DM_AUDIO_FEED)
// The Android output path of hle_audio.c on Linux (stubbed AAudio): a six-channel AudioOut played through the stereo device callback, and the feeder ring that keeps a game with
// a shallow queue (3 blocks of 256 frames) from underrunning a 960-frame burst (Octopath Traveler 0, issue #9). The "game" is a thread that gives each released block back at once.
#include <stdbool.h>
#include "../hle.h"
// the take-overs' trampolines are arm64 assembly and a section table: on Linux they are plain functions nothing calls
#undef HLE_FORCE
#undef HLE_FORCE_BIG
#define HLE_FORCE(mangled, why, ret, cname, ...) static ret cname(__VA_ARGS__) __attribute__((unused)); static ret cname(__VA_ARGS__)
#define HLE_FORCE_BIG HLE_FORCE
plat_sem_t *plat_sem_create(long v) { (void)v; return NULL; }   // the release notify and host outputs, not reached
void plat_sem_signal(plat_sem_t *s) { (void)s; }
int plat_sem_wait_ns(plat_sem_t *s, int64_t ns) { (void)s; (void)ns; return -1; }
void plat_sem_destroy(plat_sem_t *s) { (void)s; }
void *dm_bigstack_caller(void *ra) { return ra; }
#include "../hle_audio.c"
#include <assert.h>
#include <math.h>
#include <time.h>
__thread _Atomic int dm_host_work;
static uint64_t vt;   // 3DECKER-NX: the clock of play(), below; 0: the real one
uint64_t now_ns(void) { if (vt) return vt; struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (uint64_t)t.tv_sec * 1000000000ull + t.tv_nsec; }
void *objmap_get(const void *k) { (void)k; return NULL; }
void objmap_put(const void *k, void *v) { (void)k; (void)v; }
void *objmap_del(const void *k) { (void)k; return NULL; }
void hle_signal_system_event(void *g) { (void)g; }
int hle_signal_bound_system_event(void *g) { hle_signal_system_event(g); return 1; }
void hle_bind_system_event(void *g, int ac) { (void)g; (void)ac; }
module_t *module_of(const void *p) { (void)p; return NULL; }
int dm_guest_as_contains(uintptr_t a) { (void)a; return 0; }
void dm_host_helper_qos(plat_qos_t q) { (void)q; }

// the NDK's calls the stream's open and close reach; no test starts a stream
aaudio_result_t AAudio_createStreamBuilder(AAudioStreamBuilder **b) { (void)b; return -1; }
const char *AAudio_convertResultToText(aaudio_result_t r) { (void)r; return "stub"; }
const char *AAudio_convertStreamStateToText(aaudio_stream_state_t s) { (void)s; return "stub"; }
void AAudioStreamBuilder_setDirection(AAudioStreamBuilder *b, int v) { (void)b; (void)v; }
void AAudioStreamBuilder_setPerformanceMode(AAudioStreamBuilder *b, int v) { (void)b; (void)v; }
void AAudioStreamBuilder_setSharingMode(AAudioStreamBuilder *b, int v) { (void)b; (void)v; }
void AAudioStreamBuilder_setFormat(AAudioStreamBuilder *b, int v) { (void)b; (void)v; }
void AAudioStreamBuilder_setChannelCount(AAudioStreamBuilder *b, int v) { (void)b; (void)v; }
void AAudioStreamBuilder_setSampleRate(AAudioStreamBuilder *b, int v) { (void)b; (void)v; }
void AAudioStreamBuilder_setUsage(AAudioStreamBuilder *b, int v) { (void)b; (void)v; }
void AAudioStreamBuilder_setContentType(AAudioStreamBuilder *b, int v) { (void)b; (void)v; }
void AAudioStreamBuilder_setDataCallback(AAudioStreamBuilder *b, AAudioStream_dataCallback f, void *c) { (void)b; (void)f; (void)c; }
void AAudioStreamBuilder_setErrorCallback(AAudioStreamBuilder *b, AAudioStream_errorCallback f, void *c) { (void)b; (void)f; (void)c; }
aaudio_result_t AAudioStreamBuilder_openStream(AAudioStreamBuilder *b, AAudioStream **s) { (void)b; (void)s; return -1; }
aaudio_result_t AAudioStreamBuilder_delete(AAudioStreamBuilder *b) { (void)b; return 0; }
static int n_closed, stop_answer; aaudio_result_t AAudioStream_close(AAudioStream *s) { (void)s; n_closed++; return 0; }
aaudio_result_t AAudioStream_requestStart(AAudioStream *s) { (void)s; return 0; }
aaudio_result_t AAudioStream_requestStop(AAudioStream *s) { (void)s; return stop_answer; }
int32_t AAudioStream_getBufferCapacityInFrames(AAudioStream *s) { (void)s; return 0; }
int32_t AAudioStream_getDeviceId(AAudioStream *s) { (void)s; return 0; }
int32_t AAudioStream_getFramesPerBurst(AAudioStream *s) { (void)s; return 0; }
int32_t AAudioStream_getPerformanceMode(AAudioStream *s) { (void)s; return 0; }
int32_t AAudioStream_getSampleRate(AAudioStream *s) { (void)s; return 0; }
int32_t AAudioStream_getSharingMode(AAudioStream *s) { (void)s; return 0; }
aaudio_stream_state_t AAudioStream_getState(AAudioStream *s) { (void)s; return 0; }
aaudio_result_t AAudioStream_setBufferSizeInFrames(AAudioStream *s, int32_t n) { (void)s; return n; }
aaudio_result_t AAudioStream_waitForStateChange(AAudioStream *s, aaudio_stream_state_t i, aaudio_stream_state_t *o, int64_t t) { (void)s; (void)i; (void)o; (void)t; return -1; }

enum { NB = 3, BF = 256, BURST = 960 };
static int nb = NB, bf = BF, burst = BURST;   // 3DECKER-NX: the shape run() plays
static int16_t pcm[NB][BF * 6];
static gbuf blk[NB];
static aout A; static struct aa_out O;
static _Atomic int game_run;
static void *game(void *p) {   // as the game's audio thread: a released block goes straight back to the pending queue
    (void)p;
    while (atomic_load(&game_run)) {
        uint32_t rh = atomic_load(&A.rel_head), rt = atomic_load(&A.rel_tail);
        if (rh == rt) { usleep(200); continue; }
        gbuf *b = A.rel[rh & (RELMAX - 1)]; atomic_store(&A.rel_head, rh + 1);
        uint32_t qt = atomic_load(&A.q_tail); A.q[qt & (QMAX - 1)] = b; atomic_store(&A.q_tail, qt + 1);
    }
    return NULL;
}
static void setup(int feed) {
    memset(&A, 0, sizeof A); memset(&O, 0, sizeof O);
    A.ch = 6; atomic_init(&A.state, STATE_STARTED); atomic_init(&A.vol, 0x3f800000u);
    for (int i = 0; i < nb; i++) {
        for (int f = 0; f < bf; f++) { int16_t *s = pcm[i] + f * 6; memset(s, 0, 12); s[0] = 10000; s[2] = 10000; }   // front left and center: left 10000 + 7070, right 7070
        blk[i] = (gbuf){pcm[i], (uint64_t)bf * 12, (uint64_t)bf * 12}; A.q[i] = &blk[i];
    }
    atomic_init(&A.q_tail, nb);
    O.a = &A; O.ch = 2; O.rate = RATE; atomic_init(&O.lost, 0);
    if (feed) { O.ring = malloc((size_t)FEED_RING * 4); O.target = burst + RATE / 200; }
}
static unsigned run(int feed, int *bad_samples) {
    setup(feed); atomic_store(&game_run, 1); pthread_t g; pthread_create(&g, NULL, game, NULL);
    aa_feed_start(&O);
    int16_t out[BURST * 2]; *bad_samples = 0;
    for (int c = 0; c < 25; c++) {
        memset(out, 0x55, sizeof out);
        aa_render(NULL, &O, out, burst);
        if (c) for (int f = 0; f < burst; f++) if (out[f * 2] != 10000 + 7070 || out[f * 2 + 1] != 7070) (*bad_samples)++;
        usleep((useconds_t)(burst * 1000000ll / RATE));
    }
    aa_feed_stop(&O); atomic_store(&game_run, 0); pthread_join(g, NULL); free(O.ring);
    return (unsigned)atomic_load(&A.under_n);
}
// 3DECKER-NX: a phone's callback pattern played through the real callback, feeder look and measure on a clock of its own (now_ns), one event after another, so it gives the same
// numbers on any machine. A round: the callbacks of pat, gap_us apart, then nothing until the time of the frames they took has passed. The game gives a released block back turn_us after
// it was released, one at a time. The watchdog looks every 50 ms (aa_feed_grow without its thread)
// vary: the callbacks of a round come out of a fixed series instead: vary of them, each of 64 to 384 frames in steps of 16
typedef struct { const char *name; int pat[8], gap_us, blocks, frames, ch, turn_us, first, vary; } shape;   // first: the ring's size at the start (0: none)
typedef struct { unsigned under[4]; double ms[4]; uint32_t ring, most; } played;   // each 2,000 callbacks
static played play(const shape *g, int grow) {
    static int16_t snd[8][2048 * 6]; static gbuf b[8]; int16_t out[2048 * 2]; played r = {0};
    memset(&A, 0, sizeof A); memset(&O, 0, sizeof O); A.ch = g->ch; atomic_init(&A.state, STATE_STARTED); atomic_init(&A.vol, 0x3f800000u);
    for (int i = 0; i < g->blocks; i++) { b[i] = (gbuf){snd[i], (uint64_t)g->frames * 2 * g->ch, (uint64_t)g->frames * 2 * g->ch}; A.q[i] = &b[i]; }
    atomic_init(&A.q_tail, g->blocks);
    O.a = &A; O.ch = 2; O.rate = RATE;
    if (g->first) { O.ring = malloc((size_t)FEED_RING * 4); O.target = g->first; atomic_store(&O.fon, 1); while (atomic_load(&O.rt) < O.target && aa_feed_step(&O, 1500) == 500) {} }
    uint64_t cb = 1000000000ull, feed = cb, game = 0, dog = cb, round = cb; uint32_t rnd = 1077; int k = 0; unsigned n = 0, u0 = 0; uint64_t b0 = 0;
    while (n < 8000) {
        if (!game && atomic_load(&A.rel_head) != atomic_load(&A.rel_tail)) game = vt + g->turn_us * 1000ull;
        vt = cb; if (feed < vt) vt = feed; if (dog < vt) vt = dog; if (game && game < vt) vt = game;
        if (vt == game) {
            uint32_t h = atomic_load(&A.rel_head), t = atomic_load(&A.q_tail); A.q[t & (QMAX - 1)] = A.rel[h & (RELMAX - 1)];
            atomic_store(&A.rel_head, h + 1); atomic_store(&A.q_tail, t + 1); game = 0;
        } else if (vt == cb) {
            int f = g->pat[k]; if (g->vary) { rnd = rnd * 1103515245u + 12345u; f = 64 + 16 * (int)((rnd >> 16) % 21); }
            aa_render(NULL, &O, out, f); n++;
            round += (uint64_t)f * 1000000000ull / RATE; cb += g->gap_us * 1000ull;
            if (g->vary ? ++k == g->vary : k == 7 || !g->pat[++k]) { k = 0; cb = round; }
            if (n % 2000 == 0) { int w = n / 2000 - 1; r.under[w] = (unsigned)(A.under_n - u0); r.ms[w] = (A.under_b - b0) / (2.0 * g->ch) / 48; u0 = A.under_n; b0 = A.under_b; }
        } else if (vt == dog) {
            dog += 50000000ull; uint32_t w = grow ? atomic_exchange(&O.want, 0) : 0;
            if (w) { O.target = w; if (!O.ring) { O.ring = malloc((size_t)FEED_RING * 4); atomic_store(&O.fon, 2); } }
        } else feed = vt + (atomic_load(&O.fon) == 1 ? aa_feed_step(&O, 1500) : 500) * 1000ull;
    }
    r.ring = O.ring ? O.target : 0; r.most = aad_most(&O.dem); free(O.ring); O.ring = NULL; vt = 0;
    return r;
}
static void patterns(void) {
    static const shape S[] = {
        // a pattern that gives the vivo phone's two reports (the frames of one round are a guess that fits both, no log says them): 1.8.2 with a ring for a burst of 288,
        // 651 to 653 underruns and 2,952 to 2,963 ms (#1075), and 1.8.1 without one, 1,484 and 2,963 to 2,969 ms (#997)
        {"#1075, 832 in a row, 1.8.2's ring", {64, 384, 384}, 100, 3, 128, 6, 1000, 528},
        {"#997, 896 in a row, no ring", {64, 64, 384, 384}, 100, 2, 200, 6, 100, 0},
        {"832 in a row, a ring for a burst of 384", {384, 384, 64}, 100, 3, 240, 2, 300, 624},
        {"832 in a row, no ring", {384, 384, 64}, 100, 3, 240, 2, 300, 0},
        {"960 in a row", {384, 384, 192}, 100, 3, 240, 2, 1000, 624},
    }, GOOD[] = {   // phones that play well: nothing may change
        {"192 every 4 ms", {192}, 0, 4, 240, 2, 300, 0}, {"96 every 2 ms", {96}, 0, 2, 240, 2, 300, 0}, {"64 and 192", {192, 64, 192, 192}, 50, 4, 256, 6, 300, 0},
        {"832 in a row, a game with 21 ms blocks", {384, 384, 64}, 100, 3, 1024, 2, 300, 0},
        {"a slow game on a good phone (silence is the game's)", {192}, 0, 2, 240, 2, 6500, 0},
    };
    for (unsigned i = 0; i < sizeof S / sizeof *S; i++) {
        played o = play(&S[i], 0), w = play(&S[i], 1);
        printf("audio pattern: %s: %u underruns, %.0f ms of silence in 2,000 callbacks; measured (%u at once, ring %u): %u / %.0f ms, then %u / %.0f ms\n", S[i].name, o.under[1], o.ms[1], w.most, w.ring,
               w.under[0], w.ms[0], w.under[1], w.ms[1]);
        if (i < 2) assert(fabs(o.under[1] - (i ? 1485. : 652.)) < (i ? 80 : 35) && fabs(o.ms[1] - (i ? 2966. : 2957.)) < 180);   // the reports' numbers
        fflush(stdout); assert(o.under[1] > 500 && o.ms[1] > 1000 && w.ring > w.most && w.ring <= AAD_MAX && w.ms[0] < o.ms[0] / 2 && !w.under[2] && !w.under[3]);
    }
    // report #1077 (the same phone model): callbacks of 64 to 384 frames, 3.0 blocks queued, 654 underruns and 2,968 ms per 2,000. How they are spread in a round is not in the log
    for (int v = 3; v <= 4; v++) for (int f = 0; f <= 528; f += 528) {
        const shape s = {"", {0}, 100, 3, 128, 6, 1000, f, v}; played o = play(&s, 0), w = play(&s, 1);
        printf("audio pattern: #1077, %d callbacks of 64 to 384 in a row, ring %d: %u underruns, %.0f ms; measured (ring %u): %u / %.0f ms, then %u / %.0f, %u / %.0f, %u / %.0f ms\n", v, f, o.under[1], o.ms[1], w.ring,
               w.under[0], w.ms[0], w.under[1], w.ms[1], w.under[2], w.ms[2], w.under[3], w.ms[3]);
        fflush(stdout); assert(o.ms[1] > 1500 && w.ring > 528 && w.ring <= AAD_MAX && w.ms[1] < 10 && w.ms[2] < 10 && w.ms[3] < 10);
    }
    for (unsigned i = 0; i < sizeof GOOD / sizeof *GOOD; i++) {
        played w = play(&GOOD[i], 1); printf("audio pattern: %s: %u underruns, ring %u\n", GOOD[i].name, w.under[1], w.ring); fflush(stdout);
        assert(!w.ring && (i == 4) == !!w.under[1]);
    }
}
// The ring made while the stream plays, with its threads: the callback hands the queue to the feeder and no sample is lost or doubled
static void grown_live(void) {
    nb = 3; bf = 256; burst = 960; setup(0); int16_t out[BURST * 2];
    for (int i = 0; i < nb; i++) for (int f = 0; f < bf; f++) { pcm[i][f * 6] = (int16_t)(i * bf + f); pcm[i][f * 6 + 2] = 0; }   // 0 to 767, over and over
    atomic_store(&game_run, 1); pthread_t g; pthread_create(&g, NULL, game, NULL);
    int last = -1, wrong = 0;
    for (int c = 0; c < 60; c++) {
        if (c == 5) { atomic_store(&O.want, 1200); assert(aa_feed_grow(&O) == 0); }
        if (c == 30) { atomic_store(&O.want, 1000); assert(aa_feed_grow(&O) == -1); atomic_store(&O.want, 1500); assert(aa_feed_grow(&O) == 1200); }
        memset(out, 0, sizeof out); aa_render(NULL, &O, out, 240);
        unsigned miss = (unsigned)(atomic_load(&A.under_b) / 12); static unsigned m0; int got = 240 - (int)(miss - m0); m0 = miss;
        for (int f = 0; f < got; f++) { if (last >= 0 && out[f * 2] != (last + 1) % (nb * bf)) wrong++; last = out[f * 2]; }
        usleep(5000);
    }
    assert(atomic_load(&O.fon) == 1); aa_feed_stop(&O); atomic_store(&game_run, 0); pthread_join(g, NULL); free(O.ring);
    printf("audio feed: a ring made and made larger while the stream plays: %d wrong samples\n", wrong); fflush(stdout); assert(!wrong);
}
static void soft_mix(void) {   // 3DECKER-NX: DM_AUDIO_SOFT_CLIP: nothing changes up to SOFT_T, then no step, never down as the input goes up, never past full scale, the same on both sides
    int last = 0;
    for (int64_t x = 0; x <= 3 * 32768; x++) {
        int y = mix_out(x, 1), n = mix_out(-x, 1), h = mix_out(x, 0);
        assert(n == -y && y >= last && y - last <= 1 && y <= 32767 && h == (x > 32767 ? 32767 : x));
        if (x <= SOFT_T) assert(y == x);
        last = y;
    }
    assert(mix_out(-40000, 0) == -32768 && last < 32767);
    printf("audio soft clip: %d at full scale, %d at the most the six channels add up to\n", mix_out(32767, 1), mix_out(87343, 1));
}
int main(void) {
    soft_mix();
    {   // an output that refuses to stop is closed: a callback still coming would read the queue beside the silent sink
        static struct aa_out o; int n = n_closed; o.s = (AAudioStream *)&o; stop_answer = AAUDIO_ERROR_TIMEOUT;
        au_stop(&o); stop_answer = 0;
        assert(!o.s && n_closed == n + 1 && atomic_load(&o.lost));
    }
    {   // a stalled low-latency stream reopens through the mixer, once and for that output alone; a disconnect does not; a watchdog that ran late blames no stream
        static struct aa_out stalled, routed, timed;
        aa_error(NULL, &routed, AAUDIO_ERROR_DISCONNECTED);
        assert(!aa_change_mode(&routed, AAUDIO_PERFORMANCE_MODE_LOW_LATENCY, 1));
        assert(!aa_change_mode(&stalled, AAUDIO_PERFORMANCE_MODE_NONE, 0));
        assert(aa_change_mode(&stalled, AAUDIO_PERFORMANCE_MODE_LOW_LATENCY, 0));
        assert(stalled.use_mixer && atomic_load(&stalled.lost) && !routed.use_mixer);
        assert(!aa_change_mode(&stalled, AAUDIO_PERFORMANCE_MODE_LOW_LATENCY, 0));
        aa_error(NULL, &timed, AAUDIO_ERROR_TIMEOUT);
        assert(aa_change_mode(&timed, AAUDIO_PERFORMANCE_MODE_LOW_LATENCY, 1));
        assert(!wd_late(0, wd_stall_ns() * 2) && !wd_late(5, 5 + wd_stall_ns()));   // the first look, and one in time
        assert(wd_late(5, 6 + wd_stall_ns()) && !wd_late(9, 5));
    }
    patterns();   // 3DECKER-NX
    // one callback, no ring: a 6-channel block reaches the stereo device whole and in order (the frame stride is the guest's 12 bytes, the device's 4), the rest is silence
    setup(0); int16_t out[BURST * 2]; memset(out, 0x55, sizeof out);
    aa_render(NULL, &O, out, BURST);
    for (int f = 0; f < NB * BF; f++) assert(out[f * 2] == 10000 + 7070 && out[f * 2 + 1] == 7070);
    for (int f = NB * BF; f < BURST; f++) assert(out[f * 2] == 0 && out[f * 2 + 1] == 0);
    assert(atomic_load(&A.under_n) >= 1 && atomic_load(&A.under_b) == (BURST - NB * BF) * 12);   // the shortfall in the guest's 6-channel bytes (one underrun per 128-frame pull that found the queue empty)
    assert(atomic_load(&A.rel_tail) == NB && !atomic_load(&A.over_n));
    int bad; unsigned plain = run(0, &bad), fed = run(1, &bad);
    printf("audio feed: burst of %d frames, %d-frame blocks queued x%d: %u underruns without the ring, %u with it (%d wrong samples)\n", BURST, BF, NB, plain, fed, bad);
    fflush(stdout); assert(plain >= 20);   // a callback comes up short each time: the shallow queue, as in the report
    assert(fed <= 1 && bad == 0);   // the ring is primed before the stream starts; every sample is the downmix
    nb = 2; bf = 240; burst = 384;   // 3DECKER-NX: a phone that asks for 384 frames at once and a game with two 240-frame blocks (#969, #997): the ring's default covers it
    assert(burst >= FEED_MIN_BURST && 256 < FEED_MIN_BURST);
    plain = run(0, &bad); fed = run(1, &bad);
    printf("audio feed: burst of %d frames, %d-frame blocks queued x%d: %u underruns without the ring, %u with it (%d wrong samples)\n", burst, bf, nb, plain, fed, bad);
    fflush(stdout); assert(plain >= 8 && fed <= 1 && bad == 0);
    grown_live();   // 3DECKER-NX
    puts("audio feed: six-channel blocks through the stereo path, ring, and underrun accounting passed");
    return 0;
}
