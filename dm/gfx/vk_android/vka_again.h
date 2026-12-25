// 3DECKER-NX: driver calls that had no memory are made again, and a semaphore wait that ran into its timeout is no lost device (vka_dev.c), apart from Vulkan so the host
// test runs it with a driver that fails (t_android_again.c). After davdxpx's crates for Peanuts Native (097110815, df1e881ef; GPL-3.0), written again in C.
//   - A submission, a bind, a signal or a wait that answers VK_ERROR_OUT_OF_HOST_MEMORY (-1) or _DEVICE_MEMORY (-2) changed nothing (the Vulkan rules for vkQueueSubmit), so
//     the same call may be made again; memory mostly comes back as the GPU finishes work. The replay took it as final: a submission lost its part of the frame, an upload
//     batch the first content of its images for good, and a failed wait ended the game as a lost device.
//   - Arm's driver r40p0 (Mali-G57) answers every vkWaitSemaphores that runs into its timeout with VK_ERROR_DEVICE_LOST (-4) in place of VK_TIMEOUT and works on. The
//     completion thread waits 500 ms at a time, so one longer GPU frame ended the game as a GPU hang. What the driver does decides, not its name: -4 at the timeout's end
//     while the semaphore's counter still reads is a timeout. A device really lost fails before the timeout, or its counter does not read, or its next submission fails;
//     else the hang time ends the wait as before.
// A submission that waits for a swapchain image's semaphore is not one of these: Mesa takes that semaphore's payload with the call also when it fails. vka_present.c's is made once
#ifndef VKA_AGAIN_H
#define VKA_AGAIN_H
#include <stdatomic.h>
#include <stdint.h>
#ifndef VKAG_NOW
#include <time.h>
static uint64_t vkag_now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (uint64_t)t.tv_sec * 1000000000ull + (uint64_t)t.tv_nsec; }
static void vkag_nap(uint64_t ns) { struct timespec t = {(time_t)(ns / 1000000000ull), (long)(ns % 1000000000ull)}; nanosleep(&t, 0); }
#define VKAG_NOW() vkag_now()
#define VKAG_NAP(ns) vkag_nap(ns)
#endif
#define VKAG_MS 1000000ull
enum { VKAG_TIMEOUT = 2, VKAG_LOST = -4, VKAG_TRIES = 5 };   // 2 + 4 + 8 + 16 + 32 = 62 ms at most (the queue's lock is held meanwhile)
static inline int vkag_nomem(int r) { return r == -1 || r == -2; }
// call(arg) until it has memory. failed: when the last call of this kind had none to the end (0: never): for a second after, one try only, as a frame makes many of them.
// stop: the device is lost, no further call. *tries: calls made after the first
static inline int vkag_again(int (*call)(void *), void *arg, _Atomic uint64_t *failed, int (*stop)(void), int *tries) {
    int r = call(arg); *tries = 0;
    if (!vkag_nomem(r)) return r;
    uint64_t f = atomic_load(failed); if (f && VKAG_NOW() - f < 1000 * VKAG_MS) return r;
    for (int i = 0; i < VKAG_TRIES && vkag_nomem(r); i++) { VKAG_NAP((2ull << i) * VKAG_MS); if (stop()) break; r = call(arg); ++*tries; }
    atomic_store(failed, vkag_nomem(r) ? VKAG_NOW() : 0);
    return r;
}
// A wait of ns: call(arg, left). alive: the semaphore's counter reads (NULL: a wait for fences, whose answers are taken as they are). A wait without memory is one that has
// not ended, so it goes on for the rest of its time; one without an end (UINT64_MAX) that does nothing but fail ends after a second. *odd: 1 = -4 taken as a timeout
static inline int vkag_wait(int (*call)(void *, uint64_t), int (*alive)(void *), void *arg, uint64_t ns, int (*stop)(void), int *tries, int *odd) {
    uint64_t t0 = VKAG_NOW(), left = ns; *tries = 0; *odd = 0;
    for (;;) {
        uint64_t t1 = VKAG_NOW(); int r = call(arg, left);
        if (r == VKAG_LOST && alive && left >= VKAG_MS && VKAG_NOW() - t1 + left / 16 + VKAG_MS >= left && !stop() && alive(arg)) { *odd = 1; return VKAG_TIMEOUT; }   // (a driver may end a wait a little early)
        if (!vkag_nomem(r)) return r;
        uint64_t gone = VKAG_NOW() - t0;
        if (ns == UINT64_MAX ? gone >= 1000 * VKAG_MS : gone >= ns) return ns == UINT64_MAX ? r : VKAG_TIMEOUT;
        if (stop()) return r;
        left = ns == UINT64_MAX ? ns : ns - gone; VKAG_NAP(left < 5 * VKAG_MS ? left : 5 * VKAG_MS); ++*tries;
        gone = VKAG_NOW() - t0; left = ns == UINT64_MAX ? ns : gone < ns ? ns - gone : 0;
    }
}

