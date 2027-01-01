// The group and the mode of a save's files after each Commit (3DECKER-NX). Android gives an app's folder on the shared storage (Android/data/<app>) the group ext_data_rw, which the app is not in:
// its set-group-ID bit hands the group to what is made in it, and its default ACL gives that group its access. The phone's own tools, adb and a PC over USB read the saves through that group, and the
// app cannot give it back (chown is refused): only a file made in a folder that still has the bit gets it. The kernel takes the bit away when somebody who is not in the group changes the mode or the
// ACL. Run as root this makes such a folder and goes on as an ordinary user outside the group; an ordinary user needs a second group of their own for it, else nothing is checked and a [!] line says so.
// Expected by hand: every entry has the group of the folder that holds the save, and the group may read it.
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <grp.h>
#include "../hle_fs.c"
#include <sys/xattr.h>
struct dm_flags g_flag; uint64_t g_t0_ns; uint64_t now_ns(void) { return 0; }
void dm_guest_write_prepare(void *a, size_t n) { (void)a; (void)n; }
static int fails, checks;
#define CHECK(c, ...) do { checks++; if (!(c)) { fails++; printf("  ✗ "); } else printf("  ✓ "); printf(__VA_ARGS__); printf("\n"); } while (0)
enum { EXT_DATA_RW = 1078, MEDIA_RW = 1023, NOBODY = 65534 };
static gid_t g_want; static char g_root[512]; static int g_acl;

