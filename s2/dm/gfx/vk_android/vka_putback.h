// SPDX-License-Identifier: GPL-3.0-or-later
// From Alpine 2.0.840 (https://github.com/AlpineBuilds/alpine-releases, dm/gfx/vk_android/vka_putback.h), GPL-3.0-or-later
// A range's bytes put back into fresh pages that no thread can touch yet (vka_mem.c unplace_after). The pages were mapped writable and filled after: with the give-back on a
// worker (DM_VK_UNPLACE_ASYNC) the game has the memory again by then, and what it wrote between the map and the copy was overwritten with the old bytes (Pokemon Pokopia: a
// list of the game's full of a finished picture's colours, SIGSEGV). Here the pages are mapped with no access, so readers and writers fault and wait for the swap's end,
// and the bytes go in through /proc/self/mem, which writes private pages whatever their protection. The pages keep the range's own page offset, so the kernel can still merge
// them with their neighbours (mremap of filled pages is as safe but leaves one mapping each time: the caller's way when this one is refused)
#pragma once
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <sys/syscall.h>
#include <unistd.h>
static int vkpb_fd(void) { static int fd = -2; if (fd == -2) fd = open("/proc/self/mem", O_RDWR | O_CLOEXEC); return fd; }   // (one swap at a time: no race)
static int vkpb_zero(const uint8_t *p) { const uint64_t *w = (const uint64_t *)p; uint64_t o = 0; for (int i = 0; i < 512 && !o; i++) o |= w[i]; return !o; }
// t's n bytes (whole pages) into the private pages at lo, zero pages left untouched. 1 = all in, 0 = refused (some may be in)
static int vkpb_fill(int fd, uintptr_t lo, const uint8_t *t, size_t n) {
    if (fd < 0) return 0;
    for (size_t a = 0; a < n;) {
        if (vkpb_zero(t + a)) { a += 4096; continue; }
        size_t e = a + 4096; while (e < n && e - a < (1u << 20) && !vkpb_zero(t + e)) e += 4096;
        while (a < e) { ssize_t k = pwrite64(fd, t + a, e - a, (off64_t)(lo + a)); if (k < 0 && errno == EINTR) continue; if (k <= 0) return 0; a += (size_t)k; }
    }
    return 1;
}
