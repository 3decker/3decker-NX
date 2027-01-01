"""The app's own update (dev.peanuts.update, peanuts-docs/development/UPDATES.md): the download that goes on where it stopped and hands out only the release's bytes, what an
APK must be before Android's installer gets it, and the words of every failure (UpdateJvmTest on the JVM, no Android classes). Skipped without a JDK."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
import sys as _sys
from pathlib import Path as _Path
_sys.path.append(str(_Path(__file__).resolve().parents[2] / 'dm/tools/tests'))
import javarun  # noqa: E402  (UTF-8 javac/java and a timeout on every OS)

REPO = Path(__file__).resolve().parents[2]
APP = REPO / 'android/app/src'
UPDATE = APP / 'main/java/dev/peanuts/update'
TEST = APP / 'jvmtest/java/dev/peanuts/update/UpdateJvmTest.java'


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Jvm(unittest.TestCase):
    def test_jvm(self):
        with tempfile.TemporaryDirectory(prefix='appupdate_') as t:
            c = javarun.run(['javac', '-encoding', 'UTF-8', '-Xlint:all', '-Werror', '-d', t] + [str(UPDATE / f'{n}.java') for n in ('Problem', 'ApkDownload', 'ApkCheck', 'HttpWeb')]
                               + [str(TEST)], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = javarun.run(['java', '-Djava.io.tmpdir=' + t, '-cp', t, 'dev.peanuts.update.UpdateJvmTest'], capture_output=True, text=True, timeout=120)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertRegex(r.stdout, r'^ok \d+')

    def test_small_update(self):
        """3DECKER-NX: an update that carries only what changed (Patch, SmallUpdate): byte for byte or not at all, damaged and lying patches, another installed APK, and the way
        back to the whole download. 96 MB of memory: a patch of any size needs a few small buffers"""
        with tempfile.TemporaryDirectory(prefix='smallupdate_') as t:
            c = javarun.run(['javac', '-encoding', 'UTF-8', '-Xlint:all', '-Werror', '-d', t] + [str(UPDATE / f'{n}.java') for n in ('Problem', 'ApkDownload', 'Patch', 'SmallUpdate')]
                            + [str(TEST.with_name(f'{n}.java')) for n in ('SmallUpdateJvmTest', 'PatchTool')], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = javarun.run(['java', '-Xmx96m', '-Djava.io.tmpdir=' + t, '-cp', t, 'dev.peanuts.update.SmallUpdateJvmTest', str(APP / 'jvmtest/resources/patch')], capture_output=True, text=True, timeout=300)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertRegex(r.stdout, r'^ok \d+')

    def test_a_release_in_a_folder_is_for_test_apps_only(self):
        """TestRelease with each app's BuildConfig: the published one (and Peanuts' own) takes no folder, whatever update.txt says; the test app and a debug build do"""
        main = ('import dev.peanuts.update.TestRelease; public class M { public static void main(String[] a) throws Exception { java.util.Map<String, String> o = new java.util.HashMap<>(); o.put("dir", a[0]); '
                'System.out.print(TestRelease.list(o)); } }')
        for release, app, taken in ((True, 'dev.threedecker.nx', False), (True, 'dev.threedecker.nx.v21', False), (True, 'dev.threedecker.nxtest', False), (True, 'dev.threedecker.nx.test', True), (True, 'dev.threedecker.nx.test.modulos', True), (True, 'dev.threedecker.nx.test.a.b', False), (False, 'dev.threedecker.nx', True)):
            with self.subTest(app=app, release=release), tempfile.TemporaryDirectory(prefix='testrelease_') as t:
                t = Path(t); (t / 'dev/nxnative/android').mkdir(parents=True); (t / 'releases.json').write_text('[]', encoding='utf-8'); (t / 'M.java').write_text(main, encoding='utf-8')
                (t / 'dev/nxnative/android/BuildConfig.java').write_text(f'package dev.nxnative.android; public final class BuildConfig {{ public static final boolean NX_RELEASE = {str(release).lower()}; public static final String APPLICATION_ID = "{app}"; }}', encoding='utf-8')
                c = javarun.run(['javac', '-encoding', 'UTF-8', '-d', str(t), str(t / 'M.java'), str(t / 'dev/nxnative/android/BuildConfig.java')] + [str(UPDATE / f'{n}.java') for n in ('TestRelease', 'ApkDownload', 'Problem')], capture_output=True, text=True)
                self.assertEqual(c.returncode, 0, c.stderr)
                r = javarun.run(['java', '-cp', str(t), 'M', str(t)], capture_output=True, text=True, timeout=60)
                self.assertEqual((r.returncode, r.stdout), (0, '[]' if taken else 'null'), r.stderr)


def read(p): return p.read_text(encoding='utf-8')


class Wiring(unittest.TestCase):
    UPDATER = APP / 'main/java/dev/nxnative/android/Updater.java'
    UI = APP / 'main/java/dev/peanuts/ui'

    def test_the_release_takes_no_test_source(self):
        """update.txt and a release in a folder name where an update comes from: never in the release"""
        self.assertIn('if (BuildConfig.NX_RELEASE && !BuildConfig.APPLICATION_ID.matches(".*\\\\.test(\\\\.[a-z0-9]+)?")) return m;', read(self.UPDATER), 'only the side-by-side test app (never published) reads update.txt')
        self.assertIn('on = BuildConfig.NX_RELEASE && !BuildConfig.APPLICATION_ID.matches(".*\\\\.test(\\\\.[a-z0-9]+)?") || !o.containsKey("dir") ? null', read(UPDATE / 'TestRelease.java'))
        self.assertIn('if (BuildConfig.NX_RELEASE) return true;', read(self.UI / 'UpdatePage.java'))
        self.assertIn('!BuildConfig.NX_RELEASE', [l for l in read(APP / 'main/java/dev/nxnative/android/MainActivity.java').splitlines() if 'release_page_sample' in l][0])
        self.assertIn('HttpWeb() { this("https"); }', read(UPDATE / 'HttpWeb.java'))
        self.assertIn('TestRelease.on : new HttpWeb();', read(UPDATE / 'Updates.java'), 'the app asks over https')

    def test_pictures_follow_github_only(self):
        self.assertIn('allowedImageRedirect(hop == 0 ? null : url, cur, source)', read(APP / 'main/java/dev/nxnative/android/ReleaseImages.java'))

    def test_hooks(self):
        u = read(self.UPDATER)
        for call in ('UpdatePage.onStart(a, peanuts(a), checks(a))', 'UpdatePage.checkNow(a, peanuts(a))', 'UpdatePage.sample(a, offer(u), peanuts(a))', 'Updates.listAnswer(c)'):
            line = [l for l in u.splitlines() if call in l]
            self.assertEqual(len(line), 1, call)
            self.assertIn('// PEANUTS', line[0])
        self.assertRegex(read(APP / 'main/AndroidManifest.xml'), r'<activity android:name="dev\.peanuts\.ui\.UpdatePage"[^\n]*android:exported="false"[^\n]*PEANUTS')
        self.assertIn('UpdatePage.class.getName()', read(self.UI / 'AppScreens.java'), 'the second screen stays with the page')

    def test_install_asks_and_hashes(self):
        """Android's own question always; the bytes the installer gets are hashed as they are written, and nothing runs that the install would end"""
        i = read(UPDATE / 'Install.java')
        self.assertIn('setRequireUserAction(PackageInstaller.SessionParams.USER_ACTION_REQUIRED)', i)
        self.assertLess(i.index('if (!got.equals(p.sha256)) throw'), i.index('s.commit('))
        for what in ('ReuseCheck.gameRunning(c)', 'BuildPipeline.running() != 0', 'ModBuildPipeline.running() != 0'):
            self.assertIn(what, i)
        up = read(UPDATE / 'Updates.java')
        body = up[up.index('public static void install(Activity a)'):]
        self.assertLess(body.index('Install.free(app)'), body.index('Install.commit('))
        self.assertLess(body.index('Install.check(app, apk)'), body.index('Install.commit('))
        self.assertIn('if (resumed && !gone(a)) Updates.ask(a); else waiting = true;', up, 'the question waits for the app to be in front')

    def test_no_way_to_the_installer_without_the_save_backup(self):
        """3DECKER-NX: a download that ended on its page, and the way back from Android's permission page, went to the installer without the backup of the saves (2.0.8 to 2.1.4).
        The hand-over has one caller, the backup's end; a new session or a new call to it must come through there too"""
        code = {f: re.sub(r'/\*.*?\*/', '', re.sub(r'(?<!:)//[^\n]*', '', read(f)), flags=re.S) for f in (APP / 'main/java').rglob('*.java')}
        up, old = code[UPDATE / 'Updates.java'], code[self.UPDATER]
        self.assertEqual(sorted(f.name for f, s in code.items() if 'createSession(' in s), ['Install.java', 'Updater.java'])
        # dev.peanuts.update: Install.commit only in handOver, handOver only from the end of the backup, for the release asked for
        self.assertEqual([f.name for f, s in code.items() for _ in re.findall(r'\bInstall\.commit\(', s)], ['PieceStore.java', 'Updates.java', 'Updates.java'], 'the whole app, or its pieces')
        self.assertEqual(up.count('handOver('), 2, 'its declaration and one call')
        self.assertIn('private static void handOver(Activity a) {', up)
        body = up[up.index('public static void install(Activity a) {'):up.index('private static void handOver(')]
        self.assertRegex(body, r'UpdateSavesUi\.beforeInstall\(a, offer\.version, \(\) -> \{ if \(offer != null && offer\.tag\.equals\(tag\)\) handOver\(a\); \}\);')
        self.assertLess(up.index('private static void handOver('), up.index('Install.commit('))
        # the consoles that are pieces: every step makes its own backup first (a name never used before), and the hand-over is inside what runs at its end
        store = code[UPDATE / 'PieceStore.java']
        self.assertRegex(store, r'UpdateSavesUi\.beforeInstall\(a, "pieces-" \+ System\.nanoTime\(\), \(\) -> \{\s*if \(phase != Phase\.READY\) return;\s*set\(Phase\.INSTALLING, null\);\s*new Thread\(\(\) -> step\(app\)')
        self.assertEqual(len(re.findall(r'(?<![\w.])step\(', store)), 2, 'its declaration and one call')
        self.assertLess(store.index('beforeInstall('), store.index('step(app)'))
        self.assertLess(store.index('private static void step('), store.index('Install.commit('))
        self.assertEqual(store.count('beforeInstall('), 1)
        # the older path, which still installs the Mali version over this one
        self.assertEqual(len(re.findall(r'(?<![\w.])commit\(', old)), 2, 'its declaration and one call')
        self.assertRegex(old, r'UpdateSavesUi\.beforeInstall\(a, apk\.getName\(\), \(\) -> \{\s*try \{ commit\(a, apk\); \}')

    def test_a_small_update_goes_the_same_way_to_the_installer(self):
        """3DECKER-NX: it only makes the APK a whole download would have left; the backup of the saves and the installer come after it and know nothing of it"""
        up = read(UPDATE / 'Updates.java')
        for f in ('Patch', 'SmallUpdate'):
            for no in ('Installer', 'Install.', 'Intent', 'android.', 'ApkCheck.'):
                self.assertNotIn(no, re.sub(r'/\*.*?\*/|//[^\n]*', '', read(UPDATE / f'{f}.java'), flags=re.S), f)
        dl = up[up.index('public static void download(Context c'):up.index('public static void pause()')]
        small, check, ready = dl.index('SmallUpdate.run('), dl.index('Install.check(app, ApkDownload.apk(dir(app)));'), dl.index('{ set(Phase.READY, null); ready(); }')
        self.assertTrue(dl.index('if (small == null) ApkDownload.run(') < small < check < ready)
        self.assertEqual(up.count('SmallUpdate.run('), 1)
        self.assertRegex(up[up.index('private static void ready()'):], r'^private static void ready\(\) \{\s*Activity a = front\.get\(\);\s*if \(!gone\(a\) && onPage\) install\(a\);')
        self.assertEqual(len(re.findall(r'(?<![\w.])ready\(\);', up)), 1)
        self.assertIn('Install.commit(app, apk, o.apk.sha256, TOLD);', up, "the whole APK's own SHA-256, whatever made it")
        # what does not work is the whole version, and only when the player says so
        self.assertEqual(dl.count('ApkDownload.run('), 1)
        self.assertIn('prefs(app).edit().putString("whole", o.tag).apply();', dl)
        self.assertIn('SmallUpdate.build(dir(c)).delete();', up[up.index('private static void tidy('):])

    def test_the_whole_app_never_goes_over_an_app_in_pieces(self):
        """3DECKER-NX: one APK in a full install takes every split out: the player's consoles would go without a word"""
        ins, old = read(UPDATE / 'Install.java'), read(self.UPDATER)
        self.assertRegex(ins, r'static void commit\(Context c, File apk, String sha256, Told told\) throws Problem \{\s*whole\(c\);')
        self.assertRegex(old, r'private static void commit\(Activity a, File apk\) throws IOException \{\s*Context app = a\.getApplicationContext\(\);\s*dev\.peanuts\.update\.Install\.whole\(app\);')
        body = old[old.index('static void switchFlavor('):]
        self.assertLess(body.index('Install.whole(app)'), body.index('releases(app)'), 'before anything is downloaded')

    def test_pieces(self):
        with tempfile.TemporaryDirectory() as t:
            c = javarun.run(['javac', '-encoding', 'UTF-8', '-Xlint:all', '-Werror', '-d', t, *[str(UPDATE / f'{n}.java') for n in ('Problem', 'ApkDownload', 'Patch', 'SmallUpdate', 'PieceList')],
                             str(TEST.with_name('PieceListJvmTest.java'))], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            j = javarun.run(['java', '-cp', t, 'dev.peanuts.update.PieceListJvmTest', str(APP / 'jvmtest/resources/patch'), t, str(REPO / 'android/app/pieces.tsv')], capture_output=True, text=True)
            self.assertEqual(j.returncode, 0, j.stdout + j.stderr)

    def test_one_save_backup_at_a_time(self):
        """Its page turned or closed meanwhile: no second backup, a backup that is whole counts for the next Install, and nothing is installed from a screen that is gone"""
        s = read(APP / 'main/java/dev/nxnative/android/UpdateSavesUi.java')
        s = s[s.index('public static void beforeInstall('):s.index('private static final String FAILED')]
        steps = ['version.equals(doneFor)) { install.run(); return; }', 'if (running) {', '.show();\n        running = true;', 'UpdateSaves.update(', 'running = false;', 'doneFor = version;', 'if (SaveUi.closed(a, d)) { if (gone != null) gone.run(); return; }', 'switch (r.outcome)']
        at = [s.replace('\r\n', '\n').index(x) for x in steps]
        self.assertEqual(at, sorted(at))

    def test_a_picked_save_folder_that_is_gone_is_said(self):
        """3DECKER-NX: one renamed or deleted, with the folder it was in still there, was left out of the backup without a word (UpdateSavesJvmTest has the decision)"""
        s = read(APP / 'main/java/dev/nxnative/android/UpdateSavesUi.java')
        self.assertIn('Folders.goneSave(c, g) != null || Folders.savesFolderProblem(c, g) != null, missed, away);', s)
        self.assertRegex(s, r'"switch2/folders/" \+ id \+ "/", base, true,')
        self.assertIn('| !UpdateSaves.add(l, prefix, save, expected)) { missed.add(save.getPath()); away.add(prefix + save.getName()); }', s)

    def test_the_mali_version_goes_on_when_home_is_made_again(self):
        """3DECKER-NX: the screen gone at the end of the download or of the backup stopped the install without a word: Home goes on, the one there or the next (Updater.resume)"""
        u = read(self.UPDATER)
        dl = u[u.index('private static void download(Activity a'):u.index('static void switchFlavor(')]
        self.assertIn('if (on == null || gone(on)) { pending = got; failed = fail; return; }', dl)
        self.assertNotIn('if (gone(a)) return;', dl)
        ins = u[u.index('private static void install(Activity a, File apk)'):u.index('static void resume(Activity a)')]
        self.assertIn('if (on == null || gone(on)) pending = apk; else install(on, apk);', ins)
        self.assertLess(u.index('front = new WeakReference<>(a);', u.index('static void resume(')), u.index('File f = pending;'))
        self.assertIn('if (failed != null) { String why = failed; failed = null; msg(a, "Update not installed", why); }', u)

    def test_every_next_step_has_its_button(self):
        p, page = read(UPDATE / 'Problem.java'), read(self.UI / 'UpdatePage.java')
        for step in ('AGAIN', 'PAGE', 'STORAGE', 'ANYWAY', 'WHOLE'):
            self.assertIn(f'Next.{step})', p)
            self.assertIn(f'case {step}:', page)


if __name__ == '__main__':
    unittest.main()
