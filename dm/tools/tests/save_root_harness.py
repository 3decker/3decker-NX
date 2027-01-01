"""The save code of a host (hle_fs.c with plat_android.c's journal) cut out of its sources and built for this computer, with the SDK, logs and locks around it stood in. Shared by
test_save_root.py of dm and s2."""
import os
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent

HEAD = r'''
#ifdef _WIN32
#include "posix_on_windows.h"
struct statvfs { unsigned long f_bavail, f_frsize; };
static int statvfs(const char *p, struct statvfs *v) { (void)p; (void)v; return -1; }
static ssize_t pwrite(int fd, const void *b, size_t n, off_t at) { return _lseek(fd, at, SEEK_SET) < 0 ? -1 : _write(fd, b, (unsigned)n); }
#ifndef EDQUOT
#define EDQUOT 122
#endif
#define geteuid() 0
#define dirfd(d) 0
#define unlinkat(d, n, f) (-1)
#else
#define _GNU_SOURCE
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <ftw.h>
#include <limits.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/statvfs.h>
#include <sys/xattr.h>
#include <time.h>
#include <unistd.h>
static int t_exchange(const char *a, const char *b);   // renameat2(RENAME_EXCHANGE), with EXCHANGE=1 in the environment: storage that has it (the app's own); else shared storage, which has not
#define T_EX(n, x, a, y, b, f) t_exchange(a, b)
#define syscall(...) T_EX(__VA_ARGS__)
#define SYS_renameat2 0
#endif
#include <pthread.h>
#include <stdarg.h>
#include <stdatomic.h>
// Each call that changes the disk is counted: STOP_AT=<n> ends the process before the n-th, as a kill there would; fail_unlink names a file that cannot be deleted
static long steps, stop_at = -1; static const char *fail_unlink;
// full_at / full_n: from that change on, so many calls that write or make something answer ENOSPC. bad_name: what is made under a path holding it answers bad_e (bad_how: 'o' the
// open, 't' the file's size, 'a' its guest name, 'r' a rename to it, 'l' the listing of that folder). lie_unlink: a file whose delete answers yes and does nothing. skip_name: a name left out of the next skip_n listings. cut_name: the listing of a folder whose path ends so stops with EIO after one name
static long full_at = -1, full_n = 1L << 40; static const char *bad_name, *lie_unlink, *skip_name, *cut_name; static int bad_e, bad_how = 'o', skip_n, cut_left; static DIR *cut_dir;
// tight: no room is left for as long as this path is there
static const char *tight;
static int full(void) { if (tight && !access(tight, F_OK)) { errno = ENOSPC; return 1; } if (full_at >= 0 && steps >= full_at && steps < full_at + full_n) { errno = ENOSPC; return 1; } return 0; }
static int bad(const char *p, int how) { if (bad_name && bad_how == how && strstr(p, bad_name)) { errno = bad_e; return 1; } return 0; }
static char t_opened[1200]; static const char *bad_stat;   // bad_stat: a path under it cannot be looked up (EIO) once the journal has begun
static int t_lstat(const char *p, struct stat *st) { if (bad_stat && strstr(p, bad_stat) && strstr(t_opened, ".pend")) { errno = EIO; return -1; } return lstat(p, st); }
// power: the folder a stop takes the power from too: a file whose bytes were written and not synced since is left empty
static char power[1000]; static ino_t unsynced[4096]; static int n_unsynced;
static void wrote(int fd, int synced) {
    struct stat s; int i = 0; if (!*power || fstat(fd, &s)) return; while (i < n_unsynced && unsynced[i] != s.st_ino) i++;
    if (synced) { if (i < n_unsynced) unsynced[i] = unsynced[--n_unsynced]; } else if (i == n_unsynced && i < 4096) unsynced[n_unsynced++] = s.st_ino;
}
static int lost(const char *p, const struct stat *s, int f, struct FTW *w) { (void)w; for (int i = 0; f == FTW_F && i < n_unsynced; i++) if (unsynced[i] == s->st_ino) { close(open(p, O_WRONLY | O_TRUNC)); break; } return 0; }
static void step(void) { if (++steps == stop_at) { if (*power) nftw(power, lost, 16, FTW_PHYS); _exit(77); } }
// trace: once set, each change to the disk and each fsync is written to it, in order ("<what>\t<path>"). sync_at / sync_n: so many fsyncs from that one on answer EIO
static FILE *trace; static long syncs, sync_at = -1, sync_n = 1; static int last_fd = -1; static char last_path[1200];
static void did(const char *what, const char *p) { if (trace) { fprintf(trace, "%s\t%s\n", what, p); fflush(trace); } }
static int t_fsync(int fd) { syncs++; if (sync_at >= 0 && syncs >= sync_at && syncs < sync_at + sync_n) { errno = EIO; return -1; } int r = fsync(fd); if (!r) wrote(fd, 1), did("sync", fd == last_fd ? last_path : "?"); return r; }
static int bad(const char *p, int how);
static int t_rename(const char *a, const char *b) { step(); if (bad(b, 'r')) return -1; int r = rename(a, b); if (!r) did("from", a), did("to", b); return r; }
static int t_exchange(const char *a, const char *b) {
#if !defined(_WIN32) && defined(RENAME_EXCHANGE)
    if (getenv("EXCHANGE")) { step(); if (bad(b, 'r') || bad(a, 'r') || bad(a, 'o') || bad(b, 'o')) return -1; int r = renameat2(AT_FDCWD, a, AT_FDCWD, b, RENAME_EXCHANGE); if (!r) did("swap", a), did("swap", b); step(); return r; }   // (a stop right after it too: it may be the last change there is)
#endif
    (void)a; (void)b; errno = ENOSYS; return -1;
}
static int t_unlink(const char *a) { step(); if (bad(a, 'u')) return -1; if (fail_unlink && strstr(a, fail_unlink)) { errno = EIO; return -1; } if (lie_unlink && strstr(a, lie_unlink)) return 0; int r = unlink(a); if (!r) did("gone", a); return r; }
static int t_rmdir(const char *a) { step(); if (bad(a, 'd')) return -1; int r = rmdir(a); if (!r) did("gone", a); return r; }
static int t_mkdir(const char *a, int m) { step(); (void)m; if (full() || bad(a, 'o')) return -1; int r = mkdir(a, m); if (!r) did("made", a); return r; }
static int t_remove(const char *a) { struct stat st; step(); if (bad(a, 'u')) return -1; int r = !lstat(a, &st) && S_ISDIR(st.st_mode) ? rmdir(a) : unlink(a); if (!r) did("gone", a); return r; }
static ssize_t t_write(int fd, const void *b, size_t n) { step(); if (full()) return -1; if (fd == last_fd) did("write", last_path); wrote(fd, 0); return write(fd, b, n); }
static ssize_t t_pwrite(int fd, const void *b, size_t n, off_t at) { return full() ? -1 : pwrite(fd, b, n, at); }
static int t_open(const char *p, int f, ...) {
    int m = 0; if (f & O_CREAT) { va_list v; va_start(v, f); m = va_arg(v, int); va_end(v); step(); if (full()) return -1; snprintf(t_opened, sizeof t_opened, "%s", p); }
    if ((f & (O_CREAT | O_WRONLY | O_RDWR)) && bad(p, f & O_CREAT ? 'o' : 'w')) return -1;
    int fd = open(p, f, m); last_fd = fd; snprintf(last_path, sizeof last_path, "%s", p); if (fd >= 0 && (f & O_CREAT)) did("made", p); return fd;
}
// foreign: a path holding it is another user's: its mode cannot be changed. 'x': how a guest name that cannot be set is asked for (bad_how)
static const char *foreign; static int t_chmod(const char *p, int m) { size_t l = strlen(p); if (foreign && strstr(p, foreign) && (l < 7 || strcmp(p + l - 7, ".dm-own"))) { errno = EPERM; return -1; } return chmod(p, (mode_t)m); }
static int t_lsetxattr(const char *p, const char *k, const void *v, size_t n, int f) { return bad(p, 'x') ? -1 : lsetxattr(p, k, v, n, f); }
// bad_how 'c': the file opened last, whose close fails though it is closed; 'n': what cannot list its attributes
static int t_close(int fd) { int b = fd == last_fd && bad(last_path, 'c'), e = errno, r = close(fd); if (b) errno = e; return b ? -1 : r; }
static ssize_t t_llistxattr(const char *p, char *o, size_t n) { return bad(p, 'n') ? -1 : llistxattr(p, o, n); }
static int t_ftruncate(int fd, off_t n) { return bad(t_opened, 't') ? -1 : ftruncate(fd, n); }
static DIR *t_opendir(const char *p) {
    DIR *d = bad(p, 'l') ? NULL : opendir(p); size_t l = strlen(p), k = cut_name ? strlen(cut_name) : 0;
    if (d && k && l >= k && !strcmp(p + l - k, cut_name)) cut_dir = d, cut_left = 1; else if (d == cut_dir) cut_dir = NULL;
    return d;
}
static struct dirent *t_readdir(DIR *d) { struct dirent *e = readdir(d); if (d == cut_dir && e && strcmp(e->d_name, ".") && strcmp(e->d_name, "..") && !cut_left--) { cut_left = 0; errno = EIO; return NULL; } if (e && skip_name && skip_n > 0 && !strcmp(e->d_name, skip_name)) { skip_n--; e = readdir(d); } return e; }
#undef rename
#undef mkdir
#undef fsync
#define fsync t_fsync
#define rename t_rename
#define unlink t_unlink
#define rmdir t_rmdir
#define mkdir t_mkdir
#define remove t_remove
#define write t_write
#define pwrite t_pwrite
#undef open
#define open t_open
#undef close
#define close t_close
#define llistxattr t_llistxattr
#define ftruncate t_ftruncate
#undef chmod
#define chmod t_chmod
#define lsetxattr t_lsetxattr
#define readdir t_readdir
#define opendir t_opendir
#undef lstat
#define lstat t_lstat
typedef uint32_t Result;
typedef struct romfs_img romfs_img;
static struct { int fs; } g_flag;
static int dm_ss_on(void) { return 0; }   // save states off, as they are by default (hle_savestate.h)
#ifndef F_DUPFD_CLOEXEC
#define F_DUPFD_CLOEXEC 0
#define fcntl(...) (-1)
#endif
#define RES_OK 0u
#define RES_FAIL 0xffffu
static int reds, notices;
static _Atomic uint64_t g_save_commits, g_last_commit_ns;
#define LOG(...) (reds += !strncmp(LOG_1(__VA_ARGS__, 0), "[RED]", 5), getenv("SHOW") ? (fprintf(stderr, __VA_ARGS__), fprintf(stderr, "\n")) : 0)
#define LOG_1(a, ...) a
#define LOGQ(g, ...) LOG(__VA_ARGS__)
#define die(...) (fprintf(stderr, __VA_ARGS__), exit(9))
#define HLE_NOTE(s) ((void)0)
#define HLE_FORCE(mangled, why, ret, cname, ...) static ret cname(__VA_ARGS__) __attribute__((unused)); static ret cname(__VA_ARGS__)
#define PLAT_ENOATTR ENODATA
#define DM_GAME_ID "test"
static void dm_thread_service_request(void) {}
static void dm_thread_save_request(void) {}
static uint64_t plat_clock_ns(int c) { (void)c; static uint64_t t; return t += 1000; }
static void save_sync_committed(void) {}
static void dm_mod_save_commit_extra(const char *n, const char *d) { (void)n; (void)d; }
static const char *dm_mod_rom_redirect(const char *r) { (void)r; return NULL; }
static int nup_is_spec(const char *p) { (void)p; return 0; }
static int pn_nsp_is_spec(const char *p) { (void)p; return 0; }
static int nx_image_is_spec(const char *p) { (void)p; return 0; }
static int nup_fd_spec(const char *p, int *fd) { (void)p; (void)fd; return 0; }
static romfs_img *img_open(const char *p) { (void)p; return NULL; }
static void romfs_image_close(romfs_img *m) { (void)m; }
static int img_slot_alloc(romfs_img *m) { (void)m; return -1; }
static int img_path(const char *p, int *mi, int64_t *k) { (void)p; (void)mi; (void)k; return 0; }
static int users = 1; static int dm_account_users(void) { return users; }
static void img_slot_detach(int s) { (void)s; }
static void *guest_sym(const char *n) { (void)n; return NULL; }
static const char *envdir(const char *var, const char *rel, char *buf, size_t n) { (void)rel; (void)buf; (void)n; return getenv(var); }
int plat_rename_swap(const char *a, const char *b);
uint64_t plat_room(const char *p);
int plat_save_grouped(const char *b), plat_save_regroup(const char *b);
int plat_can_exchange(const char *b, const char *tmp), plat_tree_update(const char *from, const char *to, int sync);
int plat_delta_copy(const char *from, const char *base, const char *to, int *n), plat_delta_swap(const char *a, const char *b);
void plat_swap_recover(const char *b);
int plat_clone_tree(const char *from, const char *to);
int plat_clone_changed(const char *from, const char *base, const char *to);
int plat_update_tree(const char *from, const char *to);
static const char *xname(const char *k) { static __thread char x[256]; snprintf(x, sizeof x, "user.%s", k); return x; }   // (as plat_android.c: Linux keeps only user. names)
static ssize_t plat_getxattr(const char *p, const char *k, void *b, size_t n) { return lgetxattr(p, xname(k), b, n); }
static int plat_setxattr(const char *p, const char *k, const void *b, size_t n) { return lsetxattr(p, xname(k), b, n, 0); }
static int plat_removexattr(const char *p, const char *k) { return bad(p, 'a') ? -1 : lremovexattr(p, xname(k)); }
'''

