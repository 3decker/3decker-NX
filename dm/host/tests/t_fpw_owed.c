// 3DECKER-NX: the 1/60 s steps a frame owes (fpw_owed.h) and their rows (fpslocker_rows.h vsync_owed_u32, rate_owed_f32, step_ticks_least_u32), on a simulated phone:
// each frame costs some time, the frame rate cap and, for a rate_owed_f32 row, the engine's own wait of n vsyncs hold it, and the value written at a present is the coming frame's.
// Built with FIXED the steps are the cap's alone, as before these rows: every slow phone below then fails
#include "../fpslocker_rows.h"
#include "../fpw_owed.h"
#include <assert.h>
#include <stdio.h>
static int bad;
#define CHECK(c, ...) do { if (!(c)) { bad++; printf("FAIL line %d: ", __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)
typedef struct { struct fpw_owed s; int cap, most, waits, off, n, peak; double t, steps, frames, step_cost; } sim_t;
static void start(sim_t *g, int cap, int most, int waits) { memset(g, 0, sizeof *g); g->cap = cap; g->most = most; g->waits = waits; g->n = 60 / cap; }
static int next(sim_t *g, double elapsed) {
#ifdef FIXED
    (void)elapsed; return 60 / g->cap;
#else
    return fpw_owed_next(&g->s, g->cap, g->most, g->waits, g->off, elapsed);
#endif
}
static double frame(sim_t *g, double cost) {   // one frame of cost seconds, and g->step_cost more a step
    double dt = cost + g->step_cost * g->n, cap = 1.0 / g->cap, own = g->waits ? g->n / 60.0 : 0;
    if (dt < cap) dt = cap;
    if (dt < own) dt = own;
    g->t += dt; g->steps += g->n; g->frames++;
    g->n = next(g, dt); if (g->n > g->peak) g->peak = g->n;
    return dt;
}
static void zero(sim_t *g) { g->t = g->steps = g->frames = 0; g->peak = 0; }
static double speed(const sim_t *g) { return g->steps / 60 / g->t; }
static double play(sim_t *g, double cost, double seconds) { zero(g); while (g->t < seconds) frame(g, cost); return speed(g); }
static double noise(void) { static unsigned x = 12345; x = x * 1103515245u + 12345u; return (x >> 16 & 0x7fff) / 32767.0; }

