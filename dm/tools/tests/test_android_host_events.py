"""3DECKER-NX: closing the game from the recent apps (HostEvents.java, the same file in both launchers): the screen's events go to the host on one thread, in order, and onStop waits
for the pause with a limit, so a GPU that hangs no longer freezes the app. Three parts: the order and the limits on the JVM; that nothing in either launcher goes past the
thread; and the save, with each engine's own code: random orders of pause, stop, resume, continue and the player's Stop run against a game that writes and commits its save
all the time, the process is killed at any moment (as Android does), and what the next start finds is always whole and never older than the last commit the game was told of."""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import javarun

REPO = Path(__file__).resolve().parents[3]
J = 'android/app/src/main/java/dev/nxnative/android'
TREES = {'Switch 1': REPO, 'Switch 2': REPO / 's2'}
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/HostEventsJvmTest.java'
CC = shutil.which('cc') or shutil.which('clang') or shutil.which('gcc')


def read(p): return p.read_text(encoding='utf-8')


def func(text, head):
    i = text.index(head)
    return text[i:text.index('\n}\n', i) + 3]


class Launchers(unittest.TestCase):
    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'JDK required')
    def test_order_and_limits(self):
        for name, tree in TREES.items():
            with self.subTest(launcher=name), tempfile.TemporaryDirectory() as t:
                r = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', t, str(tree / J / 'HostEvents.java'), str(TEST)], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                r = javarun.run(['java', '-cp', t, 'dev.nxnative.android.HostEventsJvmTest'], capture_output=True, text=True)
                self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr)

    def test_same_file(self):
        self.assertEqual(read(REPO / J / 'HostEvents.java'), read(REPO / 's2' / J / 'HostEvents.java'))

    def test_nothing_goes_past_the_thread(self):
        for name, tree in TREES.items():
            with self.subTest(launcher=name):
                for f in (tree / 'android/app/src/main/java').rglob('*.java'):
                    t = re.sub(r'//.*|/\*.*?\*/', '', read(f))
                    if f.name == 'Native.java': continue
                    self.assertNotRegex(re.sub(r'^\s*\*.*$', '', t, flags=re.M), r'(?<![\w.])Native\.(lifecycle|audioInterrupt)\(', f.name)
                g = read(tree / J / 'GameActivity.java')
                stop = g[g.index('    @Override protected void onStop()'):]
                self.assertRegex(stop[:stop.index('\n    }')], r'lifecycle\(this, 1\); if \(!Native\.EVENTS\.settle\(HostEvents\.STOP_MS\)\)')
                self.assertIn('Native.EVENTS.settle(HostEvents.STOP_MS) ? Native.paused()', g)
                # two screens at once (a quick return): every event, focus and window says whose it is, and only the newest screen's counts
                self.assertNotRegex(g, r'(?:EVENTS|SaveStates)\.lifecycle\([0-6]\)' if name == 'Switch 1' else r'EVENTS\.lifecycle\([02-6]\)')
                self.assertEqual(len(re.findall(r'Native\.audioFocus\((?!(?:GameActivity\.)?this, )', g)), 0)
                self.assertRegex(g, r'private void hostSetup\(\) \{\n\s+Native\.EVENTS\.own\(this\);')
                self.assertIn('boolean mine = !started || Native.EVENTS.stops(this);', stop[:stop.index('\n    }')])
                self.assertRegex(g[g.index('protected void onDestroy()'):], r'if \(started && Native\.EVENTS\.gone\(this\)\) \{ hostInBackground = true; (?:SaveStates|Native\.EVENTS)\.lifecycle\(this, 1\); \}')
                self.assertIn('if (started && mine) {', stop[:stop.index('\n    }')])
                self.assertEqual((g.count('Native.EVENTS.windowCame(h); Native.setSurface(h.getSurface());'), g.count('Native.setSurface(null)'), g.count('Native.setSurface(')), (2, 1, 4))
                self.assertIn('if (EVENTS.owns(screen)) EVENTS.post', read(tree / J / 'Native.java'))
                # a tap that finds the screen away is said in the log, not passed over
                self.assertRegex(read(tree / 'dm/host/android/input_android.c'), r'suspend_apply\("continued"\); if \(g_bg\) LOG\(')
                # the player's Stop: the screen's own events first, then the game is asked
                a = read(tree / J / 'ExitRequest.java')
                self.assertLess(a.index('Native.EVENTS.settle('), a.index('Native.requestExit('))
                self.assertIn('TIMEOUT_MS + HostEvents.SETTLE_MS + 2000', a)
        s = read(REPO / J / 'SaveStates.java')
        self.assertIn('if (!Native.EVENTS.takes(screen, event)) return; if (busy) later.add(event);', s)
        self.assertIn('&& (!started || Native.EVENTS.owns(this))', read(REPO / 's2' / J / 'GameActivity.java'))   # the old screen's end does not end the game under the new one
        for call in ('Native.stateSave(', 'Native.stateLoad('):   # a pause asked just before a state is written or read comes first
            i = s.index(call); self.assertIn('Native.EVENTS.settle(', s[i - 260:i])


