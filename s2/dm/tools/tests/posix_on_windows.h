// The few POSIX calls the save code (hle_fs.c, plat_android.c) needs beyond what a Windows C library has, so its tests run on a Windows computer too. Only for tests.
// A folder opens as a descriptor that syncs without doing anything; no symbolic links and no extended attributes (as on Android's shared storage)
#pragma once
#ifdef _WIN32
#include <dirent.h>
#include <direct.h>
#include <errno.h>
#include <fcntl.h>
#include <io.h>
#include <limits.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <time.h>
#include <unistd.h>
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#define O_CLOEXEC 0
#define O_DIRECTORY 0x10000000
#define S_IFLNK 0120000
#define S_ISLNK(m) (((m) & S_IFMT) == S_IFLNK)
#define AT_FDCWD (-100)
#define AT_SYMLINK_NOFOLLOW 0x100
#define st_atim win_atim
#define st_mtim win_mtim
struct win_stat { dev_t st_dev; ino_t st_ino; unsigned short st_mode; off_t st_size; int st_uid; struct timespec st_atim, st_mtim; };
static int win_stat_(const char *p, struct win_stat *o) {
    WIN32_FILE_ATTRIBUTE_DATA a;
    if (!GetFileAttributesExA(p, GetFileExInfoStandard, &a)) { errno = GetLastError() == ERROR_ACCESS_DENIED ? EACCES : ENOENT; return -1; }
    memset(o, 0, sizeof *o);
    o->st_mode = a.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY ? S_IFDIR | 0755 : S_IFREG | 0644;
    o->st_size = (off_t)a.nFileSizeLow;
    uint64_t t = ((uint64_t)a.ftLastWriteTime.dwHighDateTime << 32 | a.ftLastWriteTime.dwLowDateTime) - 116444736000000000ull;
    o->st_mtim.tv_sec = (time_t)(t / 10000000); o->st_mtim.tv_nsec = (long)(t % 10000000 * 100); o->st_atim = o->st_mtim;
    return 0;
}
#define stat win_stat
#define lstat(p, s) win_stat_(p, s)
#define win_stat(...) win_stat_(__VA_ARGS__)
#define mkdir(p, m) _mkdir(p)
#define WIN_DIR_FD 0x7ffffff0
static int win_open_(const char *p, int flags, ...) {
    DWORD a = GetFileAttributesA(p);
    if (a != INVALID_FILE_ATTRIBUTES && (a & FILE_ATTRIBUTE_DIRECTORY)) return WIN_DIR_FD;
    if (flags & O_DIRECTORY) { errno = a == INVALID_FILE_ATTRIBUTES ? ENOENT : ENOTDIR; return -1; }
    return _open(p, flags | _O_BINARY, _S_IREAD | _S_IWRITE);
}
#define open win_open_
static int win_fsync_(int fd) { return fd == WIN_DIR_FD ? 0 : _commit(fd) && errno != EBADF ? -1 : 0; }   // a file opened to read answers EBADF: nothing of it to write
#define fsync win_fsync_
static int win_fstat_(int fd, struct stat *o) { long long n = _filelengthi64(fd); if (n < 0) return -1; memset(o, 0, sizeof *o); o->st_mode = S_IFREG | 0644; o->st_size = (off_t)n; return 0; }
#define fstat win_fstat_
static int win_close_(int fd) { return fd == WIN_DIR_FD ? 0 : _close(fd); }
#define close win_close_
static int win_rename_(const char *a, const char *b) {
    if (MoveFileExA(a, b, MOVEFILE_REPLACE_EXISTING)) return 0;
    DWORD e = GetLastError(); errno = e == ERROR_FILE_NOT_FOUND || e == ERROR_PATH_NOT_FOUND ? ENOENT : e == ERROR_ALREADY_EXISTS ? EEXIST : EACCES; return -1;
}
#define rename win_rename_
static ssize_t readlink(const char *p, char *b, size_t n) { (void)p; (void)b; (void)n; errno = EINVAL; return -1; }
static int symlink(const char *a, const char *b) { (void)a; (void)b; errno = ENOSYS; return -1; }
static int futimens(int fd, const struct timespec *t) { (void)fd; (void)t; return 0; }
static int utimensat(int d, const char *p, const struct timespec *t, int f) { (void)d; (void)p; (void)t; (void)f; return 0; }
static char *realpath(const char *p, char *o) { return _fullpath(o, p, PATH_MAX); }
static ssize_t llistxattr(const char *p, char *b, size_t n) { (void)p; (void)b; (void)n; return 0; }
static ssize_t lgetxattr(const char *p, const char *k, void *v, size_t n) { (void)p; (void)k; (void)v; (void)n; errno = ENODATA; return -1; }
static int lsetxattr(const char *p, const char *k, const void *v, size_t n, int f) { (void)p; (void)k; (void)v; (void)n; (void)f; errno = ENOTSUP; return -1; }
static int lremovexattr(const char *p, const char *k) { (void)p; (void)k; errno = ENODATA; return -1; }
static size_t win_strlcpy_(char *d, const char *s, size_t n) { size_t l = strlen(s); if (n) { size_t k = l < n ? l : n - 1; memcpy(d, s, k); d[k] = 0; } return l; }
#define strlcpy win_strlcpy_
#define strtok_r strtok_s
#define setenv(k, v, o) _putenv_s(k, v)
#define FTW_F 0
#define FTW_D 1
#define FTW_DP 5
#define FTW_DEPTH 8
#define FTW_PHYS 1
struct FTW { int base, level; };
static int nftw(const char *p, int (*fn)(const char *, const struct stat *, int, struct FTW *), int nfd, int flags) {   // depth first only
    struct stat st; struct FTW w = {0, 0}; int r = 0;
    if (lstat(p, &st)) return -1;
    if (!S_ISDIR(st.st_mode)) return fn(p, &st, FTW_F, &w);
    DIR *d = opendir(p); if (!d) return -1;
    for (struct dirent *e; !r && (e = readdir(d));) {
        if (!strcmp(e->d_name, ".") || !strcmp(e->d_name, "..")) continue;
        char q[4300]; snprintf(q, sizeof q, "%s/%s", p, e->d_name); r = nftw(q, fn, nfd, flags);
    }
    closedir(d);
    return r ? r : fn(p, &st, FTW_DP, &w);
}
#define syscall(...) (errno = ENOSYS, -1)   // no RENAME_EXCHANGE: the journal, as on shared storage
#define SYS_renameat2 0
#endif
