"""Runtime shader detection reads the APK tools archive without loading PackNative/CPython."""
import re
import shutil
import struct
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path
import sys as _sys
from pathlib import Path as _Path
_sys.path.append(str(_Path(__file__).resolve().parents[2] / 'dm/tools/tests'))
import javarun  # noqa: E402  (UTF-8 javac/java and a timeout on every OS)

REPO = Path(__file__).resolve().parents[2]
SRC = REPO / 'android/app/src/main/java/dev/peanuts/build/RuntimeShaderMap.java'
PACKED = REPO / 'android/app/src/main/java/dev/nxnative/android/PackedTable.java'   # 3DECKER-NX
_sys.path.append(str(REPO / 'tools/pc-prep'))
import packed_table  # noqa: E402


class SharedEngine(unittest.TestCase):
    """3DECKER-NX: Koei Tecmo's engine compiles the same 7 GLSL sources at boot in each of these games; A.O.T. 2's map lacked them and its screen stayed black"""
    def test_profiles_name_the_boot_shaders(self):
        def rows(title):
            text = (REPO / 'dm/games' / title / 'shader_map.tsv').read_text(encoding='utf-8')
            return {tuple(l.split('\t')[2:5]) for l in text.splitlines() if '\t/glslc_capture/' in l}
        def groups(title):
            text = (REPO / 'dm/games' / title / 'game.tsv').read_text(encoding='utf-8')
            return next(l for l in text.splitlines() if l.startswith('shader_groups\t'))
        want = rows('0100AE00096EA000')   # Hyrule Warriors: Definitive Edition: the same sdk and GLSLC builds as A.O.T. 2
        self.assertEqual(len(want), 7)
        for title in ('0100F15003E64000', '0100F6C00641C000'):
            self.assertEqual(rows(title), want, title)
            self.assertIn('/glslc_capture/=runtime', groups(title), title)
        self.assertLessEqual({'8f8eab868b7515ae', '4a9827c6eb662959', '24344858e2453d06'}, {k for _, k, _ in want})   # the ones the players' logs name


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class RuntimeShaderMap(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix='runtime_shader_map_')
        cls.root = Path(cls.tmp.name)
        runner = cls.root / 'RuntimeShaderMapTest.java'
        runner.write_text('''package dev.peanuts.build;
import java.io.*;
public final class RuntimeShaderMapTest {
    public static void main(String[] args) throws Exception {
        try {
            if (args.length == 5 && args[0].equals("still-missing")) System.out.println(RuntimeShaderMap.stillMissing(Integer.parseInt(args[1]), Integer.parseInt(args[2]), Integer.parseInt(args[3]), Integer.parseInt(args[4])));   // PEANUTS
            else if (args.length >= 9 && args[0].equals("next")) {   // 3DECKER-NX: the record is written and read back, as from one build to the next
                RuntimeShaderMap.Start s = new RuntimeShaderMap.Start(); s.end = args[6].equals("-") ? "" : args[6]; s.used = Integer.parseInt(args[7]); s.pack = 2000;
                for (int i = args.length > 10 ? Integer.parseInt(args[10]) : 0; i > 0; i--) s.closes(Integer.parseInt(args[2]), args[11]);
                File f = File.createTempFile("start", ".tsv"); s.write(f); s = RuntimeShaderMap.Start.read(f); f.delete();
                System.out.println(new String[] {"keep", "rerun", "start"}[RuntimeShaderMap.next(Integer.parseInt(args[1]), Integer.parseInt(args[2]), Boolean.parseBoolean(args[3]), Boolean.parseBoolean(args[4]), Boolean.parseBoolean(args[5]), s, Integer.parseInt(args[8]), args.length > 9 ? Integer.parseInt(args[9]) : 0, "2.1.6")]);
            }
            else if (args.length == 5 && args[4].equals("not-found")) System.out.println(RuntimeShaderMap.missingStatic(new FileInputStream(args[0]), args[1], new File(args[2]), null, args[3].equals("-") ? null : new File(args[3])));   // 3DECKER-NX
            else if (args.length == 3 && args[2].equals("keeps-all")) System.out.println(RuntimeShaderMap.keepsAll(new FileInputStream(args[0]), args[1]));   // 3DECKER-NX
            else if (args.length == 2 && args[1].equals("capture-ms")) System.out.println(RuntimeShaderMap.captureMs(args[0]));
            else if (args.length == 3 && args[2].equals("glslc-outputs")) System.out.println(RuntimeShaderMap.glslcOutputs(new FileInputStream(args[0]), args[1]) + " " + RuntimeShaderMap.compilesAtStart(new File(args[0]).getParentFile()));   // 3DECKER-NX
            else if (args.length == 3 && args[2].equals("glslc-whole")) System.out.println(RuntimeShaderMap.glslcWhole(new FileInputStream(args[0]), args[1]));   // 3DECKER-NX
            else if (args.length == 8 && args[0].equals("next-whole")) {   // 3DECKER-NX: fed, have, end, used (the pack had 100 shaders then), closed, by, shaders in the pack; the record is written and read back
                RuntimeShaderMap.Start s = new RuntimeShaderMap.Start(); s.end = args[3].equals("-") ? "" : args[3]; s.used = Integer.parseInt(args[4]); s.pack = s.used < 0 ? -1 : 100;
                for (int i = Integer.parseInt(args[5]); i > 0; i--) s.closes(Integer.parseInt(args[2]), args[6]);
                File f = File.createTempFile("start", ".tsv"); s.write(f); s = RuntimeShaderMap.Start.read(f); f.delete();
                System.out.println(RuntimeShaderMap.NEXT[RuntimeShaderMap.nextWhole(Boolean.parseBoolean(args[1]), Integer.parseInt(args[2]), s, Integer.parseInt(args[7]), "2.1.8")]);
            }
            else if (args.length == 4 && args[0].equals("settled")) System.out.println(RuntimeShaderMap.settled(Integer.parseInt(args[1]), Integer.parseInt(args[2]), Long.parseLong(args[3])));   // 3DECKER-NX
            else if (args.length == 3 && args[2].equals("addons")) System.out.println(RuntimeShaderMap.addonsUnlisted(new FileInputStream(args[0]), args[1]));   // 3DECKER-NX
            else if (args.length == 2 && args[1].equals("all-runtime")) System.out.println(RuntimeShaderMap.allRuntime(new File(args[0])));   // PEANUTS
            else if (args.length > 2 && args[2].equals("capture-keys")) System.out.println("[" + RuntimeShaderMap.captureKeys(new FileInputStream(args[0]), args[1]) + "]");
            else if (args.length > 3 && args[3].equals("runtime-files")) System.out.println(RuntimeShaderMap.missingRuntime(new File(args[0]), new File(args[2])));
            else if (args.length > 3 && args[3].equals("runtime-files-same-build")) System.out.println(RuntimeShaderMap.missingRuntime(new File(args[0]), new File(args[2]), true));   // 3DECKER-NX
            else if (args.length > 4) System.out.println(RuntimeShaderMap.matchesBuild(new FileInputStream(args[0]), args[1], java.util.Arrays.asList(args[4].split(","))));
            else if (args.length > 3) System.out.println(RuntimeShaderMap.missingStatic(new FileInputStream(args[0]), args[1], new File(args[2]), args[3].isEmpty() || !new File(args[3]).isDirectory() ? null : new File(args[3])));
            else if (args.length > 2) System.out.println(RuntimeShaderMap.missing(new FileInputStream(args[0]), args[1], new File(args[2])));
            else System.out.println(RuntimeShaderMap.compilesAtRunTime(new FileInputStream(args[0]), args[1]));
        } catch (IOException e) {
            System.out.println("error: " + e.getMessage());
        }
    }
}
''', encoding='utf-8', newline='')
        javarun.run(['javac', '-d', str(cls.root), str(SRC), str(PACKED), str(runner)], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def detect(self, entries, title, library=None, static=False, builds=None):
        """The answer for the plain tables (a kit) and for the packed ones (3DECKER-NX: the APK's tools.zip), which must be one"""
        plain = self.detect_zip(entries, title, library, static, builds)
        entries = {n: packed_table.pack(t.encode('utf-8')) if n.endswith('/shader_map.tsv') else t for n, t in entries.items()}
        self.assertEqual(self.detect_zip(entries, title, library, static, builds), plain, 'with the map packed')
        return plain

    def detect_zip(self, entries, title, library, static, builds):
        archive = self.root / 'tools.zip'
        with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as z:
            for name, text in entries.items():
                z.writestr(name, text)
        args = ['java', '-cp', str(self.root), 'dev.peanuts.build.RuntimeShaderMapTest', str(archive), title]
        if library is not None:
            args.append(str(library))
        if static:
            args.append("static")
        if builds is not None:
            args.append(builds)
        r = javarun.run(args,
                           check=True, capture_output=True, text=True)
        return r.stdout.strip()

    def capture_keys(self, entries, title):
        archive = self.root / 'tools-keys.zip'
        with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as z:
            for name, text in entries.items():
                z.writestr(name, text)
        r = javarun.run(['java', '-cp', str(self.root), 'dev.peanuts.build.RuntimeShaderMapTest', str(archive), title, 'capture-keys'],
                           check=True, capture_output=True, text=True)
        return r.stdout.strip()

    def still_missing(self, before, have, runtime_left, in_pack=2000):   # PEANUTS
        r = javarun.run(['java', '-cp', str(self.root), 'dev.peanuts.build.RuntimeShaderMapTest', 'still-missing', *map(str, (before, have, runtime_left, in_pack))],
                           check=True, capture_output=True, text=True)
        return int(r.stdout.strip())

    def test_still_missing_after_the_capture(self):   # PEANUTS: issue #1764
        """BuildService.stepRuntimeShaders after the capture start: the count to stop the build for, 0 to keep the pack"""
        self.assertEqual(self.still_missing(0, 31, 0), 0, 'every shader captured')
        self.assertEqual(self.still_missing(0, 28, 3), 0, 'ASTLIBRA Revision: 28 of 31 in the 150 s, its presses do not lead to the other 3')
        self.assertEqual(self.still_missing(28, 28, 3), 0, 'its Retry: the folder holds the 28, so no game is started')
        self.assertEqual(self.still_missing(0, 1, 8), 8, 'a start cut short (Fire Emblem: Three Houses has nine at boot): a Retry starts the game again')
        self.assertEqual(self.still_missing(1, 1, 8), 0, '3DECKER-NX: that start got no more than the first: the game plays without them')
        self.assertEqual(self.still_missing(1, 3, 6), 6, 'it got more: once more')
        self.assertEqual(self.still_missing(1, 1, 42, 1), 42, 'a pack that lacks more than it has draws nothing (The Binding of Isaac: every shader is made at boot)')
        self.assertEqual(self.still_missing(0, 5, 31), 31, 'captures the second run did not take')
        self.assertEqual(self.still_missing(25, 25, 1), 0, '3DECKER-NX: A.O.T. 2 (#7661): 25 files, one of its list not among them; its 29 file shaders are not counted')

    def java(self, *a): return javarun.run(['java', '-cp', str(self.root), 'dev.peanuts.build.RuntimeShaderMapTest', *map(str, a)], check=True, capture_output=True, text=True).stdout.strip()

    def test_what_a_build_does_with_a_finished_pack(self):   # 3DECKER-NX
        """RuntimeShaderMap.next: rows of the list missing, files there, whether the game's every program is kept, whether the pack has their own list, whether the split reads the
        folder; then the record (how the start ended, how many files the pack was made with, of 2,000 shaders) and the shaders the pack has now"""
        for cut in (3, 4, 5, 8, 20, 25):   # A.O.T. 2: 25 programs, six of its seven rows; a start the game's end cut short is made again, whatever it gave and whether the pack has its list
            for adopted in ('true', 'false'):
                self.assertEqual(self.java('next', 7 - min(6, cut // 2 + 1), cut, 'true', adopted, 'true', 'cut', cut, 2000), 'start', (cut, adopted))
        for args, want, why in (((1, 25, 'true', 'true', 'true', 'quiet', 25, 2000), 'keep', 'its start ran its course and the pack has all it gave'),
                                ((1, 25, 'true', 'false', 'true', 'quiet', 25, 2000), 'keep', 'its list was not taken: the same job again would not take it either'),
                                ((1, 25, 'true', 'true', 'true', 'limit', 25, 2000), 'keep', 'all its time is its course too'),
                                ((1, 25, 'true', 'false', 'true', '-', -1, 2000), 'start', 'the files of 2.1.3: how their start ended is not known'),
                                ((1, 25, 'true', 'false', 'false', 'quiet', -1, 2000), 'rerun', 'a build stopped after its start: the files are there'),
                                ((0, 25, 'true', 'true', 'true', 'cut', 25, 2000), 'start', 'every row is there, but not every program'),
                                ((1, 25, 'true', 'true', 'true', 'quiet', 25, 1900), 'rerun', 'another pack was put there, whatever its time'),
                                ((1, 25, 'true', 'true', 'true', 'quiet', 20, 2000), 'rerun', 'files the pack was not made with'),
                                ((0, 31, 'false', 'false', 'true', 'cut', 31, 2000), 'keep', 'another game has its whole list'),
                                ((3, 28, 'false', 'false', 'true', '-', -1, 2000), 'rerun', 'ASTLIBRA Revision of an older app: as before, no start'),
                                ((3, 28, 'false', 'false', 'true', 'limit', 28, 2000), 'keep', 'and once'),
                                ((3, 28, 'false', 'false', 'true', 'cut', 28, 2000), 'start', 'it was cut'),
                                ((8, 1, 'false', 'false', 'true', 'limit', 1, 2000), 'start', 'fewer files than are missing: as before'),
                                ((7, 0, 'true', 'false', 'false', '-', -1, 2000), 'start', 'the first build'),
                                # the count of a whole start (glslc_keep_all's second value), then how many times the game closed by itself there and in which app
                                ((1, 25, 'true', 'false', 'true', '-', -1, 2000, 25), 'rerun', 'an older app saved all 25: no other start'),
                                ((1, 24, 'true', 'false', 'true', '-', -1, 2000, 25), 'start', 'and not all'),
                                ((1, 25, 'true', 'false', 'true', 'cut', 25, 2000, 25), 'start', 'known to be cut: the count is of one phone'),
                                ((3, 8, 'true', 'true', 'true', 'cut', 8, 2000, 25, 1, '2.1.6'), 'start', 'closed once'),
                                ((3, 8, 'true', 'true', 'true', 'cut', 8, 2000, 25, 2, '2.1.6'), 'keep', 'twice at the same point'),
                                ((3, 8, 'true', 'true', 'true', 'cut', 5, 2000, 25, 2, '2.1.6'), 'rerun', 'twice, with files the pack was not made with'),
                                ((3, 8, 'true', 'true', 'true', 'cut', 8, 2000, 25, 2, '2.1.5'), 'start', 'in another app version'),
                                ((7, 0, 'true', 'false', 'false', 'cut', -1, 2000, 25, 2, '2.1.6'), 'keep', 'twice without any'),
                                ((43, 1, 'false', 'false', 'true', 'cut', 1, 1, 0, 2, '2.1.6'), 'start', 'a pack that can draw nothing is never left so'),
                                ((8, 1, 'false', 'false', 'true', 'cut', 1, 2000, 0, 2, '2.1.6'), 'keep', 'another game')):
            self.assertEqual(self.java('next', *args), want, why)

    def test_a_shader_that_could_not_be_made_is_not_one_the_files_lack(self):   # 3DECKER-NX
        """Three rows of the files: one in the library, one that the split found and that could not be made, one it did not find"""
        title = '0100000000000001'
        row = 'vs_file.bin\t{0}\tvertex\t{1}\t/base/file\n'
        archive, split = self.root / 'notfound.zip', self.root / 'split_map.tsv'
        with zipfile.ZipFile(archive, 'w') as z: z.writestr(f'dm/games/{title}/shader_map.tsv', ''.join(row.format(i, str(i) * 16) for i in (1, 2, 3)))
        split.write_text('package\tindex\tstage\tdm_ctl_sha16\tsource\n' + row.format(1, '1' * 16) + row.format(2, '2' * 16) + 'vs_runtime.bin\t0\tvertex\t' + '9' * 16 + '\t/glslc_capture/1.glslc\n', encoding='utf-8')
        lib = self.library(title, [('1' * 16, 1)])
        self.assertEqual(self.java(archive, title, lib, split, 'not-found'), '1')
        self.assertEqual(self.java(archive, title, lib, '-', 'not-found'), '2')

    def test_a_profile_that_keeps_every_program(self):   # 3DECKER-NX
        aot = '0100F6C00641C000'
        for title, text, want in ((aot, (REPO / f'dm/games/{aot}/game.tsv').read_text(encoding='utf-8'), 'true'), (aot, 'title_id\t' + aot + '\n', 'false'), (aot, 'glslc_keep_all\t0\n', 'false')):
            archive = self.root / 'keeps.zip'
            with zipfile.ZipFile(archive, 'w') as z: z.writestr(f'dm/games/{title}/game.tsv', text)
            r = javarun.run(['java', '-cp', str(self.root), 'dev.peanuts.build.RuntimeShaderMapTest', str(archive), title, 'keeps-all'], check=True, capture_output=True, text=True)
            self.assertEqual(r.stdout.strip(), want)

    def test_the_build_does_not_start_the_game_for_the_files_shaders(self):   # 3DECKER-NX: the order of BuildService.stepRuntimeShaders
        src = (REPO / 'android/app/src/main/java/dev/peanuts/build/BuildService.java').read_text(encoding='utf-8')
        step = src[src.index('    private File stepRuntimeShaders('):src.index('    private File stepFirstCapture(')]
        self.assertLess(step.index('if (next == RuntimeShaderMap.KEEP) return keptPack('), step.index('.capture('))
        self.assertIn('boolean enough = next == RuntimeShaderMap.RERUN || start.capture(', step)
        self.assertIn('if (all) need = RuntimeShaders.ALL;', step, 'the 7th file of any kind does not end the start')
        self.assertLess(step.index('.made(RuntimeShaders.fed(work, jobFile)'), step.index('RuntimeShaders.rerun(work, jobFile, all && '), 'a start that gave nothing new makes no second job')
        self.assertLess(step.index('RuntimeShaders.rerun('), step.index('RuntimeShaders.made(work, rebuilt);'))
        self.assertEqual(step.count('return keptPack('), 4, 'a kept pack says what it lacks')
        self.assertIn('notCaptured = notInFiles = 0;', src)
        self.assertIn('if (anyway) o.put("try_anyway", true);', (REPO / 'android/app/src/main/java/dev/peanuts/build/RuntimeShaders.java').read_text(encoding='utf-8'))
        none = step[step.index('made none in two starts'):]
        self.assertTrue(none[none.index('\n'):].lstrip().startswith('return keptPack(r, work, jobFile, pack, runtimeNeed);'), 'two starts without any: what is missing, and that they were cut')
        self.assertIn('The game closes by itself while its shaders are collected', src)
        self.assertIn('startCut = cut && !startCloses && !notOpened;', src, 'one notice for a game that did not open, not two')
        # 3DECKER-NX: a game that never opened (#7938): the pack is kept, by both kinds of start, and only one that cannot draw without them is refused
        first = src[src.index('    private File stepFirstCapture('):src.index('    /** (c) the companion')]
        for s in (step, first):
            self.assertLess(s.index('RuntimeShaders.inPack(pack) > 0) {'), s.index('if (have == 0 && notOpened) throw new IOException(GAME_NOT_OPENED);'))
        self.assertIn('if (!start.away()) enough = start.capture(', step, 'nobody came back in the whole wait: not once more')
        self.assertIn('filesUnread = (notOpened ? ShaderCapture.NOT_OPENED : "") + unread(r, dump);', src)
        self.assertIn('Its start was cut short, so some of its shaders may be missing. Tap Prepare again to make the rest.', src)
        self.assertIn('of its shaders were not found in its game files. If its screen stays black, please send a report.', src)

    def test_what_the_start_gave_stays_on_the_phone(self):   # 3DECKER-NX
        """The lines that no report carried before have one beginning (Feedback's KIND_BUILD, tested in test_android_feedback.py) and no exception's text; the log's last line leaves the new
        sentences of the ready message out"""
        build = REPO / 'android/app/src/main/java/dev/peanuts/build'
        src, rs = ((build / n).read_text(encoding='utf-8') for n in ('BuildService.java', 'RuntimeShaders.java'))
        lines = [l for l in (src + rs).splitlines() if '"capture start: ' in l]
        self.assertGreater(len(lines), 5)
        for l in lines: self.assertNotRegex(l, r'getMessage|\+ e\b')
        self.assertIn('String.valueOf(message).replace(leftOutHere(), "").replace(filesUnread, "")', src)
        self.assertIn(': " + forLog(message).replace(', src[src.index('private void logEnd('):], 'the last line')
        self.assertIn('percent + " %: " + forLog(detail) + " ("', src, 'and the line of the last step, which says the same message')
        self.assertEqual((src + rs).count('log("runtime shaders: '), 10, 'a new one needs the beginning above')

    def test_glslc_outputs(self):   # 3DECKER-NX: a profile without tables whose game compiles its shaders at its start
        def run(*args): return javarun.run(['java', '-cp', str(self.root), 'dev.peanuts.build.RuntimeShaderMapTest', *args], check=True, capture_output=True, text=True).stdout.strip()
        archive, t = self.root / 'outputs.zip', '0100170008728000'
        for row, n in (('glslc_outputs\t2\n', '2 true'), ('', '0 false'), ('glslc_outputs\t0\n', '0 false'), ('glslc_outputs\tmany\n', '0 false')):
            with zipfile.ZipFile(archive, 'w') as z: z.writestr(f'dm/games/{t}/game.tsv', 'title_id\t' + t + '\n' + row)
            (self.root / 'game.tsv').write_text('title_id\t' + t + '\n' + row, encoding='utf-8')
            self.assertEqual(run(str(archive), t, 'glslc-outputs'), n, row)
        self.assertEqual(run(str(archive), '0100000000000000', 'glslc-outputs'), '0 false')
        for have, need, ms, over in ((2, 2, 0, 'true'), (0, 2, 90000, 'false'), (1, 2, 29000, 'false'), (1, 2, 30000, 'true')):
            self.assertEqual(run('settled', str(have), str(need), str(ms)), over, (have, need, ms))

    def test_glslc_whole(self):   # 3DECKER-NX: a game that compiles its programs as it goes on (Eastward, #8087)
        def run(*args): return javarun.run(['java', '-cp', str(self.root), 'dev.peanuts.build.RuntimeShaderMapTest', *args], check=True, capture_output=True, text=True).stdout.strip()
        archive, t = self.root / 'whole.zip', '010071B00F63A000'
        shipped = (REPO / f'dm/games/{t}/game.tsv').read_text(encoding='utf-8')
        for row, want, outputs in ((shipped, 'true', '57 '), ('glslc_outputs\t57\n', 'false', '57 '), ('glslc_outputs\t57\tother\n', 'false', '57 '), ('name\twhole\n', 'false', '0 ')):
            with zipfile.ZipFile(archive, 'w') as z: z.writestr(f'dm/games/{t}/game.tsv', row)
            self.assertEqual(run(str(archive), t, 'glslc-whole'), want, row[-80:])
            self.assertTrue(run(str(archive), t, 'glslc-outputs').startswith(outputs), 'the number reads as before')
        # every other game with the row ends its start as before, and keeps the pack it has
        rows = {f.parent.name: l for f in (REPO / 'dm/games').glob('*/game.tsv') for l in f.read_text(encoding='utf-8').splitlines() if l.startswith('glslc_outputs\t')}
        self.assertEqual([k for k, l in rows.items() if len(l.split('\t')) > 2], [t]); self.assertGreater(len(rows), 20)
        self.assertEqual(run(self.capture_keys({f'dm/games/{t}/game.tsv': shipped}, t).strip('[]'), 'capture-ms'), '274000')
        # fed, saved programs, how the last start ended, with how many the pack was made, closed by itself (times, app version), shaders in the pack
        for args, want, why in (
                (('false', 0, '-', -1, 0, '-', 0), 'start', 'the first time'),
                (('true', 57, '-', -1, 0, '-', 100), 'start', 'an app that wrote no end'),
                (('true', 20, 'quiet', -1, 0, '-', 100), 'start', '2.1.5: a pause ended it'),
                (('true', 57, 'enough', -1, 0, '-', 100), 'start', "2.1.5: the author's number did"),
                (('true', 70, 'limit', 70, 0, '-', 100), 'keep', 'a whole start, and the pack has it all'),
                (('true', 70, 'cut', 57, 0, '-', 100), 'start', 'the second start was cancelled or killed after it saved some'),
                (('true', 70, 'limit', 57, 0, '-', 100), 'rerun', 'the app died between the whole start and the new pack'),
                (('true', 70, 'limit', -1, 0, '-', 100), 'rerun', 'the same after a pack of 2.1.5'),
                (('false', 70, 'limit', -1, 0, '-', 0), 'rerun', 'the same the first time: the game is not started again'),
                (('true', 70, 'limit', 70, 0, '-', 90), 'rerun', 'the pack is another one'),
                (('true', 30, 'cut', 30, 1, '2.1.8', 100), 'start', 'it closed by itself once'),
                (('true', 30, 'cut', 30, 2, '2.1.8', 100), 'keep', 'twice at the same point'),
                (('true', 30, 'cut', 20, 2, '2.1.8', 100), 'rerun', 'twice, and the pack lacks some of what it saved'),
                (('true', 30, 'cut', 30, 2, '2.1.5', 100), 'start', 'another app version tries again')):
            self.assertEqual(run('next-whole', *map(str, args)), want, why)
        src = (REPO / 'android/app/src/main/java/dev/peanuts/build/BuildService.java').read_text(encoding='utf-8')
        first = src[src.index('    private File stepFirstCapture('):src.index('    /** (c) the companion')]
        self.assertIn('if (fed && !whole) return pack;', first, 'the other games: as before')
        self.assertIn('whole ? RuntimeShaders.ALL : need, !whole, ', first)
        self.assertIn('i < 2 && next == RuntimeShaderMap.START', first, 'saved programs without their pack: the game is not started')
        self.assertIn('if (!fed || cancelled) throw e;', first, 'a start that fails leaves a ready pack ready')
        self.assertNotIn('have == before', first, 'what was there before the start says nothing of the pack')
        self.assertLess(first.index('.made(fed, have, '), first.index('RuntimeShaders.rerun(work, jobFile);'))
        self.assertLess(first.index('File rebuilt = stepPrepare(r, dump);'), first.index('if (whole) RuntimeShaders.made(work, rebuilt);'), 'written only once the pack is there')

    def test_a_map_that_names_no_addon_file(self):
        """3DECKER-NX: Xenoblade Chronicles 3's profile was made without its four add-ons: a pack of an app from before that was seen gets its shaders made again"""
        t, row = '010074F013262000', 'vs_0.bin\t0\tvs\t00000000000000bb\t%s\n'
        maps = {'own files': (row % '/chr/ch.ard#BNSH@0x0', {}, 'true'), 'an add-on': (row % '/x' + row % '/aoc/1/chr.ard#BNSH@0x0', {}, 'false'),
                "an Unreal game's add-on": (row % '/ue_shaders/aoc/2/S.ushaderbytecode#UE0', {}, 'false'), 'made at run time': (row % '/glslc_capture/1', {}, 'false'),
                'a selected set': (row % '/x', {'shader_seen.tsv': 'key\tstage\n'}, 'false')}
        for name, (text, more, want) in maps.items():
            self.assertEqual(self.detect({f'dm/games/{t}/shader_map.tsv': text, **{f'dm/games/{t}/{n}': x for n, x in more.items()}}, t, 'addons'), want, name)
        self.assertEqual(self.detect({f'dm/games/{t}/game.tsv': 'name\tA game\n'}, t, 'addons'), 'false', 'a profile without a map')

    def test_capture_keys(self):
        t = '0100F9F00C696000'
        shipped = {f'dm/games/{t}/game.tsv': (REPO / f'dm/games/{t}/game.tsv').read_text(encoding='utf-8')}
        self.assertEqual(self.capture_keys(shipped, t), '[8:A*45/3]')   # issue #111: the empty save's Language Select screen
        fe3h = '010055D009F78000'
        self.assertEqual(self.capture_keys({f'dm/games/{fe3h}/game.tsv': (REPO / f'dm/games/{fe3h}/game.tsv').read_text(encoding='utf-8')}, fe3h), '[]')
        self.assertEqual(self.capture_keys({}, t), '[]')   # an APK without the profile: no input, as before
        self.assertEqual(self.capture_keys({f'dm/games/{t}/game.tsv': 'capture_keys\t8:A\nDM_AUDIO=1\n'}, t), '[8:A]')
        self.assertEqual(self.capture_keys({f'dm/games/{t}/game.tsv': 'capture_keys\t\n'}, t), '[]')   # an empty row: none
        for bad in ('8:A B', '8:A=1', '8:A;rm'):
            self.assertEqual(self.capture_keys({f'dm/games/{t}/game.tsv': f'capture_keys\t{bad}\n'}, t), 'error: The app\'s list for this game is damaged. Install the app again, then tap Retry.\nInvalid capture_keys in dm/games/' + t + '/game.tsv', bad)

    def test_capture_time_covers_the_key_script(self):
        def ms(keys):
            return int(javarun.run(['java', '-cp', str(self.root), 'dev.peanuts.build.RuntimeShaderMapTest', keys, 'capture-ms'], check=True, capture_output=True, text=True).stdout)
        self.assertEqual(ms(''), 150_000)
        self.assertEqual(ms('8:A*45/3'), 170_000)                     # the last press at 140 s, and 30 s to compile in
        self.assertEqual(ms('8:A*5/3'), 150_000)
        self.assertEqual(ms('12:A*10/3,200:Plus~0.2,203.5:A'), 233_500)
        self.assertEqual(ms('12:A*9999/3'), 600_000)                  # at most ten minutes

    def test_shipped_profiles(self):
        titles = {'010055D009F78000': 'true', '01008CF01BAAC000': 'false', '0100152000022000': 'false'}
        entries = {f'dm/games/{title}/shader_map.tsv': (REPO / f'dm/games/{title}/shader_map.tsv').read_text(encoding='utf-8')
                   for title in titles}
        for title, expected in titles.items():
            with self.subTest(title=title):
                self.assertEqual(self.detect(entries, title), expected)

    def test_only_target_profile_and_source_column_count(self):
        entries = {'dm/games/other/shader_map.tsv': 'vs_runtime.bin\t0\tvertex\t1234\t/glslc_capture/one.glslc\n',
                   'dm/games/target/shader_map.tsv': '# /glslc_capture/ignored.glslc\nvs_runtime.bin\t0\tvertex\t1234\tmain\n'}
        self.assertEqual(self.detect(entries, 'target'), 'false')

    def test_missing_profile_is_an_error(self):
        self.assertTrue(self.detect({'README': 'no profiles'}, 'target').startswith('error: '))

    def library(self, title, keys):
        header = bytearray(128)
        struct.pack_into('<II', header, 0, 0x4B56534D, 1)
        header[40:56] = title.encode('ascii')
        struct.pack_into('<II', header, 72, len(keys), 128)
        rows = bytearray()
        for key, modules in keys:
            entry = bytearray(64)
            struct.pack_into('<Q', entry, 0, int(key, 16))
            entry[17] = modules
            rows += entry
        p = self.root / 'dmsh_vk.lib'
        p.write_bytes(header + rows)
        return p

    def test_adopted_three_houses_library_missing_runtime_shaders(self):
        title = '010055D009F78000'
        profile = (REPO / f'dm/games/{title}/shader_map.tsv').read_text(encoding='utf-8')
        rows = [line.split('\t') for line in profile.splitlines() if not line.startswith('#')]
        runtime = {r[3] for r in rows if len(r) >= 5 and r[4].startswith('/glslc_capture/')}
        self.assertEqual(len(runtime), 9)
        static = {r[3] for r in rows if len(r) >= 5 and r[0].endswith('.bin') and r[3] not in runtime}
        entries = {f'dm/games/{title}/shader_map.tsv': profile}
        # No job.json is needed: the incomplete library itself is sufficient evidence.
        lib = self.library(title, [(key, 1) for key in sorted(static)])
        self.assertEqual(self.detect(entries, title, lib), '9')
        lib = self.library(title, [(key, 1) for key in sorted(static | runtime)])
        self.assertEqual(self.detect(entries, title, lib), '0')

    def test_entry_without_modules_is_still_missing(self):
        title = '0100000000000001'
        entries = {f'dm/games/{title}/shader_map.tsv': 'vs_runtime.bin\t0\tvertex\tffffffffffffffff\t/glslc_capture/a.glslc\n'}
        lib = self.library(title, [('ffffffffffffffff', 0)])
        self.assertEqual(self.detect(entries, title, lib), '1')
        lib = self.library(title, [('ffffffffffffffff', 1)])
        self.assertEqual(self.detect(entries, title, lib), '0')

    def test_invalid_library_does_not_report_complete(self):
        title = '0100000000000001'
        entries = {f'dm/games/{title}/shader_map.tsv': 'vs_runtime.bin\t0\tvertex\t1234\t/glslc_capture/a.glslc\n'}
        lib = self.library('0100000000000002', [('1234', 1)])
        self.assertTrue(self.detect(entries, title, lib).startswith('error: '))
        lib = self.library(title, [('1234', 1)])
        lib.write_bytes(lib.read_bytes()[:-1])
        self.assertTrue(self.detect(entries, title, lib).startswith('error: '))

    def test_profile_without_captures_does_not_need_library(self):
        title = '0100000000000001'
        entries = {f'dm/games/{title}/shader_map.tsv': 'vs.bin\t0\tvertex\t1234\tmain\n'}
        self.assertEqual(self.detect(entries, title, self.root / 'nonexistent.lib'), '0')


    def test_kirby_library_without_particle_group_needs_rebuild(self):
        title = '01006B601380E000'
        profile = (REPO / f'dm/games/{title}/shader_map.tsv').read_text(encoding='utf-8')
        rows = [x.split('\t') for x in profile.splitlines() if x and not x.startswith('#')]
        all_keys = {r[3] for r in rows if len(r) >= 5 and r[0].endswith('.bin')}
        particle = {r[3] for r in rows if len(r) >= 5 and '/ptcl/' in r[4]}
        self.assertEqual(len(all_keys), 47099)
        self.assertEqual(len(particle), 9693)
        entries = {f'dm/games/{title}/shader_map.tsv': profile}
        lib = self.library(title, [(k, 1) for k in sorted(all_keys - particle)])
        self.assertEqual(self.detect(entries, title, lib, static=True), '9693')
        lib = self.library(title, [(k, 1) for k in sorted(all_keys)])
        self.assertEqual(self.detect(entries, title, lib, static=True), '0')

    def test_shaders_saved_while_playing(self):   # 3DECKER-NX: Marvel Ultimate Alliance 3's /nvn_shdump/ rows are in no game file
        text = SRC.read_text(encoding='utf-8')
        listed = set(re.findall(r'"(0100[0-9A-F]{12})"', text[text.index('PLAY = Set.of('):].split(';')[0]))
        having = {p.parent.name for p in (REPO / 'dm/games').glob('*/shader_map.tsv') if '/nvn_shdump/' in p.read_text(encoding='utf-8', errors='replace')}
        self.assertEqual(listed, having, 'RuntimeShaderMap.PLAY names every profile with such rows')
        head = 'package\tindex\tstage\tdm_ctl_sha16\tsource\n'
        file, played = 'a.bin\t0\tvertex\t' + '1' * 16 + '\t/x\n', 'b.bin\t0\tpixel\t' + '2' * 16 + '\t/nvn_shdump/' + '2' * 16 + '\n'
        self.assertEqual(self.runtime_files(head + file + played, head + file), '[' + '2' * 16 + ']')
        self.assertEqual(self.runtime_files(head + file + played, head + played), 'null', 'a shader of the files is still missed')

    def test_static_repair_leaves_runtime_keys_to_capture(self):
        title = '0100000000000001'
        entries = {f'dm/games/{title}/shader_map.tsv':
                   'vs_file.bin\t0\tvertex\t1\t/base/file\nvs_runtime.bin\t1\tvertex\t2\t/glslc_capture/boot.glslc\n'}
        lib = self.library(title, [('1', 1)])
        self.assertEqual(self.detect(entries, title, lib, static=True), '0')
        self.assertEqual(self.detect(entries, title, lib), '1')

    def test_static_repair_respects_optional_and_selected_profiles(self):
        title = '0100000000000001'
        entries = {f'dm/games/{title}/shader_map.tsv':
                   'vs_file.bin\t0\tvertex\t1\t/base/file\nvs_file.bin\t1\tvertex\t2\t/update/file\n',
                   f'dm/games/{title}/shader_optional.tsv': '# optional in a registered build\n2\tolder update\n'}
        lib = self.library(title, [('1', 1)])
        self.assertEqual(self.detect(entries, title, lib, static=True), '0')
        lib = self.library(title, [('1', 0)])
        self.assertEqual(self.detect(entries, title, lib, static=True), '1')
        entries[f'dm/games/{title}/shader_seen.tsv'] = '0000000000000001\n'
        self.assertEqual(self.detect(entries, title, lib, static=True), '0')

    def runtime_files(self, profile, found, mode='runtime-files'):
        want, have = self.root / 'want.tsv', self.root / 'have.tsv'
        want.write_text(profile, encoding='utf-8', newline='')
        have.write_text(found, encoding='utf-8', newline='')
        return javarun.check_output(['java', '-cp', str(self.root), 'dev.peanuts.build.RuntimeShaderMapTest', str(want), 'unused', str(have), mode], text=True).strip()

    def test_first_build_accepts_only_runtime_generated_deficit(self):
        title = '010055D009F78000'
        profile = (REPO / f'dm/games/{title}/shader_map.tsv').read_text(encoding='utf-8')
        static = '\n'.join(line for line in profile.splitlines() if '/glslc_capture/' not in line)
        result = self.runtime_files(profile, static)
        self.assertEqual(len(result.strip('[]').split(', ')), 9)
        self.assertNotEqual(result, 'null')
        self.assertEqual(self.runtime_files(profile, profile), 'null')
        incomplete = '\n'.join(line for line in static.splitlines() if not line.startswith('vs_data.bin\t0\t'))
        self.assertEqual(self.runtime_files(profile, incomplete), 'null')
        extra = static + '\nvs_other.bin\t0\tvertex\t123456789abcdef0\t/other/file\n'
        self.assertEqual(self.runtime_files(profile, extra), 'null')

    def test_same_build_with_more_shaders_than_the_map_goes_on_to_its_capture(self):
        # 3DECKER-NX: FINAL FANTASY VIII Remastered (#951: every row is a capture) and L.A. Noire (#950: 29 of 8,968)
        extra = '\nvs_other.bin\t0\tvertex\t123456789abcdef0\t/other/file\n'
        for title, captured in (('01008B900DC0A000', 34), ('0100830004FB6000', 29)):
            profile = (REPO / f'dm/games/{title}/shader_map.tsv').read_text(encoding='utf-8')
            static = '\n'.join(line for line in profile.splitlines() if '/glslc_capture/' not in line)
            self.assertEqual(self.runtime_files(profile, static + extra), 'null')
            before = self.runtime_files(profile, static + extra, 'runtime-files-same-build')
            self.assertEqual(len(before.strip('[]').split(', ')), captured)
            self.assertEqual(self.runtime_files(profile, profile + extra, 'runtime-files-same-build'), '[]')   # after the capture
            self.assertEqual(self.runtime_files(profile, profile, 'runtime-files-same-build'), 'null')   # the same tables: nothing to say
        lines = static.splitlines()
        lines.remove(next(line for line in lines if line.startswith('vs_') and '.bin\t' in line))
        self.assertEqual(self.runtime_files(profile, '\n'.join(lines) + extra, 'runtime-files-same-build'), 'null')   # a file-based shader is missing
        self.assertEqual(self.runtime_files(static, static + extra, 'runtime-files-same-build'), 'null')   # a map without run-time rows: exact, as before

    def test_static_repair_map_build_matches_module_ids(self):
        title = '01006B601380E000'
        profile = (REPO / f'dm/games/{title}/game.tsv').read_text(encoding='utf-8')
        entries = {f'dm/games/{title}/game.tsv': profile}
        values = next(line.split('\t')[3:] for line in profile.splitlines() if line.startswith('build\t'))
        lib = self.root / 'unused.lib'
        self.assertEqual(self.detect(entries, title, lib, static=True, builds=','.join(values)), 'true')
        self.assertEqual(self.detect(entries, title, lib, static=True, builds=','.join(values[:-1])), 'false')
        changed = values.copy()
        changed[0] = 'main=' + '1' * 32
        self.assertEqual(self.detect(entries, title, lib, static=True, builds=','.join(changed)), 'false')
        self.assertEqual(self.detect({'README': 'no profile'}, title, lib, static=True, builds=','.join(values)), 'false')

    def test_static_repair_leaves_out_other_versions_rows(self):
        title = '0100000000000001'
        game = 'build\tv100\t1.0.0\tmain=' + 'a' * 32 + '\nbuild\tv200\t2.0.0\tmain=' + 'b' * 32 + '\npackage\tv200\n'
        entries = {f'dm/games/{title}/shader_map.tsv':
                   'vs_file.bin\t0\tvertex\t1\t/base/file\n'
                   'vs_file.bin\t1\tvertex\t2\t/v100/old/file\n'      # only 1.0.0 has it
                   'vs_main.bin\t0\tvertex\t3\tmain@v100\n'            # only 1.0.0's main
                   'vs_main.bin\t1\tvertex\t4\tmain@v1000\n'           # v1000 is not v100
                   'vs_file.bin\t2\tvertex\t5\t/v200/new/file\n',      # the package version's own
                   f'dm/games/{title}/game.tsv': game + 'shader_versions\tv100 v200\n'}
        lib = self.library(title, [('1', 1), ('4', 1), ('5', 1)])
        self.assertEqual(self.detect(entries, title, lib, static=True), '0')
        self.assertEqual(self.detect(entries, title, self.library(title, [('1', 1), ('4', 1)]), static=True), '1')   # its own rows still count
        self.assertEqual(self.detect(entries, title, self.library(title, [('1', 1), ('5', 1)]), static=True), '1')   # @v1000 is no tag of v100
        lib = self.library(title, [('1', 1), ('4', 1), ('5', 1)])   # one file: each library() call writes it again
        entries[f'dm/games/{title}/game.tsv'] = game   # no shader_versions: every row counts, as before
        self.assertEqual(self.detect(entries, title, lib, static=True), '2')
        entries[f'dm/games/{title}/game.tsv'] = game.replace('package\tv200', 'package\tv300') + 'shader_versions\tv100 v200\n'
        self.assertEqual(self.detect(entries, title, lib, static=True), '2')   # a package version the tables were not made from: as before
        entries[f'dm/games/{title}/game.tsv'] += 'build\tv300\t3.0.0\tmain=' + 'c' * 32 + '\n'   # 3DECKER-NX: registered: the map is still 2.0.0's, and so are its packs
        self.assertEqual(self.detect(entries, title, lib, static=True), '0')
        self.assertEqual([self.detect(entries, title, lib, static=True, builds='main=' + c * 32) for c in 'abc'], ['false', 'true', 'false'])

    def test_shipped_multi_version_profiles_built_from_their_package_version(self):
        # #658 and #1819: the card asked to build after every build, for the 1,185 and 451 rows of the other version the packer leaves out
        for title, other in (('01007EF00011E000', 1185), ('010035F022078000', 451)):
            with self.subTest(title=title):
                d = REPO / 'dm/games' / title
                entries = {f'dm/games/{title}/{f}': (d / f).read_text(encoding='utf-8') for f in ('shader_map.tsv', 'game.tsv')}
                game = entries[f'dm/games/{title}/game.tsv']
                pkg = next(l.split('\t')[1].strip() for l in game.splitlines() if l.startswith('package\t'))
                others = [v for l in game.splitlines() if l.startswith('shader_versions\t') for v in l.split('\t')[1].split() if v != pkg]
                rows = [l.split('\t') for l in entries[f'dm/games/{title}/shader_map.tsv'].splitlines() if l and not l.startswith('#')]
                rows = [r for r in rows if len(r) >= 5 and r[0].endswith('.bin') and not r[4].startswith('/glslc_capture/')]
                theirs = {r[3] for r in rows if any(r[4].startswith(f'/{v}/') or f'@{v}' in r[4] for v in others)}
                self.assertEqual(len(theirs), other)
                built = sorted({r[3] for r in rows} - theirs)   # what the packer builds for a dump of the package version
                self.assertEqual(self.detect(entries, title, self.library(title, [(k, 1) for k in built]), static=True), '0')
                self.assertEqual(self.detect(entries, title, self.library(title, [(k, 1) for k in built[1:]]), static=True), '1')

    def test_static_repair_does_not_reject_a_generated_profile(self):
        title = '0100000000000001'
        lib = self.library(title, [('1', 1)])
        self.assertEqual(self.detect({'README': 'no shipped map'}, title, lib, static=True), '0')

    # PEANUTS begin: a profile whose every shader is a run-time capture (The Binding of Isaac: Afterbirth+): the on-device first pass may split none (PackService)
    def all_runtime(self, text):
        f = self.root / 'all_runtime_map.tsv'
        f.write_text(text, encoding='utf-8', newline='')
        return javarun.check_output(['java', '-cp', str(self.root), 'dev.peanuts.build.RuntimeShaderMapTest', str(f), 'all-runtime'], text=True).strip()

    def test_all_runtime_profiles(self):
        # a map whose every row is a run-time capture, as The Binding of Isaac: Afterbirth+'s (43 GLSLC outputs at boot)
        isaac = 'package\tindex\tstage\tdm_ctl_sha16\tsource\n' + ''.join(
            f'{st}_other.bin\t{i}\t{name}\t{i:016x}\t/glslc_capture/{i:016x}.glslc#GLSLC@0x0\n'
            for i, (st, name) in enumerate([('vs', 'vertex'), ('ps', 'pixel')] * 3))
        self.assertEqual(self.all_runtime(isaac), 'true')
        fe3h = (REPO / 'dm/games/010055D009F78000/shader_map.tsv').read_text(encoding='utf-8')
        self.assertEqual(self.all_runtime(fe3h), 'false')   # 9 run-time shaders beside file-based ones: its path does not change
        self.assertEqual(self.all_runtime('# comment only\n'), 'false')   # an empty map is not all run-time (a no-NVN game, or a failed split)
        self.assertEqual(self.all_runtime(isaac + 'vs_data.bin\t0\tvertex\t123456789abcdef0\t/data/file\n'), 'false')
        # every shipped profile but the all-run-time ones keeps the old checks
        flagged = sorted(p.parent.name for p in (REPO / 'dm/games').glob('*/shader_map.tsv') if self.all_runtime(p.read_text(encoding='utf-8')) == 'true')
        self.assertLessEqual(set(flagged), {'01005BF00E4DE000', '01005E902232A000', '010021C000B6A000', '0100CAC01C2E4000', '0100F8D01A06E000',
                                              '01009BC00C38A000', '01004680124E6000',
                                              '01008B900DC0A000', '01004B800AF5A000', '0100A2B013C4E000', '010057D0021E8000'})   # The Binding of Isaac: Afterbirth+ once its profile is in, Power Rangers: Rita's Rewind (#1209) and ASTLIBRA Revision (#896), Rabi-Ribi: every shader a run-time capture
        # 3DECKER-NX: The Binding of Isaac: Rebirth and Bloodstained: Curse of the Moon 2, profiles the Cherry Native 1.2.0 port carries, are all run-time captures too
        # 3DECKER-NX: FINAL FANTASY VIII Remastered (01008B900DC0A000, 34 GLSLC captures) and Bloodstained: Curse of the Moon (01004B800AF5A000, 11), from the Polar import, too; Puppy Cross (0100A2B013C4E000), from nx2android
    # PEANUTS end

if __name__ == '__main__':
    unittest.main()
