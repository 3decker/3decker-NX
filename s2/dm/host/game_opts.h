// Per-game options written into a module's code at load (the profile's `option` rows in dm/games/<id>/game.tsv): the lighter graphics of Fast Fusion, Donkey Kong
// Bananza and Mario Tennis Fever, and Pokemon Pokopia's event picker. The launcher passes <ENV>=1 for an option that is on. loader.c (game_opts_apply) reads the
// table below while the module's text is still writable, so no option needs Prepare again and a pack is the same with and without them. With none on nothing is read
// from the module and nothing is written.
//
// An option is a list of words, each with the word the game has there. All of them are written or none: a word that differs (another build, a word the rewriter
// moved), a branch out of reach or a place another option holds leaves the game as it is, with one [RED] line. What does not fit in one word is a stub, a few
// instructions in a page of their own beside the module (the cave); a stub runs the word it replaced itself, as on a CPU with pointer authentication the paciasp or
// pacibsp a function starts with must run for its return to work.
//
// The places in the games' code and what the values mean come from Ounce2NX (https://github.com/traumzip/Ounce2NX, MIT, Copyright (c) 2026 the Ounce2NX
// contributors; see android/NOTICE.md). The stubs and the loader's part are written here.
#ifndef DM_GAME_OPTS_H
#define DM_GAME_OPTS_H
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define GO_CAVE 0x4000u        // the stubs' page
#define GO_SITES 64            // words the options that are on may hold in one module
#define GO_REACH 0x8000000ll   // a branch reaches 128 MiB either way