MAIN = r'''
static int checks, fails;
#define CHECK(c, msg) do { checks++; if (!(c)) { fails++; fprintf(stderr, "FAIL: %s (line %d)\n", msg, __LINE__); } } while (0)
static char S[900];
static void host(char *o, size_t n, const char *rel) { snprintf(o, n, "%s/%s", S, rel); }
static int is(const char *rel, const char *want) {   // the committed file rel holds want; NULL: there is none
    char p[1100], b[64] = {0}; host(p, sizeof p, rel); FILE *f = fopen(p, "rb"); if (!f) return !want;
    size_t n = fread(b, 1, sizeof b - 1, f); fclose(f); return want && n == strlen(want) && !memcmp(b, want, n);
}
static Result put(const char *path, const char *text) {   // the game's write: CreateFile, then its bytes in the file the mount gives
    char hp[1024]; Result r = h_fs_CreateFile(path, 0); if (r && r != RES_PATH_EXISTS) return r;
    { PATH_LOCK(); if (!host_path_ex(path, hp, sizeof hp, NULL, 0)) return RES_FAIL; }
    int fd = -1, txn = in_txn_dir(hp); if ((r = open_file(&fd, path, MODE_WRITE))) return r;
    r = ftruncate(fd, 0) || write(fd, text, strlen(text)) != (ssize_t)strlen(text); if (r) save_poison_txn(txn, errno);   // as h_fs_SetFileSize and h_fs_WriteFile do
    close(fd); return r ? RES_FAIL : RES_OK;
}
static int has(const char *path) { char hp[1024]; PATH_LOCK(); return host_path_ex(path, hp, sizeof hp, NULL, 0); }
static Result mount_save(void) { return mount_ex("save", S, 0, 1, 0); }
static void restart(void) { memset(g_mnt, 0, sizeof g_mnt); g_nmnt = 0; }   // a new process: the mount table is empty, the disk as it was
static void make_old(void) { mount_save(); put("save:/a", "old"); h_fs_CreateDirectory("save:/d"); put("save:/d/b", "old b"); put("save:/z", "old z"); h_fs_Commit("save"); }
static int old_whole(void) { return is("a", "old") && is("d/b", "old b") && is("z", "old z") && is("n", NULL) && is("e/f", NULL); }
static int new_whole(void) { return is("a", "new") && is("n", "new n") && is("d/b", NULL) && is("z", NULL); }
static int edit_whole(int z) { return is("a", "new") && is("d/b", "new b") && is("e/f", "new f") && is("z", z ? "old z" : NULL); }
static int none(void) { return is("a", NULL) && is("d/b", NULL) && is("z", NULL) && is("n", NULL); }
static void afresh(void) { h_fs_DeleteDirRec("save:/"); put("save:/a", "new"); put("save:/n", "new n"); h_fs_Commit("save"); }

static void all(const char *tmp) {
    static Result (*const erase[])(const char *) = {h_fs_DeleteDirRec, h_fs_CleanDirRec};
    static const char *const roots[] = {"save:/", "save://", "save:/."};
    CHECK(mount_save() == RES_OK && g_mnt[0].commit[0] && !g_mnt[0].ro, "the save is mounted with a transaction");
    restart(); make_old(); CHECK(old_whole(), "a save is committed");
    for (int k = 0; k < 6; k++) {
        CHECK(erase[k & 1](roots[k / 2]) == RES_OK, "the root is emptied");
        CHECK(!has("save:/a") && !has("save:/d") && has("save:/"), "nothing is left in it and it is still there");
        CHECK(old_whole(), "the committed save is whole until the Commit");
        CHECK(h_fs_DeleteDir(roots[k / 2]) == RES_OK && has("save:/"), "DeleteDirectory of an empty root");
        CHECK(put("save:/a", "new") == RES_OK && put("save:/n", "new n") == RES_OK, "files are made in it again");
        CHECK(h_fs_Commit("save") == RES_OK && new_whole(), "and committed");
        CHECK(h_fs_DeleteDir(roots[k / 2]) == RES_DIR_NOT_EMPTY, "DeleteDirectory of a root with entries");
        restart(); CHECK(mount_save() == RES_OK && has("save:/n") && !has("save:/z") && new_whole(), "the next start reads what was committed");
        CHECK(h_fs_DeleteFile("save:/n") == RES_OK && put("save:/a", "old") == RES_OK && h_fs_CreateDirectory("save:/d") == RES_OK && put("save:/d/b", "old b") == RES_OK
              && put("save:/z", "old z") == RES_OK && h_fs_Commit("save") == RES_OK && old_whole(), "back to the first save");
    }
    // no Commit after the delete: the save committed last comes back
    CHECK(h_fs_DeleteDirRec("save:/") == RES_OK && put("save:/a", "new") == RES_OK, "deleted and written");
    restart(); CHECK(mount_save() == RES_OK && has("save:/z") && old_whole(), "a stop before the Commit keeps the old save");
    // a file that cannot be deleted: the Commit after it is refused, the save stays, and the next one goes through
    for (int k = 0; k < 2; k++) {
        fail_unlink = "/b"; int n = notices, r = reds;
        CHECK(erase[k]("save:/") != RES_OK && reds > r, "emptying the root fails and says so"); fail_unlink = NULL;
        CHECK(has("save:/"), "the root is still there");
        put("save:/n", "half"); CHECK(h_fs_Commit("save") != RES_OK && notices == n + 1 && old_whole(), "the Commit after it is refused: the old save is whole, and the player is told");
        CHECK(has("save:/a") && has("save:/d/b") && !has("save:/n"), "the game reads the old save again");
        CHECK(h_fs_Commit("save") == RES_OK && old_whole(), "the next Commit goes through");
    }
    // a second name of the same save, a folder below the root, and renames
    CHECK(mount_ex("alias", S, 0, 1, 0) == RES_OK && h_fs_DeleteDirRec("alias:/d") == RES_OK && !has("save:/d") && old_whole(), "a folder below the root goes as before");
    CHECK(h_fs_RenameDir("save:/", "save:/moved") != RES_OK && has("save:/a") && !has("save:/moved"), "the root is not renamed");
    CHECK(h_fs_DeleteDirRec("alias:/") == RES_OK && has("save:/") && !has("save:/a") && old_whole(), "by its second name");
    CHECK(h_fs_DeleteDirRec("save:/gone") == RES_PATH_NOT_FOUND, "a missing folder");
    CHECK(h_fs_Commit("save") == RES_OK && none(), "an emptied save is committed as the game asked");
    restart(); make_old(); CHECK(old_whole(), "and written again");
    // a save that could only be mounted read-only is never emptied
    setenv("DM_TEST_FS_FAILAT", "mountclone", 1); char w[1100]; snprintf(w, sizeof w, "%s.work", S); restart(); rm_tree(w);
    CHECK(mount_save() == RES_OK && g_mnt[0].ro, "a failed clone mounts the save read-only"); setenv("DM_TEST_FS_FAILAT", "", 1);
    CHECK(h_fs_DeleteDirRec("save:/") != RES_OK && h_fs_CleanDirRec("save:/") != RES_OK && h_fs_DeleteDir("save:/") != RES_OK && old_whole(), "and nothing in it is deleted");
    // cache storage: mounted, it keeps its folder; not mounted, it goes
    char c[1100]; struct stat st; restart(); setenv("DM_TEMP", tmp, 1);
    CHECK(h_fs_MountCache("cache", 3) == RES_OK && put("cache:/x", "x") == RES_OK && h_fs_DeleteCache(3) == RES_OK && !has("cache:/x"), "a mounted storage is emptied");
    CHECK(put("cache:/y", "y") == RES_OK, "and takes files after that");
    restart(); h_fs_DeleteCache(3); cache_dir(3, c, sizeof c); CHECK(lstat(c, &st) != 0, "one that is not mounted goes with its folder");
}
#define N(a) ((int)(sizeof(a) / sizeof *(a)))
static const char *last_listed(void) {   // of what the work folder holds: a delete of all that fails there has deleted something before, in whatever order the storage lists
    static char n[300]; char w[1100]; snprintf(w, sizeof w, "%s.work", S); DIR *d = opendir(w); for (struct dirent *e; d && (e = readdir(d));) if (e->d_name[0] != '.') snprintf(n, sizeof n, "/%s", e->d_name);
    if (d) closedir(d); return strcmp(n, "/d") ? n : "/b";
}
static void clean(void) { bad_stat = bad_name = lie_unlink = fail_unlink = skip_name = cut_name = NULL; cut_dir = NULL; bad_how = 'o'; skip_n = 0; }
// A Commit that must be refused: the save committed last is whole, the player is told, and saving goes on
static void refused(const char *what) {
    int n = notices; clean();
    CHECK(h_fs_Commit("save") != RES_OK && notices == n + 1 && old_whole(), what);
    CHECK(has("save:/a") && has("save:/d/b") && has("save:/z"), "the game reads the old save again");
    CHECK(put("save:/n", "new n") == RES_OK && h_fs_Commit("save") == RES_OK && is("n", "new n") && is("z", "old z"), "and the next change is committed");
    CHECK(h_fs_DeleteFile("save:/n") == RES_OK && h_fs_Commit("save") == RES_OK && old_whole(), "and undone");
}
static void remount(void) { h_fs_Unmount("save"); CHECK(mount_save() == RES_OK && !g_mnt[0].ro, "unmounted and mounted again"); }
static void failures(void) {
    static const int storage[] = {ENOSPC, EIO, EMFILE, ENFILE, ENOMEM, EROFS}, name[] = {EINVAL, ENAMETOOLONG, EILSEQ, ENOTSUP, EPERM, EACCES};
    make_old(); CHECK(old_whole(), "a save");
    // the root deleted, the file or folder that follows cannot be made, and the game commits without looking
    for (int k = 0; k < N(storage); k++) for (const char *how = "otawm"; *how; how++) {
        CHECK(h_fs_DeleteDirRec("save:/") == RES_OK, "all deleted");
        if (*how == 'w') h_fs_CreateFile("save:/a", 0);   // made, but it cannot be opened to write
        bad_name = "/a"; bad_e = storage[k]; bad_how = *how == 'm' ? 'o' : *how;
        CHECK((*how == 'm' ? h_fs_CreateDirectory("save:/a") : put("save:/a", "new")) != RES_OK, "the game is told");
        refused("a file that the storage failed to make: the Commit is refused");
    }
    // so does a rename: the file written beside the old one does not get its name ('r' the rename, 'a' the guest name with the rename undone, 'l' the new folder, 'f' the old one)
    for (int k = 0; k < N(storage); k++) for (const char *how = "ralf"; *how; how++) {
        CHECK(h_fs_DeleteDirRec("save:/") == RES_OK && h_fs_CreateDirectory("save:/d") == RES_OK && put("save:/tmp", "new") == RES_OK && put("save:/d/tmp", "new") == RES_OK, "all deleted, the new files written");
        bad_e = storage[k]; bad_how = *how == 'f' ? 'l' : *how; bad_name = *how == 'l' || *how == 'f' ? ".work/d" : *how == 'a' ? "/a" : ".work/a";
        CHECK(h_fs_RenameFile(*how == 'f' ? "save:/d/tmp" : "save:/tmp", *how == 'l' ? "save:/d/a" : "save:/a") != RES_OK, "a rename that fails"); clean();
        CHECK(has("save:/tmp") && has("save:/d/tmp") && !has("save:/a") && !has("save:/d/a"), "moves nothing");
        refused("and the Commit after it is refused");
    }
    // a failed rename that is an answer changes nothing: another filesystem, a refused name, a missing source, a name that is there
    static const int answer[] = {EXDEV, EINVAL, ENAMETOOLONG, ENOTSUP, EPERM, EACCES};
    for (int k = 0; k < N(answer) + 3; k++) {
        int n = notices; CHECK(put("save:/n", "new n") == RES_OK, "a file");
        if (k < N(answer)) { bad_name = ".work/x"; bad_e = answer[k]; bad_how = 'r'; CHECK(h_fs_RenameFile("save:/n", "save:/x") != RES_OK, "a refused rename"); clean(); }
        else if (k == N(answer)) CHECK(h_fs_RenameFile("save:/no", "save:/x") == RES_PATH_NOT_FOUND, "a missing source");
        else if (k == N(answer) + 1) CHECK(h_fs_RenameFile("save:/n", "save:/a") == RES_PATH_EXISTS && h_fs_RenameDir("save:/d", "save:/a") == RES_PATH_EXISTS, "a destination that exists");
        else CHECK(h_fs_RenameFile("save:/n", "save:/no/x") == RES_PATH_NOT_FOUND, "a destination without its folder");
        CHECK(h_fs_Commit("save") == RES_OK && notices == n && is("n", "new n") && is("a", "old") && is("x", NULL) && is(".dm-probe", NULL), "does not stop the save");
        CHECK(h_fs_RenameFile("save:/n", "save:/x") == RES_OK && h_fs_Commit("save") == RES_OK && is("x", "new n") && is("n", NULL), "nor the rename that follows");
        CHECK(h_fs_DeleteFile("save:/x") == RES_OK && h_fs_Commit("save") == RES_OK && old_whole(), "back");
    }
    // between two saves it is the one that goes without the file that is refused; the other still has it
    { char o[1100]; snprintf(o, sizeof o, "%s-2", S); CHECK(mount_ex("other", o, 0, 1, 0) == RES_OK && put("other:/m", "moved") == RES_OK && h_fs_Commit("other") == RES_OK, "a second save");
      CHECK(put("other:/m", "moved 2") == RES_OK && h_fs_DeleteDirRec("save:/") == RES_OK, "changes in both"); bad_name = ".work/a"; bad_how = 'r'; bad_e = ENOSPC;
      CHECK(h_fs_RenameFile("other:/m", "save:/a") != RES_OK, "a rename from one to the other"); clean(); CHECK(h_fs_Commit("other") == RES_OK && has("other:/m"), "the source's Commit goes through");
      refused("the destination's does not"); h_fs_Unmount("other"); }
    // an emptied save dropped at Unmount whose new work directory cannot be made: read-only until the next Unmount, not for good
    CHECK(h_fs_DeleteDirRec("save:/") == RES_OK, "all deleted"); h_fs_Unmount("save"); setenv("DM_TEST_FS_FAILAT", "mountclone:2", 1); char w[1100]; snprintf(w, sizeof w, "%s.work", S);   // without it the Switch 1 host brings the old one up to date and clones nothing
    for (int k = 0; k < 2; k++) {
        rm_tree(w); int n = notices; CHECK(mount_save() == RES_OK && notices == n + 1 && has("save:/a") && !has("save:/n") && put("save:/n", "x") != RES_OK && old_whole(), "read-only, and the player is told"); h_fs_Unmount("save");
    }
    setenv("DM_TEST_FS_FAILAT", "", 1); CHECK(mount_save() == RES_OK && put("save:/n", "new n") == RES_OK && h_fs_Commit("save") == RES_OK && is("n", "new n") && is("a", "old") && is("z", "old z"), "the next mount tries again and saves");
    h_fs_Unmount("save"); restart(); setenv("DM_TEST_FS_FAILAT", "mountclone:3", 1); rm_tree(w); CHECK(mount_save() == RES_OK && g_mnt[0].ro && has("save:/n"), "read-only once more, it lists what was saved since"); h_fs_Unmount("save");
    setenv("DM_TEST_FS_FAILAT", "", 1); CHECK(mount_save() == RES_OK && h_fs_DeleteFile("save:/n") == RES_OK && h_fs_Commit("save") == RES_OK && old_whole(), "back");
    bad_name = ".work"; bad_e = EACCES; CHECK(h_fs_DeleteDirRec("save:/") == RES_OK && h_fs_CreateFile("save:/a", 4) != RES_OK, "a folder that takes no file at all any more");
    refused("is a failure of the storage too");
    // a name the filesystem refuses: the game is told, and everything else it saves is committed, at once and every time
    for (int k = 0; k < N(name); k++) for (int m = 0; m < 2; m++) {
        bad_name = "/bad"; bad_e = name[k]; int n = notices;
        CHECK((m ? h_fs_CreateDirectory("save:/bad") : h_fs_CreateFile("save:/bad", 4)) != RES_OK, "a refused name");
        CHECK(put("save:/n", "new n") == RES_OK && h_fs_Commit("save") == RES_OK && notices == n && is("n", "new n") && is("a", "old") && is(".dm-probe", NULL), "does not stop the save");
        CHECK(h_fs_DeleteFile("save:/n") == RES_OK && h_fs_Commit("save") == RES_OK && old_whole(), "again and again");
    }
    clean();
    // answers that are part of normal play
    CHECK(h_fs_CreateFile("save:/a", 4) == RES_PATH_EXISTS && h_fs_CreateDirectory("save:/d") == RES_PATH_EXISTS && h_fs_CreateFile("save:/no/x", 4) == RES_PATH_NOT_FOUND
          && h_fs_DeleteDirRec("save:/no") == RES_PATH_NOT_FOUND && h_fs_DeleteDirRec("save:/a") != RES_OK && h_fs_DeleteDir("save:/d") == RES_DIR_NOT_EMPTY && h_fs_DeleteFile("save:/no") == RES_PATH_NOT_FOUND, "probes");
    CHECK(put("save:/n", "new n") == RES_OK && h_fs_Commit("save") == RES_OK && is("n", "new n"), "do not taint the save");
    h_fs_DeleteFile("save:/n"); h_fs_Commit("save"); CHECK(old_whole(), "back");
    // the root deleted and not committed, then Unmount
    for (int k = 0; k < 4; k++) {
        if (k == 3) CHECK(mount_ex("alias", S, 0, 1, 0) == RES_OK, "a second name of the save");
        if (k == 2) { fail_unlink = last_listed(); h_fs_DeleteDirRec("save:/"); clean(); } else CHECK((k & 1 ? h_fs_CleanDirRec : h_fs_DeleteDirRec)("save:/") == RES_OK, "all deleted");
        if (k == 3) { h_fs_Unmount("save"); CHECK(!has("alias:/a"), "still so under the other name"); h_fs_Unmount("alias"); CHECK(mount_save() == RES_OK, "mounted again"); } else remount();
        CHECK(has("save:/a") && has("save:/d/b") && has("save:/z"), "the next mount starts from the committed save");
        CHECK(put("save:/n", "new n") == RES_OK && h_fs_Commit("save") == RES_OK && is("a", "old") && is("d/b", "old b") && is("z", "old z") && is("n", "new n"), "and a small write does not publish an emptied one");
        CHECK(h_fs_DeleteFile("save:/n") == RES_OK && h_fs_Commit("save") == RES_OK && old_whole(), "undone");
    }
    // every other Unmount keeps what was not committed, as it did (one user)
    CHECK(put("save:/n", "new n") == RES_OK && h_fs_DeleteDirRec("save:/d") == RES_OK, "changes"); remount();
    CHECK(has("save:/n") && !has("save:/d") && h_fs_Commit("save") == RES_OK && is("n", "new n") && is("d/b", NULL), "are kept over an Unmount and committed after it");
    CHECK(h_fs_DeleteDirRec("save:/") == RES_OK && put("save:/a", "x") == RES_OK && h_fs_Commit("save") == RES_OK && put("save:/n", "new n") == RES_OK, "a commit after the delete"); remount();
    CHECK(has("save:/n") && h_fs_Commit("save") == RES_OK && is("a", "x") && is("n", "new n") && is("z", NULL), "ends it: later changes are kept again");
    h_fs_DeleteDirRec("save:/"); h_fs_Commit("save"); CHECK(none() && h_fs_DeleteDirRec("save:/") == RES_OK && put("save:/a", "first") == RES_OK, "an empty root 'deleted'"); remount();
    CHECK(has("save:/a") && h_fs_Commit("save") == RES_OK && is("a", "first"), "changes nothing either");
    users = 2; put("save:/a", "lost"); remount(); CHECK(h_fs_Commit("save") == RES_OK && is("a", "first"), "with two users an Unmount drops what was not committed"); users = 1;
    restart(); { char p[1100]; host(p, sizeof p, "a"); rm_tree(S); } make_old(); CHECK(old_whole(), "a save again");
    // a folder below the root deleted in part; and one whose delete changed nothing (which the Switch 2 host refuses too: the storage did not do what the game asked)
#ifdef DM_S2
    const int nothing = 0;
#else
    const int nothing = 1;
#endif
    CHECK(put("save:/d/c", "old c") == RES_OK && h_fs_Commit("save") == RES_OK, "two files in a folder");
    for (int k = 0; k < 4; k++) {
        fail_unlink = k & 1 ? "/c" : "/b"; Result r = (k / 2 ? h_fs_CleanDirRec : h_fs_DeleteDirRec)("save:/d"); int b = has("save:/d/b"), c = has("save:/d/c"); clean();
        CHECK(r != RES_OK, "a delete that fails"); int n = notices; r = h_fs_Commit("save");
        CHECK(b && c && nothing ? r == RES_OK && notices == n : r != RES_OK && notices == n + 1, "refused when it deleted something");
        CHECK(is("d/b", "old b") && is("d/c", "old c") && is("a", "old"), "never half a folder in the committed save");
        CHECK(h_fs_Commit("save") == RES_OK, "and saving goes on");
    }
    CHECK(h_fs_DeleteFile("save:/d/c") == RES_OK && h_fs_Commit("save") == RES_OK && old_whole(), "back");
    // a listing that leaves a name out, and a delete that did nothing
    skip_name = "z"; skip_n = 1; CHECK(h_fs_DeleteDirRec("save:/") == RES_OK && !has("save:/z"), "the root is listed again"); clean();
    CHECK(put("save:/a", "new") == RES_OK && put("save:/n", "new n") == RES_OK && h_fs_Commit("save") == RES_OK && new_whole(), "and nothing of the old save is left in the new one");
    h_fs_DeleteDirRec("save:/"); make_old(); CHECK(old_whole(), "back");
    // a new file that cannot be looked up in the middle of a commit is not a missing one: the commit fails, and the next start finishes it
    CHECK(put("save:/a", "new") == RES_OK, "a change"); bad_stat = ".new/a"; CHECK(h_fs_Commit("save") != RES_OK || getenv("EXCHANGE"), "a commit that cannot read its new file fails (an exchange reads none)"); clean(); restart(); mount_save();
    CHECK((is("a", "old") || is("a", "new")) && is("d/b", "old b") && is("z", "old z"), "and loses neither version"); put("save:/a", "old"); h_fs_Commit("save"); CHECK(old_whole(), "back");
    // a folder whose listing stops on an error is not a shorter folder: what was not listed is neither left out of a new version nor of the folder the game works in
    { static const char *const cut[] = {".work", ".work/d", ".new"};
      CHECK(put("save:/d/c", "old c") == RES_OK && h_fs_Commit("save") == RES_OK, "two files in a folder");
      for (int k = 0; k < 3; k++) {
          CHECK(put("save:/a", "new") == RES_OK, "a change"); cut_name = cut[k]; Result r = h_fs_Commit("save"); clean();
          CHECK(is("d/b", "old b") && is("d/c", "old c") && is("z", "old z") && (r == RES_OK || is("a", "old") || k == 2), "a commit whose listing stops loses nothing"); CHECK(k == 2 || r != RES_OK, "and is refused");
          h_fs_Commit("save"); CHECK(is("a", "new") && is("d/b", "old b") && is("d/c", "old c") && is("z", "old z"), "the next one goes through"); put("save:/a", "old"); CHECK(h_fs_Commit("save") == RES_OK && is("a", "old"), "back");
      }
      char w2[1100]; snprintf(w2, sizeof w2, "%s.work", S); restart(); rm_tree(w2); cut_name = "/save"; if (strlen(S) > 5 && strcmp(S + strlen(S) - 5, "/save")) cut_name = strrchr(S, '/'); CHECK(mount_save() == RES_OK && g_mnt[0].ro, "a save that cannot be listed whole at its mount is mounted read-only"); clean();
      put("save:/a", "new"); h_fs_Commit("save"); CHECK(is("d/b", "old b") && is("d/c", "old c") && is("z", "old z"), "and nothing of it is lost");
      restart(); mount_save(); put("save:/a", "old"); h_fs_DeleteFile("save:/d/c"); CHECK(h_fs_Commit("save") == RES_OK && old_whole(), "back"); }
    lie_unlink = "/z"; CHECK(h_fs_DeleteDirRec("save:/") != RES_OK, "what is still there is a failure"); refused("and the Commit after it is refused");
    // a commit that stops half way in the committed folder (its journal stays), then a write that fails: the game's folder is not made again from that half
    { char hb[1100]; snprintf(hb, sizeof hb, "%s/d/b", S); CHECK(old_whole() && put("save:/a", "new") == RES_OK && put("save:/d/b", "new b") == RES_OK, "two changes");
      bad_name = hb; bad_e = EIO; bad_how = 'r'; CHECK(h_fs_Commit("save") != RES_OK || getenv("EXCHANGE"), "a commit stopped between them");
      save_poison_txn(g_mnt[0].txn_root, EIO); CHECK(h_fs_Commit("save") != RES_OK, "a failed write: refused"); clean();
      for (int k = 0; k < 3 && h_fs_Commit("save") != RES_OK; k++) { }
      CHECK(is("a", "new") && is("d/b", "new b") && is("z", "old z"), "the next commit that goes through holds both changes, not one");
      put("save:/a", "old"); put("save:/d/b", "old b"); CHECK(h_fs_Commit("save") == RES_OK && old_whole(), "back"); }
}
// Saves that are not to be written, and two saves committed together
static Result mount_two(const char *name, char *o, size_t n) { snprintf(o, n, "%s-2", S); return mount_ex(name, o, 0, 1, 0); }
static int in(const char *dir, const char *rel, const char *want) { char was[900]; strcpy(was, S); snprintf(S, sizeof S, "%s", dir); int r = is(rel, want); strcpy(S, was); return r; }
static void own_rename_ro(void) {   // a rename into a save that fell back to read-only
    char o[1100]; make_old(); restart(); CHECK(mount_two("other", o, sizeof o) == RES_OK && put("other:/m", "moved") == RES_OK && h_fs_CreateDirectory("other:/dir") == RES_OK && h_fs_Commit("other") == RES_OK, "a second save");
    char w[1100]; snprintf(w, sizeof w, "%s.work", S); rm_tree(w);
    setenv("DM_TEST_FS_FAILAT", "mountclone:2", 1); CHECK(mount_save() == RES_OK && g_mnt[1].ro, "the first is mounted read-only"); setenv("DM_TEST_FS_FAILAT", "", 1);
    CHECK(h_fs_RenameFile("other:/m", "save:/n") == RES_FAIL && h_fs_RenameDir("other:/dir", "save:/dir") == RES_FAIL && h_fs_RenameFile("other:/m", "save:/d/n") == RES_FAIL, "nothing is moved into it");
    CHECK(h_fs_RenameFile("other:/m", "save:/a") == RES_PATH_EXISTS, "a name that is there is answered as such");
    CHECK(old_whole() && is("dir", NULL) && is("d/n", NULL) && has("other:/m") && has("other:/dir"), "both stay as they were");
    int n = notices; CHECK(put("other:/m", "moved 2") == RES_OK && h_fs_Commit("other") == RES_OK && notices == n && in(o, "m", "moved 2"), "and the other save goes on");
}
static void text(const char *p, const char *t) { FILE *f = fopen(p, "wb"); if (f) { fputs(t, f); fclose(f); } }
static void own_leftover(void) {   // a folder in the way of a transaction that the app may not empty (another user's): set aside by another name, and saving goes on
    static const char *const way[] = {".new", ".work"}; char d[1100], f[1200], aside[1200]; struct stat st; make_old();
    for (int k = 0; k < 2; k++) {
        restart(); snprintf(d, sizeof d, "%s%s", S, way[k]); rm_tree(d); mkdir(d, 0755); snprintf(f, sizeof f, "%s/stuck", d); text(f, "foreign"); if (k) { snprintf(f, sizeof f, "%s/x", d); mkdir(f, 0755); }
        bad_name = "stuck"; bad_e = EACCES; bad_how = 'u'; int n = notices;
        CHECK(mount_save() == RES_OK && !g_mnt[0].ro && notices == n && old_whole(), "the save mounts writable and the player is told nothing");
        snprintf(aside, sizeof aside, "%s.stale-0", d); CHECK(!k || in(aside, "stuck", "foreign") || !lstat(d, &st), "what could not be deleted is kept under another name");
        if (!k) CHECK(in(aside, "stuck", "foreign") && lstat(d, &st), "what could not be deleted is kept under another name");
        CHECK(put("save:/a", "new") == RES_OK && h_fs_Commit("save") == RES_OK && is("a", "new"), "and a Commit goes through"); clean(); make_old();
    }
    restart(); CHECK(mount_save() == RES_OK && !g_mnt[0].ro, "mounted"); snprintf(d, sizeof d, "%s.new", S); mkdir(d, 0755); snprintf(f, sizeof f, "%s/stuck", d); text(f, "second");
    bad_name = "stuck"; bad_e = EACCES; bad_how = 'u'; int n = notices;
    CHECK(put("save:/a", "new") == RES_OK && h_fs_Commit("save") == RES_OK && is("a", "new") && notices == n, "one that appears later does not stop a Commit");
    snprintf(aside, sizeof aside, "%s.stale-1", d); CHECK(in(aside, "stuck", "second"), "and takes the next free name"); clean();
}
#ifdef DM_S2
static long writes_to(const char *t, const char *what, const char *end) { long n = 0; char l[2600]; FILE *f = fopen(t, "rb"); while (f && fgets(l, sizeof l, f)) { l[strcspn(l, "\n")] = 0; size_t a = strlen(what), b = strlen(l), c = strlen(end); n += !strncmp(l, what, a) && b >= c && !strcmp(l + b - c, end); } if (f) fclose(f); return n; }
// Whether .pend1 goes only right after a sync of the folder that holds the markers, and the next change only after another: a sync that failed is not in the trace
static int marker_order(const char *t) {
    char l[2600], up[1100]; int synced = 0, gone = 0, good = 1, two = 0; snprintf(up, sizeof up, "sync\t%s", S); *strrchr(up, '/') = 0; FILE *f = fopen(t, "rb");
    while (f && fgets(l, sizeof l, f)) {
        l[strcspn(l, "\n")] = 0; if (!strcmp(l, up)) { synced = 1; continue; }
        two |= !strncmp(l, "made\t", 5) && strstr(l, ".pend2"); const int pend1 = two && !strncmp(l, "gone\t", 5) && strstr(l, ".pend1");   // (before .pend2 it is a Commit given up)
        if ((pend1 || gone) && !synced) good = 0;
        gone = pend1; synced = 0;
    }
    if (f) fclose(f); return good;
}
static void own_delta(void) {   // a Commit that only adds and changes files copies those alone; one that needs more copies the save whole
    char t[1100], w[1200], x[1200]; struct stat st, was; snprintf(t, sizeof t, "%s.trace", S); make_old();
#define COMMIT(what) do { trace = fopen(t, "wb"); CHECK(h_fs_Commit("save") == RES_OK && !notices, what); fclose(trace); trace = NULL; } while (0)
    snprintf(x, sizeof x, "%s/z", S); lstat(x, &was);
    put("save:/a", "changed"); put("save:/z", "old z"); h_fs_CreateDirectory("save:/new"); h_fs_CreateDirectory("save:/new/in"); put("save:/new/in/f", "f"); h_fs_CreateDirectory("save:/bare"); COMMIT("a few changes");
    CHECK(is("a", "changed") && is("z", "old z") && is("d/b", "old b") && is("new/in/f", "f"), "the save is the new version"); snprintf(w, sizeof w, "%s/bare", S); CHECK(!lstat(w, &st) && S_ISDIR(st.st_mode), "with its empty folder");
    CHECK(writes_to(t, "made\t", ".new/a") == 1 && writes_to(t, "made\t", ".new/new/in/f") == 1 && !writes_to(t, "made\t", ".new/z") && !writes_to(t, "made\t", ".new/d/b") && !writes_to(t, "made\t", ".pend1"), "only what changed is copied");
    CHECK(!lstat(x, &st) && st.st_ino == was.st_ino, "a file written again with the same bytes stays");
    COMMIT("no change"); CHECK(!writes_to(t, "sync\t", "") && !writes_to(t, "made\t", ""), "writes nothing");
    put("save:/a", "CHANGED"); COMMIT("the same size in the same moment"); CHECK(is("a", "CHANGED"), "is seen");
    put("save:/a", ""); COMMIT("a file emptied"); CHECK(is("a", ""), "is empty"); put("save:/a", "back"); COMMIT("and filled"); CHECK(is("a", "back"), "again");
    CHECK(h_fs_DeleteFile("save:/z") == RES_OK && h_fs_CreateDirectory("save:/z") == RES_OK && put("save:/z/in", "in") == RES_OK, "a folder in place of a file"); COMMIT("committed"); CHECK(is("z/in", "in") && writes_to(t, "made\t", ".new/d/b") == 1, "whole");
    int marked = 0; for (int n = 1; n < 12; n++) {   // each fsync of a Commit failing: with the marker or its name not on the storage the save is not touched
        char v[16]; snprintf(v, sizeof v, "s%d", n); put("save:/s", "s"); CHECK(h_fs_Commit("save") == RES_OK, "set up"); put("save:/s", v); sync_at = syncs + n; trace = fopen(t, "wb"); Result r = h_fs_Commit("save"); fclose(trace); trace = NULL; sync_at = -1; notices = 0;
        if (r != RES_OK && writes_to(t, "made\t", ".pend2") && !writes_to(t, "to\t", "/s")) { snprintf(w, sizeof w, "%s.pend2", S); marked++; CHECK(is("s", "s") && lstat(w, &st), "the save is as it was, with no marker"); }
        put("save:/s", v); CHECK(h_fs_Commit("save") == RES_OK && is("s", v) && is("d/b", "old b"), "the next one goes through");
    }
    CHECK(marked == 2, "both syncs of the marker count");
    for (int n = 1, r = 1; r && n < 60; n++) {   // the same with the whole journal, of a Commit that deletes
        char v[16]; snprintf(v, sizeof v, "w%d", n); put("save:/s", "s"); put("save:/gone", "g"); CHECK(h_fs_Commit("save") == RES_OK, "set up"); put("save:/s", v); h_fs_DeleteFile("save:/gone");
        sync_at = syncs + n; trace = fopen(t, "wb"); h_fs_Commit("save"); fclose(trace); trace = NULL; r = syncs >= sync_at; sync_at = -1; notices = 0;
        CHECK(marker_order(t), "no marker goes, and nothing moves, before the other's name is on the storage"); put("save:/s", v); if (has("save:/gone")) h_fs_DeleteFile("save:/gone");
        CHECK(h_fs_Commit("save") == RES_OK && is("s", v) && is("gone", NULL) && is("d/b", "old b"), "the next one goes through");
    }
    h_fs_DeleteDirRec("save:/new/in"); COMMIT("a folder deleted"); snprintf(w, sizeof w, "%s/new/in", S); CHECK(lstat(w, &st) && is("d/b", "old b") && is("a", "back"), "goes, and nothing else");
    setenv("DM_TEST_FS_FAILAT", "", 1); snprintf(w, sizeof w, "%s/d", S); chmod(w, 0555);   // not the app's to write in (root may)
    put("save:/d/b", "new b"); trace = fopen(t, "wb"); h_fs_Commit("save"); fclose(trace); trace = NULL; chmod(w, 0755);
    CHECK(!geteuid() || writes_to(t, "made\t", ".new/a") == 1, "a folder of another user: the save is copied whole, so that the folder itself can be replaced");
    restart(); CHECK(mount_save() == RES_OK && is("d/b", "new b") && is("a", "back"), "and nothing is lost");
}
static void own_spare(void) {   // on storage that exchanges folders: the save is one whole version or the other, and from the second Commit on only what differs from the one before last is written
    char t[1100], w[1200], x[1200]; struct stat st, was; snprintf(t, sizeof t, "%s.trace", S); make_old(); restart(); mount_save(); snprintf(x, sizeof x, "%s.new", S);
    COMMIT("no change"); CHECK(!writes_to(t, "sync\t", "") && !writes_to(t, "write\t", "") && lstat(x, &st), "writes nothing and leaves nothing");
    put("save:/a", "one"); COMMIT("the first"); CHECK(writes_to(t, "write\t", ".new/d/b") == 1 && is("a", "one") && in(x, "a", "old"), "copies the save whole and keeps the version it took out");
    put("save:/a", "two"); h_fs_CreateDirectory("save:/e"); put("save:/e/f", "f"); h_fs_DeleteFile("save:/z"); COMMIT("the second");
    CHECK(writes_to(t, "write\t", ".new/a") == 1 && writes_to(t, "write\t", ".new/e/f") == 1 && writes_to(t, "write\t", "") == 2, "writes what changed only");
    CHECK(is("a", "two") && is("e/f", "f") && is("d/b", "old b") && is("z", NULL), "the save is the new version"); CHECK(in(x, "a", "one") && in(x, "z", "old z"), "the other one is as it was");
    COMMIT("no change"); CHECK(!writes_to(t, "sync\t", "") && !writes_to(t, "write\t", ""), "writes nothing");
    put("save:/a", "TWO"); COMMIT("the third"); CHECK(is("a", "TWO") && is("e/f", "f") && is("z", NULL) && is("d/b", "old b"), "catches up with the two before it");
    snprintf(w, sizeof w, "%s/d/b", S); lstat(w, &was); put("save:/d/b", "old b"); COMMIT("the same bytes"); CHECK(!lstat(w, &st) && st.st_ino == was.st_ino, "are no change");
    for (int k = 0; k < 2; k++) {   // the copy fails half way: the save stays, and the next one starts afresh
        bad_name = ".new/e"; bad_e = EIO; bad_how = 'o'; put("save:/a", "no"); put("save:/e/f", k ? "no!" : "no"); int n = notices; CHECK(h_fs_Commit("save") != RES_OK && notices == n + 1 && is("a", k ? "yes" : "TWO"), "a failed copy changes nothing"); clean();
        put("save:/a", "yes"); CHECK(h_fs_Commit("save") == RES_OK && is("a", "yes") && is("d/b", "old b") && is("e/f", k ? "no!" : "no"), "and the next one is whole"); notices = 0;
    }
    h_fs_DeleteFile("save:/a"); h_fs_CreateDirectory("save:/a"); put("save:/a/in", "in"); h_fs_DeleteDirRec("save:/e"); put("save:/e", "file"); COMMIT("a folder for a file and the reverse"); CHECK(is("a/in", "in") && is("e", "file"), "is the new version"); COMMIT("again");
    put("save:/d/b", "last"); COMMIT("and once more"); CHECK(is("a/in", "in") && is("e", "file") && is("d/b", "last"), "both versions caught up");
    restart(); CHECK(mount_save() == RES_OK && !g_mnt[0].ro && lstat(x, &st) && is("d/b", "last"), "the next start clears what was kept");
    for (int k = 0; k < 4; k++) {   // what was kept is gone, or another user's, or cannot be synced: the save is copied whole, never refused
        static const char *const why[] = {"deleted from outside", "its files cannot be deleted", "its folder takes no change", "its sync fails"}, *const as[] = {"k0", "k1", "k2", "k3"};
        put("save:/p", "-"); if (k == 2) chmod(S, 0555); COMMIT("one that keeps the version before"); CHECK(!lstat(x, &st), "it is there"); notices = 0;
        if (!k) rm_tree(x);
        if (k == 1) { bad_name = ".new/p"; bad_e = EACCES; bad_how = 'u'; }
        if (k == 3) sync_at = syncs + 1;
        put("save:/p", as[k]); COMMIT(why[k]); clean(); sync_at = -1;
        CHECK(is("p", as[k]) && is("a/in", "in") && is("d/b", "last") && is("e", "file"), "the save is the new version, whole"); CHECK((k == 2 && !geteuid()) || (writes_to(t, "write\t", ".new/d/b") == 1 && writes_to(t, "sync\t", ".new/d/b") == 1), "copied whole and synced");
        snprintf(w, sizeof w, "%s.new.stale-0", S); chmod(w, 0755); CHECK(k != 1 || !lstat(w, &st), "what could not be deleted is kept under another name"); rm_tree(w); chmod(x, 0755);
        put("save:/p", "+"); COMMIT("and the next"); CHECK(is("p", "+") && writes_to(t, "write\t", "") == 1, "writes what changed only");
    }
    put("save:/p", "1"); COMMIT("kept again");   // a full storage: what is kept goes, and the game's write goes through
    { char hp[1100]; int fd; host_path("save:/p", hp, sizeof hp, NULL); fd = open(hp, O_WRONLY); atomic_store(&g_ftxn[fd], 1); tight = x;
      CHECK(h_fs_WriteFile(FH_OUT(fd), 0, "2", 1, NULL) == RES_OK && !atomic_load(&g_mnt[0].poison) && lstat(x, &st), "a write on a full storage"); atomic_store(&g_ftxn[fd], 0); close(fd); }
    tight = NULL; COMMIT("and its Commit"); CHECK(is("p", "2") && writes_to(t, "write\t", ".new/d/b") == 1, "whole"); tight = x; CHECK(h_fs_CreateDirectory("save:/g") == RES_OK && lstat(x, &st), "a folder"); tight = NULL; COMMIT("committed"); CHECK(!lstat(x, &st), "kept");
    tight = x; CHECK(h_fs_CreateFile("save:/h", 0) == RES_OK && lstat(x, &st), "a file"); tight = NULL; COMMIT("committed too"); CHECK(is("h", "") && !lstat(x, &st), "kept");
    tight = x; save_poison(ENOSPC); CHECK(h_fs_Commit("save") != RES_OK && !atomic_load(&g_mnt[0].poison) && lstat(x, &st), "the work folder is made again in the room of what was kept"); notices = 0; tight = NULL;
    put("save:/p", "3"); COMMIT("the next one"); CHECK(is("p", "3") && is("d/b", "last") && is("h", ""), "is whole");
#undef COMMIT
}
// A random play of saves, folders, renames and deletes with a Commit now and then, for every state a Commit can find what it works with in. <save>.log has the save each Commit was given
// ("try") and the one it left ("ok"); fault 1: some find the storage full, 2: some find it failing
static uint64_t tree_sum; static size_t tree_root;
static int sum_cb(const char *p, const struct stat *s, int f, struct FTW *w) {
    (void)s; (void)w; uint64_t h = 0xcbf29ce484222325ull; for (const char *c = p + tree_root; *c; c++) h = (h ^ (uint8_t)*c) * 0x100000001b3ull;
    h = (h ^ (f == FTW_F)) * 0x100000001b3ull; FILE *i = f == FTW_F ? fopen(p, "rb") : NULL; for (int c; i && (c = getc(i)) != EOF;) h = (h ^ (uint8_t)c) * 0x100000001b3ull;
    if (i) fclose(i); tree_sum += h * (h >> 7 | 1); return 0;
}
static uint64_t sum(const char *p) { tree_sum = 0; tree_root = strlen(p); nftw(p, sum_cb, 16, FTW_PHYS); return tree_sum; }
static void note(const char *k, uint64_t h) { char p[1100]; snprintf(p, sizeof p, "%s.log", S); FILE *f = fopen(p, "a"); fprintf(f, "%s %llx\n", k, (unsigned long long)h); fclose(f); }
static int fuzz(unsigned seed, long stop, int fault) {
    static const char *const at[] = {"/a", "/b", "/A", "/d", "/d/x", "/d/y", "/d/s", "/d/s/q", "/e", "/e/f", "/e/f/z", "/Name", "/name", "/v"}; static char text[70000]; char w[1100]; snprintf(w, sizeof w, "%s.work", S);
#define R(n) (((seed = seed * 1103515245u + 12345u) >> 16) % (n))
    mount_save(); steps = 0; stop_at = stop; snprintf(power, sizeof power, "%s", S); *strrchr(power, '/') = 0; note("ok", sum(S)); const int big = R(2);
    for (int i = 0; i < 250; i++) {
        char p[64], q[64]; snprintf(p, sizeof p, "save:%s", at[R(14)]); snprintf(q, sizeof q, "save:%s", at[R(14)]); snprintf(text, sizeof text, "%04d", i % 3 ? i : 0); if (big && !R(5)) { memset(text, 'a' + i % 26, 66000); text[66000] = 0; }
        const unsigned what = R(13);
        if (what < 5) put(p, text); else if (what == 5) h_fs_RenameFile(p, q); else if (what == 6) h_fs_RenameDir(p, q); else if (what == 7) h_fs_CreateDirectory(p); else if (what == 8) h_fs_DeleteFile(p);
        else if (what == 9) { if (!R(3)) h_fs_DeleteDirRec(R(4) ? p : "save:/"); }
        else if (atomic_load(&g_mnt[0].poison)) h_fs_Commit("save");
        else {
            const uint64_t h = sum(w); note("try", h); const int f = fault && !R(3); if (f && fault == 1) full_at = steps + R(25), full_n = R(2) ? 1 : 1000000; if (f && fault == 2) sync_at = syncs + 1 + R(8), sync_n = R(2) ? 1 : 1000000;
            const Result r = h_fs_Commit("save"); full_at = sync_at = -1; const uint64_t now = sum(S); if (r != RES_OK) { note("no", now); if (!f) return 21; } else { note("ok", now); if (now != h) return 20; }
        }
    }
#undef R
    printf("%ld\n", steps); return 0;
}
#endif
static void own_restore_left(void) {   // the launcher was stopped in a restore: its set file is there, and maybe a copy with a marker for one part only
    char dev[1000], set[1100], copy[1100], neu[1100], pend[1100], w[1100], f[1200]; struct stat st;
    snprintf(dev, sizeof dev, "%s_device", S); snprintf(set, sizeof set, "%s.restore-set", S); snprintf(copy, sizeof copy, "%s.restore", S);
    snprintf(neu, sizeof neu, "%s.new", S); snprintf(pend, sizeof pend, "%s.pend1", S); snprintf(w, sizeof w, "%s.work", S);
    make_old(); CHECK(mount_ex("dev", dev, 0, 1, 0) == RES_OK && put("dev:/m", "old m") == RES_OK && h_fs_Commit("dev") == RES_OK, "a save and its device save");
    for (int k = 0; k < 2; k++) {
        restart(); text(set, "names"); mkdir(copy, 0755); snprintf(f, sizeof f, "%s/a", copy); text(f, "restored");
        if (k) { mkdir(neu, 0755); snprintf(f, sizeof f, "%s/a", neu); text(f, "journal"); text(pend, ""); }
        int n = notices; CHECK(mount_save() == RES_OK && g_mnt[0].ro && notices == n + 1, "the save is mounted read-only and the player is told");
        CHECK(mount_ex("dev", dev, 0, 1, 0) == RES_OK && g_mnt[1].ro && notices == n + 2, "and so is its device save");
        CHECK(has("save:/a") && has("dev:/m") && put("save:/n", "x") != RES_OK && put("dev:/m", "x") != RES_OK && h_fs_DeleteDirRec("save:/") != RES_OK, "both are read, neither written");
        h_fs_Commit("save"); h_fs_Commit("dev"); CHECK(old_whole() && in(dev, "m", "old m"), "both stay as they were");
        CHECK(!lstat(set, &st) && in(copy, "a", "restored") && (!k || (!lstat(pend, &st) && in(neu, "a", "journal"))), "and so does what the launcher needs to finish");
        unlink(set); unlink(pend); rm_tree(neu); rm_tree(copy);   // (the launcher's recovery, seen from here)
        restart(); CHECK(mount_save() == RES_OK && !g_mnt[0].ro && mount_ex("dev", dev, 0, 1, 0) == RES_OK && !g_mnt[1].ro, "without it both can be written");
        CHECK(put("save:/n", "new n") == RES_OK && h_fs_Commit("save") == RES_OK && is("n", "new n") && h_fs_DeleteFile("save:/n") == RES_OK && h_fs_Commit("save") == RES_OK && old_whole(), "and are");
    }
    // another save's unfinished restore, a folder of a similar name included, is no concern of this one
    char o[1100]; snprintf(f, sizeof f, "%s-2.restore-set", S); text(f, "names"); restart();
    CHECK(mount_save() == RES_OK && !g_mnt[0].ro && mount_two("other", o, sizeof o) == RES_OK && g_mnt[1].ro, "only the save it names");
}
static void own_commit_list(void) {   // nn::fs::Commit(names, count)
    char o[1100], c[1100]; make_old(); CHECK(mount_two("other", o, sizeof o) == RES_OK && put("other:/m", "old m") == RES_OK && h_fs_Commit("other") == RES_OK && mount_ex("alias", S, 0, 1, 0) == RES_OK, "two saves, one with two names");
    snprintf(c, sizeof c, "%s.cache", S); CHECK(mount_ex("cache", c, 0, 0, 0) == RES_OK && mount_ex("rom", S, 1, 0, 0) == RES_OK, "a storage without a transaction, and one that is read-only");
    const char *const all[] = {"save", "cache", "other", "alias", "save"}, *const rev[] = {"other", "save"}, *const gone[] = {"save", "other", "no"}, *const nul[] = {"save", NULL}, *const ro[] = {"save", "rom"};
    CHECK(h_fs_CommitList(all, -1) != RES_OK && h_fs_CommitList(NULL, 1) != RES_OK && h_fs_CommitList(all, 0) == RES_OK, "counts");
    CHECK(put("save:/n", "new n") == RES_OK && put("other:/m", "new m") == RES_OK, "a change in each");
    uint64_t was = g_save_commits;
    CHECK(h_fs_CommitList(gone, 3) != RES_OK && h_fs_CommitList(nul, 2) != RES_OK && h_fs_CommitList(ro, 2) != RES_OK && old_whole() && in(o, "m", "old m") && g_save_commits == was, "a list with a name that cannot be committed writes nothing");
    CHECK(h_fs_CommitList(all, 5) == RES_OK && is("n", "new n") && in(o, "m", "new m") && g_save_commits == was + 2, "both are saved, each once");
    restart(); CHECK(mount_save() == RES_OK && mount_two("other", o, sizeof o) == RES_OK && has("save:/n") && has("other:/m"), "and are there at the next start");
    CHECK(h_fs_DeleteFile("save:/n") == RES_OK && put("other:/m", "old m") == RES_OK && h_fs_CommitList(rev, 2) == RES_OK && old_whole() && in(o, "m", "old m"), "in any order");
    // a failed write in one of them, first or last in the list: neither is written, the player is told once, and the good one keeps its change for the next Commit
    for (int k = 0; k < 2; k++) {
        const char *const l[] = {k ? "save" : "other", k ? "other" : "save"};
        CHECK(put("save:/n", "new n") == RES_OK && put("other:/m", "half") == RES_OK, "changes"); { PATH_LOCK(); save_poison_txn(in_txn_dir(g_mnt[1].dir), ENOSPC); }
        int n = notices; CHECK(h_fs_CommitList(l, 2) != RES_OK && notices == n + 1 && old_whole() && in(o, "m", "old m"), "a failed write in one refuses both");
        CHECK(has("save:/n") && put("other:/m", "new m") == RES_OK && h_fs_CommitList(l, 2) == RES_OK && notices == n + 1 && is("n", "new n") && in(o, "m", "new m"), "the next one saves both");
        CHECK(h_fs_DeleteFile("save:/n") == RES_OK && put("other:/m", "old m") == RES_OK && h_fs_CommitList(l, 2) == RES_OK && old_whole() && in(o, "m", "old m"), "back");
    }
    // the storage fails in the second one: the game is told, each save is whole, and the next one saves both
    CHECK(put("save:/n", "new n") == RES_OK && put("other:/m", "new m") == RES_OK, "changes"); bad_name = "-2.new"; bad_e = ENOSPC;
    { const char *const l[] = {"save", "other"}; CHECK(h_fs_CommitList(l, 2) != RES_OK && is("n", "new n") && is("a", "old") && in(o, "m", "old m"), "the second one fails"); clean();
      CHECK(h_fs_CommitList(l, 2) == RES_OK && is("n", "new n") && in(o, "m", "new m"), "and is saved by the next"); }
}
static int lists(int argc, char **argv) {   // <save folder> [STOP_AT [FULL_AT [FULL_N]]]: both saves changed and committed together, stopped before one change to the disk; then the next start. 0: each is whole
    const char *const l[] = {"save", "other"}; char o[1100]; snprintf(o, sizeof o, "%s-2", S);
    if (!strcmp(argv[1], "list")) {
        mount_save(); mount_two("other", o, sizeof o); put("other:/m", "old m"); h_fs_Commit("other"); put("save:/a", "new"); h_fs_DeleteFile("save:/z"); put("other:/m", "new m"); put("other:/k", "new k");
        steps = 0; stop_at = argc > 3 ? atol(argv[3]) : -1; if (argc > 4) full_at = atol(argv[4]); if (argc > 5) full_n = atol(argv[5]);
        return h_fs_CommitList(l, 2) != RES_OK;
    }
    mount_save(); mount_two("other", o, sizeof o); if (g_mnt[0].ro || g_mnt[1].ro) return 14;
    int a = is("a", "new") && is("z", NULL) && is("d/b", "old b") ? 1 : old_whole() ? 0 : 9, b = in(o, "m", "new m") && in(o, "k", "new k") ? 1 : in(o, "m", "old m") && in(o, "k", NULL) ? 0 : 9;
    return a == 9 || b == 9 || b > a ? 13 : 10 + a + b;   // 10 both old, 11 the first new, 12 both new
}
#ifdef DM_S2
static void own_deletes(void) {   // a delete the storage refused; the game does not look and commits
    static const int storage[] = {EIO, ENOSPC, EROFS, EMFILE, ENOMEM}, name[] = {EPERM, EACCES, EINVAL, ENAMETOOLONG, ENOTSUP};
    make_old(); CHECK(h_fs_CreateDirectory("save:/v") == RES_OK && h_fs_Commit("save") == RES_OK && old_whole(), "a save");
    for (int k = 0; k < N(storage); k++) for (int m = 0; m < 6; m++) {   // a file, an empty folder, a folder and its contents, one emptied; then the folder that cannot be listed to find the name
        CHECK(put("save:/n", "half") == RES_OK, "a change beside it"); bad_e = storage[k];
        if (m < 4) { bad_name = m == 0 ? ".work/a" : m == 1 ? ".work/v" : ".work/d"; bad_how = m == 1 ? 'd' : 'u'; } else { bad_name = ".work"; bad_how = 'l'; }
        Result r = m == 0 || m == 4 ? h_fs_DeleteFile("save:/a") : m == 1 || m == 5 ? h_fs_DeleteDir("save:/v") : m == 2 ? h_fs_DeleteDirRec("save:/d") : h_fs_CleanDirRec("save:/d"); clean();
        CHECK(r != RES_OK && r != RES_PATH_NOT_FOUND && r != RES_DIR_NOT_EMPTY, "the game is told, and not that it is gone");
        refused("a delete the storage refused: the Commit is refused");
    }
    // the reading of a folder stops on an error: the name after it is not "not found", for a delete, a new file nor a look
    int seen = 0; { char q[1100]; for (const char *const *f = (const char *const[]){"a", "d", "z", "v", NULL}; *f; f++) { snprintf(q, sizeof q, "save:/%s", *f);
        { char hp[1024]; cut_name = ".work"; PATH_LOCK(); errno = 0; int ok = host_path_ex(q, hp, sizeof hp, NULL, 0), e = errno; clean(); CHECK(ok || e == EIO, "found, or not read: never missing"); seen += !ok; } } }
    CHECK(seen == 3, "one name is read before the listing stops"); cut_name = ".work"; CHECK(put("save:/new", "x") != RES_OK, "no new file in a folder that cannot be read"); refused("nor a Commit after it");
    // a refusal of the name, or of an entry the app may not delete in a folder it can write, is an answer: it never stops the save
    CHECK(put("save:/keep", "keep") == RES_OK && h_fs_Commit("save") == RES_OK, "a file");
    for (int k = 0; k < N(name); k++) {
        bad_name = ".work/keep"; bad_e = name[k]; bad_how = 'u'; int n = notices; CHECK(h_fs_DeleteFile("save:/keep") != RES_OK, "a refused delete"); clean();
        CHECK(put("save:/n", "new n") == RES_OK && h_fs_Commit("save") == RES_OK && notices == n && is("n", "new n") && is("keep", "keep"), "does not stop the save");
        CHECK(h_fs_DeleteFile("save:/n") == RES_OK && h_fs_Commit("save") == RES_OK, "nor the next");
    }
    // the answers of a console
#ifndef _WIN32   // (unlink of a folder: EISDIR or EPERM there, EACCES on Windows)
    CHECK(h_fs_DeleteFile("save:/d") == RES_PATH_NOT_FOUND, "a folder is no file");
#endif
    int n = notices; CHECK(put("save:/n", "new n") == RES_OK && h_fs_DeleteFile("save:/no") == RES_PATH_NOT_FOUND && h_fs_DeleteFile("save:/no/x") == RES_PATH_NOT_FOUND && h_fs_DeleteDir("save:/d") == RES_DIR_NOT_EMPTY
          && h_fs_DeleteDir("save:/no") == RES_PATH_NOT_FOUND && h_fs_DeleteDir("save:/a") != RES_OK && h_fs_DeleteDirRec("save:/no") == RES_PATH_NOT_FOUND && h_fs_DeleteDirRec("save:/a") != RES_OK && h_fs_CleanDirRec("save:/no") == RES_PATH_NOT_FOUND && h_fs_CleanDirRec("save:/a") != RES_OK, "probes");
    CHECK(h_fs_Commit("save") == RES_OK && notices == n && is("n", "new n"), "do not taint the save");
}
#endif
static int play(unsigned seed) {   // a game that goes on whatever it is answered: files and folders made, moved within a save and between two, a temporary storage and the save, deleted, and committed by name and by list
    static const char *const at[] = {"/a", "/b", "/d", "/d/x", "/d/y", "/e", "/e/f/z", "/Name"}, *const mnt[] = {"save", "save", "other", "temp"}; char o[1100], t[1100]; snprintf(t, sizeof t, "%s.temp", S); mkdir(t, 0755);
    static const char *const one[] = {"save", "temp", "save"}, *const no[] = {"save", "no"};
    mount_save(); mount_two("other", o, sizeof o); mount_ex("temp", t, 0, 0, 0);
#define R(n) ((seed = seed * 1103515245u + 12345u) >> 16) % (n)
    for (int i = 0; i < 400; i++) {
        char p[64], q[64], text[32]; int k = R(4); snprintf(p, sizeof p, "%s:%s", mnt[k], at[R(8)]); k = R(4); snprintf(q, sizeof q, "%s:%s", mnt[k], at[R(8)]); snprintf(text, sizeof text, "text %d", i);
        const int what = R(16); long r = 0;
        switch (what) {
        case 0: case 1: case 2: case 3: r = put(p, text); break;
        case 4: case 5: case 6: r = h_fs_RenameFile(p, q); break;
        case 7: case 8: r = h_fs_RenameDir(p, q); break;
        case 9: r = h_fs_CreateDirectory(p); break;
        case 10: r = h_fs_DeleteFile(p); break;
        case 11: r = R(3) ? h_fs_DeleteDir(p) : h_fs_DeleteDirRec(p); break;
        case 12: r = h_fs_Commit("save"); break;
        case 13: r = h_fs_Commit("other"); break;
        case 14: r = h_fs_CommitList(one, 1 + R(3)); break;
        case 15: r = R(2) ? h_fs_CommitList(no, 2) : has(p); break;
        }
        printf("%d %s %s %lx\n", what, p, q, r);
    }
#undef R
    printf("%d notices, read-only %d %d\n", notices, g_mnt[0].ro, g_mnt[1].ro); return 0;
}
int main(int argc, char **argv) {   // <what> <save folder> [STOP_AT [FULL_AT [FULL_N]]]
    snprintf(S, sizeof S, "%s", argv[2]); for (char *p = S; *p; p++) if (*p == '\\') *p = '/';
    if (!strcmp(argv[1], "all")) { char t[1000]; snprintf(t, sizeof t, "%s.temp", S); all(t); fprintf(stderr, "%d checks, %d failed\n", checks, fails); return fails != 0; }
    if (!strcmp(argv[1], "failures")) { failures(); fprintf(stderr, "%d checks, %d failed\n", checks, fails); return fails != 0; }
    static const struct { const char *what; void (*run)(void); } own[] = {{"rename_ro", own_rename_ro}, {"restore_left", own_restore_left}, {"leftover", own_leftover}, {"commit_list", own_commit_list},
#ifdef DM_S2
        {"deletes", own_deletes}, {"delta", own_delta}, {"spare", own_spare},
#endif
    };
    for (int i = 0; i < N(own); i++) if (!strcmp(argv[1], own[i].what)) { own[i].run(); fprintf(stderr, "%d checks, %d failed\n", checks, fails); return fails != 0; }
    if (!strcmp(argv[1], "list") || !strcmp(argv[1], "looklist")) return lists(argc, argv);
#ifdef DM_S2
    if (!strcmp(argv[1], "fuzz")) return fuzz((unsigned)atol(argv[3]), atol(argv[4]), atoi(argv[5]));
    if (!strcmp(argv[1], "fuzzlook")) { if (mount_save() || g_mnt[0].ro) return 22; printf("%llx\n", (unsigned long long)sum(S)); return put("save:/zz", "after") || h_fs_Commit("save") || !is("zz", "after") ? 23 : 0; }
#endif
    if (!strcmp(argv[1], "play")) return play((unsigned)atol(argv[3]));
    if (!strcmp(argv[1], "make")) { make_old(); return !old_whole(); }
    if (!strcmp(argv[1], "afresh") || !strcmp(argv[1], "erase")) {   // the game's start after a mount: deletes all and writes on, stopped before one change to the disk
        mount_save(); steps = 0; stop_at = argc > 3 ? atol(argv[3]) : -1; if (argc > 4) full_at = atol(argv[4]); if (argc > 5) full_n = atol(argv[5]);
        if (argv[1][0] == 'a') afresh(); else { h_fs_DeleteDirRec("save:/"); h_fs_Commit("save"); }
        return 0;
    }
    if (!strncmp(argv[1], "edit", 4) || !strncmp(argv[1], "mixed", 5) || !strncmp(argv[1], "same", 4)) {   // a Commit of a few changes (mixed: a file deleted too; same: none), its steps counted
        // from the Commit on: 0 it succeeded, 1 it was refused and the player told, 2 it was refused, which only the game was told. SYNC_AT, SYNC_N: fsyncs that fail; TRACE: a file for what it does
        const char *e; mount_save();
        for (int k = strchr(argv[1], '2') ? 3 : 0; k; k--) { put("save:/a", k == 1 ? "old" : k == 2 ? "before" : "first"); put("save:/gone", k == 2 ? "gone" : ""); if (k != 2) h_fs_DeleteFile("save:/gone"); h_fs_Commit("save"); }   // edit2, mixed2, same2: not the first Commit of the run
        if (argv[1][0] != 's') { put("save:/a", "new"); put("save:/d/b", "new b"); h_fs_CreateDirectory("save:/e"); put("save:/e/f", "new f"); if (argv[1][0] == 'm') h_fs_DeleteFile("save:/z"); }
        steps = 0; stop_at = argc > 3 ? atol(argv[3]) : -1; if (argc > 4) full_at = atol(argv[4]); if (argc > 5) full_n = atol(argv[5]);
        if ((e = getenv("SYNC_AT"))) sync_at = atol(e);
        if ((e = getenv("SYNC_N"))) sync_n = atol(e);
        if ((e = getenv("TRACE"))) trace = fopen(e, "wb");
        syncs = 0; Result r = h_fs_Commit("save");
        return r == RES_OK ? 0 : notices ? 1 : 2;
    }
    if (!strcmp(argv[1], "open")) {   // the next start only reads: what it finds (as look), nothing written
        if (mount_save() || g_mnt[0].ro || has("save:/a") != !is("a", NULL) || has("save:/d/b") != !is("d/b", NULL)) return 14;
        return old_whole() ? 10 : new_whole() ? 11 : none() ? 12 : edit_whole(1) ? 16 : edit_whole(0) ? 17 : 13;
    }
    if (!strcmp(argv[1], "folders")) { make_old(); for (int i = 0; i < 30; i++) { char f[64]; snprintf(f, sizeof f, "save:/f%d", i); h_fs_CreateDirectory(f); strcat(f, "/x"); put(f, "x"); } return h_fs_Commit("save") != RES_OK; }
    if (!strcmp(argv[1], "look")) {   // the next start: 10 the old save, 11 the new one, 12 none, 13 a mix, 16 edit's, 17 mixed's
        steps = 0; stop_at = argc > 3 ? atol(argv[3]) : -1; if (mount_save() || g_mnt[0].ro) return 14;   // STOP_AT: this start is stopped too, in its recovery
        stop_at = -1;
        int r = old_whole() ? 10 : new_whole() ? 11 : none() ? 12 : edit_whole(1) ? 16 : edit_whole(0) ? 17 : 13;
        if (put("save:/a", "after") || h_fs_Commit("save") || !is("a", "after")) return 15;   // and saving goes on
        return r;
    }
    return 3;
}
'''


