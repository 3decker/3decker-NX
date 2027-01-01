// PEANUTS: byte ranges consumed by Vulkan draw input, independent of device state.
#pragma once
#include <stdint.h>

// A direct draw starts at index 0 of this binding. For an indirect draw both
// firstIndex and indexCount are GPU inputs: bind every complete mapped index.
static inline uint64_t vkdi_index_span(uint64_t mapped, unsigned width, uint32_t count, int indirect) {
    uint64_t bytes = (uint64_t)count * width;
    return indirect ? mapped & ~(uint64_t)(width - 1) : bytes <= mapped ? bytes : 0;
}

static inline uint64_t vkdi_arg_span(uint32_t n, uint32_t stride, uint32_t record_bytes) {
    return n ? (uint64_t)(n - 1) * stride + record_bytes : 0;
}

// 1: quads as triangles; 2: a closed line strip. Reject a result that cannot
// be expressed by vkCmdDrawIndexed before allocating or writing its indices.
static inline uint32_t vkdi_expanded_count(int expand, uint32_t count) {
    uint64_t n = expand == 1 ? (uint64_t)(count / 4) * 6 : (uint64_t)count + 1;
    return count && n <= UINT32_MAX ? (uint32_t)n : 0;
}

// 3DECKER-NX: a record of an indirect draw of quads or a line loop can hold bytes that are no counts: the GPU had not written it when it was read (Fire Emblem Warriors,
// 454,696,479 vertices x 454,827,292 instances). Drawn, they ask for gigabytes of indices or keep the GPU busy until the driver gives the device up. One draw past these
// is more than the console itself draws in a frame, so it is taken for such bytes and not drawn. 0 vertices or 0 instances draw nothing and are fine
#define VKDI_IND_VERTS (1u << 24)   // of one instance: 96 MiB of indices for quads
#define VKDI_IND_WORK  (1u << 26)   // vertices x instances
static inline int vkdi_ind_sane(uint32_t count, uint32_t instances) {
    return count <= VKDI_IND_VERTS && instances <= VKDI_IND_VERTS && (uint64_t)count * instances <= VKDI_IND_WORK;
}

// An indirect quad draw's record {count, instances, first, base instance} as indexed indirect arguments over the shared list of quad indices, cap of them: quad_indirect.comp
// is this rule on the GPU (vka_quadind.inc). A record past the list or past VKDI_IND_WORK draws nothing
#define VKDI_IND_QUADS (1u << 18)
static inline int vkdi_quad_args(const uint32_t rec[4], uint32_t cap, uint32_t out[5]) {
    uint32_t q = rec[0] >> 2, first = rec[2]; int ok = q <= cap / 6 && (!q || rec[1] <= VKDI_IND_WORK / 4 / q);
    out[0] = ok ? q * 6 : 0; out[1] = ok ? rec[1] : 0; out[2] = 0; out[3] = first; out[4] = rec[3];
    if (out[0] && !(first & 3) && first / 4 <= cap / 6 && first / 4 * 6 <= cap - out[0]) { out[2] = first / 4 * 6; out[3] = 0; }   // as the CPU expansion: base vertex 0
    return ok;
}
