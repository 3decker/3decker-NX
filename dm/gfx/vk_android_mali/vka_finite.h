// 3DECKER-NX: finite_fix is Peanuts Native pull request #3609 (c01eb212) by Yusfft, GPL-3.0; the cause was found first by nxnative d75a2157a (seedds with RobiiAragon, MIT)
// for Metal. Here a game option (DM_VK_UPLOAD_FINITE), kept apart from vka_tex.c so dm/host/tests/t_android_finite.c can build it alone. Included after nvn.h (NVN_FORMAT_*)
// Non-finite texels of a float texture uploaded from guest storage go in as 0. A texture whose first content is its storage takes the bytes the host's guest memory holds; on
// the console the GPU writes its render targets into that memory, here into Vulkan images, so storage a render target used before keeps older bytes. Splatoon 3's Side Order
// reflection cube array (128x128, 78 layers, R11G11B10F) came in with NaN texels at a few face edges; blending kept them and the mip chain spread them: black blotches on
// glossy surfaces and the sky. Returns the number of texels (R11G11B10F) or channels changed
#pragma once
#include <stddef.h>
#include <stdint.h>
#include <string.h>

static inline uint64_t finite_fix(uint32_t fmt, uint8_t *p, size_t n) {
    uint64_t k = 0;
    switch (fmt) {
    case NVN_FORMAT_R11G11B10F:   // R: bits 0-10 (exponent 6-10), G: 11-21 (17-21), B: 22-31 (27-31)
        for (size_t i = 0; i + 4 <= n; i += 4) {
            uint32_t v, o; memcpy(&v, p + i, 4); o = v;
            if (((v >> 6) & 0x1f) == 0x1f) v &= ~0x7ffu;
            if (((v >> 17) & 0x1f) == 0x1f) v &= ~(0x7ffu << 11);
            if (((v >> 27) & 0x1f) == 0x1f) v &= ~(0x3ffu << 22);
            if (v != o) { memcpy(p + i, &v, 4); k++; }
        }
        break;
    case NVN_FORMAT_R16F: case NVN_FORMAT_RG16F: case NVN_FORMAT_RGB16F: case NVN_FORMAT_RGBA16F:
        for (size_t i = 0; i + 2 <= n; i += 2) { uint16_t h; memcpy(&h, p + i, 2); if ((h & 0x7c00) == 0x7c00) { h = 0; memcpy(p + i, &h, 2); k++; } }
        break;
    case NVN_FORMAT_R32F: case NVN_FORMAT_RG32F: case NVN_FORMAT_RGB32F: case NVN_FORMAT_RGBA32F:
        for (size_t i = 0; i + 4 <= n; i += 4) { uint32_t v; memcpy(&v, p + i, 4); if ((v & 0x7f800000u) == 0x7f800000u) { v = 0; memcpy(p + i, &v, 4); k++; } }
        break;
    default: break;
    }
    return k;
}
// Whether finite_fix looks at the format
static inline int finite_fmt(uint32_t fmt) {
    switch (fmt) {
    case NVN_FORMAT_R11G11B10F: case NVN_FORMAT_R16F: case NVN_FORMAT_RG16F: case NVN_FORMAT_RGB16F: case NVN_FORMAT_RGBA16F:
    case NVN_FORMAT_R32F: case NVN_FORMAT_RG32F: case NVN_FORMAT_RGB32F: case NVN_FORMAT_RGBA32F: return 1;
    default: return 0;
    }
}
