// 3DECKER-NX: the driver's binds once more when the kernel had no memory (vka_kgslretry.h, vka_dev.c kf_aux): only ENOMEM, for a bounded time, with the caller's result and errno
#include "../../gfx/vk_android/vka_kgslretry.h"
#include <stdio.h>
static int fails;
#define CHECK(c) do { if (!(c)) { fails++; printf("FAILED line %d: %s\n", __LINE__, #c); } } while (0)
static int left, code, calls;   // the calls that still fail, with which errno
static int call(void *u) { (void)u; calls++; if (left) { if (left > 0) left--; errno = code; return -1; } return 0; }
static double nap(int ms) { errno = EACCES; return ms; }   // (a sleep may change errno)
static int run(int n, int e, double max, vkkr_result *o) { left = n; code = e; calls = 0; errno = 0; return vkkr_run(call, 0, nap, max, o); }
int main(void) {
    vkkr_result o;
    CHECK(run(0, 0, 1500, &o) == 0 && calls == 1 && !o.first_err && !o.err && !o.ms);
    CHECK(run(3, ENOMEM, 1500, &o) == 0 && calls == 4 && o.tries == 4 && o.first_err == ENOMEM && !o.err && o.ms == 14);
    CHECK(run(-1, ENOMEM, 1500, &o) == -1 && errno == ENOMEM && o.ms >= 1500 && o.ms < 1564 && calls == o.tries);
    CHECK(run(-1, ENOMEM, 0, &o) == -1 && calls == 1 && errno == ENOMEM);   // DM_VK_KGSL_RETRY_MS=0
    const int never[] = {EPROTO, EDEADLK, ENOENT, EINVAL, EINTR, EAGAIN, ETIMEDOUT};
    for (unsigned i = 0; i < sizeof never / sizeof *never; i++) CHECK(run(-1, never[i], 1500, &o) == -1 && calls == 1 && errno == never[i] && !o.ms);
    CHECK(vkkr_is_aux(0xc0200957u) && vkkr_is_aux(0xc0280957u) && !vkkr_is_aux(0xc0080913u) && !vkkr_is_aux(0xc0200956u));
    printf(fails ? "t_android_kgslretry: %d FAILED\n" : "t_android_kgslretry: ok\n", fails);
    return fails != 0;
}
