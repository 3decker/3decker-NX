// 3DECKER-NX: a sparse bind batch in pieces (vka_sparsesplit.h, vka_sparse.c vks_queue_locked): the pieces against a model of the queue. Every bind goes once and in order, a
// piece runs only after the one before it, a failed piece leaves exactly the binds not on the queue, and what is submitted later waits for all that went
#include "../../gfx/vk_android/vka_sparsesplit.h"
#include <stdio.h>
#include <stdlib.h>
static int fails;
#define CHECK(c) do { if (!(c)) { fails++; if (fails < 20) printf("FAILED line %d: %s\n", __LINE__, #c); } } while (0)
enum { MAXN = 3000 };
static uint32_t arr[VKSS_KINDS][MAXN], cnt[VKSS_KINDS];   // pending binds, numbered
static uint32_t ran[VKSS_KINDS][MAXN * 2], nran[VKSS_KINDS];   // as the queue got them
static uint64_t sig, sval;   // g_sig, g_sval

// One vks_queue_locked with the piece `bad` failing (-1: none). Returns the pieces that went
static int flush(uint32_t max, int bad) {
    const uint32_t total[VKSS_KINDS] = {cnt[0], cnt[1], cnt[2]}; uint32_t done = 0, k; int np = 0; vkss_piece p;
    if (!total[0] && !total[1] && !total[2]) return 0;
    uint64_t signalled = ++sig;   // the empty submission before
    while ((k = vkss_next(total, done, max, &p))) {
        CHECK(!max || k <= max); CHECK(k == p.n[0] + p.n[1] + p.n[2]);
        for (int a = 0; a < VKSS_KINDS; a++) CHECK(p.at[a] + p.n[a] <= total[a]);
        if (np == bad) break;
        uint64_t from = sig, n = from + 1;
        CHECK(from == signalled); signalled = n;   // it waits for the value of the piece before (or of the empty submission), and signals a larger one
        for (int a = 0; a < VKSS_KINDS; a++) for (uint32_t i = 0; i < p.n[a]; i++) ran[a][nran[a]++] = arr[a][p.at[a] + i];
        sig = sval = n; done += k; np++;
    }
    if (done) {
        if (vkss_next(total, done, 0, &p)) for (int a = 0; a < VKSS_KINDS; a++) vkss_drop(arr[a], &cnt[a], p.at[a], sizeof arr[a][0]);
        else cnt[0] = cnt[1] = cnt[2] = 0;
        CHECK(sval == signalled);   // later submissions wait for the last piece that went
    }
    return np;
}
static void fill(uint32_t a, uint32_t b, uint32_t c) {
    cnt[0] = a; cnt[1] = b; cnt[2] = c; for (int k = 0; k < VKSS_KINDS; k++) { nran[k] = 0; for (uint32_t i = 0; i < cnt[k]; i++) arr[k][i] = i; }
}
static void whole(uint32_t a, uint32_t b, uint32_t c) {   // each bind once, in order, none left
    const uint32_t t[VKSS_KINDS] = {a, b, c};
    for (int k = 0; k < VKSS_KINDS; k++) { CHECK(cnt[k] == 0); CHECK(nran[k] == t[k]); for (uint32_t i = 0; i < nran[k]; i++) CHECK(ran[k][i] == i); }
}
int main(void) {
    fill(0, 0, 1024); CHECK(flush(128, -1) == 8); whole(0, 0, 1024);   // the batch that lost the device
    fill(0, 0, 1024); CHECK(flush(0, -1) == 1); whole(0, 0, 1024);     // DM_VK_SPARSE_SPLIT=0: as before
    fill(0, 0, 128); CHECK(flush(128, -1) == 1); whole(0, 0, 128);
    fill(0, 0, 129); CHECK(flush(128, -1) == 2); whole(0, 0, 129);
    fill(0, 0, 0); CHECK(flush(128, -1) == 0);
    fill(5, 200, 300); CHECK(flush(128, -1) == 4); whole(5, 200, 300);
    fill(3, 2, 1); CHECK(flush(1, -1) == 6); whole(3, 2, 1);
    fill(0, 0, 1024); CHECK(flush(128, 0) == 0); CHECK(cnt[2] == 1024 && nran[2] == 0);   // the first fails: all kept
    srand(1);
    for (int r = 0; r < 3000; r++) {   // any piece fails, then the rest goes with the next submission
        uint32_t a = (uint32_t)rand() % 60, b = (uint32_t)rand() % 60, c = (uint32_t)rand() % 700, max = (uint32_t)rand() % 5 ? 1 + (uint32_t)rand() % 150 : 0; int bad = rand() % 6;
        fill(a, b, c); uint64_t before = sig; flush(max, bad); CHECK(cnt[0] + cnt[1] + cnt[2] + nran[0] + nran[1] + nran[2] == a + b + c);
        flush(max, -1); whole(a, b, c); CHECK(sig >= before && sval <= sig);
    }
    printf(fails ? "t_android_sparsesplit: %d FAILED\n" : "t_android_sparsesplit: ok\n", fails);
    return fails != 0;
}
