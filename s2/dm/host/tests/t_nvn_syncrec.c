// A sync fenced in a command list (s2/dm/gfx/nvn/nvn_syncrec.h; hle_nvn.c nvnCommandBufferFenceSync and nvnSyncWait, vka_worker.c fence_syncs, vka_exec.c OP_FENCE_SYNC): not done
// before its list is submitted, whatever it held before, and not given an old fence back by a replay that comes late
#include <pthread.h>
#include <stdio.h>
#include "../../gfx/nvn/nvn_obj.h"
#include "../../gfx/nvn/nvn_syncrec.h"

static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

// One thread records and submits fences 1, 2, ... on one sync; the other never sees it submitted with a fence older than the last one it saw
static sync_t g_s; static int g_stop, g_back;
static void *poller(void *a) {
    (void)a; uint64_t last = 0;
    while (!__atomic_load_n(&g_stop, __ATOMIC_ACQUIRE)) {
        if (__atomic_load_n(&g_s.fenced, __ATOMIC_ACQUIRE) != 1) continue;
        uint64_t f = __atomic_load_n(&g_s.fence, __ATOMIC_RELAXED);
        if (f < last || !f) g_back = 1;
        last = f;
    }
    return NULL;
}

int main(void) {
    sync_t s = {0};   // as nvnSyncInitialize leaves it
    CHECK(!nvn_sync_unsubmitted(&s), "a sync never fenced reads as recorded");
    nvn_sync_record(&s);
    CHECK(nvn_sync_unsubmitted(&s) && !s.fence, "recorded, not submitted: a wait must not be answered as done");
    nvn_sync_submitted(&s, 7);
    CHECK(!nvn_sync_unsubmitted(&s) && s.fenced == 1 && s.fence == 7, "the submit did not give its fence");
    nvn_sync_record(&s);   // the next frame, the same sync without a new Initialize
    CHECK(nvn_sync_unsubmitted(&s), "recorded again: the last frame's fence still answers for it");
    CHECK(s.fence == 7, "the last fence is lost: a GPU wait before the new fence in the list has nothing to wait for");
    nvn_sync_replayed(&s, 7, 7);   // the worker replays the first submission only now
    CHECK(nvn_sync_unsubmitted(&s), "a late replay gave the sync its old fence");
    nvn_sync_submitted(&s, 9);
    nvn_sync_replayed(&s, 7, 7);
    CHECK(s.fence == 9, "a late replay put fence %llu over 9", (unsigned long long)s.fence);
    nvn_sync_record(&s);
    nvn_sync_replayed(&s, 0, 12);   // inline: no fence before the replay
    CHECK(s.fenced == 1 && s.fence == 12, "an inline replay did not fence the sync");

    pthread_t t; pthread_create(&t, NULL, poller, NULL);
    for (uint64_t f = 1; f < 200000; f++) { nvn_sync_record(&g_s); nvn_sync_submitted(&g_s, f); }
    __atomic_store_n(&g_stop, 1, __ATOMIC_RELEASE); pthread_join(t, NULL);
    CHECK(!g_back, "a poll saw a submitted sync with an older fence");
    if (!fails) printf("t_nvn_syncrec: ok\n");
    return fails != 0;
}
