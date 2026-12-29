// The small POSIX calls the host's code uses that a Windows C library lacks, for the tests that build a piece of it on a Windows computer (hostcc.py). Only for tests.
// posix_on_windows.h, beside it, is the save code's fuller set
#pragma once
#if defined(_WIN32) && !defined(__ASSEMBLER__)
#include <direct.h>
#include <errno.h>
#include <io.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/time.h>
#include <sys/types.h>
#include <sys/utime.h>
#include <time.h>
__declspec(dllimport) unsigned long __stdcall GetCurrentThreadId(void);
__attribute__((constructor)) static void posix_binary(void) { _set_fmode(0x8000); }   // files as their bytes: no CR LF, no end at 0x1a
#ifndef setenv
static inline int posix_setenv(const char *k, const char *v, int over) { return !over && getenv(k) ? 0 : _putenv_s(k, v); }   // (Windows has no empty variable: "" removes it)
#define setenv posix_setenv
#define unsetenv(k) _putenv_s(k, "")
#endif
#define gettid() ((pid_t)GetCurrentThreadId())
#define fsync(fd) _commit(fd)
#define flockfile(f) _lock_file(f)
#define funlockfile(f) _unlock_file(f)
static inline ssize_t posix_pread(int fd, void *b, size_t n, long long at) {   // moves the file's position back after it: not for two threads on one descriptor
    long long was = _lseeki64(fd, 0, 1); if (was < 0 || _lseeki64(fd, at, 0) < 0) return -1;
    int r = _read(fd, b, n > 0x7ffff000u ? 0x7ffff000u : (unsigned)n); _lseeki64(fd, was, 0); return r;
}
#define pread posix_pread
#ifndef O_CLOEXEC
#define O_CLOEXEC 0
#endif
#define localtime_r(t, o) (localtime_s(o, t) ? NULL : (o))
#define gmtime_r(t, o) (gmtime_s(o, t) ? NULL : (o))
static inline char *posix_strndup(const char *s, size_t n) { size_t l = strnlen(s, n); char *o = (char *)malloc(l + 1); if (o) { memcpy(o, s, l); o[l] = 0; } return o; }
#define strndup posix_strndup
static inline ssize_t posix_pwrite(int fd, const void *b, size_t n, long long at) {
    long long was = _lseeki64(fd, 0, 1); if (was < 0 || _lseeki64(fd, at, 0) < 0) return -1;
    int r = _write(fd, b, (unsigned)n); _lseeki64(fd, was, 0); return r;
}
#define pwrite posix_pwrite
#define fdatasync(fd) _commit(fd)
static inline int posix_fallocate_small(int fd, long long at, long long n) { long long was = _filelengthi64(fd); return was < 0 ? EBADF : at + n > was && _chsize_s(fd, at + n) ? ENOSPC : 0; }
#define posix_fallocate posix_fallocate_small
#define getpagesize() 4096
#define pipe(fds) _pipe(fds, 65536, 0x8000)
#define alarm(s) ((void)(s))   // a test's own watchdog: the runner's timeout ends one that hangs
#define mkdir(p, mode) _mkdir(p)
static inline int posix_utimes(const char *p, const struct timeval t[2]) { struct __utimbuf64 u = {t[0].tv_sec, t[1].tv_sec}; return _utime64(p, &u); }   // whole seconds
#define utimes posix_utimes
typedef unsigned id_t;
#ifndef O_NOFOLLOW
#define O_NOFOLLOW 0
#endif
#define LOCK_EX 2
#define LOCK_NB 4
#define LOCK_UN 8
#define flock(fd, how) ((void)(fd), (void)(how), 0)   // one process in these tests
#define lstat stat   // no symbolic links
#endif