static void steady(void) {
    static const struct { int cap, most, waits, fps; double want; } k[] = {
        {60, 3, 0, 60, 1}, {60, 3, 0, 45, 1}, {60, 3, 0, 30, 1}, {60, 3, 0, 25, 1}, {60, 3, 0, 20, 1}, {60, 3, 0, 15, .75},   // JUMP FORCE at 60
        {30, 3, 0, 60, 1}, {30, 3, 0, 45, 1}, {30, 3, 0, 30, 1}, {30, 3, 0, 25, 1}, {30, 3, 0, 20, 1}, {30, 3, 0, 15, .75},   // and at its 30
        {20, 3, 0, 20, 1},
        {60, 2, 1, 60, 1}, {60, 2, 1, 45, 1}, {60, 2, 1, 40, 1}, {60, 2, 1, 30, 1}, {60, 2, 1, 25, 25 / 30.}, {60, 2, 1, 20, 20 / 30.},   // Sparking! ZERO: 30 fps at the least
        {30, 2, 1, 30, 1}, {30, 2, 1, 25, 25 / 30.} };
    for (unsigned i = 0; i < sizeof k / sizeof *k; i++) {
        sim_t g; start(&g, k[i].cap, k[i].most, k[i].waits); double v = play(&g, 1.0 / k[i].fps, 60);
        printf("cap %d, phone %d fps, most %d%s: speed %.4f (want %.4f), %.1f fps\n", k[i].cap, k[i].fps, k[i].most, k[i].waits ? ", the engine waits" : "", v, k[i].want, g.frames / g.t);
        CHECK(fabs(v / k[i].want - 1) < (k[i].want < 1 && !k[i].waits ? 0.03 : 0.01), "speed %.4f, want %.4f", v, k[i].want);
        CHECK(g.peak <= k[i].most, "%d steps in a frame", g.peak);
        if (k[i].fps >= k[i].cap) CHECK(g.peak == 60 / k[i].cap, "more steps than the cap's though the phone holds it");
    }
}
static void nearly(void) {   // 59 to 60 fps at a 60 cap, with a hitch every 5 s: an engine that waits stays at 60, it is not sent to 30 for a hundredth of speed
    for (double fps = 59; fps < 60; fps += .5) {
        sim_t g; start(&g, 60, 2, 1); for (int i = 0; g.t < 120; i++) frame(&g, i % 300 == 299 ? .05 : 1 / fps);
        CHECK(g.peak == 1, "%.1f fps: sent to 30", fps);
    }
    sim_t g; start(&g, 60, 3, 0); double v = play(&g, 1 / 58.5, 60); CHECK(fabs(v - 1) < 0.01, "58.5 fps: speed %.4f", v);
}
static void uneven(void) {
    for (int waits = 0; waits < 2; waits++) for (int kind = 0; kind < 4; kind++) {
        sim_t g; start(&g, 60, waits ? 2 : 3, waits);
        for (int i = 0; g.t < 60; i++) {
            double c = kind == 0 ? (i & 1 ? .023 : .010) : kind == 1 ? (i % 3 == 2 ? .030 : .010) : kind == 2 ? .012 + .020 * noise() : .0205 + .004 * noise();
            frame(&g, c);
        }
        printf("uneven %d%s: speed %.4f, %.1f fps\n", kind, waits ? ", the engine waits" : "", speed(&g), g.frames / g.t);
        CHECK(fabs(speed(&g) - 1) < 0.01, "speed %.4f", speed(&g));
    }
    // presents that come early and late around a held 60 (elapsed as measured, not held by a limiter): never fast
    for (int waits = 0; waits < 2; waits++) {
        struct fpw_owed s; memset(&s, 0, sizeof s); double t = 0, steps = 0; int n = 1;
        for (int i = 0; i < 3600; i++) { double dt = (i % 3 == 2 ? 30 : 10) / 1000.0; t += dt; steps += n; n = fpw_owed_next(&s, 60, waits ? 2 : 3, waits, 0, dt); }
        CHECK(fabs(steps / 60 / t - 1) < 0.01, "10, 10, 30 ms: speed %.4f", steps / 60 / t);
    }
}
static void stall(void) {
    for (int waits = 0; waits < 2; waits++) for (int fps = 45; fps <= 60; fps += 15) {
        sim_t g; start(&g, 60, waits ? 2 : 3, waits); play(&g, 1.0 / fps, 10);
        frame(&g, 2.0); CHECK(g.n == 1, "%d steps after a stall of 2 s", g.n);
        zero(&g); for (int i = 0; i < 60; i++) frame(&g, 1 / 60.);
        CHECK(g.steps == 60, "%.0f steps in the 60 frames after a stall", g.steps);
        // a hitch short of a stall: two steps to catch up with at most, then the cap's own
        start(&g, 60, waits ? 2 : 3, waits); play(&g, 1 / 60., 10); frame(&g, 0.2);
        zero(&g); for (int i = 0; i < 60; i++) frame(&g, 1 / 60.);
        CHECK(g.steps <= 63 && g.n == 1, "%.0f steps in the 60 frames after a hitch of 0.2 s", g.steps);
        if (waits) CHECK(g.steps == 60, "one hitch sent the game to 30 fps");
    }
}
static void caps(void) {
    sim_t g; start(&g, 60, 3, 0); play(&g, 1 / 25., 10);
    g.cap = 30; g.t = 0; frame(&g, 1 / 60.); CHECK(g.n == 2, "%d steps at a new cap of 30", g.n);
    CHECK(fabs(play(&g, 1 / 60., 10) - 1) < 0.01 && g.peak == 2, "the cap at 30: speed %.4f", speed(&g));
    g.cap = 60; frame(&g, 1 / 60.); CHECK(g.n == 1, "%d steps at a new cap of 60", g.n);
    CHECK(fabs(play(&g, 1 / 60., 10) - 1) < 0.01 && g.peak == 1, "back at 60: speed %.4f", speed(&g));
    CHECK(fabs(play(&g, 1 / 25., 60) - 1) < 0.01, "slow again: speed %.4f", speed(&g));
    start(&g, 60, 2, 1); play(&g, 1 / 45., 10); CHECK(g.peak == 2, "never at two steps");
    g.cap = 30; frame(&g, 1 / 60.); g.cap = 60; frame(&g, 1 / 60.); CHECK(g.n == 1, "%d steps at a new cap", g.n);
}
static void off(void) {   // online play, a movie: the cap's own steps, whatever the phone does; and no debt from that time
    for (int waits = 0; waits < 2; waits++) {
        sim_t g; start(&g, 60, waits ? 2 : 3, waits); play(&g, 1 / 30., 5); CHECK(g.peak > 1, "no extra steps offline");
        g.off = 1; frame(&g, 1 / 30.); play(&g, 1 / 30., 20); CHECK(g.peak == 1, "%d steps in online play", g.peak);
        g.off = 0; zero(&g); frame(&g, 1 / 60.); CHECK(g.n == 1, "a debt from online play");
    }
}
static void spiral(void) {
    sim_t g; start(&g, 60, 3, 0); g.step_cost = .030;   // the steps are the frame: more of them only make it longer
    play(&g, .001, 120); printf("30 ms a step: %.1f fps, speed %.3f\n", g.frames / g.t, speed(&g));
    CHECK(g.frames / g.t > 24, "%.1f fps: the extra steps ate the frame rate", g.frames / g.t);
    start(&g, 60, 3, 0); g.step_cost = .004;   // most of the frame is drawing: the steps are worth it, and the measure costs little
    play(&g, .060, 120); printf("4 ms a step: %.1f fps, speed %.3f\n", g.frames / g.t, speed(&g));
    CHECK(speed(&g) > .95 * 3 / (60 * .072), "speed %.3f", speed(&g));
    start(&g, 60, 3, 0); g.step_cost = .008; play(&g, .010, 60); CHECK(fabs(speed(&g) - 1) < 0.01, "8 ms a step: speed %.4f", speed(&g));
}