KILL = r'''
#define _GNU_SOURCE
#include <assert.h>
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <ftw.h>
#include <limits.h>
#include <pthread.h>
#include <signal.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
#undef assert
#define assert(x) do { if (!(x)) { fprintf(stderr, "line %d: %s\n", __LINE__, #x); _exit(9); } } while (0)
#define LOG(...) ((void)0)
#define LOGQ(...) ((void)0)
#define LOG_ON(g) 0
__attribute__((unused)) static void swap_dir_meta(const char *a, const char *b) { (void)a; (void)b; }
__attribute__((unused)) static void dir_mode(const char *p, mode_t m) { chmod(p, m & 07777); }
__attribute__((unused)) static void note_report(const char *a, const char *b) { (void)a; (void)b; }
@JOURNAL@
// ---- the host around the events, stood in ----
typedef struct { _Atomic int acked, commits, exits, suspends; } shared; static shared *S;
static _Thread_local int guest; static _Atomic int dm_host_work, in_commit; static unsigned seed; static int hang;
static int dm_is_guest_thread(void) { return guest; }
@GUEST@
static void dm_focus_set(int v) { (void)v; }
static void dm_audio_suspend(int v) { (void)v; }
static void dm_haptics_suspend(int a, int b) { (void)a; (void)b; }
enum { DM_HAPTICS_INACTIVE, DM_HAPTICS_INTERRUPTED };
static void input_release(void) {}
static void cpu_line(const char *w) { (void)w; }
static void crash_watch_hold(int v) { (void)v; }
static void guest_clock_freeze_for(int a, int b) { (void)a; (void)b; }
static void vka_guest_exiting(void) {}
static void vka_pso_pause(int v) { (void)v; }
static void vka_pso_save(int v) { (void)v; }
static int vka_pso_save_wait(int ms) { (void)ms; return 1; }
void vka_pso_clean_exit(void) {} void vka_sup_report(void) {} void vka_atlas_report(void) {}
static void (*peanuts_lifecycle)(int);
static void dm_gfx_suspend(int on) { if (!on) return; if (hang) for (;;) pause(); atomic_fetch_add(&S->suspends, 1); usleep(rand_r(&seed) % 4000); }   // the GPU's work, short, long or never done
static pthread_mutex_t g_lc_mu = PTHREAD_MUTEX_INITIALIZER;
static int g_bg, g_intr, g_pause, g_susp, g_resumed; static _Atomic int g_exiting;
static void audio_apply(void) { dm_audio_suspend(g_susp || g_intr || g_exiting); }
// ---- each engine's own ----
@LIFE@
// ---- the game: writes both files of its save and commits, for ever; it stops only where the engine stops a guest thread, never inside a commit ----
static char work[512], save[512], neu[600];
static void put(const char *d, const char *n, int gen) {
    char p[700]; snprintf(p, sizeof p, "%s/%s", d, n); int f = open(p, O_WRONLY | O_CREAT | O_TRUNC, 0644); assert(f >= 0);
    int v[512]; for (int i = 0; i < 512; i++) v[i] = gen; assert(write(f, v, sizeof v) == sizeof v); close(f);
}
static int get(const char *d, const char *n) {   // the generation a file holds, -1 for a torn or missing one
    char p[700]; snprintf(p, sizeof p, "%s/%s", d, n); int f = open(p, O_RDONLY); if (f < 0) return -1;
    int v[513]; ssize_t k = read(f, v, sizeof v); close(f); if (k != 512 * (ssize_t)sizeof(int)) return -1;
    for (int i = 1; i < 512; i++) if (v[i] != v[0]) return -1;
    return v[0];
}
static void *game(void *a) {
    guest = 1;
    for (int gen = (int)(intptr_t)a;; gen++) {
        dm_guest_suspend_wait(); put(work, "slot", gen);
        dm_guest_suspend_wait(); put(work, "index", gen);
        dm_guest_suspend_wait();
        swap_rm_tree(neu); assert(!mkdir(neu, 0755)); put(neu, "slot", get(work, "slot")); put(neu, "index", get(work, "index"));
        assert(!plat_rename_swap(neu, save)); swap_rm_tree(neu);
        atomic_store(&S->acked, gen); atomic_fetch_add(&S->commits, 1);
    }
    return NULL;
}
static void *stop(void *a) {   // the player's Stop: the game is asked, on a thread of its own, and runs until it left the section
    (void)a; usleep(rand() % 20000);
    pthread_mutex_lock(&g_lc_mu); g_exiting = 1; suspend_apply("exit request"); audio_apply(); pthread_mutex_unlock(&g_lc_mu);
    int c = atomic_load(&S->commits); for (int i = 0; i < 3000 && atomic_load(&S->commits) < c + 2; i++) usleep(1000);
    if (atomic_load(&S->commits) >= c + 2) atomic_fetch_add(&S->exits, 1);
    pthread_mutex_lock(&g_lc_mu); g_exiting = 0; pthread_mutex_unlock(&g_lc_mu);
    kill(getpid(), SIGKILL); return NULL;
}
static void run(unsigned s, int gen) {
    seed = s; srand(s); hang = s % 10 == 9;
    pthread_t t, u; pthread_create(&t, NULL, game, (void *)(intptr_t)gen);
    if (s % 3 == 0 && !hang) pthread_create(&u, NULL, stop, NULL);
    static const int orders[][6] = {{2, 3, 0, 1, -1}, {2, 3, 4, 0, 1, -1}, {4, 2, 3, 5, -1}, {0, 3, 0, 1, 2, -1}, {5, 0, 1, 4, 2, 3}, {0, 1, 2, 3, 4, 5}, {1, 2, 0, 1, 7, -1}};
    for (;;) { const int *o = orders[rand() % 7]; for (int i = 0; i < 6 && o[i] >= 0; i++) { if (o[i] != 7) nxhost_lifecycle(o[i]); if (rand() % 3 == 0) usleep(rand() % 1500); } }
}
int main(int argc, char **argv) {
    assert(argc == 3); int rounds = atoi(argv[2]);
    snprintf(work, sizeof work, "%s/work", argv[1]); snprintf(save, sizeof save, "%s/save", argv[1]); snprintf(neu, sizeof neu, "%s.new", save);
    S = mmap(NULL, sizeof *S, PROT_READ | PROT_WRITE, MAP_SHARED | MAP_ANONYMOUS, -1, 0); assert(S != MAP_FAILED);
    mkdir(work, 0755); mkdir(save, 0755); put(save, "slot", 1); put(save, "index", 1); atomic_store(&S->acked, 1);
    int unfinished = 0;
    // At least these rounds, and on a busy disk more until the game committed as many times: few commits say little
    for (int r = 0; r < rounds || (r < rounds * 6 && atomic_load(&S->commits) < rounds); r++) {
        pid_t p = fork(); assert(p >= 0);
        if (!p) run((unsigned)r, atomic_load(&S->acked) + 1);
        srand(1000 + (unsigned)r); if (r % 3 || r % 10 == 9) { usleep(rand() % 40000); kill(p, SIGKILL); }   // Android ends the process at any moment; else the player's Stop does
        int st; assert(waitpid(p, &st, 0) == p); assert(WIFSIGNALED(st) && WTERMSIG(st) == SIGKILL);
        // the next start: the mount finishes what was cut off, as hle_fs.c does
        int a = get(save, "slot"), b = get(save, "index"); unfinished += a != b || !access(neu, F_OK);
        plat_swap_recover(save); a = get(save, "slot"); b = get(save, "index"); int k = atomic_load(&S->acked);
        if (a != b || (a != k && a != k + 1)) { fprintf(stderr, "round %d: slot %d, index %d, the game was told %d\n", r, a, b, k); return 1; }
        atomic_store(&S->acked, a);
    }
    printf("%d commits, %d pauses, %d stops that waited for the game, %d cut off\n", S->commits, S->suspends, S->exits, unfinished);
    return S->commits < rounds || S->suspends < rounds || !S->exits || !unfinished;
}
'''


