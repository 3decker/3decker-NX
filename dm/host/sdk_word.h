// 3DECKER-NX: single code words of an sdk module changed as it is loaded, for a game already prepared: the same word in dm/tools/sdk_patches.tsv would be in the rewrite key and every
// player of every game with that sdk build would prepare again. Each row names one game (the profile's program ID), one sdk build and the word it expects; anything else is left alone.
// Plain C, no host state (dm/host/tests/t_sdk_word.c)
#pragma once
#include <stdint.h>
#include <string.h>

typedef struct { uint64_t program; const char *build; uint64_t off; uint32_t old, now; } sdk_word_t;
// Outlast: Bundle of Terror and Outlast 2, SDK 4.4.1: an alignment assert ends in a udf at sdk+0x81d14 while the games load their PhysX NROs; the caller already handles the null that
// a return gives. What makes the pointer misaligned is not known (workaround, open). From Polar (hidayat077, MIT: dm/tools/sdk_patches.py), which ran both games with it. The Room has
// this sdk build too and keeps the assert
static const sdk_word_t k_sdk_word[] = {
    { UINT64_C(0x01008D4007A1E000), "9f834fc45b7849a9472b28f7167698f1", 0x81d14, 0xe7ffdefe, 0xd65f03c0 },
    { UINT64_C(0x0100DE70085E8000), "9f834fc45b7849a9472b28f7167698f1", 0x81d14, 0xe7ffdefe, 0xd65f03c0 },
};

// The words of this game's sdk (build, its code [base, base + text_end)): how many were changed, or -1 when a row is this game's and build's and the code has another word there (nothing written)
static inline int sdk_word_apply(uint64_t program, const char *build, uint8_t *base, uint64_t text_end) {
    int n = 0;
    for (int write = 0; write < 2; write++)
        for (unsigned i = 0; i < sizeof k_sdk_word / sizeof *k_sdk_word; i++) {
            const sdk_word_t *w = &k_sdk_word[i]; uint32_t have;
            if (w->program != program || strcmp(w->build, build)) continue;
            if (write) { memcpy(base + w->off, &w->now, 4); n++; continue; }
            if (text_end < 4 || w->off > text_end - 4) return -1;
            memcpy(&have, base + w->off, 4);
            if (have != w->old) return -1;
        }
    return n;
}
