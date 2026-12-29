// 3DECKER-NX: what the log says about a shader the library lacks, beside the "is not in the shader library" line: its stage, its lengths, when its key was made and where its control section and code
// are. LEGO Star Wars: The Skywalker Saga (#3606) lacked eight shaders that are in no list, and the key alone does not say whether the split misses a file or the key was made from other bytes.
// The same file in dm/gfx/nvn and s2/dm/gfx/nvn. Free of Vulkan and of the game (dm/tools/tests/test_missing_shader_line.py). hle_nvn.c nvn_prog_key_look fills it, for the lines printed only
#ifndef NVN_KEYLOOK_H
#define NVN_KEYLOOK_H
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

enum { NVN_KL_UNKNOWN = 0, NVN_KL_SET, NVN_KL_DRAW };          // when the key was made: at nvnProgramSetShaders, or later (the code was in no memory pool then), at the first draw
enum { NVN_KL_UNREAD = 0, NVN_KL_SAME, NVN_KL_OTHER };         // what the control section and the code give now: not readable, the same key, another one
typedef struct { uint64_t control, data; uint32_t nctl, ncode; uint8_t made, now; const char *stage; } nvn_keylook;   // nctl 0: the control section was not read

// The stage as shader_split.py reads it (nvn2_stage, glslc_stage, sph_stage). nvn2: a control section of version 0xc9; w0, w30: the code's words at 0 and +0x30
static inline const char *nvn_kl_stage(const uint8_t *ctl, int nvn2, uint32_t w0, uint32_t w30, uint32_t ncode) {
    static const char *const sph[6] = {"?", "vertex", "hull", "domain", "geometry", "pixel"};
    uint32_t w = w0;
    if (nvn2) { if (ctl[0x56] >= 5 && ctl[0x56] <= 7) return ctl[0x56] == 5 ? "compute" : ctl[0x56] == 6 ? "task" : "mesh"; if (ncode < 4) return "?"; }
    else {
        uint32_t g[3]; memcpy(g, ctl + 0x748, sizeof g);
        if (ncode < 4) return "?";
        if (w0 == 0x12345679u) return "compute";
        if (w0 != 0x12345678u) return g[0] && g[1] && g[2] ? "compute" : "?";
        if (ncode < 0x34) return "?";
        w = w30;
    }
    uint32_t ty = w >> 10 & 0xf;
    return !ty && (w & 0x1f) == 1 ? "vertex" : ty < 6 ? sph[ty] : "?";
}
// where: an address as text ("main+0x12ab", or in no module). Without the line's head and newline
static inline void nvn_kl_line(char *b, size_t size, uint64_t key, const nvn_keylook *k, void (*where)(uint64_t a, char *b, size_t n)) {
    static const char *const made[3] = {"when is not known", "at SetShaders", "at the first draw"}, *const now[3] = {"cannot be read", "give the same key", "give another key"};
    char c[96] = "none", d[96] = "none";
    if (k->control) where(k->control, c, sizeof c);
    if (k->data) where(k->data, d, sizeof d);
    if (k->nctl) snprintf(b, size, "missing shader %016llx: %s, control %u bytes at %s, code %u bytes at %s; key made %s, its bytes now %s", (unsigned long long)key, k->stage, k->nctl, c, k->ncode, d, made[k->made], now[k->now]);
    else snprintf(b, size, "missing shader %016llx: control at %s cannot be read, code at %s; key made %s", (unsigned long long)key, c, d, made[k->made]);
}
#endif
