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
// Processor cores > Saver: the cores the game's busy threads may use, in may[c] (1: yes): all but the one or two fastest, so the core that takes the most power for its speed rests.
// Returns their count, 0 when the chip has no such choice and Android places the threads (as Auto): no fast core stands apart, fewer than three middle cores would be left
// (a Helio G99, a Dimensity 7300: without their fast cores only small ones), or a core's capacity is unknown, when a small core can pass for a middle one by its clock
static int core_saver(const long *khz, const long *cap, int n, unsigned char *may) {
    int mid, fast = core_groups(khz, cap, n, may, &mid);
    int ok = fast >= 1 && fast <= 2 && mid >= 3;
    for (int c = 0; c < n; c++) if (cap[c] <= 0) ok = 0;
    for (int c = 0; c < n; c++) may[c] = ok && may[c] != 1;
    return ok ? n - fast : 0;
}
