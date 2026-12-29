// The replay's time by kind of record (dm/gfx/vk_android/vka_rectime.h): which records are timed, the "pace cost" text, the [longframe] line's remark and its size
#include <stdlib.h>
#include <time.h>
#include "../../gfx/nvn/nvn_obj.h"
#include "../../gfx/vk_android/vka_rectime.h"

static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)
#define MS 1000000ull
static uint64_t now_ns(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (uint64_t)t.tv_sec * 1000000000ull + (uint64_t)t.tv_nsec; }

int main(void) {
    // Draws, state and inline updates come thousands a frame: never timed
    const int no[] = {OP_DRAW, OP_DRAW_IDX, OP_DRAW_TEX, OP_UPDATE_UB, OP_SCISSOR, OP_CALL, OP_JUMP, OP_END, OP_COPY_STRIDE, OP_BLEND_COLOR};
    for (size_t i = 0; i < sizeof no / sizeof *no; i++) CHECK(rct_class((unsigned)no[i]) == -1, "op %d is timed", no[i]);
    CHECK(rct_class(OP_COPY_B2T) == RCT_B2T && rct_class(OP_DISPATCH) == RCT_DISP && rct_class(OP_CLEAR_BUF) == RCT_BUF && rct_class(OP_BARRIER) == RCT_BAR, "the kinds");

    static vka_rct w; vka_rct_sum was, a; char b[420], hd[280];
    rct_read(&w, &was);
    for (int i = 0; i < 17; i++) { rct_add(&w, RCT_B2T, 14 * MS); rct_add(&w, RCT_WAIT, 13 * MS); rct_add(&w, RCT_DISP, MS / 5); rct_add(&w, RCT_BAR, MS / 100); }
    rct_read(&w, &a);
    rct_text(b, sizeof b, &a, &was, 1, 2, 1.0);
    CHECK(!strcmp(b, "buffer to texture copies 238.0 ms (17), dispatches 3.4 ms (17); of the recording, waits for the GPU's results 221.0 ms (17)"), "%s", b);
    CHECK(rct_top_ms(&a, &was) > 241.5 && rct_top_ms(&a, &was) < 241.6, "what runs inside a record is not added twice: %f", rct_top_ms(&a, &was));
    rct_text(b, sizeof b, &a, &was, 2, RCT_TOP, 0.05);
    CHECK(!strcmp(b, "buffer to texture copies 119.0 ms (8.5), dispatches 1.7 ms (8.5), barriers and target changes 0.1 ms (8.5); of the recording, waits for the GPU's results 110.5 ms (8.5)"), "%s", b);

    // Into the line's first remark: after what is there, or alone; a normal frame says nothing
    strcpy(hd, " (game waited for the replay worker 240.0)"); rct_head(hd, sizeof hd, &a, &was);
    CHECK(!strcmp(hd, " (game waited for the replay worker 240.0; replay: buffer to texture copies 238.0 ms (17), dispatches 3.4 ms (17); of the recording, waits for the GPU's results 221.0 ms (17))"), "%s", hd);
    hd[0] = 0; rct_head(hd, sizeof hd, &a, &was); CHECK(!strncmp(hd, " (replay: buffer to texture copies 238.0", 40) && hd[strlen(hd) - 1] == ')', "%s", hd);
    vka_rct_sum c = a; c.ns[RCT_CLEAR] += MS / 2; c.n[RCT_CLEAR]++;
    hd[0] = 0; rct_head(hd, sizeof hd, &c, &a); CHECK(!hd[0], "under a millisecond is not said: %s", hd);
    rct_text(b, sizeof b, &a, &a, 1, RCT_TOP, 0.05); CHECK(!b[0], "nothing between equal readings: %s", b);
    rct_text(b, sizeof b, &a, &was, 0, RCT_TOP, 0.05); CHECK(!b[0], "no frames, no text");

    // No room: whole names only, always ended, and a full remark is left as it is
    vka_rct_sum big, zero = {0}; memset(&big, 0x0f, sizeof big);
    for (size_t n = 1; n < sizeof b; n++) { memset(b, 'x', sizeof b); rct_text(b, n, &big, &zero, 1, RCT_TOP, 0.05); CHECK(strnlen(b, n) < n && b[n] == 'x', "size %zu", n); }
    for (size_t k = 0; k < sizeof hd - 1; k++) {
        memset(hd, 'y', k); hd[k] = 0; if (k) hd[k - 1] = ')';
        rct_head(hd, sizeof hd, &a, &was); size_t l = strnlen(hd, sizeof hd); CHECK(l < sizeof hd && (!l || hd[l - 1] == ')'), "remark of %zu", k);
    }

    // What a normal frame pays: 300 timed records (told, not checked: the machine's clock decides it)
    uint64_t t0 = now_ns(); for (int i = 0; i < 300000; i++) { uint64_t t = now_ns(); rct_add(&w, RCT_BAR, now_ns() - t); }
    printf("t_rectime: 300 timed records cost %.1f us\n", (now_ns() - t0) / 1e6);
    if (fails) { printf("t_rectime: %d failed\n", fails); return 1; }
    printf("t_rectime: ok\n"); return 0;
}