static unsigned char mem[0x400] __attribute__((aligned(8)));
static int rd(uint64_t a, void *o, size_t n) { uintptr_t lo = (uintptr_t)mem; if (a < lo || a + n > lo + sizeof mem) return 0; memcpy(o, (void *)(uintptr_t)a, n); return 1; }
static int writes; static void wr(uint64_t a, uint32_t v) { writes++; memcpy((void *)(uintptr_t)a, &v, 4); }
#define B "0123456789abcdef0123456789abcdef"
static void rows(void) {
    struct fpw_rows r, o; uint64_t base = (uintptr_t)mem; uint32_t v; float f;
    static const char *const no[] = {B ",vsync_owed_u32,@0x10,1,0", B ",vsync_owed_u32,@0x10,1,4", B ",vsync_owed_u32,@0x10,2,3", B ",vsync_owed_u32,@0x10,1,3:1", B ",vsync_owed_u32,@0x10,1,",
        B ",vsync_owed_u32,@0x10,1,3;" B ",rate_owed_f32,@0x14,1,2", B ",step_ticks_least_u32,@0x10,1,1000000000:1", B ",step_ticks_least_u32,@0x10,1,1000000000:99", B ",step_ticks_least_u32,@0x10,1,:30"};
    for (unsigned i = 0; i < sizeof no / sizeof *no; i++) CHECK(fpw_parse(no[i], B, &r) == -1, "%s taken", no[i]);
    CHECK(fpw_parse(B ",target_f32,@0x20,1,0", B, &r) == 1 && !fpw_owed_row(&r) && !fpw_apply_owed(&r, base, 0, 60, 2, rd, wr), "a set without an owed row");
    // at the cap's own steps the values are vsync_u32's and target_f32's, bit for bit
    for (int fps = 20; fps <= 60; fps += fps == 20 ? 10 : 30) {
        assert(fpw_parse(B ",vsync_u32,@0x10,1,0;" B ",target_f32,@0x14,1,0", B, &r) == 2); fpw_apply(&r, base, fps, rd, wr);
        assert(fpw_parse(B ",vsync_owed_u32,@0x18,1,3", B, &o) == 1); fpw_apply(&o, base, fps, rd, wr); fpw_apply_owed(&o, base, 0, fps, 60 / fps, rd, wr);
        assert(fpw_parse(B ",rate_owed_f32,@0x1c,1,2", B, &o) == 1); fpw_apply(&o, base, fps, rd, wr); fpw_apply_owed(&o, base, 0, fps, 60 / fps, rd, wr);
        CHECK(!memcmp(mem + 0x10, mem + 0x18, 8), "another value at %d fps", fps);
    }
    assert(fpw_parse(B ",rate_owed_f32,@0x1c,1,2;" B ",vsync_u32,@0x10,1,0", B, &o) == 2);
    fpw_apply(&o, base, 60, rd, wr); fpw_apply_owed(&o, base, 0, 60, 2, rd, wr); memcpy(&f, mem + 0x1c, 4); memcpy(&v, mem + 0x10, 4);
    CHECK(f == 30 && v == 1, "two steps: rate %g, interval %u", f, v);   // the present interval stays the cap's
    writes = 0; fpw_apply_owed(&o, base, 0, 60, 2, rd, wr); fpw_apply_owed(&o, base, 0, 45, 2, rd, wr); fpw_apply_owed(&o, base, 0, 60, 0, rd, wr); CHECK(!writes, "%d writes", writes);
    // the period of a cap under the least one: the least one's, the same bits; over it, step_ticks_u32's
    static const int cap[] = {15, 20, 30, 40, 45, 60, 90, 120};
    for (unsigned i = 0; i < sizeof cap / sizeof *cap; i++) {
        assert(fpw_parse(B ",step_ticks_u32,@0x10,1,1000000000:1;" B ",step_ticks_least_u32,@0x14,1,1000000000:30", B, &r) == 2);
        fpw_apply(&r, base, cap[i], rd, wr); uint32_t was, now; memcpy(&was, mem + 0x10, 4); memcpy(&now, mem + 0x14, 4);
        CHECK(now == (cap[i] < 30 ? 33333333u : was), "%d fps: %u ns", cap[i], now);
    }
}
int main(void) {
    steady(); nearly(); uneven(); stall(); caps(); off(); spiral(); rows();
    printf(bad ? "%d failed\n" : "all passed\n", bad); return bad != 0;
}
