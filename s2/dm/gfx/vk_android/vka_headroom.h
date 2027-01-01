// 3DECKER-NX: what Android 16 says is left of the CPU and of the GPU (ASystemHealth_getCpuHeadroom / getGpuHeadroom, libandroid, API level 36), for the log only: one line after a pace
// line, 0 to 100 %, 0 = no more to give. Each call is a binder call of a millisecond or more, the first one longer, so a thread of its own makes them; asking never waits, and while an
// answer is not there no other is asked. An older Android has no such functions: no thread, no line. Nothing reads the values. dm/host/tests/t_android_headroom.c.
// The same file in the three engines (vka_perf.c pace_tick)
#ifndef VKA_HEADROOM_H
#define VKA_HEADROOM_H
#include <dlfcn.h>
#include <pthread.h>
#include <semaphore.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
typedef int (*vkhr_get)(const void *params, float *out);   // params NULL: the device's own window, of the whole process for the CPU
enum { VKHR_TRIES = 3 };   // errors in a row after which a figure is not asked any more (ENOTSUP on a device without it)
typedef struct { vkhr_get cpu, gpu; int up, cpu_bad, gpu_bad; sem_t sem; _Atomic int busy; uint64_t frame; void (*say)(const char *); } vkhr;   // up: 0 not looked, 1 the thread runs, -1 none

static void vkhr_one(vkhr_get get, int *bad, char *b, size_t n) {
    float v = 0; int r = *bad >= VKHR_TRIES ? -1 : get(NULL, &v);
    if (*bad < VKHR_TRIES) *bad = r ? *bad + 1 : 0;
    if (r) snprintf(b, n, r == -1 ? "not given" : "error %d", r);
    else if (v != v) snprintf(b, n, "not known now");   // (NaN: too little work, or the service has none yet)
    else snprintf(b, n, "%.0f %%", (double)v);
}
static int vkhr_look(vkhr *h) {   // one reading and its line; 0 = neither figure is given any more
    char c[32], g[32], t[160]; vkhr_one(h->cpu, &h->cpu_bad, c, sizeof c); vkhr_one(h->gpu, &h->gpu_bad, g, sizeof g);
    int over = h->cpu_bad >= VKHR_TRIES && h->gpu_bad >= VKHR_TRIES;
    snprintf(t, sizeof t, "headroom up to frame %llu: CPU %s, GPU %s%s", (unsigned long long)h->frame, c, g, over ? "; not asked any more" : "");
    h->say(t); return !over;
}
static void *vkhr_main(void *a) {
    vkhr *h = a; pthread_setname_np(pthread_self(), "vk-headroom");
    for (;;) {
        while (sem_wait(&h->sem)) { }   // (interrupted by a signal)
        if (!vkhr_look(h)) return NULL;   // (busy stays set: nothing is asked again)
        atomic_store_explicit(&h->busy, 0, memory_order_release);
    }
}
static void vkhr_ask(vkhr *h, uint64_t frame, void (*say)(const char *)) {   // one thread calls it (pace_tick); never waits
    if (!h->up) {
        h->up = -1;
        if (!h->cpu || !h->gpu) {   // (a test gives its own)
            void *l = dlopen("libandroid.so", RTLD_NOW); if (!l) return;
            h->cpu = (vkhr_get)dlsym(l, "ASystemHealth_getCpuHeadroom"); h->gpu = (vkhr_get)dlsym(l, "ASystemHealth_getGpuHeadroom");
        }
        pthread_t th; h->say = say;
        if (!h->cpu || !h->gpu || sem_init(&h->sem, 0, 0) || pthread_create(&th, NULL, vkhr_main, h)) return;
        pthread_detach(th); h->up = 1;
    }
    if (h->up < 0 || atomic_load_explicit(&h->busy, memory_order_acquire)) return;
    h->frame = frame; atomic_store_explicit(&h->busy, 1, memory_order_relaxed); sem_post(&h->sem);
}
#endif
