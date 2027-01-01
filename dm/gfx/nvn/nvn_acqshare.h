// 3DECKER-NX: DM_NVN_ACQ_SHARE. A second thread asks for the window's next texture while the first still waits for its own inside nvnWindowAcquireTexture (the host's vsync wait).
// Two threads of a game begin the same frame then: both saw that none was begun. TMNT: Shredder's Revenge (MonoGame) does so as it loads its opening movie: the loading thread binds
// its target, finds no frame begun and waits a whole acquire of its own; the main thread's frame goes on meanwhile and clears the bindings, and the loading thread reads a null target.
// Shared, the second call gets the texture the first is waiting for, at once, and takes no turn of the swap chain: the second thread goes on before the first does.
// Pure part, tested by dm/host/tests/t_nvn_acqshare.c
#pragma once
#include <pthread.h>

typedef struct { pthread_mutex_t mu; const void *win; pthread_t who; int idx; unsigned hits; } nvn_acqshare;
#define NVN_ACQSHARE_INIT {.mu = PTHREAD_MUTEX_INITIALIZER}

// The index another thread is waiting for on this window, or -1: this call waits itself
static inline int nvn_acqshare_take(nvn_acqshare *a, const void *win) {
    pthread_mutex_lock(&a->mu);
    int i = a->win == win && !pthread_equal(a->who, pthread_self()) ? a->idx : -1;
    if (i >= 0) a->hits++;
    pthread_mutex_unlock(&a->mu); return i;
}
// This thread waits for idx from here; another window's wait in progress keeps its place. 1 when noted: nvn_acqshare_end ends it
static inline int nvn_acqshare_begin(nvn_acqshare *a, const void *win, int idx) {
    pthread_mutex_lock(&a->mu);
    int ok = !a->win; if (ok) { a->win = win; a->who = pthread_self(); a->idx = idx; }
    pthread_mutex_unlock(&a->mu); return ok;
}
static inline void nvn_acqshare_end(nvn_acqshare *a) { pthread_mutex_lock(&a->mu); a->win = NULL; pthread_mutex_unlock(&a->mu); }
