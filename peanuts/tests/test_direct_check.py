"""3DECKER-NX: Check data on a direct NSP/XCI game (dev.peanuts.build.DirectCheck): what it reads, in which order, what each answer of the importer becomes, and when a
kept answer still counts. On the JVM with a made-up importer (skipped without a JDK); the native check itself is dm/peanuts/import/tests/verify_test.c's."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / 'dm/tools/tests'))
import javarun  # noqa: E402  UTF-8 javac/java and a timeout on every OS

MAIN = REPO / 'android/app/src/main/java/dev/peanuts'
NATIVE = '''package dev.peanuts.importer;
public final class Native {
    public interface Progress { void on(String step, long done, long total); }
    public static int checkRomfs(String s, Progress p) { return -1; }
    public static void checkRomfsStop(boolean on) { }
    public static String lastError() { return ""; }
    public static int keys(String k) { return -1; }
    public static byte[] readRomfsFile(String s, String r, int n) { return null; }
}
'''
STUBS = '''package dev.peanuts.build;
final class Compressed { static boolean is(java.io.File f) { return false; } }
final class Importer { static String lastError() { return ""; } }
'''
RUN = r'''package dev.peanuts.build;
import java.io.*; import java.nio.file.*; import java.util.*;
public final class Run {
    static void is(Object got, Object want, String what) { if (!String.valueOf(got).equals(String.valueOf(want))) throw new AssertionError(what + ": " + got + ", wanted " + want); }
    static final List<String> read = new ArrayList<>(); static final List<Integer> seen = new ArrayList<>();
    static DirectCheck.Result go(NspDirect.Manifest m, boolean keys, int... rc) {
        read.clear(); seen.clear();
        return DirectCheck.run(m, new DirectCheck.Reader() {
            int i;
            public int check(String s, DirectCheck.Progress p) { read.add(s); p.on(0); p.on(50); p.on(100); return rc[i++]; }
            public String error() { return "Base.nsp is damaged: the bytes at 0x4000 of its RomFS do not match their checksum"; }
            public boolean keys() { return keys; }
        }, seen::add);
    }
    static File file(File d, String n, int size) throws IOException { File f = new File(d, n); Files.write(f.toPath(), new byte[size]); return f; }
    public static void main(String[] a) throws Exception {
        File d = new File(a[0]), b = file(d, "Base.nsp", 600), u = file(d, "Up.nsp", 200), x = file(d, "Dlc.nsp", 200);
        Files.write(new File(d, "nsp-direct.tsv").toPath(), ("format\t1\ntitle_id\t0100AAAA0000B000\nversion\t131072\nbase\t" + b + "\nupdate\t" + u + "\naoc\t1\t0100AAAA0000B001\t" + x
                + "\naoc\t2\t0100AAAA0000B002\t" + new File(d, "gone.nsp") + "\n").getBytes("UTF-8"));
        NspDirect.Manifest m = NspDirect.read(d);
        DirectCheck.Result r = go(m, true, 0, 0);
        is(r.state, DirectCheck.GOOD, "all match"); is(read, Arrays.asList("nsp:" + b + "|" + u, "nsp:" + x + "|aoc/1"), "what is read: as the game opens it, no missing add-on");
        is(seen, "[0, 40, 80, 80, 90, 100]", "one progress over all of it");
        String good = DirectCheck.keep(m, r);
        is(DirectCheck.kept(m, good), DirectCheck.GOOD, "kept"); is(DirectCheck.kept(m, null), DirectCheck.NOT_YET, "never checked"); is(DirectCheck.kept(m, "junk"), DirectCheck.NOT_YET, "junk");
        r = go(m, true, 1, 0);
        is(r.state + " " + r.file + " " + read.size(), DirectCheck.CHANGED + " Base.nsp 1", "stops at the first that does not match, and names it");
        is(DirectCheck.kept(m, DirectCheck.keep(m, r)), DirectCheck.CHANGED, "kept");
        is(go(m, true, 2, 0).state, DirectCheck.NO_SUMS, "a part without checksums"); is(read.size(), 2, "the rest is read"); is(go(m, true, 2, 1).state, DirectCheck.CHANGED, "and can still be bad");
        for (int k : new int[] {3, -1}) { r = go(m, true, k, 0); is(r.state, k, "stopped, or not read"); is(DirectCheck.keep(m, r), null, "nothing is kept of it"); }
        is(go(m, false, 0, 0).state, DirectCheck.UNREAD, "no keys"); is(read.size(), 0, "nothing read");
        // an import that stopped at a file, then the same file played directly: said, until the check finds it good or the file is another
        String why = "Up.nsp: the update v131072 is damaged: the bytes at 0x19ba28000 of its RomFS do not match their checksum"; List<File> in = Arrays.asList(b, u, x);
        is(DirectCheck.altered(why, in), u, "the file the import names");
        is(DirectCheck.altered("Up.nsp is damaged: hash level 2 of its RomFS does not match its checksum", in), u, "another wording of it");
        for (String other : new String[] {null, "", "Up.nsp: the update is damaged: a.nca is 5 bytes, its header says 6", "Gone.nsp: the base game is damaged: the bytes at 0x0 of its RomFS do not match their checksum"})
            is(DirectCheck.altered(other, in), null, "says nothing of a file here: " + other);
        Map<File, String> failed = new HashMap<>();
        is(DirectCheck.words(DirectCheck.known(m, null, failed::get)), "not checked", "nothing known");
        is(DirectCheck.words(DirectCheck.known(m, good, failed::get)), "good", "Check data found it good");
        failed.put(u, DirectCheck.mark(u));
        is(DirectCheck.words(DirectCheck.known(m, null, failed::get)), "altered", "never in silence");
        is(DirectCheck.known(m, good, failed::get), DirectCheck.CHANGED, "an import's bad end after a good check counts");
        file(d, "Up.nsp", 201); is(DirectCheck.known(NspDirect.read(d), null, failed::get), DirectCheck.NOT_YET, "a new copy of it"); is(DirectCheck.kept(NspDirect.read(d), good), DirectCheck.NOT_YET, "another update file: to check again");
        System.out.println("ok");
    }
}
'''


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class DirectCheck(unittest.TestCase):
    def test_answers(self):
        with tempfile.TemporaryDirectory(prefix='dcheck_') as t:
            d = Path(t)
            for n, s in (('Native', NATIVE), ('Compressed', STUBS), ('Run', RUN)):
                (d / (n + '.java')).write_text(s, encoding='utf-8')
            (d / 'game').mkdir()
            c = javarun.run(['javac', '-encoding', 'UTF-8', '-d', str(d / 'out'), *(str(d / (n + '.java')) for n in ('Native', 'Compressed', 'Run')),
                             str(MAIN / 'build/NspDirect.java'), str(MAIN / 'build/DirectCheck.java')], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = javarun.run(['java', '-cp', str(d / 'out'), 'dev.peanuts.build.Run', str(d / 'game')], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr)

    def test_a_failed_import_is_kept_and_cleared(self):
        """BuildService keeps the failed file and clears it after a good import; the log gets a fixed word only, never a name, on a line of its own"""
        b = (MAIN / 'build/BuildService.java').read_text(encoding='utf-8')
        self.assertIn('if (altered != null) dev.peanuts.PeanutsPrefs.importFailed(this, altered, DirectCheck.mark(altered));', b)
        self.assertIn('for (File f : inputs) dev.peanuts.PeanutsPrefs.importFailed(this, f, null);', b)
        self.assertEqual(b.count('log("import: direct data: " + directData(directDir));'), 2)

    def test_an_import_s_stop_and_a_check_s_are_apart(self):
        jni = (REPO / 'dm/peanuts/import/nximport_jni.c').read_text(encoding='utf-8')
        self.assertIn('Java_dev_peanuts_importer_Native_checkRomfs(JNIEnv *env, jclass cls, jstring spec, jobject cb)', jni)
        self.assertIn('Java_dev_peanuts_importer_Native_checkRomfsStop(JNIEnv *env, jclass cls, jboolean on) { nximport_romfs_check_stop(', jni)


if __name__ == '__main__':
    unittest.main()