// ---- Stubs: words of code, with the ones that depend on the place marked ----
enum { GOS_CAP2, GOS_SET2, GOS_FXSKIP, GOS_CAPF3C, GOS_CAPF90, GOS_LODERR, GOS_LODDIST, GOS_FOG, GOS_SCALES0, GOS_TERRAIN, GOS_TODAY, GOS_FIRSTDAY, GOS_BELOW, GOS_N };
#define GOW_BACK 0xffff0001u     // b to the word after the replaced one
#define GOW_WAS 0xffff0002u      // the replaced word
#define GOW_CALL 0xffff0003u     // bl to the function the replaced bl called
#define GOW_PARAM 0xffff0004u    // the option's parameter, low half
#define GOW_PARAMHI 0xffff0005u  // and high half
static const struct { uint8_t n; uint32_t w[24]; } go_stubs[GOS_N] = {
    /* GOS_CAP2: the two 32-bit sizes at x1 (width, height): a side above 4096 becomes the parameter; then the function goes on
       ldr w9,3f; ldr w10,[x1]; cmp w10,#4096; b.ls 1f; str w9,[x1]; 1: ldr w10,[x1,#4]; cmp w10,#4096; b.ls 2f; str w9,[x1,#4]; 2: WAS; BACK; 3: PARAM */
    [GOS_CAP2] = { 12, { 0x18000169, 0xb940002a, 0x7140055f, 0x54000049, 0xb9000029, 0xb940042a, 0x7140055f, 0x54000049, 0xb9000429, GOW_WAS, GOW_BACK, GOW_PARAM } },
    /* GOS_SET2: the two 32-bit sizes at x1 become the parameter
       ldr w9,1f; str w9,[x1]; str w9,[x1,#4]; WAS; BACK; 1: PARAM */
    [GOS_SET2] = { 6, { 0x180000a9, 0xb9000029, 0xb9000429, GOW_WAS, GOW_BACK, GOW_PARAM } },
    /* GOS_FXSKIP: the effect at x1: its disable byte (+0x34) in w8, set first for a type (+0x38, below 64) whose bit the parameter has
       ldrb w8,[x1,#0x34]; cbnz w8,2f; ldr w8,[x1,#0x38]; cmp w8,#63; b.hi 1f; ldr x9,3f; lsr x9,x9,x8; ands w8,w9,#1; b.eq 2f; strb w8,[x1,#0x34]; 2: ret; 1: mov w8,wzr; ret; 3: PARAM; PARAMHI */
    [GOS_FXSKIP] = { 15, { 0x3940d028, 0x35000128, 0xb9403828, 0x7100fd1f, 0x540000e8, 0x58000109, 0x9ac82529, 0x72000128, 0x54000040, 0x3900d028, 0xd65f03c0, 0x2a1f03e8, 0xd65f03c0, GOW_PARAM, GOW_PARAMHI } },
    /* GOS_CAPF3C: the float at x1+0x3c is at most the parameter
       ldr s16,[x1,#0x3c]; ldr s17,2f; fcmp s16,s17; b.le 1f; str s17,[x1,#0x3c]; 1: WAS; BACK; 2: PARAM */
    [GOS_CAPF3C] = { 8, { 0xbd403c30, 0x1c0000d1, 0x1e312200, 0x5400004d, 0xbd003c31, GOW_WAS, GOW_BACK, GOW_PARAM } },
    /* GOS_CAPF90: the float at x1+0x90 is at most the parameter
       ldr s16,[x1,#0x90]; ldr s17,2f; fcmp s16,s17; b.le 1f; str s17,[x1,#0x90]; 1: WAS; BACK; 2: PARAM */
    [GOS_CAPF90] = { 8, { 0xbd409030, 0x1c0000d1, 0x1e312200, 0x5400004d, 0xbd009031, GOW_WAS, GOW_BACK, GOW_PARAM } },
    /* GOS_LODERR: the float at x19+0x31c times the parameter; the replaced load; back to the caller
       ldr s16,[x19,#0x31c]; ldr s17,1f; fmul s16,s16,s17; str s16,[x19,#0x31c]; WAS; ret; 1: PARAM */
    [GOS_LODERR] = { 7, { 0xbd431e70, 0x1c0000b1, 0x1e310a10, 0xbd031e70, GOW_WAS, 0xd65f03c0, GOW_PARAM } },
    /* GOS_LODDIST: the group at x0: s0 is its fourth distance; the first three (+0x74) times the parameter, each only when the level after it has a mesh (+0x280, every 0xa0); its fade width (+0x68) at most 0.001; back to the caller
       str s0,[x0,#0x80]; ldr s17,3f; mov x9,x0; mov x10,x0; 1: ldr x11,[x10,#0x280]; cbz x11,2f; ldr s16,[x9,#0x74]; fmul s16,s16,s17; str s16,[x9,#0x74]; 2: add x9,x9,#4; add x10,x10,#0xa0; sub x11,x10,x0; cmp x11,#0x1e0; b.lo 1b; ldr s16,[x0,#0x68]; ldr s17,4f; fmin s16,s16,s17; str s16,[x0,#0x68]; ret; 3: PARAM; 4: 0x3a83126f */
    [GOS_LODDIST] = { 21, { 0xbd008000, 0x1c000251, 0xaa0003e9, 0xaa0003ea, 0xf941414b, 0xb400008b, 0xbd407530, 0x1e310a10, 0xbd007530, 0x91001129, 0x9102814a, 0xcb00014b, 0xf107817f, 0x54fffee3, 0xbd406810, 0x1c0000b1, 0x1e315a10, 0xbd006810, 0xd65f03c0, GOW_PARAM, 0x3a83126f } },
    /* GOS_FOG: the volume at x1: +0x3c at most 64, +0x40 at most 32
       ldr w9,[x1,#0x3c]; cmp w9,#64; b.le 1f; mov w9,#64; str w9,[x1,#0x3c]; 1: ldr w9,[x1,#0x40]; cmp w9,#32; b.le 2f; mov w9,#32; str w9,[x1,#0x40]; 2: WAS; BACK */
    [GOS_FOG] = { 12, { 0xb9403c29, 0x7101013f, 0x5400006d, 0x52800809, 0xb9003c29, 0xb9404029, 0x7100813f, 0x5400006d, 0x52800409, 0xb9004029, GOW_WAS, GOW_BACK } },
    /* GOS_SCALES0: s0 times the parameter before the replaced fmul s1, s0, s2 (which writes s1)
       ldr s1,1f; fmul s0,s0,s1; WAS; BACK; 1: PARAM */
    [GOS_SCALES0] = { 5, { 0x1c000081, 0x1e210800, GOW_WAS, GOW_BACK, GOW_PARAM } },
    /* GOS_TERRAIN: the two floats at x19+0x100 and x19+0x11c times the parameter
       ldr s1,1f; ldr s0,[x19,#0x100]; fmul s0,s0,s1; str s0,[x19,#0x100]; ldr s0,[x19,#0x11c]; fmul s0,s0,s1; str s0,[x19,#0x11c]; WAS; BACK; 1: PARAM */
    [GOS_TERRAIN] = { 10, { 0x1c000121, 0xbd410260, 0x1e210800, 0xbd010260, 0xbd411e60, 0x1e210800, 0xbd011e60, GOW_WAS, GOW_BACK, GOW_PARAM } },
    /* GOS_TODAY: the game's date function, then the parameter (day << 16 | month) over the month and day it wrote at x1, at noon
       stp x29,x30,[sp,#-32]!; mov x29,sp; str x1,[sp,#16]; CALL; ldr x1,[sp,#16]; ldp x29,x30,[sp],#32; ldr w8,1f; stur w8,[x1,#2]; mov w8,#12; strh w8,[x1,#6]; str wzr,[x1,#8]; ret; 1: PARAM */
    [GOS_TODAY] = { 13, { 0xa9be7bfd, 0x910003fd, 0xf9000be1, GOW_CALL, 0xf9400be1, 0xa8c27bfd, 0x180000c8, 0xb8002028, 0x52800188, 0x79000c28, 0xb900083f, 0xd65f03c0, GOW_PARAM } },
    /* GOS_FIRSTDAY: the game's first-date function, then that day of 2027 at x0 and w0 = 1 (there is a date)
       stp x29,x30,[sp,#-32]!; mov x29,sp; str x0,[sp,#16]; CALL; ldr x1,[sp,#16]; ldp x29,x30,[sp],#32; mov w8,#2027; strh w8,[x1]; ldr w8,1f; stur w8,[x1,#2]; mov w8,#12; strh w8,[x1,#6]; str wzr,[x1,#8]; mov w0,#1; ret; 1: PARAM */
    [GOS_FIRSTDAY] = { 16, { 0xa9be7bfd, 0x910003fd, 0xf9000be0, GOW_CALL, 0xf9400be1, 0xa8c27bfd, 0x5280fd68, 0x79000028, 0x180000e8, 0xb8002028, 0x52800188, 0x79000c28, 0xb900083f, 0x52800020, 0xd65f03c0, GOW_PARAM } },
    /* GOS_BELOW: the replaced subs, then flags that say below (0 - the parameter, which is never 0); uses x10
       WAS; ldr w10,1f; cmp xzr,x10; BACK; 1: PARAM */
    [GOS_BELOW] = { 5, { GOW_WAS, 0x1800006a, 0xeb0a03ff, GOW_BACK, GOW_PARAM } },
};

