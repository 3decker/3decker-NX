"""The save code of a host (hle_fs.c with plat_android.c's journal) cut out of its sources and built for this computer, with the SDK, logs and locks around it stood in. Shared by
test_save_root.py of dm and s2."""
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent

HEAD = r'''
#ifdef _WIN32
#include "posix_on_windows.h"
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
#include <sys/xattr.h>
#include <time.h>
#include <unistd.h>
#define syscall(...) (errno = ENOSYS, -1)
#define SYS_renameat2 0
#endif
#include <pthread.h>
#include <stdatomic.h>
// Each call that changes the disk is counted: STOP_AT=<n> ends the process before the n-th, as a kill there would; fail_unlink names a file that cannot be deleted
static long steps, stop_at = -1; static const char *fail_unlink;
static void step(void) { if (++steps == stop_at) _exit(77); }
static int t_rename(const char *a, const char *b) { step(); return rename(a, b); }
static int t_unlink(const char *a) { step(); if (fail_unlink && strstr(a, fail_unlink)) { errno = EIO; return -1; } return unlink(a); }
static int t_rmdir(const char *a) { step(); return rmdir(a); }
static int t_mkdir(const char *a, int m) { step(); (void)m; return mkdir(a, m); }
static int t_remove(const char *a) { struct stat st; step(); return !lstat(a, &st) && S_ISDIR(st.st_mode) ? rmdir(a) : unlink(a); }
static ssize_t t_write(int fd, const void *b, size_t n) { step(); return write(fd, b, n); }
#undef rename
#undef mkdir
#define rename t_rename
#define unlink t_unlink
#define rmdir t_rmdir
#define mkdir t_mkdir
#define remove t_remove
#define write t_write
typedef uint32_t Result;
typedef struct romfs_img romfs_img;
static struct { int fs; } g_flag;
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
static int dm_account_users(void) { return 1; }
static const char *envdir(const char *var, const char *rel, char *buf, size_t n) { (void)rel; (void)buf; (void)n; return getenv(var); }
int plat_rename_swap(const char *a, const char *b);
void plat_swap_recover(const char *b);
int plat_clone_tree(const char *from, const char *to);
int plat_clone_changed(const char *from, const char *base, const char *to);
int plat_update_tree(const char *from, const char *to);
static ssize_t plat_getxattr(const char *p, const char *k, void *b, size_t n) { return lgetxattr(p, k, b, n); }
static int plat_setxattr(const char *p, const char *k, const void *b, size_t n) { return lsetxattr(p, k, b, n, 0); }
static int plat_removexattr(const char *p, const char *k) { return lremovexattr(p, k); }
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
    step(); FILE *f = fopen(hp, "wb"); if (!f) return RES_FAIL; fputs(text, f); fclose(f); return RES_OK;
}
static int has(const char *path) { char hp[1024]; PATH_LOCK(); return host_path_ex(path, hp, sizeof hp, NULL, 0); }
static Result mount_save(void) { return mount_ex("save", S, 0, 1, 0); }
static void restart(void) { memset(g_mnt, 0, sizeof g_mnt); g_nmnt = 0; }   // a new process: the mount table is empty, the disk as it was
static void make_old(void) { mount_save(); put("save:/a", "old"); h_fs_CreateDirectory("save:/d"); put("save:/d/b", "old b"); put("save:/z", "old z"); h_fs_Commit("save"); }
static int old_whole(void) { return is("a", "old") && is("d/b", "old b") && is("z", "old z") && is("n", NULL); }
static int new_whole(void) { return is("a", "new") && is("n", "new n") && is("d/b", NULL) && is("z", NULL); }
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
int main(int argc, char **argv) {   // <what> <save folder> [STOP_AT]
    snprintf(S, sizeof S, "%s", argv[2]); for (char *p = S; *p; p++) if (*p == '\\') *p = '/';
    if (!strcmp(argv[1], "all")) { char t[1000]; snprintf(t, sizeof t, "%s.temp", S); all(t); fprintf(stderr, "%d checks, %d failed\n", checks, fails); return fails != 0; }
    if (!strcmp(argv[1], "make")) { make_old(); return !old_whole(); }
    if (!strcmp(argv[1], "afresh") || !strcmp(argv[1], "erase")) {   // the game's start after a mount: deletes all and writes on, stopped before one change to the disk
        mount_save(); steps = 0; stop_at = argc > 3 ? atol(argv[3]) : -1;
        if (argv[1][0] == 'a') afresh(); else { h_fs_DeleteDirRec("save:/"); h_fs_Commit("save"); }
        return 0;
    }
    if (!strcmp(argv[1], "look")) {   // the next start: 10 the old save, 11 the new one, 12 none, 13 a mix
        if (mount_save() || g_mnt[0].ro) return 14;
        int r = old_whole() ? 10 : new_whole() ? 11 : none() ? 12 : 13;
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
    parts = [between(fs, '#define RES_PATH_NOT_FOUND', 'typedef struct { char name[0x301]'), between(fs, '#define MAX_MOUNT', '\n') + '\n',
             fs[fs.rindex('typedef struct {', 0, fs.index('char name[32]; char dir[1024]')):fs.index('// DM_FSLOG=<file>')].replace(
                 'LOG("front_save_failed', 'notices++; LOG("front_save_failed'),
             between(fs, 'static int dm_fs_test_fail(', 'static int in_txn_dir'), between(fs, 'static int in_txn_dir', '\n') + '\n',
             between(fs, 'static int rm_tree(const char *p)', '\n') + '\n']
    if not s1: parts.append(between(fs, 'static int clear_leftover(', '// Reads and checks a RomFS image'))
    parts += [between(fs, 'static const char *fwd_slashes(', '// A path on an image mount')]
    parts += [between(fs, 'static int save_journal_pending(' if s1 else 'static romfs_img *mount_archive(', '// APFS is case-insensitive')]
    parts += [between(fs, '#define FS_GUEST_NAME', '// PEANUTS begin: check whether' if s1 else 'static int set_guest_name(')]
    if s1: parts.append(between(fs, 'static int is_save_mount_n(', '// PEANUTS end'))
    parts += [between(fs, 'static int set_guest_name(', '// A write-open of an SD card file' if s1 else 'static Result err_res(')]
    if s1: parts.append('static int sd_view_has(const char *p) { (void)p; return 0; }\n')
    parts += [between(fs, 'static Result err_res(', '// ---------- Mount'), between(fs, 'static const char *cache_dir(', '\n') + '\n',
              between(fs, 'HLE_FORCE("_ZN2nn2fs17MountCacheStorageEPKci"', 'HLE_FORCE("_ZN2nn2fs17MountCacheStorageEPKc"'),
              between(fs, 'static Result commit_mount_locked(' if s1 else 'enum { COMMIT_ERR_NONE', '// A mount list is atomic only'),
              between(fs, '// ---------- Path operations', '// file data cache (a global'),
              between(fs, 'HLE_FORCE("_ZN2nn2fs15DeleteDirectoryEPKc"', 'HLE_FORCE("_ZN2nn2fs12GetEntryTypeE')]
    return HEAD + '\n' + '\n'.join(parts) + '\n' + plat + MAIN


def build(host, d):
    (d / 'save.c').write_text(source(host), encoding='utf-8', newline='')
    r = subprocess.run(['cc', '-std=gnu11', '-w', '-O1', '-I', str(HERE), '-o', str(d / 'save'), str(d / 'save.c'), '-lpthread'], capture_output=True, text=True, encoding='utf-8', errors='replace')
    if r.returncode: raise AssertionError(r.stderr[-6000:])
    return str(d / 'save')
