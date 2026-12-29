// Coarser pixel shading of chosen pixel shaders (DM_VK_COARSE, DM_VK_COARSE_PS; VK_KHR_fragment_shading_rate): which shaders, and how many pixels one run of each covers.
// The rate is each shader's own: a mask that is blurred anyway takes 2x2 where the light beside it shows blocks at more than 2x1.
// Header only, no Vulkan headers: dm/host/tests/t_android_coarse.c tests it. vka_dev.c reads the list, vka_draw.c sets the rate at each draw.
#ifndef VKA_COARSE_H
#define VKA_COARSE_H
#include <stdint.h>
#include <stdlib.h>

enum { VKA_COARSE_OFF = 0, VKA_COARSE_2X1 = 1, VKA_COARSE_2X2 = 2, VKA_COARSE_MAX = 32 };
typedef struct { int n; uint64_t key[VKA_COARSE_MAX]; uint8_t rate[VKA_COARSE_MAX]; } vka_coarse_list;

// DM_VK_COARSE_PS: "<key>[:<rate>],...", the key in hexadecimal, the rate 1 (2x1) or 2 (2x2); without one, def (DM_VK_COARSE). NULL when the whole text was read, else where
// reading stopped (not a key, not a rate, or one shader too many): the entries before it stay
static inline const char *vka_coarse_parse(vka_coarse_list *l, const char *s, int def) {
    l->n = 0;
    while (s && *s) {
        char *e; uint64_t k = strtoull(s, &e, 16); int r = def;
        if (e == s || l->n == VKA_COARSE_MAX) return s;
        if (*e == ':') { if (e[1] != '1' && e[1] != '2') return s; r = e[1] - '0'; e += 2; }
        if (*e && *e != ',') return s;
        l->key[l->n] = k; l->rate[l->n++] = (uint8_t)r;
        s = *e ? e + 1 : e;
    }
    return NULL;
}
static inline uint32_t vka_coarse_rate(const vka_coarse_list *l, uint64_t key) {
    for (int i = 0; i < l->n; i++) if (l->key[i] == key) return l->rate[i];
    return VKA_COARSE_OFF;
}
#endif