// ---- The options ----
enum { GOE_WORD, GOE_B, GOE_STUB, GOE_CALL };   // a word; a branch to an offset; b to a stub; bl to a stub
typedef struct { uint32_t off, was; uint8_t kind, stub; uint64_t arg; } go_edit;
typedef struct { const char *env, *build, *module; const go_edit *e; uint8_t n; } go_row;
#define GO_E(...) (const go_edit[]){__VA_ARGS__}, sizeof((const go_edit[]){__VA_ARGS__}) / sizeof(go_edit)
#define W(off, was, now) {off, was, GOE_WORD, 0, now}
#define B(off, was, to) {off, was, GOE_B, 0, to}
#define S(off, was, stub, param) {off, was, GOE_STUB, stub, param}
#define C(off, was, stub, param) {off, was, GOE_CALL, stub, param}

#define FF_MAIN "e76e60ef4fe21decb40223b5de5e6396", "main"        // Fast Fusion v262144
#define FF_SHADOW(n) GO_E(S(0x4f528, 0xd503237f, GOS_CAP2, n))
#define FF_FX(type) GO_E(C(0x535dc, 0x3940d028, GOS_FXSKIP, 1ull << (type)), C(0x535f4, 0x3940d028, GOS_FXSKIP, 1ull << (type)))
#define FF_LOD(err, dist) GO_E(C(0x510e4, 0xf94c2660, GOS_LODERR, err), S(0x772cc, 0x17ff14b2, GOS_LODDIST, dist), S(0x77420, 0x17ff145d, GOS_LODDIST, dist))
#define DKB_MAIN "e25c90c1c136638885659fd55bf8a03b", "main"       // Donkey Kong Bananza v458752
#define DKB_SHADOW(f) S(0x81918, 0x1e220801, GOS_SCALES0, f), S(0x32f548, 0x1e220801, GOS_SCALES0, f)
#define DKB_TERRAIN(f, far) GO_E(S(0x1730dc, 0x294b2668, GOS_TERRAIN, f), W(0x1731d8, 0x39038a7f, 0xd503201f), W(0x1908138, 0x52a84909, far))
#define MTF_NRO "250a510a934129cb38e930c9a29082b6", "nro0"        // Mario Tennis Fever 1.1.1
#define PKP2_MAIN "76a489f3bd3642fa5e18bd83d32c98ba", "main"      // Pokemon Pokopia 2.0.1
#define PKP2_DAY(d) GO_E(C(0x4f1398, 0x9430e6ee, GOS_FIRSTDAY, d), S(0x4eb8d4, 0xeb080128, GOS_BELOW, d), C(0x4eb590, 0x97f0a41b, GOS_TODAY, d), C(0x4ed13c, 0x97f09d30, GOS_TODAY, d), \
    C(0x488068, 0x97f23165, GOS_TODAY, d), C(0x4ee3a0, 0x97f09897, GOS_TODAY, d), C(0x4ee6b0, 0x97f097d3, GOS_TODAY, d), C(0x4ee7dc, 0x97f09788, GOS_TODAY, d), \
    C(0x4ef200, 0x97f094ff, GOS_TODAY, d), C(0x4ef33c, 0x97f094b0, GOS_TODAY, d), C(0x4ef624, 0x97f093f6, GOS_TODAY, d), C(0x487e34, 0x97f231f2, GOS_TODAY, d))
