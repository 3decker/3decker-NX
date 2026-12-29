// The profiles' options written into a module's code at load (game_opts.h). No game files: a module is empty but for the words the table
// expects. Everywhere: nothing on writes nothing; each option writes its own words, once, and all of them or none; the branches and the stubs' words. On arm64 the
// stubs also run, from the places they are written to
#include "../game_opts.h"
#undef NDEBUG
#include <assert.h>
#include <stddef.h>
#if defined __aarch64__
#include <sys/mman.h>
#else   // the stubs do not run: plain memory
#define PROT_READ 0
#define PROT_WRITE 0
#define mprotect(p, n, how) ((void)(p), 0)
#endif

#define SIZE 0x2000000u
#define ALL (SIZE + 2 * GO_CAVE)   // a page before the image (the gap), the image, the page after it
static uint8_t *map, *img, *was, *cave;
static struct { uint8_t *base; uint64_t text_end; char name[8], build_id[40]; } m;
static int problems, written;
static void say(int problem, const char *line) { (void)line; if (problem) problems++; else written++; }
static void put(uint32_t off, uint32_t w) { memcpy(img + off, &w, 4); }
static uint32_t at(uint32_t off) { uint32_t w; memcpy(&w, img + off, 4); return w; }
// The places a test looks at after each step: 256 bytes around every word of the table, and the two pages for stubs. table() also compares the whole module, once an option
static uint32_t blocks[1024]; static int nblocks;
static void find_blocks(void) {
    static const uint32_t more[] = {GO_CAVE, 
        0x1145fc, 0x112af50,   // Pokemon Pokopia's date functions
        0x122ffc, 0x1271080,
    };
    for (uint32_t i = 0; i < 2 * GO_CAVE; i += 256) blocks[nblocks++] = i < GO_CAVE ? i : SIZE + i;
    for (unsigned i = 0; i < sizeof more / sizeof *more; i++) blocks[nblocks++] = (more[i] + (i ? GO_CAVE : 0)) & ~255u;
    for (int i = 0; i < GO_NROWS; i++) for (int k = 0; k < go_rows[i].n; k++) for (int d = -4; d <= 8; d += 12) {
        uint32_t b = (GO_CAVE + go_rows[i].e[k].off + (uint32_t)d) & ~255u; int have = 0;
        for (int q = 0; q < nblocks; q++) have |= blocks[q] == b;
        if (!have) { assert(nblocks < 1024); blocks[nblocks++] = b; }
    }
}
static void keep(void) { for (int i = 0; i < nblocks; i++) memcpy(was + blocks[i], map + blocks[i], 256); }
static int same(void) { for (int i = 0; i < nblocks; i++) if (memcmp(was + blocks[i], map + blocks[i], 256)) return 0; return 1; }
static void none_on(void) { for (int i = 0; i < GO_NROWS; i++) unsetenv(go_rows[i].env); }
static void start(const char *build, const char *module) {   // a fresh module of that build, no option on
    none_on(); assert(!mprotect(map, ALL, PROT_READ | PROT_WRITE)); for (int i = 0; i < nblocks; i++) memset(map + blocks[i], 0, 256);
    m.base = img; m.text_end = SIZE - 0x4000; strcpy(m.name, module); strcpy(m.build_id, build); problems = written = 0;
    for (int i = 0; i < GO_NROWS; i++) if (go_mine(&go_rows[i], build, module)) for (int k = 0; k < go_rows[i].n; k++) put(go_rows[i].e[k].off, go_rows[i].e[k].was);
    keep();
}
static int wants(void) { return go_wants_cave(m.build_id, m.name); }
static void run(uint8_t *page) { go_state st; memset(&st, 0, sizeof st); go_run(m.build_id, m.name, &st, img, m.text_end, page, GO_CAVE, say); }
static void apply(void) { run(wants() ? cave : NULL); }
static const go_row *row(const char *env, const char *build) {
    for (int i = 0; i < GO_NROWS; i++) if (!strcmp(go_rows[i].env, env) && !strcmp(go_rows[i].build, build)) return &go_rows[i];
    assert(!"a row the test names"); return NULL;
}
static uint32_t target(uint32_t off) { return off + (uint32_t)((int32_t)(at(off) << 6) >> 4); }   // where the branch at off goes, from the image's start
static uint32_t cave_word(uint32_t off, int i) { uint32_t w; memcpy(&w, img + (int32_t)target(off) + i * 4, 4); return w; }

