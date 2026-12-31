// Early completion effects of a submission's parts (DM_VK_PART_EFFECTS, vka_exec.c "Part effects"): which effects a part may take with it, the queue between the thread that
// submits the parts and the one that waits for their fences ("vk-parts"), and when a GPU write recorded in a part counts as landed. No Vulkan here: a fence is a pointer
// (dm/host/tests/t_android_parteff.c). From igawa6/peanuts-native pull requests 3758 (murizada1) and 4101 (montotech), GPL-3.0-or-later; 3DECKER-NX: the events held while
// a texture's copy into its storage waits for the submission's end, the release of parts by the completion thread (cleared), and the landed writes
#pragma once
#include <pthread.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>

// The kinds of vka_exec.c's pop this looks at
enum { VKA_PE_EVENT = 1, VKA_PE_COUNTER = 2, VKA_PE_REPORT = 5, VKA_PE_QUERIES = 6, VKA_PE_AFTER = 7 };   // an event; a counter report (a timestamp); a counted samples-passed report; queries given back unread; "the parts up to this number first"
// Which events a part takes: none; those right behind a counted samples-passed report (they say that the report is there); every one
enum { VKA_PE_EV_NONE, VKA_PE_EV_REPORT, VKA_PE_EV_ALL };

// How many effects at the front of the list a part takes. Every effect it does not take ends the run, so the order of the effects stays the game's: a timestamp's time is
// taken from the submission's completion, and an event may stand for a copy that only the submission's end makes (vka_tex_writeback: the caller then asks for VKA_PE_EV_NONE).
// kind: the first record's field, stride: the records' size. 0 = nothing to take
static inline int vka_parteff_take(const int *kind, size_t stride, int n, int ev) {
    int take = 0, any = 0, rep = 0;
    for (; take < n; take++) {
        int k = *(const int *)((const char *)kind + stride * (size_t)take);
        if (k == VKA_PE_REPORT) { rep = 1; any = 1; }
        else if (k == VKA_PE_QUERIES) { rep = 0; any = 1; }
        else if (k == VKA_PE_AFTER) rep = 0;   // an earlier part's marker: this part's own covers it
        else if (k == VKA_PE_EVENT && (ev == VKA_PE_EV_ALL || (ev == VKA_PE_EV_REPORT && rep))) any = 1;
        else break;
    }
    return any ? take : 0;
}
// The timestamp reports at the front of the list, which a part's effects may pass (vka_parteff_take starts behind them). Unreal Engine 3 records one at the start of each
// frame, before its occlusion queries (BioShock Infinite), and it would keep every part from taking them. They stay with the submission, whose completion gives their time. A
// game that takes a later event as the sign that such a timestamp is written reads the one before it. ts, ts_top: the two types that are timestamps; another counter's is not passed
static inline int vka_parteff_skip(const int *kind, const uint32_t *type, size_t stride, int n, uint32_t ts, uint32_t ts_top) {
    int s = 0;
    for (; s < n && *(const int *)((const char *)kind + stride * (size_t)s) == VKA_PE_COUNTER; s++) {
        uint32_t t = *(const uint32_t *)((const char *)type + stride * (size_t)s);
        if (t != ts && t != ts_top) break;
    }
    return s;
}
// The k >= 1 records from s on leave the list of n, one marker comes in their place. Returns the new length
static inline int vka_parteff_splice(void *list, size_t size, int n, int s, int k, const void *marker) {
    char *p = (char *)list + size * (size_t)s;
    memmove(p + size, p + size * (size_t)k, size * (size_t)(n - s - k)); memcpy(p, marker, size);
    return n - k + 1;
}

// Parts in queue order. seq: 1, 2, ...; after: the fence whose effects come before this part's (the last one signalled before its submission)
typedef struct { uint64_t seq, after; void *fence, *ops; int n; } vka_parteff_rec;
enum { VKA_PE_N = 256 };
// taken: replay thread only. gpu: the GPU has done the parts up to this number (their effects may still be running). done: their effects have run. cleared: the completion
// thread waits for the parts up to this number, so it has run the effects of every submission before theirs
typedef struct { vka_parteff_rec r[VKA_PE_N]; uint64_t taken, pushed, gpu, done, cleared; pthread_mutex_t mu; pthread_cond_t cv; } vka_parteff_ring;
#define VKA_PE_RING_INIT {.mu = PTHREAD_MUTEX_INITIALIZER, .cv = PTHREAD_COND_INITIALIZER}