#define PKP3_MAIN "24b7f2793553d9d274609fdd0db4b90f", "main"      // Pokemon Pokopia 3.0.0
#define PKP3_DAY(d) GO_E(C(0x554f38, 0x94347052, GOS_FIRSTDAY, d), S(0x54e7c8, 0xeb080128, GOS_BELOW, d), C(0x54e430, 0x97ef52f3, GOS_TODAY, d), C(0x5501dc, 0x97ef4b88, GOS_TODAY, d), \
    C(0x5503d4, 0x97ef4b0a, GOS_TODAY, d), C(0x4dcdc8, 0x97f1188d, GOS_TODAY, d), C(0x551ee0, 0x97ef4447, GOS_TODAY, d), C(0x5521f0, 0x97ef4383, GOS_TODAY, d), \
    C(0x55231c, 0x97ef4338, GOS_TODAY, d), C(0x552d50, 0x97ef40ab, GOS_TODAY, d), C(0x552e8c, 0x97ef405c, GOS_TODAY, d), C(0x553174, 0x97ef3fa2, GOS_TODAY, d), \
    C(0x4dcb94, 0x97f1191a, GOS_TODAY, d))
static const go_row go_rows[] = {
    // Fast Fusion: the shadow map the scene asks for (8192 a side, three of them) at most this wide; 64 and no draws without shadows
    {"DM_FF_SHADOW_4096", FF_MAIN, FF_SHADOW(4096)},
    {"DM_FF_SHADOW_2048", FF_MAIN, FF_SHADOW(2048)},
    {"DM_FF_SHADOW_1024", FF_MAIN, FF_SHADOW(1024)},
    {"DM_FF_SHADOW_512", FF_MAIN, FF_SHADOW(512)},
    {"DM_FF_SHADOW_OFF", FF_MAIN, GO_E(S(0x4f528, 0xd503237f, GOS_SET2, 64), W(0x13c9c4, 0xb9400a68, 0x2a1f03f5), B(0x13c9c8, 0x34000628, 0x13c9f4), B(0x3f350, 0xf94076a8, 0x3f574))},
    // the engine's own list of screen effects, by type: ambient occlusion 0x31, screen reflections 0x1f, motion blur 0xe
    {"DM_FF_AO_OFF", FF_MAIN, FF_FX(0x31)},
    {"DM_FF_REFL_OFF", FF_MAIN, FF_FX(0x1f)},
    {"DM_FF_BLUR_OFF", FF_MAIN, FF_FX(0xe)},
    // screen reflections and the light probes at half size, which the engine has a path for
    {"DM_FF_REFL_HALF", FF_MAIN, GO_E(S(0x2939c, 0xd503237f, GOS_CAPF3C, 0x3f000000))},
    {"DM_FF_GI_HALF", FF_MAIN, GO_E(S(0x32be0, 0xd503237f, GOS_CAPF90, 0x3f000000), B(0x334f4, 0x540005a0, 0x335a8))},
    // a mesh changes to its simpler versions at 2 or 4 times the pixel error, and at a half or a quarter of the distance
    {"DM_FF_LOD_LOW", FF_MAIN, FF_LOD(0x40000000, 0x3f000000)},
    {"DM_FF_LOD_LOWEST", FF_MAIN, FF_LOD(0x40800000, 0x3e800000)},
    // the race's fog volume: 64 cells across and 32 deep, from 106 and 64
    {"DM_FF_FOG_LOW", FF_MAIN, GO_E(S(0x2e7c0, 0xd503237f, GOS_FOG, 0))},
    // Donkey Kong Bananza: the shadow maps' size factor, in the two places that work it out; without shadows also no shadow draws
    {"DM_DKB_SHADOW_HALF", DKB_MAIN, GO_E(DKB_SHADOW(0x3f000000))},
    {"DM_DKB_SHADOW_QUARTER", DKB_MAIN, GO_E(DKB_SHADOW(0x3e800000))},
    {"DM_DKB_SHADOW_OFF", DKB_MAIN, GO_E(DKB_SHADOW(0x3e800000), B(0x892bc, 0x5400014b, 0x892e4))},
    // the distances from which the terrain uses its simpler versions, times a half or a quarter
    {"DM_DKB_TERRAIN_LOW", DKB_MAIN, DKB_TERRAIN(0x3f000000, 0x52a83909)},
    {"DM_DKB_TERRAIN_LOWEST", DKB_MAIN, DKB_TERRAIN(0x3e800000, 0x52a82909)},
    // Mario Tennis Fever: the large shadow map's side (7168) and the near one's (1024)
    {"DM_MTF_SHADOW_3584", MTF_NRO, GO_E(W(0x1246a2c, 0xf2c38008, 0xf2c1c008))},
    {"DM_MTF_SHADOW_1792", MTF_NRO, GO_E(W(0x1246a2c, 0xf2c38008, 0xf2c0e008))},
    {"DM_MTF_SHADOW_896", MTF_NRO, GO_E(W(0x1246a2c, 0xf2c38008, 0xf2c07008))},
    {"DM_MTF_SHADOW_448", MTF_NRO, GO_E(W(0x1246a2c, 0xf2c38008, 0xf2c03808))},
    {"DM_MTF_SHADOW_OFF", MTF_NRO, GO_E(W(0x1246a60, 0xf90006d4, 0xf90006df), W(0x1246a7c, 0x94021831, 0xd503201f), W(0x1246a98, 0xf92b7af6, 0xf92b7aff), W(0x1246aac, 0x39000379, 0x3900037f))},
    {"DM_MTF_NEAR_768", MTF_NRO, GO_E(W(0x1246804, 0xb9405419, 0x52806019))},
    {"DM_MTF_NEAR_512", MTF_NRO, GO_E(W(0x1246804, 0xb9405419, 0x52804019))},
    {"DM_MTF_NEAR_OFF", MTF_NRO, GO_E(W(0x1246804, 0xb9405419, 0x52804019), W(0x11aa900, 0x7100053f, 0xb8746aa8), B(0x11aa904, 0x54ff776b, 0x11a9760))},
    // Pokemon Pokopia: the day its events' code asks for, a day inside the chosen event at noon (day << 16 | month); the rest of the game keeps the real date
    {"DM_PKP_EVENT_HOPPIP", PKP2_MAIN, PKP2_DAY(0x000b0003)},
    {"DM_PKP_EVENT_COPYCAT", PKP2_MAIN, PKP2_DAY(0x00010004)},
    {"DM_PKP_EVENT_JUMPROPE", PKP2_MAIN, PKP2_DAY(0x00160004)},
    {"DM_PKP_EVENT_SABLEYE", PKP2_MAIN, PKP2_DAY(0x001e0004)},
    {"DM_PKP_EVENT_JIRACHI", PKP2_MAIN, PKP2_DAY(0x00180006)},
    {"DM_PKP_EVENT_HIDE", PKP2_MAIN, PKP2_DAY(0x00160007)},
    {"DM_PKP_EVENT_FEEBAS", PKP2_MAIN, PKP2_DAY(0x000e0008)},
    {"DM_PKP_EVENT_PUMPKABOO", PKP2_MAIN, PKP2_DAY(0x0012000a)},
    {"DM_PKP_EVENT_APPLIN", PKP2_MAIN, PKP2_DAY(0x0011000b)},
    // the same in 3.0.0, which has three more
    {"DM_PKP_EVENT_HOPPIP", PKP3_MAIN, PKP3_DAY(0x000b0003)},
    {"DM_PKP_EVENT_COPYCAT", PKP3_MAIN, PKP3_DAY(0x00010004)},
    {"DM_PKP_EVENT_JUMPROPE", PKP3_MAIN, PKP3_DAY(0x00160004)},
    {"DM_PKP_EVENT_SABLEYE", PKP3_MAIN, PKP3_DAY(0x001e0004)},
    {"DM_PKP_EVENT_JIRACHI", PKP3_MAIN, PKP3_DAY(0x00180006)},
    {"DM_PKP_EVENT_HIDE", PKP3_MAIN, PKP3_DAY(0x00160007)},
    {"DM_PKP_EVENT_FEEBAS", PKP3_MAIN, PKP3_DAY(0x000e0008)},
    {"DM_PKP_EVENT_PUMPKABOO", PKP3_MAIN, PKP3_DAY(0x0012000a)},
    {"DM_PKP_EVENT_APPLIN", PKP3_MAIN, PKP3_DAY(0x0011000b)},
    {"DM_PKP_EVENT_DELIBIRD1", PKP3_MAIN, PKP3_DAY(0x000c000c)},
    {"DM_PKP_EVENT_DELIBIRD2", PKP3_MAIN, PKP3_DAY(0x001b000c)},
    {"DM_PKP_EVENT_SWIRLIX", PKP3_MAIN, PKP3_DAY(0x00010002)},
};
#undef W
#undef B
#undef S
#undef C
#define GO_NROWS (int)(sizeof go_rows / sizeof *go_rows)

