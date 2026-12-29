// The smaller block for a 32-bit game's refused request (dm/host/a32/a32_fit.h), on a made-up allocator with one free piece
#include <stdio.h>
#include "../a32/a32_fit.h"
#define MB (1u << 20)
static uint32_t g_free, g_out; static int g_calls, g_bad;
static uint32_t get(void *u, uint32_t n) { (void)u; g_calls++; if (g_out || n > g_free) return 0; g_out = n; return 0x9E000000u; }
static void put(void *u, uint32_t p) { (void)u; if (!g_out || p != 0x9E000000u) g_bad++; g_out = 0; }
static int g_fail;
static void check(uint32_t free_b, uint32_t want_size, const char *what) {
    g_free = free_b; g_out = 0; g_calls = 0; g_bad = 0; uint32_t size = 0;
    uint32_t p = a32_fit_block(96 * MB, 16 * MB, 8 * MB, 8 * MB, &size, get, put, NULL);
    int ok = !g_bad && size == want_size && (p != 0) == (want_size != 0) && g_out == want_size;
    if (!ok) g_fail++;
    printf("%s %s: %u MB free -> %u MB (%d requests)\n", ok ? "ok" : "FAIL", what, free_b / MB, size / MB, g_calls);
}
int main(void) {
    check(65 * MB, 56 * MB, "the largest that leaves the spare");
    check(64 * MB, 56 * MB, "exactly the block and the spare");
    check(95 * MB, 80 * MB, "just under what was asked");
    check(24 * MB, 16 * MB, "the floor and the spare");
    check(17 * MB, 16 * MB, "the floor alone, without the spare");
    check(1 * MB, 0, "not even the floor");
    check(0, 0, "nothing");
    static const struct { uint32_t mb; int asked, out; const char *what; } k[] = {
        {1306, 0, 1, "too short to start: outside"}, {1306, 1, 1, "too short to start, asked"}, {1545, 0, 1, "just under the least"}, {1546, 0, 0, "the least: as before"},
        {1550, 0, 0, "report 2132's region, not asked: as before"}, {1550, 1, 1, "report 2132's region, asked"}, {1759, 1, 1, "just short"}, {1760, 1, 0, "enough: never"}, {2047, 1, 0, "a full region: never"}};
    for (unsigned i = 0; i < sizeof k / sizeof *k; i++) {
        int got = a32_pool_outside(k[i].mb * MB, 1546 * MB, 1760 * MB, k[i].asked);
        if (got != k[i].out) g_fail++;
        printf("%s %s: %u MB -> %s\n", got == k[i].out ? "ok" : "FAIL", k[i].what, k[i].mb, got ? "outside" : "in the heap");
    }
    static const struct { const char *option, *capture; int asked; const char *what; } a[] = {
        {NULL, NULL, 0, "play, the option off"}, {"1", NULL, 1, "play, the option on"}, {"0", NULL, 0, "play, 0"}, {"", "", 0, "both empty"},
        {NULL, "/x", 2, "a preparation's start by itself"}, {"1", "/x", 1, "a preparation's start with the option on"}, {"0", "/x", 0, "a preparation's start told not to"}};
    for (unsigned i = 0; i < sizeof a / sizeof *a; i++) {
        int got = a32_pool_asked(a[i].option, a[i].capture);
        if (got != a[i].asked) g_fail++;
        printf("%s %s: %d\n", got == a[i].asked ? "ok" : "FAIL", a[i].what, got);
    }
    static const struct { unsigned mb, closes; const char *anyway, *capture; int stop; const char *what; } t[] = {
        {906, 1230, NULL, NULL, 1, "reports 3376, 3377"}, {1230, 1230, NULL, NULL, 1, "report 3841"}, {1232, 1230, NULL, NULL, 0, "above what was seen to close"},
        {1546, 1230, NULL, NULL, 0, "an AYN Thor"}, {2048, 1230, NULL, NULL, 0, "a full region"}, {906, 0, NULL, NULL, 0, "a game not seen to close"},
        {1230, 1230, "1", NULL, 0, "started all the same"}, {1230, 1230, "0", "", 1, "0 and an empty capture"}, {1230, 1230, NULL, "/x", 0, "a preparation's start"}};
    for (unsigned i = 0; i < sizeof t / sizeof *t; i++) {
        int got = a32_too_short(t[i].mb * MB, t[i].closes * MB, t[i].anyway, t[i].capture);
        if (got != t[i].stop) g_fail++;
        printf("%s %s: %u MB -> %s\n", got == t[i].stop ? "ok" : "FAIL", t[i].what, t[i].mb, got ? "not started" : "started");
    }
    return g_fail != 0;
}
