// 3DECKER-NX: a float buffer texture starts from zeros before the first dispatch that writes it (DM_VK_FRESH_BUF_ZERO, off unless a profile turns it on). After
// ibuhs/HogwartsiOS 17e0851c (fresh_buffers_zero, for Metal; MIT, the notice is in NOTICE). Unreal's Niagara makes its particle buffers without clearing them, its simulation
// shader writes only the attributes it knows, and the sprite shader reads its colour from others: what the memory held before. On the console that is the GPU's own earlier
// output; here those pictures are Vulkan images, and the memory keeps older bytes, now and then a colour of 1e33 that bloom spreads over the whole picture.
// Only this decision is here, so dm/host/tests/t_android_fbzero.c can run it alone; vka_draw.c (fresh_bufs_zero) of both engines records the fill
#pragma once
#include <stdint.h>
#include <stdlib.h>

// Whether a binding's buffer texture is of the kind: written by a plain store, R32F, whole groups of 64 elements (Niagara pads its particles to that). An atomic is left alone: a
// counter the game has set itself
static inline int vkfz_kind(int rw, int atomic, int is_r32f, uint32_t elems) { return rw && !atomic && is_r32f && elems && !(elems & 63); }

// The texture serials whose first write was handled: a set that only grows (8 to 16 bytes for each such buffer the game ever makes). A serial is never given twice, so a new
// buffer under an old texture ID is a new one, and one buffer under two IDs is filled once
typedef struct { uint64_t *e; uint32_t cap, n; } vkfz_set;
static inline uint32_t vkfz_at(const vkfz_set *s, uint64_t v) {
    uint32_t i = (uint32_t)((v * 0x9e3779b97f4a7c15ull) >> 32) & (s->cap - 1);
    while (s->e[i] && s->e[i] != v) i = (i + 1) & (s->cap - 1);
    return i;
}
// 1 = serial v is new, and noted. 0 = it was handled, is none (0), or there is no memory to note it: then it is not filled, as a fill at each dispatch would wipe the particles
static inline int vkfz_first(vkfz_set *s, uint64_t v) {
    if (!v) return 0;
    if (s->n * 2 >= s->cap) {
        vkfz_set b = {calloc(s->cap ? s->cap * 2 : 256, sizeof *b.e), s->cap ? s->cap * 2 : 256, s->n};
        if (!b.e) return 0;
        for (uint32_t i = 0; i < s->cap; i++) if (s->e[i]) b.e[vkfz_at(&b, s->e[i])] = s->e[i];
        free(s->e); *s = b;
    }
    uint32_t i = vkfz_at(s, v);
    if (s->e[i]) return 0;
    s->e[i] = v; s->n++;
    return 1;
}
