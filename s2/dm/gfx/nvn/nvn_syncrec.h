// A sync's state across nvnCommandBufferFenceSync (from nxnative 94043e4b3, MIT). The fence is recorded now and gets its value when the list is submitted; between the two the sync
// kept what it held before (nothing, or an older fence), so nvnSyncWait answered "signaled" and a game that asks before it submits reused buffers the GPU was still reading (upstream:
// CryEngine's buffer ring, Kingdom Come: Deliverance). The older fence stays in the object: a GPU wait recorded before the new fence in the same list is on it. Included after
// nvn_obj.h; tested by s2/dm/host/tests/t_nvn_syncrec.c
#pragma once
enum { NVN_SYNC_RECORDED = 6 };   // sync_t.fenced: recorded in a command list that was not submitted yet
static inline void nvn_sync_record(sync_t *s) { __atomic_store_n(&s->fenced, NVN_SYNC_RECORDED, __ATOMIC_RELEASE); }
static inline void nvn_sync_submitted(sync_t *s, uint64_t fence) {   // the fence before the state: another thread may be polling
    __atomic_store_n(&s->fence, fence, __ATOMIC_RELAXED);
    __atomic_store_n(&s->fenced, 1, __ATOMIC_RELEASE);
}
static inline int nvn_sync_unsubmitted(const sync_t *s) { return __atomic_load_n(&s->fenced, __ATOMIC_ACQUIRE) == NVN_SYNC_RECORDED; }
// The replay reaches the fence's record. When its submission was given its fence beforehand (reserved != 0: the worker), the sync has it since the submit, and the game may have
// recorded, fenced or freed it again since: it is not touched. Replayed inline (reserved 0), this is where it gets it
static inline void nvn_sync_replayed(sync_t *s, uint64_t reserved, uint64_t fence) { if (!reserved) nvn_sync_submitted(s, fence); }