def between(s, a, b):
    i = s.index(a)
    return s[i:s.index(b, i + len(a))]


def source(host):
    fs = (host / 'hle_fs.c').read_text(encoding='utf-8')
    pl = (host / 'plat' / 'plat_android.c').read_text(encoding='utf-8')
    s1 = 'static int save_journal_pending(' in fs
    plat = between(pl, '// No copy-on-write clone on ext4', '// Linux keeps an application')
    parts = [between(fs, '#define IMG_H(', '\n') + '\n'] if '#define IMG_H(' in fs else []   # an image entry's handle is no save file (save_request_fd)
    parts += [between(fs, '#define RES_PATH_NOT_FOUND', 'typedef struct { char name[0x301]'), between(fs, '#define MAX_MOUNT', '\n') + '\n',
             fs[fs.rindex('typedef struct {', 0, fs.index('char name[32]; char dir[1024]')):fs.index('// DM_FSLOG=<file>')].replace(
                 'LOG("front_save_failed', 'notices++; LOG("front_save_failed'),
             between(fs, 'static int dm_fs_test_fail(', 'static int in_txn_dir'), between(fs, 'static int in_txn_dir', '\n') + '\n',
             between(fs, 'static int rm_tree(const char *p)', '\n') + '\n']
    if 'static int clear_leftover(' in fs: parts.append(between(fs, 'static int clear_leftover(', '// Reads and checks a RomFS image'))
    parts += [between(fs, 'static const char *fwd_slashes(', '// A path on an image mount')]
    parts += [between(fs, 'static int save_journal_pending(' if s1 else 'static romfs_img *mount_archive(', '// APFS is case-insensitive')]
    parts += [between(fs, '#define FS_GUEST_NAME', '// PEANUTS begin: check whether' if s1 else 'static int set_guest_name(')]
    if s1: parts.append(between(fs, 'static int is_save_mount_n(', '// PEANUTS end'))
    parts += [between(fs, 'static int set_guest_name(', '// A write-open of an SD card file' if s1 else 'static Result err_res(')]
    if s1: parts.append('static int sd_view_has(const char *p) { (void)p; return 0; }\n')
    parts += [between(fs, 'static Result err_res(', '// ---------- Mount'), between(fs, 'static const char *cache_dir(', '\n') + '\n',
              between(fs, 'HLE_FORCE("_ZN2nn2fs17MountCacheStorageEPKci"', 'HLE_FORCE("_ZN2nn2fs17MountCacheStorageEPKc"'),
              between(fs, 'static Result commit_mount_locked(' if s1 else 'enum { COMMIT_ERR_NONE', '// The overload with a CommitOption'),
              between(fs, '// ---------- Path operations', '// file data cache (a global'),
              between(fs, 'HLE_FORCE("_ZN2nn2fs15DeleteDirectoryEPKc"', 'HLE_FORCE("_ZN2nn2fs12GetEntryTypeE')]
    if not s1: parts.append(between(fs, '#define FH_OUT(', 'typedef struct {') + between(fs, 'HLE_FORCE("_ZN2nn2fs9WriteFileE', 'HLE_FORCE("_ZN2nn2fs11GetFileSizeE'))
    opened = between(fs, '    int w = mode &' if s1 else '    const int w = mode &', '    struct stat st; fstat(fd, &st);')   # OpenFile past its image mounts
    if 'static int own_synced(' in fs: parts.append(between(fs, 'static int own_synced(', 'HLE_FORCE('))   # (an earlier version has none)
    parts.append('static int sd_copy_up(const char *p, char *o, size_t n) { (void)p; (void)o; (void)n; return 0; }\n'
                 'static Result fs_missed(const char *p, Result r) { (void)p; return r; }\n'
                 'static Result open_file(int *out, const char *path, int mode) {\n' + opened + '    *out = fd; return RES_OK;\n}\n')
    if not s1: parts.append(between(fs, 'static int host_mounted(', 'HLE_FORCE('))
    parts.append(between(fs, '// 3DECKER-NX: with one user an Unmount leaves', '// ---------- Files'))
    return ('' if s1 else '#define DM_S2 1\n') + HEAD + '\n' + '\n'.join(parts) + '\n' + plat + MAIN