// u::rwx g::rwx g:media_rw:rwx m::rwx o::--- as the system's volume daemon sets it; other: the named group may only read
static int acl(const char *p, const char *name, int other) {
    struct __attribute__((packed)) { uint32_t v; struct { uint16_t tag, perm; uint32_t id; } e[5]; } a = {2, {{1, 7, ~0u}, {4, 7, ~0u}, {8, other ? 5 : 7, MEDIA_RW}, {16, 7, ~0u}, {32, 0, ~0u}}};
    return setxattr(p, name, &a, sizeof a, 0);
}
static void put(const char *d, const char *n, const char *s) { char p[1200]; snprintf(p, sizeof p, "%s/%s", d, n); FILE *f = fopen(p, "w"); if (!f) { perror(p); exit(1); } fputs(s, f); fclose(f); }
static int bad_in(const char *p, int say) {   // entries without the group, or that it may not read
    struct stat st; if (lstat(p, &st)) return 1;
    int dir = S_ISDIR(st.st_mode), n = st.st_gid != g_want || (st.st_mode & (dir ? 050 : 040)) != (dir ? 050 : 040);
    if (n && say) printf("      %s: group %d, mode %o\n", p + strlen(g_root), (int)st.st_gid, (unsigned)(st.st_mode & 07777));
    DIR *d = dir ? opendir(p) : NULL; struct dirent *e;
    while (d && (e = readdir(d))) if (strcmp(e->d_name, ".") && strcmp(e->d_name, "..")) { char q[1200]; snprintf(q, sizeof q, "%s/%s", p, e->d_name); n += bad_in(q, say); }
    if (d) closedir(d);
    return n;
}
static int holds(const char *d, const char *n, const char *s) { char p[1200], b[64] = {0}; snprintf(p, sizeof p, "%s/%s", d, n); FILE *f = fopen(p, "r"); if (!f) return 0; size_t k = fread(b, 1, 63, f); fclose(f); return k == strlen(s) && !memcmp(b, s, k); }
static Result save_write(const char *path, const char *s) {
    uint64_t h; h_fs_CreateFile(path, 0); Result r = h_fs_OpenFile(&h, path, MODE_WRITE); if (r) return r;
    h_fs_SetFileSize(h, (int64_t)strlen(s)); r = h_fs_WriteFile(h, 0, s, strlen(s), NULL); h_fs_CloseFile(h); return r;
}
static void commits(const char *save) {   // what a session does: files written again, new ones, a new folder, deleted ones
    char t[32];
    for (int i = 1; i <= 4; i++) {
        snprintf(t, sizeof t, "version %d", i);
        if (i == 2) h_fs_CreateDirectory("save:/made");
        if (i == 4) h_fs_DeleteFile("save:/sub/c");
        int w = save_write("save:/a", t) || save_write("save:/sub/b", t) || (i == 2 && (save_write("save:/made/d", t) || save_write("save:/sub/c", t)));
        Result r = h_fs_Commit("save");
        CHECK(!w && r == RES_OK && holds(save, "a", t) && holds(save, "sub/b", t), "Commit %d publishes the files", i);
        CHECK(!bad_in(save, 1), "Commit %d: each entry of the save has the group of the folder it is in, with its access", i);
    }
}
static void scene(const char *what, int k) {
    printf("%s\n", what); fflush(stdout);
    pid_t pid = fork(); if (pid) { int s = 1; waitpid(pid, &s, 0); if (!WIFEXITED(s) || WEXITSTATUS(s) > 100) { fails++; printf("  ✗ the scene ended by itself (%#x)\n", s); return; } fails += WEXITSTATUS(s); return; }
    fails = 0; char save[600], p[700], neu[700]; snprintf(save, sizeof save, "%s/save%d", g_root, k); snprintf(neu, sizeof neu, "%s.new", save);
    mkdir(save, 0755); snprintf(p, sizeof p, "%s/sub", save); mkdir(p, 0755); put(save, "a", "old"); put(save, "sub/b", "old"); put(save, "sub/c", "old");
    setenv("DM_SAVE", save, 1);
    if (k == 1 || k == 2) {   // a save a faulty version wrote: some of it has the app's own group
        snprintf(p, sizeof p, "%s/a", save); int r = chown(p, (uid_t)-1, getegid()); snprintf(p, sizeof p, "%s/sub", save); r |= chown(p, (uid_t)-1, getegid());
        CHECK(!r && bad_in(save, 0) == 2, "two entries have the wrong group");
    }
    if (k == 3) { CHECK(!chmod(save, 0770), "the folder has lost its set-group-ID bit, as the saves of 2.1.4 have"); snprintf(p, sizeof p, "%s/sub", save); chmod(p, 0770); }
    if (k == 4 && g_acl) { acl(save, "system.posix_acl_access", 1); snprintf(p, sizeof p, "%s/sub", save); acl(p, "system.posix_acl_access", 1); }
    CHECK(h_fs_MountSave("save", NULL) == RES_OK, "mount the save");
    if (k == 2) { CHECK(h_fs_Commit("save") == RES_OK && !bad_in(save, 1), "a Commit with nothing changed puts the group right"); _exit(fails); }
    if (k == 5) {   // the version kept for the next Commit has lost the bit since
        save_write("save:/a", "first"); CHECK(h_fs_Commit("save") == RES_OK, "a first Commit");
        chmod(neu, 0770); snprintf(p, sizeof p, "%s/sub", neu); chmod(p, 0770);
    }
    commits(save); _exit(fails);
}
int main(void) {
    setbuf(stdout, NULL); const char *t = getenv("TMPDIR"); int out = 1;
    if (!geteuid() && t && *t && !seteuid(NOBODY)) { out = faccessat(AT_FDCWD, t, X_OK | W_OK, AT_EACCESS); if (seteuid(0)) return 1; }   // (a folder of root's own: the ordinary user would not get in)
    else out = 0;
    snprintf(g_root, sizeof g_root, "%s/t_fs_group.XXXXXX", t && *t && !out ? t : "/tmp"); if (!mkdtemp(g_root)) { perror("mkdtemp"); return 1; }
    if (!geteuid()) {
        g_want = EXT_DATA_RW; gid_t own = NOBODY;
        if (chown(g_root, NOBODY, g_want) || chmod(g_root, 02770)) { perror("t_fs_group: the folder"); return 1; }
        g_acl = !acl(g_root, "system.posix_acl_default", 0);
        if (setgroups(1, &own) || setgid(NOBODY) || setuid(NOBODY)) { perror("t_fs_group: as an ordinary user"); return 1; }
    } else {
        gid_t g[64]; int n = getgroups(64, g); while (n > 0 && g[n - 1] == getegid()) n--;
        if (n <= 0 || chown(g_root, (uid_t)-1, g[n - 1]) || chmod(g_root, 02770)) { printf("  [!] nothing checked: this user has no second group, and only root can make the folder Android has\n"); rmdir(g_root); return 0; }
        g_want = g[n - 1]; g_acl = !acl(g_root, "system.posix_acl_default", 0);
    }
    if (!g_acl) printf("  [!] no ACL on this volume: the group alone is checked\n");
    umask(g_acl ? 0077 : 0007);   // an app's own mask is 0077; with a default ACL the folder decides
    scene("① a save made in the app's folder", 0);
    scene("② a save with another ACL than its folder gives", 4);
    scene("③ the kept version lost the bit", 5);
    rm_tree(g_root); printf("%d failed\n", fails); return fails ? 1 : 0;
}
