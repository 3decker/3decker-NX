// Pacer unit tests: given a clock sequence, the expected wait durations are hand-calculated. The period 16.666 ms is written as P = 16666667 ns.
#include "../nvn/nvn_pace.h"
#include <stdio.h>

// 3DECKER-NX: a game that draws a frame after each acquire (cost ns, alternating a / b) into ntex textures: its rate in tenths of a frame a second. grid: nvn_pace_free's
static int rate(int ntex, int grid, uint64_t a, uint64_t b, uint64_t period, uint64_t *held) {
    nvn_pacer p = {0}; uint64_t avail[4] = {0}, late[4] = {0}, t = 1000000000ull, first = 0, slot = 0, prev = 0; int n = 6000; *held = 0;
    for (int i = 0; i < n; i++) {
        int x = i % ntex; *held += nvn_pace_late_wait(avail[x], late[x], t);
        if (avail[x] > t) t = avail[x];
        t += i & 1 ? b : a; prev = p.target;
        slot = t + nvn_pace(&p, t, period); if (!i) first = slot;
        if (i && p.target < prev + period) return -1;   // the cadence never runs faster than the period
        avail[x] = nvn_pace_free(&p, slot, period, grid); late[x] = p.target < slot ? slot - p.target : 0;
    }
    return (int)((n - 1) * 10000000000ull / (slot - first));
}

int main(void) {
    const uint64_t P = 16666667, MS = 1000000;
    struct { uint64_t now, period, want; const char *why; } c[] = {
        {1000 * MS, P, 0, "first frame: starts the beat, no wait"},
        {1005 * MS, P, 1000 * MS + P - 1005 * MS, "5 ms early: wait until 1000+P"},
        {1000 * MS + 2 * P - 2 * MS, P, 2 * MS, "third frame 2 ms early: wait 2 ms"},
        {1000 * MS + 3 * P + 3 * MS, P, 0, "3 ms late (less than a period): present at once, beat point stays 1000+3P"},
        {1000 * MS + 4 * P - 1 * MS, P, 1 * MS, "next frame 1 ms early: wait until 1000+4P in the original phase"},
        {1000 * MS + 7 * P, P, 0, "two periods behind (stall): restart the beat now, no burst to catch up"},
        {1000 * MS + 7 * P + 4 * MS, P, P - 4 * MS, "next frame after the restart: wait until the new target"},
        {1000 * MS + 9 * P, 0, 0, "period 0 (DM_PRESENT_HZ=0): no wait"},
        {1000 * MS + 9 * P + 1 * MS, 2 * P, 2 * P - 1 * MS, "back to interval 2: beat point = previous frame time 9P + 2P"},
        {1000 * MS + 11 * P + 3 * MS, 2 * P, 2 * P - 3 * MS, "interval 2, next frame: beat point 13P"},
    };
    nvn_pacer p = {0}; int fail = 0, n = sizeof c / sizeof *c;
    for (int i = 0; i < n; i++) {
        uint64_t got = nvn_pace(&p, c[i].now, c[i].period);
        int ok = got == c[i].want;
        printf("%-52s expected wait %8.3f ms → got %8.3f ms %s\n", c[i].why, c[i].want / 1e6, got / 1e6, ok ? "✓" : "✗");
        fail += !ok;
    }
    {   // 3DECKER-NX: late presents and two window textures (nvn_pace_free)
        uint64_t h; struct { int ntex, grid; uint64_t a, b; int lo, hi, held; const char *why; } r[] = {
            {2, 0, 12, 20, 540, 555, 1, "12 / 20 ms, two textures: the late slots cost frames"},
            {2, 1, 12, 20, 599, 601, 1, "the same from the cadence: 60 fps"},
            {3, 0, 12, 20, 599, 601, 0, "three textures: 60 fps either way"},
            {3, 1, 12, 20, 599, 601, 0, "three textures from the cadence"},
            {2, 0, 10, 10, 599, 601, 0, "steady 10 ms: nothing late"},
            {2, 1, 10, 10, 599, 601, 0, "steady 10 ms from the cadence: held to 60"},
            {2, 0, 18, 18, 554, 557, 0, "steady 18 ms: the game's own rate"},
            {2, 1, 18, 18, 554, 557, 0, "steady 18 ms from the cadence: the same"},
        };
        for (unsigned i = 0; i < sizeof r / sizeof *r; i++) {
            int f = rate(r[i].ntex, r[i].grid, r[i].a * MS, r[i].b * MS, P, &h), ok = f >= r[i].lo && f <= r[i].hi && (r[i].grid || (h > 0) == r[i].held);
            printf("%-60s %.1f fps, held %.2f ms a frame %s\n", r[i].why, f / 10.0, h / 6000.0 / 1e6, ok ? "✓" : "✗"); fail += !ok; n++;
        }
        nvn_pacer q = {5 * P}; int ok = nvn_pace_free(&q, 5 * P + MS, 0, 1) == 0 && nvn_pace_free(&q, 5 * P + MS, P, 0) == 6 * P + MS && nvn_pace_free(&q, 5 * P + MS, P, 1) == 6 * P;
        printf("period 0, the slot, the cadence %s\n", ok ? "✓" : "✗"); fail += !ok; n++;
    }
    printf("== %d checks, %d failed ==\n", n, fail);
    return fail != 0;
}
