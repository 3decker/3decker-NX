// Where the null behind a crash came from (../null_from.h): code words in a made-up module at BASE, its memory as a short list of cells
#include <stdlib.h>
#include "../null_from.h"
#define CHECK(c) do { if (!(c)) { printf("FAIL %d: %s\n  \"%s\"\n", __LINE__, #c, t); return 1; } } while (0)
#define HAS(s) CHECK(strstr(t, s))
#define NOT(s) CHECK(!strstr(t, s))
#define BASE 0x7100000000ull
#define N(a) ((int)(sizeof(a) / sizeof *(a)))
static struct { uint64_t a, v; } cell[8]; static int ncell;
static int rd(uint64_t a, void *out, size_t len) {
    uint8_t *o = out; int hit = 0;
    for (size_t k = 0; k < len; k += 8) for (int i = 0; i < ncell; i++) if (cell[i].a == a + k) { memcpy(o + k, &cell[i].v, 8); hit++; }
    return hit * 8 == (int)len ? 0 : -1;
}
static void name(uint64_t a, char *b, size_t n) {
    if (a >= BASE && a < BASE + 0x100000) snprintf(b, n, "main+%#llx", (unsigned long long)(a - BASE)); else snprintf(b, n, "%#llx", (unsigned long long)a);
}
static uint64_t x[31]; static char t[640];
static void put(uint64_t a, uint64_t v) { cell[ncell].a = a; cell[ncell++].v = v; }
static void fresh(void) { ncell = 0; memset(x, 0, sizeof x); }
static int say(const uint32_t *w, int n, int at, int call, size_t room) {
    static null_from f; f = (null_from){.w = w, .n = n, .at = BASE + 0x1000, .x = x, .sp = 0x4000, .rd = rd, .name = name};
    memset(t, '#', sizeof t); return null_from_text(&f, BASE + 0x1000 + (uint64_t)at * 4, call, t, room);
}
int main(void) {
    {   // a pointer read from an object before a call, used after a jump over another path: the call's answer (0 too) is not to blame
        static const uint32_t w[] = {
            0xf9402295,   // ldr x21, [x20, #0x40]
            0xaa1503e0,   // mov x0, x21
            0x94000400,   // bl
            0x34000060,   // cbz w0, +3
            0xf9400269,   // ldr x9, [x19]
            0x14000002,   // b +2
            0xf94002a8,   // ldr x8, [x21]
            0xf9400108};  // ldr x8, [x8]
        fresh(); x[20] = 0x5000; put(0x5040, 0);
        CHECK(say(w, N(w), 6, 0, sizeof t)); HAS("main+0x1018 uses [x21+0] with x21=0; x21 was read at main+0x1000 from [x20+64] = 0x5040, which holds 0 now; x20: not set in the"); NOT("call"); NOT("jump");
        put(0x6000, 0); x[21] = 0x6000;                       // one step on: two ways lead there
        CHECK(say(w, N(w), 7, 0, sizeof t)); HAS("x8 was read at main+0x1018 from [x21+0] = 0x6000, which holds 0 now; x21 was read at main+0x1000"); HAS("(a jump also leads"); }
    {   // a variable of the game's own, and the object it names, both registers written over since
        static const uint32_t w[] = {
            0xf0000009,   // adrp x9, 3 pages on
            0xf9409129,   // ldr x9, [x9, #0x120]
            0xf9400928,   // ldr x8, [x9, #0x10]
            0xf9400500};  // ldr x0, [x8, #8]
        fresh(); x[9] = 0x5000; put(BASE + 0x4120, 0x5000); put(0x5010, 0);
        CHECK(say(w, N(w), 3, 0, sizeof t)); HAS("uses [x8+8] with x8=0; x8 was read at main+0x1008 from [x9+16] = 0x5010, which holds 0 now; x9 was read at main+0x1004 from [x9+288] = main+0x4120, which is not 0 now; x9 is the address main+0x4000");
        cell[1].v = 0x77; CHECK(say(w, N(w), 3, 0, sizeof t)); HAS("0x5010, which is not 0 now"); NOT("0x77");   // set since by another thread; what it holds is not told
        ncell = 1; CHECK(say(w, N(w), 3, 0, sizeof t)); HAS("cannot be read"); }
    {   // FIFA 23's shape (reports #3150, #3418, #3446): the answer of the call just before, here to an import
        static const uint32_t w[] = {
            0x94000400,   // bl +0x1000
            0xf945d409};  // ldr x9, [x0, #0xba8]
        fresh(); CHECK(say(w, N(w), 1, 0, sizeof t)); HAS("main+0x1004 uses [x0+2984] with x0=0; x0 is the answer of the call at main+0x1000 to main+0x2000");
        put(BASE + 0x2000, 0xf9400e11d0000010ull); put(BASE + 0x2008, 0xd61f022091006210ull); put(BASE + 0x4018, BASE + 0x9990);   // adrp x16; ldr x17, [x16, #0x18]; add; br x17
        CHECK(say(w, N(w), 1, 0, sizeof t)); HAS("to main+0x9990"); }
    {   // a null function pointer
        static const uint32_t w[] = {
            0xf9400668,   // ldr x8, [x19, #8]
            0xd63f0100};  // blr x8
        fresh(); x[19] = 0x5000; put(0x5008, 0);
        CHECK(say(w, N(w), 1, 1, sizeof t)); HAS("main+0x1004 calls the address in x8 (0); x8 was read at main+0x1000 from [x19+8] = 0x5008, which holds 0 now");
        CHECK(!say(w, N(w), 0, 1, sizeof t) && !t[0]); }      // no call there
    {   static const uint32_t w[] = {
            0x9a8a0128,   // csel x8, x9, x10, eq
            0xf8617900,   // ldr x0, [x8, x1, lsl #3]
            0xa9412be8,   // ldp x8, x10, [sp, #16]
            0xb9400540,   // ldr w0, [x10, #4]
            0xc8dffe68,   // ldar x8, [x19]
            0x91006108,   // add x8, x8, #0x18
            0xf900011f,   // str xzr, [x8]
            0xf8408668,   // ldr x8, [x19], #8
            0x3dc00500,   // ldr q0, [x8, #16]
            0xd65f03c0,   // ret
            0xf8bfc268,   // ldapr x8, [x19]
            0xf9400100};  // ldr x0, [x8]
        fresh(); x[19] = 0x5000; put(0x5000, 0); put(0x4018, 0);
        CHECK(say(w, N(w), 1, 0, sizeof t)); HAS("uses [x8+0 + index x1] with x8=0; x8 was computed at main+0x1000"); NOT("read at");
        CHECK(say(w, N(w), 3, 0, sizeof t)); HAS("x10 was read at main+0x1008 from [sp+24] = 0x4018, which holds 0 now");
        x[8] = 0x18; CHECK(say(w, N(w), 6, 0, sizeof t)); HAS("with x8=0x18; x8 = x8+24; x8 was read at main+0x1010 from [x19+0] = 0x5000, which holds 0 now");
        x[8] = 0; CHECK(say(w, N(w), 8, 0, sizeof t)); HAS("uses [x8+16]"); HAS("read at main+0x101c from [x19+0]; x19: not set"); NOT("0x5000");   // that load moved x19: where it pointed is not known
        CHECK(say(w, N(w), 11, 0, sizeof t)); HAS("x8 was read at main+0x1028 from [x19+0] = 0x5000, which holds 0 now; x19: not set in the 1 instructions before");   // the RET ends another function
        CHECK(!say(w, N(w), 0, 0, sizeof t) && !say(w, N(w), 40, 0, sizeof t) && !say(w, N(w), -400, 0, sizeof t));
        CHECK(say(w, N(w), 11, 0, 20) && strlen(t) == 19 && t[20] == '#'); }   // never past the buffer
    {   // an item of a list that is null: the address is small and not 0, and the line goes on to the list (LOLLIPOP CHAINSAW RePOP)
        static const uint32_t w[] = {
            0xf9401a6a,   // ldr x10, [x19, #0x30]
            0x52800b0c,   // mov w12, #0x58
            0x9bac296a,   // umaddl x10, w11, w12, x10
            0xb9409d49,   // ldr w9, [x10, #0x9c]
            0x8b0b1148,   // add x8, x10, x11, lsl #4
            0xf9400108,   // ldr x8, [x8]
            0x8b0b0148,   // add x8, x10, x11
            0xf9400108,   // ldr x8, [x8]
            0x9b0c7d6a,   // mul x10, x11, x12
            0xb9409d49};  // ldr w9, [x10, #0x9c]
        fresh(); x[19] = 0x5000; x[10] = 0x108; x[11] = 3; x[12] = 0x58; put(0x5030, 0);
        CHECK(say(w, N(w), 3, 0, sizeof t)); HAS("main+0x100c uses [x10+156] with x10=0x108; x10 = x10 + item x11 (3) of 88 bytes at main+0x1008; x10 was read at main+0x1000 from [x19+48] = 0x5030, which holds 0 now"); NOT("computed");
        x[8] = 0x30; CHECK(say(w, N(w), 5, 0, sizeof t)); HAS("x8 = x10 + item x11 (3) of 16 bytes at main+0x1010; x10 = x10 + item x11 (3) of 88 bytes at main+0x1008; x10 was read at");
        CHECK(say(w, N(w), 7, 0, sizeof t)); HAS("; x8 was computed at main+0x1018"); NOT("item");    // which of the two is the list is not known
        CHECK(say(w, N(w), 9, 0, sizeof t)); HAS("; x10 was computed at main+0x1020"); NOT("item"); }   // no list in it
    srand(1);   // any words at all: it ends, inside its buffer
    for (int i = 0; i < 20000; i++) {
        static uint32_t w[2 * NF_SIDE + 1];
        for (int k = 0; k < N(w); k++) { w[k] = (uint32_t)rand() << 17 ^ (uint32_t)rand() << 8 ^ (uint32_t)rand(); if (rand() % 6 == 0) w[k] = 0x54000000u | (uint32_t)(rand() % 60 - 30 & 0x7ffff) << 5; if (rand() % 6 == 0) w[k] = 0xf9400000u | (uint32_t)(rand() & 0x3ff); }
        for (int k = 0; k < 31; k++) x[k] = (uint64_t)rand() << 20;
        w[NF_SIDE] = 0xf9400000u | (uint32_t)(rand() & 0x3ff); size_t room = 1 + (size_t)(rand() % 500);
        say(w, N(w), NF_SIDE, 0, room); CHECK(strlen(t) < room && t[room] == '#');
    }
    printf("t_null_from: ok\n"); return 0;
}