def build(host, d):
    (d / 'save.c').write_text(source(host), encoding='utf-8', newline='')
    r = subprocess.run(['cc', '-std=gnu11', '-w', '-O1', '-I', str(HERE), '-o', str(d / 'save'), str(d / 'save.c'), '-lpthread'], capture_output=True, text=True, encoding='utf-8', errors='replace')
    if r.returncode: raise AssertionError(r.stderr[-6000:])
    return str(d / 'save')


OLD, NEW, NONE, EDIT, MIXED = 10, 11, 12, 16, 17   # what the next start finds; 13 is a mix, 14 a save it cannot write, 15 a save that cannot be written again


class SaveRootTests:
    """The tests of one host: HOST is its folder (test_save_root.py of dm and s2)"""
    HOST = None
    REFUSED = {1}   # how a refused Commit ends: the player is told as well as the game

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(); cls.d = Path(cls.tmp.name); cls.exe = build(cls.HOST, cls.d)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    ENV = {}
    KINDS = ('edit', EDIT), ('mixed', MIXED), ('same', OLD)   # a Commit of a few changes, one that deletes too, one of none

    def run_(self, *a, **env):
        return subprocess.run([self.exe, *map(str, a)], env=dict(os.environ, **self.ENV, **{k: str(v) for k, v in env.items()}), capture_output=True, text=True, encoding='utf-8', errors='replace')

    def test_deleted_written_committed_and_mounted_again(self):
        r = self.run_('all', self.d / 'all'); self.assertEqual(r.returncode, 0, r.stderr)

    def test_failures_never_reach_the_committed_save_and_normal_play_is_not_refused(self):
        r = self.run_('failures', self.d / 'failures'); self.assertEqual(r.returncode, 0, r.stderr)

    def fresh(self, *name):
        s = self.d / '_'.join(map(str, name)) / 'save'; s.parent.mkdir(); self.assertEqual(self.run_('make', s).returncode, 0)
        return s

    def each(self, f, cases):
        with ThreadPoolExecutor(8) as p: return list(p.map(lambda c: f(*c), cases))

    def test_a_stop_anywhere_leaves_the_old_save_or_the_new_one(self):
        def one(what, n):
            s = self.fresh(what, n); stopped = self.run_(what, s, n).returncode == 77
            return stopped, self.run_('look', s).returncode
        for what, last in (('afresh', NEW), ('erase', NONE)):
            with self.subTest(what):
                found = self.each(one, [(what, n) for n in range(1, 60)]); seen = [x for stopped, x in found if stopped]
                self.assertTrue(found[0][0] and not found[-1][0], 'the stops cover the whole run')
                self.assertEqual(found[-1][1], last)
                self.assertEqual(set(seen), {OLD, last}, seen)
                self.assertEqual(seen, sorted(seen), 'once new, never old again')

    def test_a_second_stop_in_the_recovery(self):
        def one(what, n, m):
            s = self.fresh(what, 'then', n, m); self.run_(what, s, n)
            return (n, m), self.run_('look', s, m).returncode == 77, self.run_('look', s).returncode
        for what, last in (('afresh', NEW), ('erase', NONE)):
            with self.subTest(what):
                found = [x for x in self.each(one, [(what, n, m) for n in range(3, 40, 3) for m in range(1, 20, 2)]) if x[1]]
                self.assertTrue(found); self.assertEqual([x for x in found if x[2] not in (OLD, last)], [])

    def test_a_full_storage_leaves_the_old_save_or_the_new_one(self):
        def one(what, n, k):   # from the n-th change on, k calls find it full (the last case: all of them); the game does not look and commits
            s = self.fresh(what, 'full', n, k); self.run_(what, s, -1, n, k)
            return (n, k), self.run_('look', s).returncode
        for what, last in (('afresh', NEW), ('erase', NONE)):
            with self.subTest(what):
                found = self.each(one, [(what, n, k) for n in range(1, 40) for k in (1, 2, 1 << 30)])
                self.assertEqual([x for x in found if x[1] not in (OLD, last)], []); self.assertEqual({x[1] for x in found}, {OLD, last})

    def test_a_commit_of_a_few_changes_stopped_full_or_failing_at_any_step(self):
        """A stop before each change to the disk, a full storage from each on, and each fsync failing: a Commit that says it succeeded is there at the next start, one that failed
        says so, and the next start finds the old save or the new one, whole, and can go on saving"""
        def one(what, n, full, sync, k):
            s = self.fresh(what, n, full, sync, k); c = self.run_(what, s, n, full, k, **({'SYNC_AT': sync, 'SYNC_N': k} if sync > 0 else {})).returncode
            return (n, full, sync, k), c, self.run_('look', s).returncode
        for what, last in self.KINDS:
            with self.subTest(what):
                cases = [(n, -1, 0, 1) for n in range(1, 60)] + [(-1, n, 0, k) for n in range(0, 45) for k in (1, 2, 1 << 30)] + [(-1, -1, n, k) for n in range(1, 40) for k in (1, 2, 1 << 30)]
                found = self.each(one, [(what, *c) for c in cases])
                self.assertEqual([x for x in found if x[1] not in {0, 77} | self.REFUSED or x[2] not in (OLD, last) or (x[1] == 0 and x[2] != last)], [])
                ends = {x[1] for x in found if x[0][0] > 0}; self.assertEqual(ends | ({77} if what.startswith('same') else set()), {0, 77}, 'the stops cover the whole Commit')   # (no change may be no step at all)
                if not what.startswith('same'): self.assertEqual({x[2] for x in found if x[1] == 77}, {OLD, last})

    def test_a_second_stop_in_the_recovery_of_a_few_changes(self):
        def one(what, n, m):
            s = self.fresh(what, 'then', n, m); self.run_(what, s, n)
            return (n, m), self.run_('look', s, m).returncode == 77, self.run_('look', s).returncode
        for what, last in self.KINDS[:2]:
            with self.subTest(what):
                found = [x for x in self.each(one, [(what, n, m) for n in range(4, 44, 2) for m in range(1, 20, 2)]) if x[1]]
                self.assertTrue(found); self.assertEqual([x for x in found if x[2] not in (OLD, last)], [])

    def own(self, what):
        r = self.run_(what, self.d / what); self.assertEqual(r.returncode, 0, r.stderr)

    def test_a_rename_into_a_save_that_is_read_only_is_refused(self): self.own('rename_ro')

    def test_a_save_whose_restore_the_launcher_did_not_finish_is_not_written(self): self.own('restore_left')

    def test_a_leftover_that_cannot_be_deleted_is_set_aside(self): self.own('leftover')

    def test_saves_committed_together_are_all_saved_or_none_with_a_failed_write(self): self.own('commit_list')

    def test_a_full_storage_in_a_commit_of_two_saves_leaves_each_one_whole(self):
        def one(n, k):   # from the n-th change on, k calls find it full
            s = self.fresh('listfull', n, k); return self.run_('list', s, -1, n, k).returncode, self.run_('looklist', s).returncode
        found = self.each(one, [(n, k) for n in range(1, 60) for k in (1, 2, 1 << 30)])
        self.assertLessEqual({x for _, x in found}, {10, 11, 12}, found)
        self.assertEqual([f for f in found if f[0] == 0 and f[1] != 12], [], 'a success that was none')
        self.assertIn((1, 10), found); self.assertIn((1, 11), found)

    def test_a_stop_in_a_commit_of_two_saves_leaves_each_one_whole(self):
        def one(n):
            s = self.fresh('list', n); return self.run_('list', s, n).returncode, self.run_('looklist', s).returncode
        found = self.each(one, [(n,) for n in range(1, 80)]); seen = [x for c, x in found if c == 77]
        self.assertEqual(found[-1], (0, 12), 'the stops cover the whole run')
        self.assertEqual(set(seen), {10, 11, 12}, seen); self.assertEqual(seen, sorted(seen), 'the first one first, and never old again')


