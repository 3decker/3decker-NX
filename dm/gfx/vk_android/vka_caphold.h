// 3DECKER-NX: whether the frame cap in effect holds the game below its own rate (vka_dev.c vka_cap_holds, both engines). The time such a cap leaves is slack the clocks can give
// back, so the ADPF reports then say how long a frame's work took against the cap's period (vka_perf.c span_pct, DM_VK_ADPF_CAP). A cap the game does not reach by itself holds
// nothing: a 30 fps game (33.3 ms) under a cap of 45 (22.2 ms) works 28 ms a frame and is on time, and against the cap's period each of its frames would ask for higher clocks.
// The game's own period, from the periods it asks its presents for (60 in a row, vka_perf.c vka_perf_frame):
//  - under a cap of 30 or less, the shortest it kept: a game with a frame step asks for the cap's own period from its first frame, so a shortest one as long as the cap's is held;
//  - under a cap above 30, the one it keeps now: a 30 fps game's logos and menus often run at 60, and its shortest would be theirs for the rest of the run.
// Not known yet (the first 60 presents): 60 fps, as the GPU floor takes it (vka_floor_period_ns).
// From Toakhorizone/Ganupi-Peanut e1b29391 (Toakhorizone), GPL-3.0-or-later. Plain C: dm/host/tests/t_android_caphold.c
#ifndef VKA_CAPHOLD_H
#define VKA_CAPHOLD_H
#include <stdint.h>

// cap_ns: the cap's period (0: none); shortest_ns, now_ns: the shortest period the game kept, and the one it kept last (0: none yet)
static inline int vka_cap_held(int64_t cap_ns, int64_t shortest_ns, int64_t now_ns) {
    int64_t top = shortest_ns >= 4000000 && shortest_ns < 16666667 ? shortest_ns : 16666667;   // the fastest it may go (vka_floor_period_ns)
    if (cap_ns <= top) return 0;
    int64_t own = cap_ns < 33000000 && now_ns ? now_ns : shortest_ns;
    return own <= cap_ns + cap_ns / 50;
}
#endif