// The replay thread: the next part's number, 0 when VKA_PE_N parts are on their way (the effects then stay with the submission)
static inline uint64_t vka_parteff_number(vka_parteff_ring *q) {
    uint64_t done = __atomic_load_n(&q->done, __ATOMIC_ACQUIRE);
    return q->taken - done < VKA_PE_N ? ++q->taken : 0;
}
// The thread that submits, in the order of the numbers
static inline void vka_parteff_push(vka_parteff_ring *q, vka_parteff_rec e) {
    pthread_mutex_lock(&q->mu);
    q->r[e.seq % VKA_PE_N] = e; q->pushed = e.seq;
    pthread_cond_broadcast(&q->cv); pthread_mutex_unlock(&q->mu);
}
// The parts' thread: sleeps until the next one is there
static inline vka_parteff_rec vka_parteff_next(vka_parteff_ring *q) {
    pthread_mutex_lock(&q->mu);
    while (q->pushed <= q->done) pthread_cond_wait(&q->cv, &q->mu);
    vka_parteff_rec e = q->r[(q->done + 1) % VKA_PE_N];
    pthread_mutex_unlock(&q->mu);
    return e;
}
// The parts' thread, once part e's fence is reached: sleeps until the effects of every submission before it have run, that is until fence e.after is published (done(); whoever
// published it calls vka_parteff_kick) or the completion thread waits for this part (cleared). The second case is a step of the completion thread over several fences (a hang, a lost
// device, DM_VK_DONE_LAST): it publishes them only at the step's end, so without it the two threads would wait for each other for ever
static inline int vka_parteff_ready(const vka_parteff_ring *q, const vka_parteff_rec *e, uint64_t done) { return done >= e->after || q->cleared >= e->seq; }   // (mu held)
static inline void vka_parteff_behind(vka_parteff_ring *q, const vka_parteff_rec *e, uint64_t (*done)(void)) {
    pthread_mutex_lock(&q->mu);
    __atomic_store_n(&q->gpu, e->seq, __ATOMIC_RELEASE);   // (before any of its effects: a game thread that saw one finds the part's writes landed)
    while (!vka_parteff_ready(q, e, done())) pthread_cond_wait(&q->cv, &q->mu);
    pthread_mutex_unlock(&q->mu);
}
static inline void vka_parteff_kick(void *q_) { vka_parteff_ring *q = q_; pthread_mutex_lock(&q->mu); pthread_cond_broadcast(&q->cv); pthread_mutex_unlock(&q->mu); }
static inline void vka_parteff_finish(vka_parteff_ring *q, uint64_t seq) {
    pthread_mutex_lock(&q->mu);
    __atomic_store_n(&q->done, seq, __ATOMIC_RELEASE);
    pthread_cond_broadcast(&q->cv); pthread_mutex_unlock(&q->mu);
}
// The completion thread, before the submission's own effects: those of its parts up to seq have run
static inline void vka_parteff_wait(vka_parteff_ring *q, uint64_t seq) {
    if (__atomic_load_n(&q->done, __ATOMIC_ACQUIRE) >= seq) return;
    pthread_mutex_lock(&q->mu);
    if (q->cleared < seq) { q->cleared = seq; pthread_cond_broadcast(&q->cv); }
    while (q->done < seq) pthread_cond_wait(&q->cv, &q->mu);
    pthread_mutex_unlock(&q->mu);
}

// Whether a GPU write into guest memory has landed (vka_tex.c g_gw): its submission's fence is done, or the GPU had done its part before the submission now recorded began (part,
// 0: in no such part; pdone: the number then). A game that saw an event of that part may have written the memory since: the write must not be applied over the CPU's newer
// bytes. Not the number as it is now: a reader takes the memory first and asks afterwards, and the write could land in between
static inline int vka_parteff_landed(uint64_t fence, uint64_t done, uint64_t part, uint64_t pdone) { return (fence && fence <= done) || (part && part <= pdone); }
