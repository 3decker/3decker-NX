// 3DECKER-NX: a vertex shader's memory writes taken out, for a rasterized draw on a GPU without vertexPipelineStoresAndAtomics (DM_VK_VS_FRAG). Its writes are made first by its fragment
// form over points (vka_vsfrag.h, vka_draw.c vsf_pre); the draw itself then runs this variant, which Vulkan allows there: every store, memory copy and atomic store into a storage buffer
// or raw global memory is dropped, and each atomic with a result becomes a plain load, which reads what the points wrote. The outputs are computed as before, so the picture is the same
// except where an output depends on an atomic's result (it then sees the value after every vertex's atomic, not its own turn's).
// After droidplay-core 81b6eb20 (enjoyerofslop, dm/android/spv_nostore.h), MIT, Copyright (c) 2026 seedds (NOTICE). Different here: a shader that writes an image is refused, and a load
// from a raw global address names its alignment, which SPIR-V asks for. Plain C: dm/tools/tests/test_vs_frag.py
#pragma once
#include <stddef.h>
#include <stdint.h>
// w[n]: the module. scratch: 2 * bound words (w[3]). o[cap]: the result (n words is enough). -> its word count, or 0 when nothing is dropped (not a vertex shader, no write) or it cannot
// be done (an image write or texel atomic, an atomic flag, o too small)
static inline size_t vka_spv_nostore(const uint32_t *w, size_t n, uint32_t *scratch, uint32_t *o, size_t cap) {
    if (n < 5 || w[0] != 0x07230203u || cap < n) return 0;
    uint32_t bound = w[3], *cls = scratch, *ty = scratch + bound;   // cls[pointer type]: its storage class + 1; ty[id]: a pointer-valued id's type, or an integer / float type's width
    for (uint32_t i = 0; i < 2 * bound; i++) scratch[i] = 0;
    int vtx = 0, drop = 0; size_t k = 5;
    for (size_t i = 5; i < n;) {
        uint32_t len = w[i] >> 16, op = w[i] & 0xffff; const uint32_t *a = w + i + 1; if (!len || i + len > n) return 0;
        if (op == 15 && len > 1) { if (a[0]) return 0; vtx = 1; }   // OpEntryPoint Vertex
        if (op == 99 || op == 318 || op == 319) return 0;   // OpImageWrite, OpAtomicFlagTestAndSet / Clear
        if ((op == 32 || op == 39) && len > 2 && a[0] < bound) cls[a[0]] = a[1] + 1;   // OpTypePointer, OpTypeForwardPointer
        if ((op == 21 || op == 22) && len > 2 && a[0] < bound) ty[a[0]] = a[1];   // OpTypeInt, OpTypeFloat
        // results that may be pointers: OpVariable, access chains, OpCopyObject, OpConvertUToPtr, OpBitcast, OpFunctionParameter, OpFunctionCall, OpLoad, OpSelect, OpPhi, OpImageTexelPointer
        if ((op == 59 || (op >= 65 && op <= 67) || op == 70 || op == 83 || op == 60 || op == 120 || op == 124 || op == 55 || op == 57 || op == 61 || op == 169 || op == 245) && len > 2 && a[1] < bound) ty[a[1]] = a[0];
        i += len;
    }
    if (!vtx) return 0;
    for (int q = 0; q < 5; q++) o[q] = w[q];
    for (size_t i = 5; i < n;) {
        uint32_t len = w[i] >> 16, op = w[i] & 0xffff, p = 0; const uint32_t *a = w + i + 1; int atom = 0;   // p: the pointer written through; atom: an atomic with a result
        if ((op == 62 || op == 63 || op == 64 || op == 228) && len > 1) p = a[0];   // OpStore, OpCopyMemory(Sized), OpAtomicStore
        if ((op == 227 || (op >= 229 && op <= 242) || op == 6035 || op == 5614 || op == 5615) && len > 5) { p = a[2]; atom = 1; }   // OpAtomicLoad, the read-modify-write atomics (FAdd / FMin / FMax EXT too)
        uint32_t c = p && p < bound && ty[p] && ty[p] < bound ? cls[ty[p]] : 0;
        if (c == 11 + 1) return 0;   // Image: a texel's atomic
        if (c == 2 + 1 || c == 12 + 1 || c == 5349 + 1) {   // Uniform (a BufferBlock: a uniform buffer takes no write), StorageBuffer, PhysicalStorageBuffer
            if (atom) {   // what is there
                int phys = c == 5349 + 1; if (k + 6 > cap) return 0;
                o[k++] = (phys ? 6u : 4u) << 16 | 61; o[k++] = a[0]; o[k++] = a[1]; o[k++] = a[2];
                if (phys) { o[k++] = 2; o[k++] = a[0] < bound && ty[a[0]] == 64 ? 8 : 4; }   // Aligned
            }
            drop++; i += len; continue;
        }
        if (k + len > cap) return 0;
        for (uint32_t q = 0; q < len; q++) o[k++] = w[i + q];
        i += len;
    }
    return drop ? k : 0;
}
