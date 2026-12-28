// 3DECKER-NX: which cores "Use fast cores" (nxlaunch.c pinThreads) gives the replay thread and the game's threads. Apart from it so a PC test can run it (dm/tools/tests/test_core_groups.py)
#pragma once
// khz: each core's top clock (0: unknown); cap: its cpu_capacity, the kernel's own figure for its power, 1024 for the strongest (0: unknown); of n cores.
// kind: 1 fast (the top clock), 2 middle (75 % of it or more), 0 small. Returns the fast cores' count, 0 when no clock is known; *mid: the middle ones' count.
// The clock alone took small cores for middle ones: a Helio G99 (Cortex-A55 at 2.0 GHz beside A76 at 2.2), a Dimensity 7300 (2.0 beside 2.5), an Exynos 1380 (2.0 beside 2.4)
// got the game on their small cores with the setting on. A core of less than half the strongest one's capacity is a small one, whatever its clock
static int core_groups(const long *khz, const long *cap, int n, unsigned char *kind, int *mid) {
    long top = 0, most = 0; int fast = 0; *mid = 0;
    for (int c = 0; c < n; c++) { if (khz[c] > top) top = khz[c]; if (cap[c] > most) most = cap[c]; }
    for (int c = 0; c < n; c++) {
        int small = cap[c] > 0 && cap[c] * 2 < most;
        kind[c] = !top ? 0 : khz[c] == top && !small ? 1 : khz[c] * 4 >= top * 3 && !small ? 2 : 0;
        fast += kind[c] == 1; *mid += kind[c] == 2;
    }
    return fast;
}
