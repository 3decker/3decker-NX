// 3DECKER-NX: the last few segments the recording thread's buffer addresses fell in (vka_mem.c vka_gpu_addr_run), asked before its table of translations. That table is keyed by the exact
// range, 4,096 slots of 56 bytes: a game that writes its uniforms into a ring binds a new range at nearly every draw, so each lookup took a slot nobody had asked for (a miss of the
// core's caches, and of the slot), though all of them lie in one or two segments. Recording four streams shaped like games' logs on a PC, the table was 10-12 % of the thread's time.
// A segment gives every range in it the same answer the whole lookup gives, as long as the table of segments stands (its generation). One thread. Header only: dm/host/tests/t_android_segfront.c
#ifndef VKA_SEGFRONT_H
#define VKA_SEGFRONT_H
#include <stdint.h>
enum { VKSF_SEGS = 4 };
typedef struct { uint64_t lo, hi, buf, boff; } vksg_seg;   // [lo, hi): bytes of buffer buf, whose first is at boff
typedef struct { uint64_t gen; unsigned n, at; vksg_seg s[VKSF_SEGS]; } vksg_front;
// The bytes of [addr, addr + len) from addr on in one buffer; 0: in none of the kept segments (or the table changed: ask the whole lookup)
static inline uint64_t vksg_run(const vksg_front *f, uint64_t gen, uint64_t addr, uint64_t len, uint64_t *buf, uint64_t *off) {
    if (f->gen != gen) return 0;
    for (unsigned i = 0; i < f->n; i++) {
        const vksg_seg *s = &f->s[i];
        if (addr - s->lo >= s->hi - s->lo) continue;
        *buf = s->buf; *off = addr - s->lo + s->boff;
        return s->hi - addr < len ? s->hi - addr : len;
    }
    return 0;
}
// A segment the whole lookup found, with the generation read before it
static inline void vksg_put(vksg_front *f, uint64_t gen, vksg_seg s) {
    if (f->gen != gen) { f->gen = gen; f->n = f->at = 0; }
    if (f->n < VKSF_SEGS) { f->s[f->n++] = s; return; }
    f->s[f->at] = s; f->at = (f->at + 1) % VKSF_SEGS;
}
#endif
