"""A save put back from a copy can lack its owner's permissions, which a console does not have (reports #7523, #5813: the game stopped because its save answered EACCES), or belong to
another user. The hosts' own save code (save_root_harness.py), run as a user the permissions stop: the save mounts writable, keeps every file under its name and is whole after a Commit;
a file that refuses to be opened while the game runs is opened through its permission or a copy; a storage that fails that copy taints the save; a mod's file is never touched; and a copy
a stop left is neither listed nor in the way."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import save_root_harness as H

REPO = Path(__file__).resolve().parents[3]
EXTRA = r'''
typedef struct { uint64_t a, b; uint32_t name, nlen; int type; } img_ent;
struct romfs_img { img_ent *e; const char *names; };
static int64_t img_find(const romfs_img *m, const char *p) { (void)m; (void)p; return -1; }
static int dm_mod_save_hidden(const char *n) { (void)n; return 0; }
'''
MAIN = r'''
#define GN "user." FS_GUEST_NAME
static mode_t mode_of(const char *p) { struct stat s; return lstat(p, &s) ? 0 : s.st_mode & 07777; }
static const char *name_of(const char *p) { static char v[64]; ssize_t n = lgetxattr(p, GN, v, 63); v[n > 0 ? n : 0] = 0; return v; }
static void at(char *o, const char *rel) { snprintf(o, 1200, "%s%s", S, rel); }
static int there(const char *p) { struct stat s; return !lstat(p, &s); }
static int goes_on(const char *t) { return !put("save:/a", t) && !h_fs_Commit("save") && is("a", t) && is("z", "old z"); }
static void names(void) {   // a guest name on a file without its owner's write permission
    char p[1200]; make_old(); at(p, "/.dm-case-1"); text(p, "upper"); setxattr(p, GN, "Z", 1, 0); chmod(p, 0444);
    for (int k = 0; k < 3; k++) {
        restart(); mount_save(); CHECK(!g_mnt[0].ro && has("save:/Z"), "the game finds its file");
        CHECK(goes_on(k & 1 ? "one" : "two") && !strcmp(name_of(p), "Z") && is(".dm-case-1", "upper"), "and a Commit keeps its name");
    }
    CHECK(!put("save:/Z", "new") && !h_fs_Commit("save") && is(".dm-case-1", "new") && !strcmp(name_of(p), "Z"), "written too");
}
static void name_lost(void) {   // the storage does not take the name: a copy without it is no copy
    char p[1200]; make_old(); at(p, "/.dm-case-1"); text(p, "upper"); setxattr(p, GN, "Z", 1, 0);
    restart(); char w[1200]; at(w, ".work"); rm_tree(w); bad_name = ".work"; bad_how = 'x'; bad_e = ENOSPC; mount_save();
    CHECK(g_mnt[0].ro && has("save:/Z") && is(".dm-case-1", "upper") && !strcmp(name_of(p), "Z"), "the save can be read, and is as it was"); clean();
    restart(); mount_save(); CHECK(!g_mnt[0].ro && has("save:/Z"), "writable again"); put("save:/Z", "more");
    bad_name = ".new"; bad_how = 'x'; bad_e = ENOSPC; notices = 0; Result r = h_fs_Commit("save"); CHECK(r && is(".dm-case-1", "upper") && old_whole(), "nor does a Commit go through without it"); clean();
    h_fs_Unmount("save"); restart(); rm_tree(w); bad_name = "/.dm-case-1"; bad_how = 'n'; bad_e = EIO; mount_save(); CHECK(g_mnt[0].ro && !strcmp(name_of(p), "Z"), "one whose attributes cannot be listed is not taken for one without"); clean();
    restart(); rm_tree(w); bad_name = "/save"; bad_how = 'n'; bad_e = ENOTSUP; mount_save(); CHECK(!g_mnt[0].ro, "on storage that has none at all it mounts"); clean();
}
static void ours(void) {   // files that cannot be read or written and folders that cannot be listed or written in, all this app's
    static const struct { const char *rel; int mode; } way[] = {{"/a", 0444}, {"/a", 0200}, {"/a", 0}, {"/d", 0555}, {"/d", 0300}, {"/d", 0}, {"/d/b", 0}, {"", 0555}};
    for (int k = 0; k < N(way); k++) for (int first = 0; first < 2; first++) {
        char p[1200], w[1200]; make_old(); restart(); at(p, way[k].rel); chmod(p, way[k].mode); if (first) { at(w, ".work"); rm_tree(w); } notices = 0;
        mount_save(); CHECK(!g_mnt[0].ro && !notices && old_whole(), "it mounts writable, and whole");
        CHECK(!put("save:/a", "new") && !put("save:/d/b", "new b") && !put("save:/d/c", "c") && !h_fs_Commit("save") && is("a", "new") && is("d/b", "new b") && is("d/c", "c") && is("z", "old z"), "and is saved");
        CHECK((mode_of(p) & 0600) == 0600, "its owner may use it from now on"); h_fs_DeleteFile("save:/d/c"); h_fs_Commit("save"); restart();
    }
}
static void theirs(void) {   // another user's: nothing of theirs is changed, and what can be read is taken over by the next Commit
    char p[1200], a[1200], b[1200]; make_old(); restart(); at(p, "/a"); at(a, ".work"); rm_tree(a); chmod(p, 0444); foreign = "/save/a"; notices = 0;
    mount_save(); CHECK(!g_mnt[0].ro && mode_of(p) == 0444, "it mounts writable"); CHECK(goes_on("one") && goes_on("two") && goes_on("three") && !notices, "and is saved again and again");
    foreign = NULL; put("save:/a", "old"); h_fs_Commit("save"); restart(); at(p, "/d"); at(b, "/d/b"); rm_tree(a); chmod(p, 0555); foreign = "/save/d"; mount_save();
    CHECK(g_mnt[0].ro && old_whole() && mode_of(p) == 0555, "a folder of theirs that cannot be written in: the save is read only, as it was"); foreign = NULL; chmod(p, 0755);
}
static char hp_[1024]; static const char *work_of(const char *g) { PATH_LOCK(); return host_path_ex(g, hp_, sizeof hp_, NULL, 0) ? hp_ : "?"; }
static void closed(void) {   // the storage tells of a failed write only as the copy is closed: no Commit has one file without the other
    for (int k = 0; k < 2; k++) {
        make_old(); foreign = NULL; chmod(work_of("save:/a"), 0444); foreign = "/a"; bad_name = ".dm-own"; bad_how = 'c'; bad_e = k ? EIO : ENOSPC;
        CHECK(put("save:/a", "half"), "the game is told"); clean(); foreign = NULL; CHECK(!put("save:/z", "other"), "the other file is written");
        CHECK(h_fs_Commit("save") && old_whole(), "the Commit is refused, and both files are the old ones"); h_fs_Unmount("save"); restart();
    }
}
static void running(void) {   // it changes while the game runs
    char w[1200]; make_old(); snprintf(w, sizeof w, "%s", work_of("save:/a"));
    chmod(w, 0444); CHECK(goes_on("one"), "its permission is given back");
    chmod(w, 0444); foreign = "/a"; CHECK(goes_on("two"), "another user's: a copy takes its place");
    // the storage fails the copy, at each step of it: the save is tainted and the old one stays
    static const struct { const char *name; int how, e; } way[] = {{".dm-own", 'o', ENOSPC}, {".dm-own", 'w', EIO}, {".dm-own", 'c', ENOSPC}, {".dm-own", 'c', EIO}, {"/a", 'r', EIO}};
    for (int k = 0; k < N(way) + 1; k++) {
        foreign = NULL; chmod(work_of("save:/a"), 0444); foreign = "/a"; notices = 0; int f = k == N(way); if (!f) bad_name = way[k].name, bad_how = way[k].how, bad_e = way[k].e; else sync_at = syncs + 1;
        Result r = put("save:/a", "half"); CHECK(r, "the game is told"); put("save:/z", "other"); clean(); sync_at = -1; foreign = NULL; snprintf(w, sizeof w, "%s.work/.dm-own", S); CHECK(!there(w), "no copy is left");
        r = h_fs_Commit("save"); CHECK(r && is("a", "two") && is("z", "old z"), "and no Commit of the rest passes"); h_fs_Unmount("save"); restart(); mount_save(); CHECK(!g_mnt[0].ro, "");
    }
    foreign = NULL; chmod(work_of("save:/a"), 0444); foreign = "/a"; bad_name = ".dm-own"; bad_how = 'o'; bad_e = EACCES; int fd = -1;
    CHECK(open_file(&fd, "save:/a", MODE_WRITE) != RES_OK, "a copy that is refused as well: refused, as before"); clean(); foreign = NULL;
}
static int listed(const char *dir, int ro, const char *not) {   // how many the game sees in a folder; -1: one it must not
    dirh_t h = {0}; h.d = opendir(dir); strcpy(h.path, dir); h.mode = DIRMODE_DIR | DIRMODE_FILE; h.ro = ro; DirectoryEntry e[8]; int64_t n = 0, c = 0;
    h_fs_DirCount(&c, (uint64_t)&h); h_fs_ReadDirectory(&n, e, (uint64_t)&h, 8); closedir(h.d); for (int i = 0; i < n; i++) if (!strcmp(e[i].name, not)) return -1; return n == c ? (int)n : -2;
}
static void others(void) {   // the SD card: a mod's file, the game's own, and a copy a stop left
    char g[1200], m[1200], p[1200], q[1200]; snprintf(g, sizeof g, "%s-sd", S); snprintf(m, sizeof m, "%s-mod", S); mkdir(g, 0755); mkdir(m, 0755); setenv("DM_SDCARD_OVERLAY", m, 1);
    snprintf(p, sizeof p, "%s/f", m); text(p, "mod"); chmod(p, 0); snprintf(q, sizeof q, "%s/own", g); text(q, "own"); chmod(q, 0444);
    int fd = -1;
#ifdef DM_S2
    mount_ex("sd", g, 0, 0, 0); strcpy(g_mnt[0].overlay, m);   // (this host has no mods on the card yet; the game's files have them)
#else
    mount_rom_ex("sd", g, 0, 0, 0, 2, 0); CHECK(*g_mnt[0].overlay, "the mod's folder is over the card's");
#endif
    struct stat was, is_; lstat(p, &was); CHECK(open_file(&fd, "sd:/f", MODE_READ) != RES_OK, "a mod's file that cannot be read"); lstat(p, &is_); CHECK(was.st_ino == is_.st_ino && !mode_of(p), "is as it was");
    snprintf(p, sizeof p, "%s/.dm-own", m); CHECK(!there(p), "and no copy was made there");
    CHECK(!own_file("sd:/f", m) && own_file("sd:/own", q) && !own_file("no:/own", q), "whose a file is");
    CHECK(open_file(&fd, "sd:/own", MODE_READ | MODE_WRITE) == RES_OK && mode_of(q) == 0644, "the game's own is opened"); close(fd);
    snprintf(p, sizeof p, "%s/.dm-own", g); text(p, "half"); CHECK(listed(g, 1, ".dm-own") == 1 && there(p), "a copy a stop left is not listed"); CHECK(listed(g, 0, ".dm-own") == 1 && !there(p), "and goes");
    text(p, "half"); dirh_t h = {0}; dir_snapshot(&h, &g_mnt[0], "/"); int n = 0; for (int i = 0; i < h.nsnap; i++) n += strcmp(h.snap[i].name, ".dm-own") ? 1 : 10; CHECK(n == 2 && !there(p), "nor with the mods' files"); free(h.snap);
    *g_mnt[0].overlay = 0; h_fs_CreateDirectory("sd:/e"); snprintf(p, sizeof p, "%s/e/.dm-own", g); text(p, "half"); CHECK(h_fs_DeleteDir("sd:/e") == RES_OK, "a folder with nothing else is empty");
    h_fs_CreateDirectory("sd:/e"); text(p, "half"); snprintf(q, sizeof q, "%s/e/x", g); text(q, "x"); CHECK(h_fs_DeleteDir("sd:/e") == RES_DIR_NOT_EMPTY && there(q), "one with more is not");
}
static int cut(int argc, char **argv) {   // no save: cut <folder> <stop> <foreign>, then cut <folder> look
    char p[1200], b[20] = {0}; at(p, "/f"); if (!strcmp(argv[3], "look")) { int fd = open(p, O_RDONLY); int n = (int)read(fd, b, 19); return n == 8 && !strcmp(b, "precious") ? 0 : 1; }
    mkdir(S, 0755); text(p, "precious"); sync(); chmod(p, 0444); mount_ex("sd", S, 0, 0, 0); foreign = atoi(argv[4]) ? "/f" : NULL; strcpy(power, S); steps = 0; stop_at = atol(argv[3]); int fd = -1;
    Result r = open_file(&fd, "sd:/f", MODE_READ | MODE_WRITE); step(); (void)argc; return r ? 2 : 0;
}
int main(int argc, char **argv) {
    snprintf(S, sizeof S, "%s", argv[2]); if (!geteuid() && (setegid(65534) || seteuid(65534))) return 76;   // root may open anything
    static const struct { const char *what; void (*run)(void); } t[] = {{"names", names}, {"name_lost", name_lost}, {"closed", closed}, {"ours", ours}, {"theirs", theirs}, {"running", running}, {"others", others}};
    if (!strcmp(argv[1], "cut")) return cut(argc, argv);
    for (int i = 0; i < N(t); i++) if (!strcmp(argv[1], t[i].what)) { t[i].run(); fprintf(stderr, "%d checks, %d failed\n", checks, fails); return fails || !checks; }
    return 3;
}
'''


def program(host):
    fs = (host / 'hle_fs.c').read_text(encoding='utf-8'); s = H.source(host)
    lists = H.between(fs, '#define FH_IN(', '\n') + '\n' if '#define FH_IN(' in fs and '#define FH_IN(' not in s else ''
    dirs = H.between(fs, 'typedef struct { char name[0x301]', '\n') + '\n' + H.between(fs, 'typedef struct { DIR *d; char path[1024];', 'HLE_FORCE("_ZN2nn2fs13OpenDirectoryE') + H.between(fs, 'HLE_FORCE("_ZN2nn2fs13ReadDirectoryE', 'HLE_FORCE("_ZN2nn2fs14CloseDirectoryE') \
        + H.between(fs, 'HLE_FORCE("_ZN2nn2fs22GetDirectoryEntryCountE', '// Whether the user')
    i = s.index('static int checks, fails;'); s = s[:i] + lists + EXTRA + dirs + s[i:]
    return s.replace('int main(int argc, char **argv) {', 'static int main_(int argc, char **argv) {', 1) + MAIN


@unittest.skipUnless(shutil.which('cc') and sys.platform == 'linux', 'permissions and attributes as Android has them')
class SaveFileMode(unittest.TestCase):
    HOST, ENV = REPO / 'dm/host', {}

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(); cls.d = Path(cls.tmp.name); cls.d.chmod(0o777); (cls.d / 'save.c').write_text(program(cls.HOST), encoding='utf-8')
        r = subprocess.run(['cc', '-std=gnu11', '-w', '-O1', '-I', str(H.HERE), '-I', str(cls.HOST), '-o', str(cls.d / 'save'), str(cls.d / 'save.c'), '-lpthread'], capture_output=True, text=True)
        if r.returncode: raise AssertionError(r.stderr[-6000:])

    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()

    def run_(self, what, *a, d=None):
        d = d or Path(tempfile.mkdtemp(dir=self.d)); d.chmod(0o777)
        return d, subprocess.run([str(self.d / 'save'), what, str(d / 'save'), *map(str, a)], env=dict(os.environ, **self.ENV), capture_output=True, text=True)

    def own(self, what): r = self.run_(what)[1]; self.assertEqual(r.returncode, 0, r.stderr)

    def test_a_name_kept_as_an_attribute_is_never_lost(self): self.own('names')

    def test_a_copy_without_that_name_is_no_copy(self): self.own('name_lost')

    def test_a_copy_that_fails_as_it_is_closed_stops_the_commit(self): self.own('closed')

    def test_a_save_of_ours_without_permissions_is_used_as_any_other(self): self.own('ours')

    def test_one_of_another_user(self): self.own('theirs')

    def test_a_file_that_refuses_while_the_game_runs(self): self.own('running')

    def test_mods_and_what_a_stop_left(self): self.own('others')

    def test_a_power_cut_anywhere_leaves_the_file_whole(self):
        for foreign in (0, 1):
            ends = []
            for n in range(1, 30):
                d, r = self.run_('cut', n, foreign); ends.append(r.returncode); self.assertEqual(self.run_('cut', 'look', d=d)[1].returncode, 0, (foreign, n))
                if r.returncode != 77: break
            self.assertEqual(ends[-1], 0); self.assertGreater(len(ends), 1 + 3 * foreign)


class SaveFileMode2(SaveFileMode): HOST = REPO / 's2/dm/host'


@unittest.skipUnless(shutil.which('cc') and sys.platform == 'linux', "renameat2 is Linux's")
class SaveFileMode2Exchange(SaveFileMode2): ENV = {'EXCHANGE': '1'}


if __name__ == '__main__': unittest.main()