class TraceTests:
    """The order of what a Commit does to the disk. ORDERED: the Commits that are made under the journal's own syncs"""
    ORDERED = ('edit', 'mixed')

    def trace(self, what, make='make'):
        """What a Commit does to the disk, in order: [(what, path)], the save's own folder as 'save'"""
        s = Path(tempfile.mkdtemp(dir=self.d)) / 'save'; self.assertEqual(self.run_(make, s).returncode, 0); t = Path(str(s.parent) + '.txt')
        self.assertEqual(self.run_(what, s, TRACE=t).returncode, 0)
        root = s.parent.as_posix() + '/'
        return [(w, 'save/..' if p + '/' == root else p.replace(root, '')) for w, p in (l.split('\t') for l in t.read_text(encoding='utf-8').splitlines())]

    def test_what_a_commit_syncs_is_enough_for_a_power_cut(self):
        """A phone that loses power keeps only what was synced, in any order for the rest. So the new copy is synced whole before a marker names it, the marker before the save changes, and
        every folder of the save that changed before the marker that would do it again goes"""
        up = lambda p: p.rsplit('/', 1)[0] if '/' in p else 'save/..'
        mine = lambda p: p == 'save' or p.startswith('save/')
        for what in self.ORDERED:
            with self.subTest(what):
                t = self.trace(what); last = lambda path, end: max((i for i, e in enumerate(t[:end]) if e == ('sync', path)), default=-1)
                markers = [i for i, (w, p) in enumerate(t) if w == 'made' and '.pend' in p]
                self.assertEqual([t[i][1] for i in markers], ['save.pend2'] if what == 'edit' else ['save.pend1', 'save.pend2'])
                there = {}   # the new copy: each file's last write and each folder's last change
                for i, (w, p) in enumerate(t[:markers[0]]):
                    if not p.startswith('save.new'): continue
                    if w == 'gone': there.pop(p, None)
                    elif w in ('write', 'made'): there[p] = i
                    if w in ('gone', 'made') and p != 'save.new': there[up(p)] = i
                self.assertTrue({'save.new', 'save.new/a', 'save.new/d', 'save.new/d/b', 'save.new/e', 'save.new/e/f'} <= set(there))
                for p, i in there.items(): self.assertGreater(last(p, markers[0]), i, f'{p} is synced before the marker')
                changed = [i for i, (w, p) in enumerate(t) if w != 'sync' and mine(p)]
                for m in markers:   # a marker is on the storage, content and name, before anything it guards
                    nxt = min(i for i in changed + [i for i, e in enumerate(t) if e == ('gone', 'save.pend1')] if i > m)
                    self.assertGreater(last(t[m][1], nxt), m); self.assertGreater(last('save/..', nxt), last(t[m][1], nxt))
                def folders(a, b):   # each folder of the save changed between a and b was synced after that
                    for i in changed:
                        if a <= i < b: self.assertGreater(last(up(t[i][1]), b), i, f'{t[i]} is synced')
                end = t.index(('gone', 'save.pend2')); folders(0, end)
                if what == 'mixed':
                    folders(0, markers[1]); g = t.index(('gone', 'save.pend1')); self.assertGreater(last('save/..', min(i for i in changed if i > g)), g)
                self.assertFalse([i for i in changed if i > end]); self.assertGreater(last('save/..', len(t)), end, 'and the marker is gone for good when Commit returns')


