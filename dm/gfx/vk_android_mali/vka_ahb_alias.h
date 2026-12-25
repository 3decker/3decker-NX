// 3DECKER-NX: DM_VK_AHB_ALIAS (off by default): zero-copy guest memory on Arm's driver, which has neither placed maps nor memory exported as a file descriptor the CPU can map.
// A memory pool becomes an AHardwareBuffer that Vulkan imports and that is mapped at the guest's own address. The idea is Valhall Native's (v2.0.0, by NeeKinG, GPL-3.0; also in
// MaliSX2 0.8.1's driver); written anew with public calls only. What may be aliased and the account are in vka_ahbplan.h; vka_mem.c place() does the swap. Included by vka_mem.c only.
// Neither Vulkan nor Android promises that a CPU map of such a buffer sees the GPU's writes without more: the self-check at the start (ahb_check) decides, on the phone itself
#pragma once
#include <android/hardware_buffer.h>
#include <signal.h>
#include <sys/mman.h>
#include <sys/resource.h>
#include <sys/socket.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
#include "vka_ahbplan.h"

static struct { vkah_t t; pthread_mutex_t mu; int uncached; PFN_vkGetAndroidHardwareBufferPropertiesANDROID props; } g_ahb = {.mu = PTHREAD_MUTEX_INITIALIZER};
static _Thread_local int t_ahb_off;   // place() copies this range: its alias failed