// ---- The loader's part ----
static inline int go_on(const char *env) { const char *v = getenv(env); return v && !strcmp(v, "1"); }
static inline int go_mine(const go_row *r, const char *build, const char *module) { return !strcmp(r->build, build) && !strcmp(r->module, module); }

// Whether an option that is on needs the cave in this module: 0 keeps the module's mapping as it is without options
static inline int go_wants_cave(const char *build, const char *module) {
    for (int i = 0; i < GO_NROWS; i++)
        if (go_mine(&go_rows[i], build, module) && go_on(go_rows[i].env))
            for (int k = 0; k < go_rows[i].n; k++) if (go_rows[i].e[k].kind >= GOE_STUB) return 1;
    return 0;
}

// A branch word (op 0x14000000: b, 0x94000000: bl) from one address to another; 0 when it does not reach
static inline uint32_t go_branch(uint32_t op, uintptr_t from, uintptr_t to) {
    int64_t d = (int64_t)to - (int64_t)from;
    return (d & 3) || d < -GO_REACH || d >= GO_REACH ? 0 : op | ((uint32_t)(d >> 2) & 0x3ffffffu);
}

typedef struct { uint32_t off, was; uint8_t kind, stub; uint32_t at; uint64_t arg; } go_site;   // a word written: at is its stub's place in the cave
typedef struct { go_site s[GO_SITES]; int n; uint32_t used; } go_state;                        // zero at the module's start