def tree(s):
    """Everything on the storage beside and in a save but the names of its folder: path → bytes (None: a folder) and the attributes the host keeps the guest's names in"""
    out = {}
    for p in sorted(s.parent.rglob('*')):
        attrs = {k: os.getxattr(p, k) for k in os.listxattr(p)} if hasattr(os, 'listxattr') else {}
        if p.relative_to(s.parent).parts[0].endswith('.new'): continue   # what a Commit took out may be kept there for the next one; a mount clears it
        out[p.relative_to(s.parent).as_posix()] = (p.read_bytes() if p.is_file() else None, attrs)
    return out


class OtherVersionTests(SaveRootTests):
    """The saves of an earlier version and this one's are the same: each reads what the other wrote, also when the other was stopped or found the storage full at any change to the disk"""
    OLD = None   # its host folder (a checkout of its tag)

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        (cls.d / 'old').mkdir(); cls.new, cls.old = cls.exe, build(Path(cls.OLD), cls.d / 'old')

    def by(self, exe, *a):
        return subprocess.run([exe, *map(str, a)], env=dict(os.environ, **self.ENV), capture_output=True).returncode

    def test_the_same_bytes_and_an_old_save_read_unchanged(self):
        for what, last in (('make', OLD), ('edit', EDIT), ('mixed', MIXED), ('afresh', NEW), ('erase', NONE), ('folders', OLD)):
            with self.subTest(what):
                found = []
                for name, exe in (('old', self.old), ('new', self.new)):
                    s = self.d / f'bytes_{what}_{name}' / 'save'; s.parent.mkdir()
                    if what not in ('make', 'folders'): self.assertEqual(self.by(self.old, 'make', s), 0)
                    self.assertEqual(self.by(exe, what, s), 0); found.append((s, tree(s)))
                self.assertEqual(found[0][1], found[1][1], 'the two versions write the same')
                s = found[0][0]; stat = {p: p.stat().st_mtime_ns for p in s.rglob('*')}; saved = {k: v for k, v in found[0][1].items() if k.split('/')[0] == 'save'}
                self.assertEqual(self.by(self.new, 'open', s), last)
                self.assertEqual({k: v for k, v in tree(s).items() if k.split('/')[0] == 'save'}, saved)
                self.assertEqual({p: p.stat().st_mtime_ns for p in s.rglob('*')}, stat, 'opened, not written')
                self.assertEqual(self.by(self.old, 'open', found[1][0]), last)

    def test_each_finishes_what_the_other_left(self):
        def one(what, a, b, n, full):
            s = self.fresh('cross', what, a == self.old, n, full)
            self.by(a, what, s, *((-1, n) if full else (n,)))
            return what, n, full, self.by(b, 'look', s)
        for a, b in ((self.new, self.old), (self.old, self.new)):
            for what, last in (('edit', EDIT), ('mixed', MIXED), ('afresh', NEW), ('erase', NONE)):
                with self.subTest(what, writer='new' if a == self.new else 'old'):
                    found = self.each(one, [(what, a, b, n, full) for n in range(1, 60) for full in (0, 1)])
                    self.assertEqual([f for f in found if f[3] not in (OLD, last)], []); self.assertEqual({f[3] for f in found}, {OLD, last})

    def test_two_saves_committed_together_are_read_by_the_other(self):
        def one(n):
            s = self.fresh('crosslist', n); c = self.by(self.new, 'list', s, n); return c, self.by(self.old, 'looklist', s)
        found = self.each(one, [(n,) for n in range(1, 80)])
        self.assertEqual(found[-1], (0, 12)); self.assertEqual({x for _, x in found}, {10, 11, 12}, found)

    def test_a_game_gets_the_answers_it_got(self):
        """No call of a game whose save can be written is answered otherwise (a list of two saves apart: test_two_saves_committed_together…), and the same ends on the storage"""
        def one(seed):
            out = []
            for name, exe in (('old', self.old), ('new', self.new)):
                s = self.d / f'play_{seed}_{name}' / 'save'; s.parent.mkdir()
                r = subprocess.run([exe, 'play', str(s), str(seed)], env=dict(os.environ, **self.ENV), capture_output=True, text=True); out.append((r.returncode, r.stdout, tree(s)))
            return seed, out[0] == out[1], out[0][0], out[0][1]
        found = self.each(one, [(n,) for n in range(1, 81)])
        self.assertEqual([f[0] for f in found if not f[1] or f[2]], [])
        said = [l.split() for f in found for l in f[3].splitlines() if l[:2] in ('4 ', '5 ', '6 ', '7 ', '8 ')]
        for a, b in (('save', 'save'), ('temp', 'save'), ('other', 'save'), ('save', 'temp')):   # renames of each kind were done, not only refused
            self.assertGreater(sum(l[3] == '0' and l[1].startswith(a) and l[2].startswith(b) for l in said), 20, (a, b))
        self.assertGreater(sum(f[3].count('\n14 ') for f in found), 500)
