// mmap over VirtualAlloc, for tests built on Windows (hostcc.py). A mapped file is a copy of its bytes: nothing written to the memory reaches the file
#pragma once
#include <errno.h>
#include <io.h>
#include <stddef.h>
#include <sys/types.h>
#define PROT_NONE 0
#define PROT_READ 1
#define PROT_WRITE 2
#define PROT_EXEC 4
#define MAP_SHARED 1
#define MAP_PRIVATE 2
#define MAP_FIXED 0x10
#define MAP_ANONYMOUS 0x20
#define MAP_ANON MAP_ANONYMOUS
#define MAP_NORESERVE 0x4000
#define MAP_POPULATE 0x8000
#define MAP_FIXED_NOREPLACE 0x100000
#define MAP_FAILED ((void *)-1)
#define MADV_DONTNEED 4
#define MADV_WILLNEED 3
#define MADV_SEQUENTIAL 2
#define MADV_RANDOM 1
__declspec(dllimport) void *__stdcall VirtualAlloc(void *, size_t, unsigned long, unsigned long);
__declspec(dllimport) int __stdcall VirtualFree(void *, size_t, unsigned long);
__declspec(dllimport) int __stdcall VirtualProtect(void *, size_t, unsigned long, unsigned long *);
static inline unsigned long mman_prot(int p) { return p & PROT_EXEC ? 0x40 : p & PROT_WRITE ? 0x04 : p & PROT_READ ? 0x02 : 0x01; }
static inline int munmap(void *p, size_t n) { (void)n; return VirtualFree(p, 0, 0x8000) ? 0 : (errno = EINVAL, -1); }   // a whole mapping only
static inline int mprotect(void *p, size_t n, int prot) { unsigned long was; return VirtualProtect(p, n, mman_prot(prot), &was) ? 0 : (errno = EINVAL, -1); }
static inline int madvise(void *p, size_t n, int a) { (void)p; (void)n; (void)a; return 0; }
static inline void *mmap(void *at, size_t n, int prot, int flags, int fd, long long off) {
    if (!n || (flags & MAP_FIXED)) { errno = EINVAL; return MAP_FAILED; }   // MAP_FIXED over a mapping: Windows has no such thing
    char *p = (char *)VirtualAlloc(at, n, 0x3000, 0x04); if (!p) { errno = ENOMEM; return MAP_FAILED; }
    if (!(flags & MAP_ANONYMOUS)) {
        long long was = _lseeki64(fd, 0, 1); size_t got = 0; int r = 0;
        if (was < 0 || _lseeki64(fd, off, 0) < 0) { VirtualFree(p, 0, 0x8000); errno = EBADF; return MAP_FAILED; }
        while (got < n && (r = _read(fd, p + got, (unsigned)(n - got > 1u << 30 ? 1u << 30 : n - got))) > 0) got += (size_t)r;
        _lseeki64(fd, was, 0); if (r < 0) { VirtualFree(p, 0, 0x8000); errno = EIO; return MAP_FAILED; }
    }
    if (prot != (PROT_READ | PROT_WRITE)) mprotect(p, n, prot);
    return p;
}
