// The [longframe] line (dm/gfx/nvn/nvn_longframe.h) and its first remark (dm/gfx/vk_android/vka_lfwait.h): a present that blocks is in its own frame's line, with what it
// waited for and the replay's texture prepare, also when the prepare still runs as the present returns; what a stall needs is within the 500 characters a report keeps; a
// total read while the writer runs never counts a part twice, and none is lost. dm/tools/tests/test_longframes.py reads the same line (LINE)
#include <pthread.h>
#include <stdatomic.h>
#include <stdlib.h>
static void (*at_store)(void);   // called after each store of vka_lfwait.h's writer: there the system may take its thread off the core
#undef atomic_store_explicit
#define atomic_store_explicit(p, v, order) do { __c11_atomic_store(p, v, order); if (at_store) at_store(); } while (0)
#include "../../gfx/nvn/nvn_longframe.h"
#include "../../gfx/vk_android/vka_lfwait.h"

static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)
#define MS 1000000ull
static const char LINE[] = "frame 33303 (1598.27 s) whole frame 373.7 ms, submit+present 357.7 ms (game waited for the texture lock 357.5; texture prepare 360.0 ms, changed textures 350.0, 12 read again; "
                           "new images 3, 8.0 ms), GPU 6.0 ms (busy; span 6.0 ms, 0.0 waiting for the recording); new pipelines 0 + shader libraries 0, 0.0 ms in all; texture uploads 3 first + 12 re-uploads, "
                           "96.0 MB / 341.0 ms; busiest threads over 610 ms: 'vk-replay' 402, 'vk-upload' 30, '12 Main' 21; draws with a hybrid pipeline 0; waits: GPU fences 0.0";

static vka_lfw W; static _Atomic int stop;
static _Atomic uint64_t tick = 1;
static uint64_t clk(void) { return atomic_fetch_add(&tick, 1); }   // the writer's clock, never the same twice; the reader only looks at it
static uint64_t wrote[LFW_N], over, lost, reads;
static void *writer(void *a) {
    for (int i = 0, n = a ? *(int *)a : 200000; i < n; i++) {
        uint64_t t = clk();
        for (int p = 0; p < LFW_N; p++) { lfw_part(&W, p, t); uint64_t e = atomic_fetch_add(&tick, 1000) + 999; wrote[p] += e - t; t = e; }
        lfw_part(&W, -1, t);
    }
    atomic_store(&stop, 1); return NULL;
}

// One reading of W. It is held against the clock after it: against the clock before it, one in some 100,000 "failed" with nothing wrong (the reader was off its core in between and
// parts ended). From below against the clock before it: a part is 1000, the seven follow each other, and only one tick between two prepares belongs to none
static void reading(void) {
    uint64_t now = atomic_load(&tick), sum = 0; vka_lfw_sum s; lfw_read(&W, now, &s);
    for (int i = 0; i < LFW_N; i++) sum += s.ns[i];
    over += sum > atomic_load(&tick); lost += sum + now / (1000 * LFW_N + 1) + 2 < now; reads++;
}
static void readings(const char *who) {
    CHECK(reads > 0 && !lost, "%s: %llu of %llu readings lacked a part", who, (unsigned long long)lost, (unsigned long long)reads);
    CHECK(!over, "%s: %llu of %llu readings held more time than had passed (a part counted twice)", who, (unsigned long long)over, (unsigned long long)reads);
    over = lost = reads = 0;
}