static void table(void) {   // every row, by itself
    for (int i = 0; i < GO_NROWS; i++) {
        const go_row *r = &go_rows[i];
        start(r->build, r->module); apply(); assert(same());
        setenv(r->env, "0", 1); apply(); assert(same()); setenv(r->env, "", 1); apply(); assert(same());
        setenv(r->env, "1", 1);
        int stubs = 0; for (int k = 0; k < r->n; k++) stubs += r->e[k].kind >= GOE_STUB;
        assert(!!stubs == wants());
        apply(); assert(!same() && written == 1 && !problems);
        for (int k = 0; k < r->n; k++) {
            const go_edit *e = &r->e[k]; uint32_t w = at(e->off);
            if (e->kind == GOE_WORD) assert(w == e->arg && w != e->was);
            else if (e->kind == GOE_B) assert(w >> 26 == 5 && target(e->off) == e->arg);
            else {
                assert(w >> 26 == (e->kind == GOE_CALL ? 0x25 : 5) && img + (int32_t)target(e->off) >= cave && img + (int32_t)target(e->off) < cave + GO_CAVE);
                for (int q = 0; q < go_stubs[e->stub].n; q++) {
                    uint32_t t = go_stubs[e->stub].w[q], c = cave_word(e->off, q);
                    if (t == GOW_WAS) assert(c == e->was);
                    else if (t == GOW_PARAM) assert(c == (uint32_t)e->arg);
                    else if (t == GOW_PARAMHI) assert(c == (uint32_t)(e->arg >> 32));
                    else if (t == GOW_BACK || t == GOW_CALL) {
                        assert(c >> 26 == (t == GOW_BACK ? 5u : 0x25u));
                        uint32_t from = target(e->off) + q * 4, to = from + (uint32_t)((int32_t)(c << 6) >> 4);
                        assert(to == (t == GOW_BACK ? e->off + 4 : e->off + (uint32_t)((int32_t)(e->was << 6) >> 4)));
                    } else assert(c == t);
                }
            }
        }
        // nothing but its words and the cave
        for (int k = 0; k < r->n; k++) put(r->e[k].off, r->e[k].was);
        assert(!memcmp(img, was + GO_CAVE, SIZE));
        // a second time, and with any one word not the game's: refused whole
        for (int k = 0; k < r->n; k++) {
            start(r->build, r->module); setenv(r->env, "1", 1); put(r->e[k].off, 0x12345678); keep(); apply(); assert(same() && problems == 1 && !written);
        }
        start(r->build, r->module); setenv(r->env, "1", 1); apply(); keep(); apply(); assert(same());
        start("0123456789abcdef0123456789abcdef", r->module); setenv(r->env, "1", 1); memset(img, 0x5a, 256); keep(); assert(!wants()); apply(); assert(same());
        start(r->build, "sdk"); setenv(r->env, "1", 1); assert(!wants()); apply(); assert(same());
        // the code ends before a word, no page for the stubs, or one too far away
        start(r->build, r->module); setenv(r->env, "1", 1); m.text_end = r->e[0].off + 3; apply(); assert(same());
        if (stubs) {
            start(r->build, r->module); setenv(r->env, "1", 1); run(NULL); assert(same());
            uint32_t bad, found; go_state st = {0};
            assert(go_apply(r, &st, img, m.text_end, img + 0x10000000, GO_CAVE, &bad, &found) && !st.n && !st.used && same());
            assert(go_apply(r, &st, img, m.text_end, cave, 8, &bad, &found) && !st.n && !st.used && same());
        }
    }
    for (int i = 0; i < GO_NROWS; i++) for (int k = i + 1; k < GO_NROWS; k++)
        assert(strcmp(go_rows[i].env, go_rows[k].env) || strcmp(go_rows[i].build, go_rows[k].build) || strcmp(go_rows[i].module, go_rows[k].module));   // one row an option and build
}