// A file descriptor of the buffer's memory: the buffer is sent over a socket pair of ours (a public call; its handle's own descriptors have none), and of the descriptors
// that arrive the first whose memory holds n bytes is kept (the allocator's metadata is another, smaller one). -1 = none
static int ahb_fd(AHardwareBuffer *b, size_t n) {
    int sv[2], got = -1; if (socketpair(AF_UNIX, SOCK_STREAM | SOCK_CLOEXEC, 0, sv)) return -1;
    if (!AHardwareBuffer_sendHandleToUnixSocket(b, sv[0])) {
        char data[4096]; _Alignas(struct cmsghdr) char ctl[CMSG_SPACE(32 * sizeof(int))];
        struct iovec io = {data, sizeof data}; struct msghdr mh = {.msg_iov = &io, .msg_iovlen = 1, .msg_control = ctl, .msg_controllen = sizeof ctl};
        if (recvmsg(sv[1], &mh, MSG_CMSG_CLOEXEC | MSG_DONTWAIT) > 0)
            for (struct cmsghdr *c = CMSG_FIRSTHDR(&mh); c; c = CMSG_NXTHDR(&mh, c)) {
                if (c->cmsg_level != SOL_SOCKET || c->cmsg_type != SCM_RIGHTS) continue;
                size_t k = (c->cmsg_len - CMSG_LEN(0)) / sizeof(int);
                for (size_t i = 0; i < k; i++) {
                    int fd; memcpy(&fd, CMSG_DATA(c) + i * sizeof fd, sizeof fd);
                    if (got < 0 && lseek(fd, 0, SEEK_END) >= (off_t)n) got = fd; else close(fd);
                }
            }
    }
    close(sv[0]); close(sv[1]); return got;
}
// The CPU map and the descriptor go once the buffer is at the guest's address (ahb_settle); the rest when the range is given back (seg_free)
static void ahb_settle(vka_fd_memory *m, size_t n) {
    if (m->mapped) munmap(m->mapped, n);
    if (m->fd >= 0) close(m->fd);
    m->mapped = NULL; m->fd = -1;
}
static void ahb_free(VkBuffer buf, VkDeviceMemory mem, void *ahb) {
    if (buf) vk.vkDestroyBuffer(V.dev, buf, NULL);
    if (mem) vk.vkFreeMemory(V.dev, mem, NULL);
    if (ahb) AHardwareBuffer_release(ahb);
}
// A buffer of n bytes over an AHardwareBuffer, mapped for the CPU somewhere. NULL, or the step that failed with everything undone
static const char *ahb_make(size_t n, int uncached, vka_fd_memory *m, void **ahb) {
    *m = (vka_fd_memory){.fd = -1}; *ahb = NULL;
    AHardwareBuffer *b = NULL; const char *why = NULL;
    AHardwareBuffer_Desc d = {.width = (uint32_t)n, .height = 1, .layers = 1, .format = AHARDWAREBUFFER_FORMAT_BLOB, .usage = AHARDWAREBUFFER_USAGE_GPU_DATA_BUFFER |
        (uncached ? AHARDWAREBUFFER_USAGE_CPU_READ_RARELY | AHARDWAREBUFFER_USAGE_CPU_WRITE_RARELY : AHARDWAREBUFFER_USAGE_CPU_READ_OFTEN | AHARDWAREBUFFER_USAGE_CPU_WRITE_OFTEN)};
    if (AHardwareBuffer_allocate(&d, &b) || !b) return "no such AHardwareBuffer";
    VkAndroidHardwareBufferPropertiesANDROID ap = {VK_STRUCTURE_TYPE_ANDROID_HARDWARE_BUFFER_PROPERTIES_ANDROID};
    VkExternalMemoryBufferCreateInfo ei = {VK_STRUCTURE_TYPE_EXTERNAL_MEMORY_BUFFER_CREATE_INFO, .handleTypes = VK_EXTERNAL_MEMORY_HANDLE_TYPE_ANDROID_HARDWARE_BUFFER_BIT_ANDROID};
    VkBufferCreateInfo bi = {VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO, .pNext = &ei, .size = n, .usage = vka_guest_usage(V.bda), .sharingMode = VK_SHARING_MODE_EXCLUSIVE};
    VkMemoryRequirements mr = {0}; uint32_t bits = 0;
    if (g_ahb.props(V.dev, b, &ap)) why = "the driver does not take the buffer";
    else if (vk.vkCreateBuffer(V.dev, &bi, NULL, &m->buf)) { m->buf = VK_NULL_HANDLE; why = "vkCreateBuffer"; }
    else {
        vk.vkGetBufferMemoryRequirements(V.dev, m->buf, &mr); bits = mr.memoryTypeBits & ap.memoryTypeBits;
        if (mr.size > ap.allocationSize) why = "the buffer is too small for the driver";
        else if (!bits) why = "no memory type for it";
    }
    if (!why) {
        VkMemoryAllocateFlagsInfo af = {VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_FLAGS_INFO, .flags = VK_MEMORY_ALLOCATE_DEVICE_ADDRESS_BIT};
        VkMemoryDedicatedAllocateInfo de = {VK_STRUCTURE_TYPE_MEMORY_DEDICATED_ALLOCATE_INFO, .pNext = V.bda ? &af : NULL, .buffer = m->buf};
        VkImportAndroidHardwareBufferInfoANDROID im = {VK_STRUCTURE_TYPE_IMPORT_ANDROID_HARDWARE_BUFFER_INFO_ANDROID, .pNext = &de, .buffer = b};
        VkMemoryAllocateInfo ai = {VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO, .pNext = &im, .allocationSize = ap.allocationSize, .memoryTypeIndex = (uint32_t)__builtin_ctz(bits)};
        if (vk.vkAllocateMemory(V.dev, &ai, NULL, &m->mem)) { m->mem = VK_NULL_HANDLE; why = "the import"; }
        else if (vk.vkBindBufferMemory(V.dev, m->buf, m->mem, 0)) why = "vkBindBufferMemory";
        else if ((m->fd = ahb_fd(b, n)) < 0) why = "no file descriptor of its memory";
        else { void *p = mmap(NULL, n, PROT_READ | PROT_WRITE, MAP_SHARED, m->fd, 0); if (p == MAP_FAILED) why = "its memory cannot be mapped"; else m->mapped = p; }
    }
    if (why) { ahb_settle(m, n); ahb_free(m->buf, m->mem, b); *m = (vka_fd_memory){.fd = -1}; return why; }
    *ahb = b; return NULL;
}