// One option into a module's text at base (its first text_end bytes), with its stubs in the cave (cave_len bytes at cave; 0 without one). NULL when written; else why
// not, with the word's offset in *bad, and nothing is changed
static inline const char *go_apply(const go_row *r, go_state *st, uint8_t *base, uint64_t text_end, uint8_t *cave, uint32_t cave_len, uint32_t *bad, uint32_t *found) {
    uint32_t now[16], code[16][24], used = st->used; go_site site[16]; int join[16];
    if (r->n > 16) return "has too many words";
    if (st->n + r->n > GO_SITES) return "is one option too many";
    for (int k = 0; k < r->n; k++) {
        const go_edit *e = &r->e[k];
        uint8_t *at = base + e->off;
        *bad = e->off; *found = 0; join[k] = -1;
        if ((e->off & 3) || (uint64_t)e->off + 4 > text_end) return "is outside the code";
        memcpy(found, at, 4);
        for (int i = 0; i < st->n; i++) if (st->s[i].off == e->off) join[k] = i;
        if (join[k] >= 0) {   // held by an option written before: only the effects' stub takes both (their bits together)
            const go_site *s = &st->s[join[k]];
            if (e->stub != GOS_FXSKIP || e->kind < GOE_STUB || s->stub != e->stub || s->kind != e->kind || s->was != e->was) return "is held by another option";
            continue;
        }
        if (*found != e->was) return "is not the game's word";
        site[k] = (go_site){e->off, e->was, e->kind, e->stub, 0, e->arg};
        if (e->kind == GOE_WORD) { now[k] = (uint32_t)e->arg; continue; }
        if (e->kind == GOE_B) {
            if (e->arg + 4 > text_end || !(now[k] = go_branch(0x14000000u, e->off, (uintptr_t)e->arg))) return "branches outside the code";
            continue;
        }
        uint32_t n = go_stubs[e->stub].n;
        if (!cave || used + n * 4 > cave_len) return "has no room for its code";
        uint8_t *to = cave + used;
        site[k].at = used; used += (n * 4 + 15) & ~15u;
        if (!(now[k] = go_branch(e->kind == GOE_CALL ? 0x94000000u : 0x14000000u, (uintptr_t)at, (uintptr_t)to))) return "is too far from its code";
        for (uint32_t i = 0; i < n; i++) {
            uint32_t w = go_stubs[e->stub].w[i]; uintptr_t pc = (uintptr_t)to + i * 4;
            if (w == GOW_BACK) w = go_branch(0x14000000u, pc, (uintptr_t)at + 4);
            else if (w == GOW_WAS) w = e->was;
            else if (w == GOW_CALL) w = (e->was >> 26) != 0x25 ? 0 : go_branch(0x94000000u, pc, (uintptr_t)at + (intptr_t)((int32_t)(e->was << 6) >> 4));
            else if (w == GOW_PARAM) { code[k][i] = (uint32_t)e->arg; continue; }
            else if (w == GOW_PARAMHI) { code[k][i] = (uint32_t)(e->arg >> 32); continue; }
            if (!w) return "is too far from its code";
            code[k][i] = w;
        }
    }
    for (int k = 0; k < r->n; k++) {   // everything fits: write it
        const go_edit *e = &r->e[k];
        if (join[k] >= 0) {
            go_site *s = &st->s[join[k]]; s->arg |= e->arg;
            for (uint32_t i = 0; i < go_stubs[s->stub].n; i++) {
                uint32_t w = go_stubs[s->stub].w[i], half = w == GOW_PARAM ? (uint32_t)s->arg : (uint32_t)(s->arg >> 32);
                if (w == GOW_PARAM || w == GOW_PARAMHI) memcpy(cave + s->at + i * 4, &half, 4);
            }
            continue;
        }
        if (e->kind >= GOE_STUB) memcpy(cave + site[k].at, code[k], go_stubs[e->stub].n * 4u);
        memcpy(base + e->off, &now[k], 4);
        st->s[st->n++] = site[k];
    }
    st->used = used;
    return NULL;
}

