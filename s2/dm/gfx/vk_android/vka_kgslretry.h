// 3DECKER-NX: the Vulkan driver's sparse binds once more when the kernel had no memory for them (vka_dev.c kg_ioctl; DM_VK_KGSL_RETRY_MS), free of Vulkan and of the
// kernel's headers so the unit test (dm/host/tests/t_android_kgslretry.c) runs the same code.
// Why: Turnip sends a bind with IOCTL_KGSL_GPU_AUX_COMMAND and takes any error of it for a lost device, which ends the game; it never asks again. For that call the kernel's
// driver allocates its list of ranges with __GFP_NORETRY, which gives up after one try at freeing pages, so it can fail with gigabytes that could be freed (Mario Kart World
// while it loads: 1 start in 12 with 80 MiB free). With ENOMEM the kernel has undone all it made and nothing is on its queue: the same call may be made again a little later.
// No other error is tried again: with EPROTO the command is on the queue already, and the rest would fail for good
#ifndef VKA_KGSLRETRY_H
#define VKA_KGSLRETRY_H
#include <errno.h>
enum { VKKR_AUX = 0x0957 };   // the type (0x09) and number (0x57) of IOCTL_KGSL_GPU_AUX_COMMAND: the size of its struct is in the upper bits
static inline int vkkr_is_aux(unsigned req) { return (req & 0xffff) == VKKR_AUX; }
typedef struct { int tries, first_err, err; double ms; } vkkr_result;   // tries: calls made; the errno of the first and of the last (0: it went through); ms waited in all
// call(u): the kernel call, -1 with errno. nap(ms): sleeps and returns the ms that went by. At most max_ms of waiting: 2, 4, 8 ... 64 ms between two calls
static inline int vkkr_run(int (*call)(void *), void *u, double (*nap)(int), double max_ms, vkkr_result *o) {
    int r, step = 2; *o = (vkkr_result){0};
    for (;;) {
        r = call(u); o->tries++; o->err = r < 0 ? errno : 0;
        if (o->tries == 1) o->first_err = o->err;
        if (o->err != ENOMEM || o->ms >= max_ms) break;
        o->ms += nap(step); if (step < 64) step *= 2;
    }
    if (r < 0) errno = o->err;
    return r;
}
#endif
