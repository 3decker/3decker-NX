// 3DECKER-NX: work too slow for the frame's thread (sysfs reads of clocks, thermal and battery calls) on a thread of its own, made at the first post and kept for the
// game's life. One record waits: the poster only copies it, and while the thread is busy a later record replaces the waiting one, so nothing queues up behind frames.
// From BananaNative e8acfecc and 02ed79f1 (MIT), written as a header of its own.
#pragma once
#include <pthread.h>
#include <stddef.h>
#include <string.h>

typedef struct {
    pthread_mutex_t mu; pthread_cond_t cv;
    void (*work)(const void *job);
    void *waiting, *running;   // size bytes each
    size_t size;
    int up, full;
} off_frame;
#define OFF_FRAME_INIT(fn, a, b) {PTHREAD_MUTEX_INITIALIZER, PTHREAD_COND_INITIALIZER, fn, &(a), &(b), sizeof(a), 0, 0}

static void *off_frame_main(void *p) {
    off_frame *o = p;
    for (;;) {
        pthread_mutex_lock(&o->mu);
        while (!o->full) pthread_cond_wait(&o->cv, &o->mu);
        memcpy(o->running, o->waiting, o->size); o->full = 0;
        pthread_mutex_unlock(&o->mu);
        o->work(o->running);
    }
    return NULL;
}
// 0: no thread could be made, and the caller does the work itself
static int off_frame_post(off_frame *o, const void *job) {
    pthread_mutex_lock(&o->mu);
    if (!o->up) { pthread_t t; if (!pthread_create(&t, NULL, off_frame_main, o)) { pthread_detach(t); o->up = 1; } }
    int up = o->up;
    if (up) { memcpy(o->waiting, job, o->size); o->full = 1; pthread_cond_signal(&o->cv); }
    pthread_mutex_unlock(&o->mu);
    return up;
}
