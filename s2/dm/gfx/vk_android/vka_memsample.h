// 3DECKER-NX: the phone's memory as the texture cache's limit reads it (vka_tex.c img_limit_update), read by a thread of its own. The files (/proc/meminfo, /proc/pressure/memory) and the
// driver's memory budget were read under the texture lock every 60 frames (15 under pressure), and a read that takes milliseconds held the replay and the game's thread for all of them.
// The caller asks (vkms_ask, never waits), goes on with the limit it has, and takes the answer at its next look. No lock of the caller's is taken here, and the reader takes none of them.
// All calls under one lock of the caller's (g_tmu); free of Vulkan: dm/tools/tests/test_mem_sample.py. The same file in the three engines
#ifndef VKA_MEMSAMPLE_H
#define VKA_MEMSAMPLE_H
#include <pthread.h>
#include <semaphore.h>
#include <stdatomic.h>
#include <stdint.h>

enum { VKMS_RAM = 1, VKMS_PSI = 2, VKMS_BUDGET = 4, VKMS_STATUS = 8, VKMS_KGSL = 16 };   // what to read
enum { VKMS_LEAD = 2 };   // asked this many frames before the update is due: a pressure that rises right after one reading is still acted on no later than when each update read for itself
typedef struct {
    int want; uint64_t frame, imgs, fb;                 // the caller's, at the asking: what to read, the frame, the images' and the file-backed pools' bytes that go with MemAvailable
    uint64_t mem_total, mem_avail; double psi;          // 0 / -1 = not known
    uint64_t heap_budget, heap_usage, local_usage;      // VK_EXT_memory_budget: the image heap's, and the use of all device-local heaps
    uint64_t anon, swap, kgsl; int status_ok, kgsl_ok;  // the process's own (RAM saver)
} vkms_sample;
enum { VKMS_IDLE, VKMS_ASKED, VKMS_READY };
typedef struct { _Atomic int st; int up; sem_t sem; void (*read)(vkms_sample *); vkms_sample s; } vkms;   // up: 0 not tried, 1 the thread runs, -1 it could not start

static void *vkms_main(void *arg) {
    vkms *m = arg;
#ifdef VKMS_THREAD_INIT
    VKMS_THREAD_INIT();
#endif
    for (;;) {
        while (sem_wait(&m->sem)) { }   // (interrupted by a signal)
        if (atomic_load_explicit(&m->st, memory_order_acquire) != VKMS_ASKED) continue;
        m->read(&m->s);
        atomic_store_explicit(&m->st, VKMS_READY, memory_order_release);
    }
    return NULL;
}
static int vkms_start(vkms *m, void (*read)(vkms_sample *)) {   // 1 = there is a reader; 0 = the caller reads for itself
    if (m->up) return m->up > 0;
    pthread_t th; m->read = read;
    if (sem_init(&m->sem, 0, 0)) { m->up = -1; return 0; }
    m->up = pthread_create(&th, NULL, vkms_main, m) ? -1 : 1;
    if (m->up > 0) pthread_detach(th);
    return m->up > 0;
}
static int vkms_state(vkms *m) { return atomic_load_explicit(&m->st, memory_order_acquire); }
static void vkms_ask(vkms *m, const vkms_sample *q) {   // (idle only)
    m->s = *q; atomic_store_explicit(&m->st, VKMS_ASKED, memory_order_release); sem_post(&m->sem);
}
static int vkms_take(vkms *m, vkms_sample *out) {   // 1 = the answer, once
    if (vkms_state(m) != VKMS_READY) return 0;
    if (out) *out = m->s;
    atomic_store_explicit(&m->st, VKMS_IDLE, memory_order_relaxed);
    return 1;
}
// One look of an update that needs want: 1 = the answer is in *out; 0 = asked and not there yet; -1 = nothing asked (an answer to another question is dropped): ask when it is time
static int vkms_look(vkms *m, int want, vkms_sample *out) {
    int st = vkms_state(m);
    if (st == VKMS_ASKED) return 0;
    return st == VKMS_READY && vkms_take(m, out) && (out->want & want) == want ? 1 : -1;
}
#endif