int main(void) {
    // Three frames 16 ms apart; the present of the second one blocks for 358 ms. The numbers are read as each present ends
    uint64_t last = 0, t = 1000 * MS; vka_lfw w = {0}; vka_lfw_tot was = {0}, a = {0}; char hd[280];
    CHECK(nvn_lf_span(&last, t) == -1, "the first reading has no length");
    lfw_read(&w, t, &was.prep);
    t += 16 * MS;
    lfw_part(&w, LFW_START, t); lfw_part(&w, LFW_CHANGED, t + 2 * MS); for (int i = 0; i < 12; i++) lfw_count(&w);
    lfw_part(&w, LFW_TABLES, t + 352 * MS);   // the lock goes while an image is made: the present returns, the prepare goes on
    a.lock = 357500000; a.nimg = 3; a.img_ns = 8 * MS;
    uint64_t end = t + 357700000; lfw_read(&w, end, &a.prep);
    double fr = nvn_lf_span(&last, end);
    CHECK(fr > 373.6 && fr < 373.8, "the frame whose present blocked is the long one: %.1f", fr);
    CHECK(a.prep.ns[LFW_TABLES] == 5700000 && a.prep.ns[LFW_CHANGED] == 350 * MS, "the running part's time so far is in");
    lfw_head(hd, sizeof hd, &a, &was);
    CHECK(strstr(hd, "game waited for the texture lock 357.5; texture prepare 357.7 ms, changed textures 350.0, 12 read again; new images 3, 8.0 ms"), "%s", hd);
    lfw_part(&w, -1, t + 360 * MS);
    vka_lfw_tot b = a; lfw_read(&w, end + 16 * MS, &b.prep);
    fr = nvn_lf_span(&last, end + 16 * MS); lfw_head(hd, sizeof hd, &b, &a);
    CHECK(fr > 15.9 && fr < 16.1, "the frame after it is a short one: %.1f", fr);
    CHECK(!strcmp(hd, " (texture prepare 2.3 ms, tables and first uses 2.3, 0 read again)"), "the rest of the prepare, once: %s", hd);
    lfw_head(hd, sizeof hd, &b, &b); CHECK(!hd[0], "nothing waited for, nothing said: %s", hd);

    // A part inside another: the memory check of every 60 frames under its own name, the rest still the part it interrupts; nothing outside a prepare
    static vka_lfw w2; vka_lfw_tot b0 = {0}, c = {0}; uint64_t u = end + 20 * MS; CHECK(lfw_sub(&w2, LFW_LIMIT, u) == -1, "no prepare runs"); lfw_back(&w2, -1, u + MS); lfw_read(&w2, u + 2 * MS, &c.prep);
    lfw_head(hd, sizeof hd, &c, &b0); CHECK(!hd[0], "a part outside a prepare counts nothing: %s", hd);
    lfw_part(&w2, LFW_START, u); int in = lfw_sub(&w2, LFW_DEAD, u + MS / 2); lfw_sub(&w2, LFW_LIMIT, u + MS); lfw_back(&w2, in, u + 5 * MS); lfw_part(&w2, -1, u + 6 * MS);
    lfw_read(&w2, u + 6 * MS, &c.prep); lfw_head(hd, sizeof hd, &c, &b0);
    CHECK(!strcmp(hd, " (texture prepare 6.0 ms, the memory check 4.0, 0 read again)"), "the inner part: %s", hd);

    // The line, and where a report cuts it
    nvn_lf_rec r = {.f = 33303, .fr = 373.7, .nv = 357.7, .t_s = 1598.27, .up = 3, .rup = 12, .up_mb = 96, .up_ms = 341};
    lfw_read(&w, end + 16 * MS, &a.prep); lfw_head(r.hd, sizeof r.hd, &a, &was); strcpy(r.ex, "; waits: GPU fences 0.0");
    char l[2100], cut[501]; nvn_lf_line(l, sizeof l, &r, 6.0, " (busy; span 6.0 ms, 0.0 waiting for the recording)", "; busiest threads over 610 ms: 'vk-replay' 402, 'vk-upload' 30, '12 Main' 21");
    CHECK(!strcmp(l, LINE), "the line changed:\n%s\n%s", l, LINE);
    snprintf(cut, sizeof cut, "[dm] [longframe] %s", l);
    CHECK(strstr(cut, "the texture lock 357.5") && strstr(cut, "changed textures 350.0") && strstr(cut, "96.0 MB / 341.0 ms") && strstr(cut, "'vk-replay' 402"), "a report cuts what the stall needs: %s", cut);
    // Every remark at its largest: the text ends inside its buffer
    vka_lfw_tot big = {0}; memset(&big, 0x0f, sizeof big); vka_lfw_tot zero = {0}; lfw_head(r.hd, sizeof r.hd, &big, &zero);
    CHECK(strlen(r.hd) < sizeof r.hd, "head too long");

    // The reader's thread off its core between its clock and the totals, while a part ends and the next begins: the totals are ahead of its clock, by time that did pass
    static vka_lfw w3; vka_lfw_sum s3; lfw_part(&w3, LFW_START, 100); lfw_part(&w3, LFW_WRITES, 170); lfw_read(&w3, 150, &s3);
    CHECK(s3.ns[LFW_START] == 70 && !s3.ns[LFW_WRITES], "a clock older than the running part: %llu + %llu", (unsigned long long)s3.ns[LFW_START], (unsigned long long)s3.ns[LFW_WRITES]);

    // The writer stopped after each of its stores in turn: the reader neither waits for it nor reads half of them
    int few = 3; at_store = reading; writer(&few); at_store = NULL;
    readings("the writer stopped"); atomic_store(&stop, 0);

    // And a reader beside it
    pthread_t th; pthread_create(&th, NULL, writer, NULL);
    while (!atomic_load(&stop)) reading();
    pthread_join(th, NULL);
    readings("both running");
    vka_lfw_sum s; lfw_read(&W, clk(), &s);
    for (int i = 0; i < LFW_N; i++) CHECK(s.ns[i] == wrote[i], "part %d: %llu read, %llu written", i, (unsigned long long)s.ns[i], (unsigned long long)wrote[i]);

    if (fails) { printf("t_longframe: %d failed\n", fails); return 1; }
    printf("t_longframe: ok\n"); return 0;
}
