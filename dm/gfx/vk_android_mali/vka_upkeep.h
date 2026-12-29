// 3DECKER-NX: which game memory the Mali copy mode copies again although it did not change (vka_mem.c vka_mali_sync_ro, mali_sync_dir), apart from the engine so the host test runs it.
// No Android or Vulkan here
#pragma once
#include <stdint.h>
#include <string.h>

// ---- The ranges the game writes nearly every frame (DM_VK_MALI_UPLOAD_HOT, with DM_VK_MALI_UPLOAD_OPT). A range kept between submissions is write-protected; when the game writes it before
// any later submission could use the kept copy, the protection, the fault and the copy were all paid for nothing. After VKUK_MISS such times in a row the range is copied as without the switch
// for VKUK_REST submissions that use it, then protected once to see; each failed look doubles the rest, up to VKUK_REST << VKUK_LEVELS, and a copy that was used clears it all.
// A range is found by its address and size in one of VKUK_WAYS places; a new one takes the place unused for longest, and forgetting a range only costs protections. (One place a range in 2048:
// 2400 ranges of 64 KiB pushed each other out and the rule rarely applied.) The caller holds the lock of the list of ranges
enum { VKUK_N = 8192, VKUK_WAYS = 4, VKUK_MISS = 3, VKUK_REST = 16, VKUK_LEVELS = 5 };
typedef struct { uint64_t lo, hi; uint32_t sub; uint16_t rest; uint8_t miss, level, kept, used; } vkuk_t;   // sub: the last submission that used it; kept: protected then; used: and found kept later
typedef struct { vkuk_t v[VKUK_N]; } vkuk_tab;
static inline vkuk_t *vkuk_slot(vkuk_tab *t, uint64_t lo, uint64_t hi, uint32_t sub) {
    uint64_t h = (lo >> 4) * 0x9E3779B97F4A7C15ull ^ (hi - lo) * 0xC2B2AE3D27D4EB4Full; vkuk_t *k = &t->v[(h >> 40) % (VKUK_N / VKUK_WAYS) * VKUK_WAYS], *old = k;
    for (int i = 0; i < VKUK_WAYS; i++) {
        if (k[i].lo == lo && k[i].hi == hi) return &k[i];
        if (old->hi && (!k[i].hi || sub - k[i].sub > sub - old->sub)) old = &k[i];
    }
    return old;
}
static inline void vkuk_hit(vkuk_tab *t, uint64_t lo, uint64_t hi, uint32_t sub) {   // the range was in the list
    vkuk_t *k = vkuk_slot(t, lo, hi, sub);
    if (k->lo == lo && k->hi == hi && k->kept && k->sub != sub) { k->sub = sub; k->used = 1; k->miss = k->level = 0; }
}
static inline int vkuk_protect(vkuk_tab *t, uint64_t lo, uint64_t hi, uint32_t sub) {   // the range has to be copied: 1 = protect it and keep it
    vkuk_t *k = vkuk_slot(t, lo, hi, sub);
    if (k->lo != lo || k->hi != hi) { *k = (vkuk_t){lo, hi, sub, 0, 0, 0, 1, 0}; return 1; }
    if (k->sub == sub) return k->kept;   // (twice in one submission: another range of the list took its place)
    k->sub = sub;
    if (k->rest) { if (--k->rest) return 0; k->miss = VKUK_MISS - 1; k->kept = 1; k->used = 0; return 1; }
    if (k->kept && !k->used) { if (++k->miss >= VKUK_MISS) { k->miss = 0; k->kept = 0; k->rest = (uint16_t)(VKUK_REST << k->level); if (k->level < VKUK_LEVELS) k->level++; return 0; } }
    else k->miss = 0;
    k->kept = 1; k->used = 0; return 1;
}

// ---- The share copied again unchanged, for the "pace cost" line: in one submission of VKUS_EVERY (a prime, so not always the same one of a frame), one copy in four is compared with what the
// GPU's buffer held, VKUS_BYTES in every VKUS_STEP, for at most VKUS_NS of the submission (the buffer may be memory the CPU reads slowly)
enum { VKUS_EVERY = 293, VKUS_STEP = 32768, VKUS_BYTES = 512, VKUS_NS = 1000000 };
enum { VKUS_KEEP, VKUS_SMALL, VKUS_SHADER, VKUS_TEX, VKUS_N };   // what DM_VK_MALI_UPLOAD_OPT can keep; vertices, indices and copies in smaller ranges; uniform and storage buffers; textures
typedef struct { uint64_t seen[VKUS_N], same[VKUS_N], left; unsigned n; int on; } vkus;
static inline void vkus_begin(vkus *s, uint32_t sub) { s->on = sub % VKUS_EVERY == 0; if (s->on) { s->left = VKUS_NS; s->n = sub / VKUS_EVERY; } }
static inline void vkus_look(vkus *s, int kind, const uint8_t *was, const uint8_t *now, uint64_t n, uint64_t (*clock)(void)) {   // before the copy
    if (!s->on || !s->left || (s->n++ & 3)) return;
    uint64_t t0 = clock(); int same = 1; unsigned k = 0;
    for (uint64_t o = 0; o < n && same; o += VKUS_STEP) {
        uint64_t part = n - o < VKUS_STEP ? n - o : VKUS_STEP, at = part > VKUS_BYTES ? ((s->n * 2654435761u + o / VKUS_STEP * 40503u) % ((part - VKUS_BYTES) / 64 + 1)) * 64 : 0;
        same = !memcmp(was + o + at, now + o + at, (size_t)(part < VKUS_BYTES ? part : VKUS_BYTES));
        if (!(++k & 31) && clock() - t0 > s->left) { s->left = 0; return; }   // (a range not looked at to its end does not count)
    }
    uint64_t t = clock() - t0; s->left = t < s->left ? s->left - t : 0;
    s->seen[kind] += n; if (same) s->same[kind] += n;
}