static void pairs(void) {   // two choices of one group at once (stored settings of an older version): the first stays, the second changes nothing
    const char *b = "e76e60ef4fe21decb40223b5de5e6396";
    start(b, "main"); setenv("DM_FF_SHADOW_4096", "1", 1); apply(); uint32_t site = at(0x4f528), code = cave_word(0x4f528, go_stubs[GOS_CAP2].n - 1);
    start(b, "main"); setenv("DM_FF_SHADOW_4096", "1", 1); setenv("DM_FF_SHADOW_OFF", "1", 1); apply();
    assert(written == 1 && problems == 1 && at(0x4f528) == site && cave_word(0x4f528, go_stubs[GOS_CAP2].n - 1) == code && code == 4096);
    const go_row *off = row("DM_FF_SHADOW_OFF", b); for (int k = 1; k < off->n; k++) assert(at(off->e[k].off) == off->e[k].was);
    // the three effects share their two words: one stub at each, with every type's bit
    start(b, "main"); setenv("DM_FF_AO_OFF", "1", 1); setenv("DM_FF_REFL_OFF", "1", 1); setenv("DM_FF_BLUR_OFF", "1", 1); apply();
    const go_edit *e = row("DM_FF_AO_OFF", b)->e;
    for (int k = 0; k < 2; k++) assert(cave_word(e[k].off, 13) == (1u << 0x1f | 1u << 0xe) && cave_word(e[k].off, 14) == 1u << (0x31 - 32));
    // every option of the module that can be on together fits
    start(b, "main");
    const char *all[] = {"DM_FF_SHADOW_2048", "DM_FF_AO_OFF", "DM_FF_REFL_HALF", "DM_FF_BLUR_OFF", "DM_FF_GI_HALF", "DM_FF_LOD_LOWEST", "DM_FF_FOG_LOW"};
    for (int i = 0; i < 7; i++) setenv(all[i], "1", 1);
    apply(); for (int i = 0; i < 7; i++) { const go_row *r = row(all[i], b); for (int k = 0; k < r->n; k++) assert(at(r->e[k].off) != r->e[k].was); }
}

#if defined __aarch64__
// ---- The stubs run ----
typedef struct { uint64_t x[31]; float s[32]; uint64_t nzcv; } regs;
void run_at(void *fn, regs *r);
__asm__(".text\n.p2align 2\n.globl run_at\nrun_at:\n"
        "stp x29,x30,[sp,#-112]!\nmov x29,sp\nstp x19,x20,[sp,#16]\nstp x21,x22,[sp,#32]\nstp x23,x24,[sp,#48]\nstp x25,x26,[sp,#64]\nstp x27,x28,[sp,#80]\nstr x1,[sp,#96]\n"
        "mov x16,x0\nmov x17,x1\nldp s0,s1,[x17,#248]\nldr s2,[x17,#256]\nldp x8,x9,[x17,#64]\nldp x10,x11,[x17,#80]\nldr x19,[x17,#152]\nldp x0,x1,[x17]\n"
        "blr x16\n"
        "ldr x17,[sp,#96]\nstp x0,x1,[x17]\nstp x8,x9,[x17,#64]\nstp x10,x11,[x17,#80]\nstr x19,[x17,#152]\nstp s0,s1,[x17,#248]\nstr s2,[x17,#256]\nmrs x0,nzcv\nstr x0,[x17,#376]\n"
        "ldp x19,x20,[sp,#16]\nldp x21,x22,[sp,#32]\nldp x23,x24,[sp,#48]\nldp x25,x26,[sp,#64]\nldp x27,x28,[sp,#80]\nldp x29,x30,[sp],#112\nret\n");