// Exclusives and atomics on the memory, in a child process: on memory the CPU does not cache a core may refuse them with a fault, which would end the game
static int ahb_atomics(uint8_t *p) {
    pid_t c = fork(); if (c < 0) return 0;
    if (!c) {
        signal(SIGBUS, SIG_DFL); signal(SIGSEGV, SIG_DFL); signal(SIGILL, SIG_DFL); sigset_t none; sigemptyset(&none); sigprocmask(SIG_SETMASK, &none, NULL);
        _Atomic uint32_t *w = (_Atomic uint32_t *)p; atomic_store(w, 0); uint32_t tmp, st; int ok = 1;
        for (int i = 0; i < 1000; i++) atomic_fetch_add(w, 1);
#if defined(__aarch64__)
        for (int i = 0, t = 0; i < 1000; i++) do { __asm__ volatile("ldaxr %w0, [%2]\n add %w0, %w0, #1\n stlxr %w1, %w0, [%2]" : "=&r"(tmp), "=&r"(st) : "r"(p) : "memory"); if (++t > 1000000) _exit(2); } while (st);
        __asm__ volatile("dc zva, %0" : : "r"(p + 4096) : "memory");   // (memset uses it)
        ok = atomic_load(w) == 2000;
#else
        (void)tmp; (void)st;
#endif
        _exit(ok ? 0 : 1);
    }
    for (int i = 0; i < 1000; i++) {
        int st = 0; pid_t r = waitpid(c, &st, WNOHANG);
        if (r == c) return WIFEXITED(st) && !WEXITSTATUS(st);
        if (r < 0 && errno != EINTR) return 0;
        usleep(1000);
    }
    kill(c, SIGKILL); waitpid(c, NULL, 0); return 0;
}
static uint64_t ahb_read_ns(const volatile uint64_t *p, size_t n) {   // the CPU's time to read n bytes, the best of three
    uint64_t best = UINT64_MAX;
    for (int k = 0; k < 3; k++) { uint64_t t0 = mono_ns(), s = 0; for (size_t i = 0; i < n / 8; i++) s += p[i]; __asm__ volatile("" : : "r"(s)); uint64_t t = mono_ns() - t0; if (t < best) best = t; }
    return best;
}
// One copy or fill of the check, on the engine's queue, waited for. 0 = done
static VkResult ahb_run(VkCommandBuffer cb, VkFence fe, VkBuffer from, VkBuffer to, size_t n, uint32_t fill) {
    VkCommandBufferBeginInfo bi = {VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO, .flags = VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT};
    vk.vkResetCommandBuffer(cb, 0); vk.vkBeginCommandBuffer(cb, &bi);
    if (from) { VkBufferCopy c = {0, 0, n}; vk.vkCmdCopyBuffer(cb, from, to, 1, &c); } else vk.vkCmdFillBuffer(cb, to, 0, n, fill);
    VkMemoryBarrier mb = {VK_STRUCTURE_TYPE_MEMORY_BARRIER, .srcAccessMask = VK_ACCESS_TRANSFER_WRITE_BIT, .dstAccessMask = VK_ACCESS_HOST_READ_BIT};
    vk.vkCmdPipelineBarrier(cb, VK_PIPELINE_STAGE_TRANSFER_BIT, VK_PIPELINE_STAGE_HOST_BIT, 0, 1, &mb, 0, NULL, 0, NULL);
    vk.vkEndCommandBuffer(cb); vk.vkResetFences(V.dev, 1, &fe);
    VkSubmitInfo si = {VK_STRUCTURE_TYPE_SUBMIT_INFO, .commandBufferCount = 1, .pCommandBuffers = &cb};
    pthread_mutex_lock(&V.qmu); VkResult r = vk.vkQueueSubmit(V.q, 1, &si, fe); pthread_mutex_unlock(&V.qmu);
    return r ? r : vk.vkWaitForFences(V.dev, 1, &fe, VK_TRUE, 2000000000ull);
}
// The self-check on one kind of buffer: made, mapped at a fixed address, protected and unprotected, and eight rounds each way with the lines in the CPU's cache (read there
// before the GPU writes, just written before the GPU reads), so a map the GPU does not share caches with is caught. 1 = usable; why says what was found
static int ahb_check(int uncached, char *why, size_t whyn) {
    enum { N = 256 << 10, NW = N / 4 };
    vka_fd_memory m, h = {.fd = -1}; void *ahb = NULL; const char *bad = ahb_make(N, uncached, &m, &ahb);
    if (bad) { snprintf(why, whyn, "%s", bad); return 0; }
    VkCommandPool cp = VK_NULL_HANDLE; VkCommandBuffer cb = VK_NULL_HANDLE; VkFence fe = VK_NULL_HANDLE; void *hp = NULL; int lost = 0;
    void *at = mmap(NULL, N, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0); int remap = 0, g2c = NW, c2g = NW, kernel = 0, atomics = 0; uint64_t rd = 0, rn = 0; VkResult r = VK_SUCCESS;
    volatile uint32_t *a = NULL;
    if (at != MAP_FAILED && mmap(at, N, PROT_READ | PROT_WRITE, MAP_SHARED | MAP_FIXED, m.fd, 0) == at) {
        a = at; volatile uint32_t *o = m.mapped; remap = !mprotect((char *)at + 65536, 65536, PROT_READ);
        for (int i = 0; i < NW; i++) o[i] = (uint32_t)i ^ 0x5eed1234u;
        for (int i = 0; i < NW; i++) remap &= a[i] == ((uint32_t)i ^ 0x5eed1234u);
        remap &= !mprotect((char *)at + 65536, 65536, PROT_READ | PROT_WRITE);
    }
    if (remap) {
        uint32_t w = 0; kernel = !plat_mem_read((uint64_t)(uintptr_t)at, &w, 4) && w == 0x5eed1234u;
        atomics = ahb_atomics(at);
        void *plain = malloc(N); if (plain) { memset(plain, 1, N); rn = ahb_read_ns(plain, N); free(plain); } rd = ahb_read_ns(at, N);
        VkBufferCreateInfo bi = {VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO, .size = N, .usage = VK_BUFFER_USAGE_TRANSFER_DST_BIT}; VkMemoryRequirements mr = {0};
        if (!(r = vk.vkCreateBuffer(V.dev, &bi, NULL, &h.buf))) vk.vkGetBufferMemoryRequirements(V.dev, h.buf, &mr); else h.buf = VK_NULL_HANDLE;
        VkMemoryAllocateInfo ai = {VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO, .allocationSize = mr.size, .memoryTypeIndex = vka_mem_type(mr.memoryTypeBits, VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT, 0)};
        if (!r && ai.memoryTypeIndex == UINT32_MAX) r = VK_ERROR_FEATURE_NOT_PRESENT;
        if (!r && (r = vk.vkAllocateMemory(V.dev, &ai, NULL, &h.mem))) h.mem = VK_NULL_HANDLE;
        if (!r) r = vk.vkBindBufferMemory(V.dev, h.buf, h.mem, 0);
        if (!r) r = vk.vkMapMemory(V.dev, h.mem, 0, VK_WHOLE_SIZE, 0, &hp);
        VkCommandPoolCreateInfo pi = {VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO, .flags = VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT, .queueFamilyIndex = V.qf};
        if (!r) r = vk.vkCreateCommandPool(V.dev, &pi, NULL, &cp);
        VkCommandBufferAllocateInfo ca = {VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO, .commandPool = cp, .level = VK_COMMAND_BUFFER_LEVEL_PRIMARY, .commandBufferCount = 1};
        if (!r) r = vk.vkAllocateCommandBuffers(V.dev, &ca, &cb);
        VkFenceCreateInfo fi = {VK_STRUCTURE_TYPE_FENCE_CREATE_INFO}; if (!r) r = vk.vkCreateFence(V.dev, &fi, NULL, &fe);
        const volatile uint32_t *hw = hp;
        for (uint32_t k = 0; k < 8 && !r; k++) {
            uint32_t s = 0; for (int i = 0; i < NW; i++) s += a[i]; __asm__ volatile("" : : "r"(s));   // the old words in the cache
            if ((r = ahb_run(cb, fe, VK_NULL_HANDLE, m.buf, N, 0xa5a50000u + k))) break;
            int ok = 0; for (int i = 0; i < NW; i++) ok += a[i] == 0xa5a50000u + k;
            if (ok < g2c) g2c = ok;
            for (int i = 0; i < NW; i++) a[i] = ((uint32_t)i * 2654435761u) ^ k;   // new words, still in the cache
            if ((r = ahb_run(cb, fe, m.buf, h.buf, N, 0))) break;
            ok = 0; for (int i = 0; i < NW; i++) ok += hw[i] == (((uint32_t)i * 2654435761u) ^ k);
            if (ok < c2g) c2g = ok;
        }
        lost = r == VK_TIMEOUT || r == VK_ERROR_DEVICE_LOST;
    }
    int ok = !r && vkah_sound(NW, g2c, c2g, remap, atomics);
    if (!remap) snprintf(why, whyn, "a map at a fixed address or mprotect fails");
    else if (r) snprintf(why, whyn, "the GPU's part failed (%d)", r);
    else snprintf(why, whyn, "the CPU saw %d and the GPU %d of %d words, atomics %s, CPU reads take %.1f times normal memory's, the kernel's copies %s", g2c, c2g, (int)NW, atomics ? "work" : "fail",
                  rn ? (double)rd / (double)rn : 0.0, kernel ? "work" : "fail (cheats and the fps lock do not reach aliased memory)");
    if (at != MAP_FAILED) munmap(at, N);
    ahb_settle(&m, N);
    if (!lost) {   // (work the GPU may still run keeps its memory)
        if (fe) vk.vkDestroyFence(V.dev, fe, NULL);
        if (cp) vk.vkDestroyCommandPool(V.dev, cp, NULL);
        ahb_free(h.buf, h.mem, NULL); ahb_free(m.buf, m.mem, ahb);
    }
    return ok;
}
// Once, when the device is made (vka_dev.c), only with the option on. One line says how it went; when anything is missing every pool is copied as before
void vka_ahb_start(int enabled) {
    int want = VKA_ENV("DM_VK_AHB_ALIAS", 0); char why[256] = "";
    if (want <= 0) return;
    if (!vkah_applies(want, V.driver_id == VK_DRIVER_ID_ARM_PROPRIETARY, V.placed, V.fd_alias, V.mali_staging)) snprintf(why, sizeof why, "only for Arm's own driver in the copy mode");
    else if (!enabled) snprintf(why, sizeof why, "the driver lacks VK_ANDROID_external_memory_android_hardware_buffer or VK_EXT_queue_family_foreign, or the game shares OpenGL textures");
    else if (!(g_ahb.props = (PFN_vkGetAndroidHardwareBufferPropertiesANDROID)vk.vkGetDeviceProcAddr(V.dev, "vkGetAndroidHardwareBufferPropertiesANDROID"))) snprintf(why, sizeof why, "the driver lacks vkGetAndroidHardwareBufferPropertiesANDROID");
    else {
        int ok = ahb_check(0, why, sizeof why);
        if (!ok && want >= 2) { VLOG("zero-copy guest memory: buffers the CPU caches do not work here (%s); trying uncached ones", why); g_ahb.uncached = 1; ok = ahb_check(1, why, sizeof why); }
        struct rlimit rl = {0}; getrlimit(RLIMIT_NOFILE, &rl);
        g_ahb.t.max = vkah_room(rl.rlim_cur); g_ahb.t.on = ok && g_ahb.t.max > 0;
    }
    if (g_ahb.t.on) VLOG("zero-copy guest memory: on (DM_VK_AHB_ALIAS=%d), buffers the CPU %s, up to %d; %s", want, g_ahb.uncached ? "does not cache" : "caches", g_ahb.t.max, why);
    else VLOG("zero-copy guest memory: off (DM_VK_AHB_ALIAS=%d): %s; memory pools are copied as before", want, why);
}
// place(): an alias for [lo, hi), or 0 = copy it as before
static int ahb_take(uintptr_t lo, uintptr_t hi, vka_fd_memory *m, void **ahb) {
    if (!g_ahb.t.on) return 0;
    pthread_mutex_lock(&g_ahb.mu);
    int a = t_ahb_off ? VKAH_STOPPED : vkah_ask(&g_ahb.t, lo, hi, (uint64_t)getpagesize(), atomic_load(&g_maps_n), atomic_load(&g_maps_max));
    if (a) { g_ahb.t.copied++; g_ahb.t.copied_bytes += hi - lo; }
    pthread_mutex_unlock(&g_ahb.mu);
    if (a) { static _Atomic int n; if (atomic_fetch_add(&n, 1) < 4) VLOG("zero-copy guest memory: pool memory %#lx+%#lx is copied (%s)", (unsigned long)lo, (unsigned long)(hi - lo), t_ahb_off ? "its alias failed" : vkah_why(a)); return 0; }
    const char *bad = ahb_make(hi - lo, g_ahb.uncached, m, ahb);
    if (!bad) return 1;
    pthread_mutex_lock(&g_ahb.mu); int f = ++g_ahb.t.fails; g_ahb.t.copied++; g_ahb.t.copied_bytes += hi - lo; pthread_mutex_unlock(&g_ahb.mu);
    VLOG("zero-copy guest memory: pool memory %#lx+%#lx: %s failed: it is copied as before%s", (unsigned long)lo, (unsigned long)(hi - lo), bad, f >= VKAH_FAILS ? ", and so is every pool from here on" : "");
    return 0;
}
static void ahb_placed(uintptr_t lo, uintptr_t hi) { pthread_mutex_lock(&g_ahb.mu); vkah_add(&g_ahb.t, lo, hi); pthread_mutex_unlock(&g_ahb.mu); }
static void ahb_map_failed(uintptr_t lo, uintptr_t hi) {
    pthread_mutex_lock(&g_ahb.mu); int f = ++g_ahb.t.fails; pthread_mutex_unlock(&g_ahb.mu);
    VLOG("zero-copy guest memory: pool memory %#lx+%#lx could not be mapped at its address: it is copied as before%s", (unsigned long)lo, (unsigned long)(hi - lo), f >= VKAH_FAILS ? ", and so is every pool from here on" : "");
}
// seg_free(): 1 = the alias's memory may be freed; 0 = the GPU may still use it, so it stays for good
static int ahb_gone(uintptr_t lo, uintptr_t hi, int gpu_done) { pthread_mutex_lock(&g_ahb.mu); int f = vkah_end(&g_ahb.t, lo, hi, gpu_done); pthread_mutex_unlock(&g_ahb.mu); return f; }
static void ahb_line(const char *tag) {   // beside the copy mode's own counts (vka_m5b_diag_log)
    if (!g_ahb.t.on) return;
    pthread_mutex_lock(&g_ahb.mu);
    int n = g_ahb.t.n, f = g_ahb.t.fails; uint64_t b = g_ahb.t.bytes, mk = g_ahb.t.made, c = g_ahb.t.copied, cb = g_ahb.t.copied_bytes, k = g_ahb.t.kept_bytes;
    pthread_mutex_unlock(&g_ahb.mu);
    VLOG("zero-copy guest memory (%s): %d ranges aliased now, %.1f MB (%llu since the start); %llu ranges copied, %.1f MB; %d failures; %.1f MB kept for the GPU", tag ? tag : "snap", n, b / 1048576.0,
         (unsigned long long)mk, (unsigned long long)c, cb / 1048576.0, f, k / 1048576.0);
}