// Every option that is on, in the table's order, into one module: base, text_end and cave as go_apply takes them. say gets one line an option: a problem, or what was written
typedef void (*go_say)(int problem, const char *line);
static inline void go_run(const char *build, const char *module, go_state *st, uint8_t *base, uint64_t text_end, uint8_t *cave, uint32_t cave_len, go_say say) {
    char line[256];
    for (int i = 0; i < GO_NROWS; i++) {
        const go_row *r = &go_rows[i];
        if (strcmp(r->module, module) || !go_on(r->env)) continue;
        if (strcmp(r->build, build)) {   // on, but the row is another build's: one line when none is this build's
            int mine = 0, first = 1;
            for (int k = 0; k < GO_NROWS; k++) if (!strcmp(go_rows[k].env, r->env) && !strcmp(go_rows[k].module, module)) { mine |= !strcmp(go_rows[k].build, build); if (k < i) first = 0; }
            if (!mine && first) { snprintf(line, sizeof line, "option %s: not made for %s %s; the game runs without it", r->env, module, build); say(1, line); }
            continue;
        }
        uint32_t bad = 0, found = 0; const char *why = go_apply(r, st, base, text_end, cave, cave ? cave_len : 0, &bad, &found);
        if (why) snprintf(line, sizeof line, "option %s: %s+%#x (%08x) %s; the game runs without it", r->env, module, (unsigned)bad, (unsigned)found, why);
        else snprintf(line, sizeof line, "option %s: %d words of %s written", r->env, r->n, module);
        say(why != NULL, line);
    }
}
#endif