_Static_assert(offsetof(regs, s) == 248 && offsetof(regs, nzcv) == 376, "run_at's places");
#define RET 0xd65f03c0u
#define AUTIBSP 0xd50323ffu
static void fresh(void) { for (int i = 0; i < nblocks; i++) __builtin___clear_cache((char *)map + blocks[i], (char *)map + blocks[i] + 256); }
// Run the option's code at off: a function's start (its pacibsp in the stub needs the autibsp after it), or a place in one, with the return address kept in between
static void go(uint32_t off, regs *r) {
    uint32_t w = at(off); int start_of = 0;
    for (int i = 0; i < GO_NROWS; i++) if (go_mine(&go_rows[i], m.build_id, m.name)) for (int k = 0; k < go_rows[i].n; k++) if (go_rows[i].e[k].off == off) start_of = go_rows[i].e[k].was == 0xd503237f;
    if (start_of) { put(off + 4, AUTIBSP); put(off + 8, RET); }
    else { assert(!at(off - 4) && !at(off + 4)); put(off - 4, 0xa9bf7bfd); put(off + 4, 0xa8c17bfd); put(off + 8, RET); }   // stp x29,x30,[sp,#-16]! / ldp x29,x30,[sp],#16
    assert(at(off) == w); assert(!mprotect(map, ALL, PROT_READ | PROT_EXEC));
    fresh();
    run_at(img + off - (start_of ? 0 : 4), r);
    assert(!mprotect(map, ALL, PROT_READ | PROT_WRITE));
    put(off - 4, start_of ? at(off - 4) : 0); put(off + 4, 0); put(off + 8, 0);
}
static float fl(const uint8_t *p) { float f; memcpy(&f, p, 4); return f; }
static uint32_t wd(const uint8_t *p) { uint32_t w; memcpy(&w, p, 4); return w; }
static void sf(uint8_t *p, float f) { memcpy(p, &f, 4); }
static void sw(uint8_t *p, uint32_t w) { memcpy(p, &w, 4); }

