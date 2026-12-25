// 3DECKER-NX: from Peanuts Native pull request #2798 (7b6f1e3a) by aaron4567891-prog, GPL-3.0; here a game option (DM_VK_BC1_ALPHA) instead of a profile key
// NVN's RGB_DXT1 (0x41, sRGB 0x45) made as RGBA_DXT1 (0x42, 0x46), kept apart from vka_tex.c so dm/host/tests/t_android_bc1alpha.c can build it alone. A BC1 block in
// three-colour mode has transparent texels; Vulkan's BC1_RGB reads them opaque black, BC1_RGBA transparent (Mortal Kombat 1's meter bars: a black background). Whether the
// console reads every RGB_DXT1 texture that way is not checked across games, so it is off unless a game asks
#pragma once
#include <stdatomic.h>
#include <stdlib.h>

static inline int bc1a_fmt(int nvn_format, int on) { return on && (nvn_format == 0x41 || nvn_format == 0x45) ? nvn_format + 1 : nvn_format; }

// DM_VK_BC1_ALPHA=1, read once: the formats are resolved once a run
static inline int bc1a_on(void) {
    static _Atomic int v = -1; int on = atomic_load_explicit(&v, memory_order_relaxed);
    if (on < 0) { const char *e = getenv("DM_VK_BC1_ALPHA"); on = e && atoi(e) != 0; atomic_store_explicit(&v, on, memory_order_relaxed); }
    return on;
}
