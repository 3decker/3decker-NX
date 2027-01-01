// 3DECKER-NX: the guest's live Vulkan devices, each with the physical device it was made on, for vka_guest.c of both engines. A game may make a second instance and device and destroy
// the first, or the other way round (Trails from Zero and Trails to Azure, DXVK): the physical device of a destroyed instance crashes the loader when it is asked anything.
// After Peanuts Native 98f03ad3f (ydorb-design, pull request #1691), MIT as of that commit, Copyright (c) 2026 seedds and Swap2-Native contributors (NOTICE); leaving out the destroyed
// ones is ours. Plain C: dm/tools/tests/test_guest_devs.py
#ifndef VKA_GUEST_DEVS_H
#define VKA_GUEST_DEVS_H
#include <pthread.h>
#include <string.h>

enum { GUEST_DEVS = 16 };   // more than any game keeps; past it the oldest goes
typedef struct { void *dev, *phys; } guest_dev;
static guest_dev guest_devs[GUEST_DEVS]; static unsigned guest_devs_n;   // in the order they were made
static pthread_mutex_t guest_devs_mu = PTHREAD_MUTEX_INITIALIZER;

static void guest_devs_take(unsigned i) { memmove(guest_devs + i, guest_devs + i + 1, (guest_devs_n - i - 1) * sizeof *guest_devs); guest_devs_n--; }
// dev was made on phys: the newest now, also when the driver gives a handle again
static void guest_devs_add(void *dev, void *phys) {
    pthread_mutex_lock(&guest_devs_mu);
    for (unsigned i = 0; i < guest_devs_n; i++) if (guest_devs[i].dev == dev) { guest_devs_take(i); break; }
    if (guest_devs_n == GUEST_DEVS) guest_devs_take(0);
    guest_devs[guest_devs_n++] = (guest_dev){dev, phys};
    pthread_mutex_unlock(&guest_devs_mu);
}
// dev is going: the newest of the others, or {NULL, NULL}
static guest_dev guest_devs_drop(void *dev) {
    guest_dev r = {NULL, NULL};
    pthread_mutex_lock(&guest_devs_mu);
    for (unsigned i = 0; i < guest_devs_n; i++) if (guest_devs[i].dev == dev) { guest_devs_take(i); break; }
    if (guest_devs_n) r = guest_devs[guest_devs_n - 1];
    pthread_mutex_unlock(&guest_devs_mu);
    return r;
}
// The physical device of dev; NULL for one not made here
static void *guest_devs_phys(void *dev) {
    void *p = NULL;
    pthread_mutex_lock(&guest_devs_mu);
    for (unsigned i = 0; i < guest_devs_n; i++) if (guest_devs[i].dev == dev) p = guest_devs[i].phys;
    pthread_mutex_unlock(&guest_devs_mu);
    return p;
}
#endif
