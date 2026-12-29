// 3DECKER-NX: what our own additions to the replay call, for the tests that cut functions out of dm/gfx/vk_android and compile them alone. Included before the test's own source.
// Every record is good, no address is in a virtual pool with a window, and nothing is counted
#ifndef EXTRACTED_STUBS_H
#define EXTRACTED_STUBS_H
#include <stddef.h>
#include <stdint.h>
#ifndef REAL_UNMAPPED
static uint64_t dm_guest_unmapped(uintptr_t a, size_t n) { (void)a; (void)n; return 0; }
#endif
#include "vka_cmdhandle.h"
#define SPL_CNT(what) ((void)0)
#define VKA_VP_TEX 0
#define VKA_VP_CPU 0
#define vka_vp_maybe(a) ((void)(a), 0)
#define vka_vp_on(use) ((void)(use), 0)
#define vka_buffer_range(a, n, use, soft, b, o, p, whole) vka_buffer_run(a, n, b, o, p)
#define vka_vp_read(a, out, n) ((void)(a), (void)(out), 0)
#define vka_buffer_written(a, n) ((void)0)
#endif