@unittest.skipUnless(CC and os.name == 'posix' and os.uname().sysname == 'Linux', 'Linux and a C compiler required')
class Save(unittest.TestCase):
    def test_no_order_halves_or_loses_a_save(self):
        swap = 'if (!syscall(SYS_renameat2,'   # the Switch 2 engine swaps the folders where the storage can, and goes file by file with a journal where it cannot (shared storage)
        for name, tree, files in (('Switch 1', REPO, False), ('Switch 2, folders swapped', REPO / 's2', False), ('Switch 2, file by file', REPO / 's2', True)):
            with self.subTest(engine=name), tempfile.TemporaryDirectory() as t:
                p, o, l = (read(tree / 'dm/host' / f) for f in ('plat/plat_android.c', 'hle_os.c', 'android/input_android.c'))
                helper = p.index('static struct dirent *save_next(')
                end = p.index('\n}', helper) + 2 if p[helper:p.index('\n', helper)].rstrip().endswith('{') else p.index('\n', helper)
                journal = 'int plat_rename_swap(const char *a, const char *b);\n' + p[helper:end] + '\n' + p[p.index('static int swap_rm_cb'):p.index('// Linux keeps an application')]
                if files:
                    self.assertEqual(journal.count(swap), 1); journal = journal.replace(swap, 'if (errno = EINVAL, !syscall(-1,')
                # the Switch 2 engine also holds by a signal what still runs in game code half a second later (hle_thread.c): never a thread in host code, as a commit is, so its own
                # weak stand-in, which does nothing, says the same here
                late = re.search(r'^__attribute__\(\(weak\)\) void dm_guest_suspend_threads\(.*$', o, re.M)
                late = late or re.search(r'^__attribute__\(\(weak\)\) void dm_guest_suspend_threads\(int on\);', read(tree / 'dm/host/dm.h'), re.M)   # 3DECKER-NX: the Switch 1 engine only declares it weak, and asks first
                self.assertEqual(late is not None, 'dm_guest_suspend_threads(on' in o)
                gs = (late[0] + '\n' if late else '') + re.search(r'^static pthread_mutex_t g_gs_mu.*$', o, re.M)[0] + '\n' + func(o, 'void dm_guest_suspend(int on) {') + func(o, 'void dm_guest_suspend_wait(void) {')
                life = func(l, 'static void suspend_apply(const char *why) {') + func(l, 'void nxhost_lifecycle(int ev) {')
                c, exe = Path(t) / 't.c', Path(t) / 't.out'
                c.write_text(KILL.replace('@JOURNAL@', journal).replace('@GUEST@', gs).replace('@LIFE@', life), encoding='utf-8')
                r = subprocess.run([CC, '-std=gnu11', '-O1', '-pthread', '-Wno-address', '-o', str(exe), str(c)], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stderr)
                r = subprocess.run([str(exe), t, '300'], capture_output=True, text=True, timeout=170)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                print(name + ':', r.stdout.strip())


if __name__ == '__main__':
    unittest.main()