static void run_ff(void) {
    const char *b = "e76e60ef4fe21decb40223b5de5e6396"; regs r; _Alignas(16) uint8_t o[0x2000];
#define ON(env) start(b, "main"); setenv(env, "1", 1); apply(); memset(&r, 0, sizeof r); memset(o, 0, sizeof o); r.x[1] = (uintptr_t)o; r.x[0] = 77
    ON("DM_FF_SHADOW_2048"); sw(o, 8192); sw(o + 4, 4096); sw(o + 8, 5); go(0x4f528, &r); assert(wd(o) == 2048 && wd(o + 4) == 4096 && wd(o + 8) == 5 && r.x[0] == 77 && r.x[1] == (uintptr_t)o);
    sw(o, 1024); sw(o + 4, 8192); go(0x4f528, &r); assert(wd(o) == 1024 && wd(o + 4) == 2048);
    ON("DM_FF_SHADOW_OFF"); sw(o, 8192); sw(o + 4, 512); sw(o + 8, 5); go(0x4f528, &r); assert(wd(o) == 64 && wd(o + 4) == 64 && wd(o + 8) == 5);
    ON("DM_FF_AO_OFF"); setenv("DM_FF_BLUR_OFF", "1", 1); start(b, "main"); setenv("DM_FF_AO_OFF", "1", 1); setenv("DM_FF_BLUR_OFF", "1", 1); apply();
    for (int k = 0; k < 2; k++) {
        uint32_t off = k ? 0x535f4 : 0x535dc;
        for (uint32_t type = 0; type < 200; type++) for (int dis = 0; dis < 2; dis++) {
            memset(o, 0, 0x100); sw(o + 0x38, type); o[0x34] = (uint8_t)dis; o[0x35] = 9; r.x[1] = (uintptr_t)o; r.x[10] = 1010; r.x[11] = 1111;
            uint32_t keep = at(off + 0x18); go(off, &r); assert(at(off + 0x18) == keep);
            int want = dis || type == 0x31 || type == 0xe;
            assert(r.x[8] == (uint64_t)want && o[0x34] == want && o[0x35] == 9 && r.x[1] == (uintptr_t)o && r.x[10] == 1010 && r.x[11] == 1111);
        }
    }
    ON("DM_FF_REFL_HALF"); sf(o + 0x3c, 1.0f); go(0x2939c, &r); assert(fl(o + 0x3c) == 0.5f); sf(o + 0x3c, 0.25f); go(0x2939c, &r); assert(fl(o + 0x3c) == 0.25f);
    ON("DM_FF_GI_HALF"); sf(o + 0x90, 1.0f); go(0x32be0, &r); assert(fl(o + 0x90) == 0.5f);
    ON("DM_FF_FOG_LOW"); sw(o + 0x3c, 106); sw(o + 0x40, 64); go(0x2e7c0, &r); assert(wd(o + 0x3c) == 64 && wd(o + 0x40) == 32);
    sw(o + 0x3c, 20); sw(o + 0x40, 16); go(0x2e7c0, &r); assert(wd(o + 0x3c) == 20 && wd(o + 0x40) == 16);
    for (int k = 0; k < 2; k++) {
        ON(k ? "DM_FF_LOD_LOWEST" : "DM_FF_LOD_LOW");
        float up = k ? 4 : 2, near = k ? 0.25f : 0.5f;
        r.x[19] = (uintptr_t)o; sf(o + 0x31c, 3.0f); uint64_t v = 0x1122334455667788; memcpy(o + 0x1848, &v, 8); go(0x510e4, &r); assert(fl(o + 0x31c) == 3 * up && r.x[0] == v && r.x[19] == (uintptr_t)o);
        for (int site = 0; site < 2; site++) {   // a tail call: it returns to the function's own caller
            memset(o, 0, sizeof o); r.x[0] = (uintptr_t)o; r.s[0] = 400; sf(o + 0x74, 100); sf(o + 0x78, 200); sf(o + 0x7c, 300); sf(o + 0x68, 5); o[0x280] = 1; o[0x280 + 0x140] = 1;
            assert(!mprotect(map, ALL, PROT_READ | PROT_EXEC)); fresh(); run_at(img + (site ? 0x77420 : 0x772cc), &r); assert(!mprotect(map, ALL, PROT_READ | PROT_WRITE));
            assert(fl(o + 0x74) == 100 * near && fl(o + 0x78) == 200 && fl(o + 0x7c) == 300 * near && fl(o + 0x80) == 400 && wd(o + 0x68) == 0x3a83126f && r.x[0] == (uintptr_t)o);
            sf(o + 0x68, 0); assert(!mprotect(map, ALL, PROT_READ | PROT_EXEC)); run_at(img + 0x772cc, &r); assert(!mprotect(map, ALL, PROT_READ | PROT_WRITE)); assert(fl(o + 0x68) == 0);
        }
    }
#undef ON
}
static void run_dkb(void) {
    const char *b = "e25c90c1c136638885659fd55bf8a03b"; regs r; _Alignas(16) uint8_t o[0x400];
    static const struct { const char *env; float f; } s[] = {{"DM_DKB_SHADOW_HALF", 0.5f}, {"DM_DKB_SHADOW_QUARTER", 0.25f}, {"DM_DKB_SHADOW_OFF", 0.25f}};
    for (int i = 0; i < 3; i++) for (int k = 0; k < 2; k++) {
        start(b, "main"); setenv(s[i].env, "1", 1); apply(); memset(&r, 0, sizeof r); r.s[0] = 1.5f; r.s[1] = 9; r.s[2] = 2048; r.x[8] = 8;
        go(k ? 0x32f548 : 0x81918, &r); assert(r.s[0] == 1.5f * s[i].f && r.s[1] == 1.5f * s[i].f * 2048 && r.s[2] == 2048 && r.x[8] == 8);   // fmul s1, s0, s2 on the smaller factor
    }
    for (int i = 0; i < 2; i++) {
        start(b, "main"); setenv(i ? "DM_DKB_TERRAIN_LOWEST" : "DM_DKB_TERRAIN_LOW", "1", 1); apply(); memset(&r, 0, sizeof r); memset(o, 0, sizeof o);
        r.x[19] = (uintptr_t)o; sf(o + 0x100, 80); sf(o + 0x11c, 160); sw(o + 0x58, 11); sw(o + 0x5c, 12); go(0x1730dc, &r);
        assert(fl(o + 0x100) == (i ? 20 : 40) && fl(o + 0x11c) == (i ? 40 : 80) && r.x[8] == 11 && r.x[9] == 12);   // ldp w8, w9, [x19, #0x58]
    }
}
// Pokemon Pokopia: a date function of the game's own that writes 2 May 2030, 17:45:59, and answers 7
static void date_fn(uint32_t off, int reg) {
    static const uint16_t d[6] = {2030, 5, 2, 17, 45, 59};
    for (int i = 0; i < 6; i++) { put(off + i * 8, 0x52800000u | (uint32_t)d[i] << 5 | 9); put(off + i * 8 + 4, 0x79000000u | (uint32_t)i << 10 | (uint32_t)reg << 5 | 9); }   // mov w9, #d; strh w9, [x<reg>, #2 * i]
    put(off + 48, 0x528000e0u); put(off + 52, RET);
}
static void run_pkp(const char *b, uint32_t date, uint32_t first) {
    regs r; uint16_t t[8]; int days = 0;
    for (int i = 0; i < GO_NROWS; i++) {
        const go_row *ev = &go_rows[i]; if (strcmp(ev->build, b)) continue;
        days++; unsigned day = (unsigned)(ev->e[0].arg >> 16), month = ev->e[0].arg & 0xffff; assert(day >= 1 && day <= 31 && month >= 1 && month <= 12);
        for (int k = 0; k < ev->n; k++) {
            assert(ev->e[k].arg == ev->e[0].arg);
            start(b, "main"); date_fn(date, 1); date_fn(first, 0); if (ev->e[k].stub != GOS_BELOW) assert(target(ev->e[k].off) == (ev->e[k].stub == GOS_FIRSTDAY ? first : date));
            setenv(ev->env, "1", 1); apply(); memset(&r, 0, sizeof r); memset(t, 0xee, sizeof t);
            if (ev->e[k].stub == GOS_BELOW) {
                r.x[9] = 1000; r.x[8] = 10; go(ev->e[k].off, &r); assert(r.x[8] == 990 && r.x[9] == 1000 && !(r.nzcv >> 29 & 1));   // below: carry clear
                continue;
            }
            int f = ev->e[k].stub == GOS_FIRSTDAY; r.x[f ? 0 : 1] = (uintptr_t)t; r.x[19] = 19; go(ev->e[k].off, &r);
            assert(t[0] == (f ? 2027 : 2030) && t[1] == month && t[2] == day && t[3] == 12 && !t[4] && !t[5] && t[6] == 0xeeee && r.x[0] == (f ? 1u : 7u) && r.x[19] == 19);
        }
    }
    assert(days >= 9);
}
#endif

int main(void) {
#if defined __aarch64__
    map = mmap(NULL, ALL, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0); assert(map != MAP_FAILED);
#else
    map = malloc(ALL); assert(map);
#endif
    was = malloc(ALL); assert(was);
    img = map + GO_CAVE; memset(map, 0, ALL); memset(was, 0, ALL); find_blocks();
    for (int k = 0; k < 2; k++) { cave = k ? map : img + SIZE; table(); }   // the page after the image, and the one before it
    cave = img + SIZE; pairs();
#if defined __aarch64__
    run_ff();
    run_dkb();
    run_pkp("76a489f3bd3642fa5e18bd83d32c98ba", 0x1145fc, 0x112af50);
    run_pkp("24b7f2793553d9d274609fdd0db4b90f", 0x122ffc, 0x1271080);
    puts("t_game_opts: OK (stubs run)");
#else
    puts("t_game_opts: OK (stubs not run: not arm64)");
#endif
}