#ifdef VKA_AGAIN_VK   // vka_dev.c: the replay's function table goes through the above
static PFN_vkWaitSemaphores vkag_ws; static PFN_vkWaitForFences vkag_wf; static PFN_vkSignalSemaphore vkag_ss; static PFN_vkQueueBindSparse vkag_bs;
static _Atomic uint64_t vkag_sub_failed, vkag_sig_failed;   // (a signal that is not made leaves the GPU waiting: a time of its own)
static void vkag_tell(const char *what, int r, int tries) {
    static _Atomic int n; if (!tries || atomic_fetch_add(&n, 1) >= 8) return;
    if (vkag_nomem(r)) VRED("%s had no memory (%d), nor in %d more tries", what, r, tries); else VLOG("%s had no memory; made again %d times, it answered %d", what, tries, r);
}
typedef struct { VkQueue q; const void *info; VkFence f; } vkag_q;
static int vkag_submit1(void *a) { vkag_q *x = a; return vk.vkQueueSubmit(x->q, 1, x->info, x->f); }
static int vkag_bind1(void *a) { vkag_q *x = a; return vkag_bs(x->q, 1, x->info, x->f); }
typedef struct { VkDevice d; const void *info; } vkag_d;
static int vkag_signal1(void *a) { vkag_d *x = a; return vkag_ss(x->d, x->info); }
static int vkag_waitsem1(void *a, uint64_t ns) { vkag_d *x = a; return vkag_ws(x->d, x->info, ns); }
static int vkag_alive1(void *a) { vkag_d *x = a; uint64_t v; return !vk.vkGetSemaphoreCounterValue(x->d, ((const VkSemaphoreWaitInfo *)x->info)->pSemaphores[0], &v); }
typedef struct { VkDevice d; uint32_t n; const VkFence *f; VkBool32 all; } vkag_f;
static int vkag_waitfence1(void *a, uint64_t ns) { vkag_f *x = a; return vkag_wf(x->d, x->n, x->f, x->all, ns); }
// One submission that waits for no swapchain image (above), under V.qmu
static VkResult vka_submit_again(VkQueue q, const VkSubmitInfo *si, VkFence f) {
    vkag_q x = {q, si, f}; int k; VkResult r = vkag_again(vkag_submit1, &x, &vkag_sub_failed, vka_hung, &k); vkag_tell("vkQueueSubmit", r, k); return r;
}
static VKAPI_ATTR VkResult VKAPI_CALL vkag_BindSparse(VkQueue q, uint32_t n, const VkBindSparseInfo *bi, VkFence f) {
    if (n != 1) return vkag_bs(q, n, bi, f);
    vkag_q x = {q, bi, f}; int k; VkResult r = vkag_again(vkag_bind1, &x, &vkag_sub_failed, vka_hung, &k); vkag_tell("vkQueueBindSparse", r, k); return r;
}
static VKAPI_ATTR VkResult VKAPI_CALL vkag_Signal(VkDevice d, const VkSemaphoreSignalInfo *si) {
    vkag_d i = {d, si}; int k; VkResult r = vkag_again(vkag_signal1, &i, &vkag_sig_failed, vka_hung, &k); vkag_tell("vkSignalSemaphore", r, k); return r;
}
static VKAPI_ATTR VkResult VKAPI_CALL vkag_WaitSemaphores(VkDevice d, const VkSemaphoreWaitInfo *wi, uint64_t ns) {
    vkag_d i = {d, wi}; int k, odd; VkResult r = vkag_wait(vkag_waitsem1, vkag_alive1, &i, ns, vka_hung, &k, &odd); vkag_tell("vkWaitSemaphores", r, k);
    static _Atomic int told; if (odd && !atomic_exchange(&told, 1)) VLOG("timelines: this driver answers a semaphore wait that ran into its timeout as a lost device, and its counter still reads: taken as a timeout");
    return r;
}
static VKAPI_ATTR VkResult VKAPI_CALL vkag_WaitForFences(VkDevice d, uint32_t n, const VkFence *f, VkBool32 all, uint64_t ns) {
    vkag_f x = {d, n, f, all}; int k, odd; VkResult r = vkag_wait(vkag_waitfence1, NULL, &x, ns, vka_hung, &k, &odd); vkag_tell("vkWaitForFences", r, k); return r;
}
static void vka_again_install(void) {   // once the table is loaded (a second device keeps the driver's functions of its own load)
    if (vk.vkWaitSemaphores && vk.vkWaitSemaphores != vkag_WaitSemaphores && vk.vkGetSemaphoreCounterValue) { vkag_ws = vk.vkWaitSemaphores; vk.vkWaitSemaphores = vkag_WaitSemaphores; }
    if (vk.vkWaitForFences && vk.vkWaitForFences != vkag_WaitForFences) { vkag_wf = vk.vkWaitForFences; vk.vkWaitForFences = vkag_WaitForFences; }
    if (vk.vkSignalSemaphore && vk.vkSignalSemaphore != vkag_Signal) { vkag_ss = vk.vkSignalSemaphore; vk.vkSignalSemaphore = vkag_Signal; }
    if (vk.vkQueueBindSparse && vk.vkQueueBindSparse != vkag_BindSparse) { vkag_bs = vk.vkQueueBindSparse; vk.vkQueueBindSparse = vkag_BindSparse; }
}
#endif
#endif
