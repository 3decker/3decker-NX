"""Restoring a backup that holds no file, stopped part way (SaveStore.java of both apps): the copy beside the save says that it is complete (.dm-keep), so the next start finishes it. Without
that, recovery took the copy for one already moved in, and what stage 1 had not deleted yet of the old save stayed, a save in part. SaveStore's own code on the JVM."""
import shutil
import tempfile
import unittest
from pathlib import Path
import javarun

REPO = Path(__file__).resolve().parents[3]
SRC = 'app/src/main/java/dev/nxnative/android'
MAIN = '''package dev.nxnative.android;
import java.io.File;
import java.nio.file.*;
class RestoreEmpty {
    static void w(Path p, String s) throws Exception { Files.createDirectories(p.getParent()); Files.write(p, s.getBytes("UTF-8")); }
    public static void main(String[] x) throws Exception {
        Path r = Paths.get(x[0]), save = r.resolve("saves/save"), from = r.resolve("from"), stop = r.resolve("saves/save.pend2/x");
        w(save.resolve("a"), "old a"); w(save.resolve("z"), "old z"); Files.createDirectories(from.resolve("folder"));
        w(stop, "");   // a folder in the way of the second marker: the restore stops once stage 1 is done
        boolean stopped = false;
        try { SaveStore.restore(from.toFile(), save.toFile(), r.resolve("backups").toFile(), "20260101-000000"); } catch (java.io.IOException e) { stopped = true; }
        Files.delete(stop); Files.delete(stop.getParent());
        boolean pending = SaveStore.pending(save.toFile());
        w(save.resolve("z"), "old z");   // as after a stop inside stage 1
        boolean did = SaveStore.recover(save.toFile());
        System.out.println("stopped=" + stopped + " pending=" + pending + " recovered=" + did + " save=" + String.join(",", save.toFile().list()) + " left=" + SaveStore.pending(save.toFile())
                + " copy=" + Files.exists(r.resolve("saves/save.restore")));
        // and one that is not stopped
        w(save.resolve("z"), "old z"); SaveStore.restore(from.toFile(), save.toFile(), r.resolve("backups").toFile(), "20260101-000001");
        System.out.println("save=" + String.join(",", save.toFile().list()));
    }
}
'''


class RestoreEmpty(unittest.TestCase):
    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
    def test_a_stopped_restore_of_a_backup_without_files_is_finished(self):
        for app in ('android', 's2/android'):
            with self.subTest(app), tempfile.TemporaryDirectory() as t:
                d = Path(t); (d / 'RestoreEmpty.java').write_text(MAIN, encoding='utf-8', newline='')
                b = javarun.run(['javac', '-d', str(d / 'c'), '-sourcepath', str(REPO / app / 'app/src/main/java'), '-implicit:class', str(REPO / app / SRC / 'SaveStore.java'),
                                 str(d / 'RestoreEmpty.java')], capture_output=True, text=True); self.assertEqual(b.returncode, 0, b.stderr)
                r = javarun.run(['java', '-cp', str(d / 'c'), 'dev.nxnative.android.RestoreEmpty', str(d / 'r')], capture_output=True, text=True); self.assertEqual(r.returncode, 0, r.stderr)
                self.assertEqual(r.stdout.split('\n')[:2], ['stopped=true pending=true recovered=true save=folder left=false copy=false', 'save=folder'])

    def test_an_old_file_comes_back_only_when_the_new_one_is_not_there(self):
        # Files.exists also answers no for a file it cannot look at
        s = (REPO / 'android' / SRC / 'SaveStore.java').read_text(encoding='utf-8'); s = s[s.index('boolean settleAsideIn('):]; s = s[:s.index('return did;')]
        self.assertIn('Files.notExists(to.toPath(), LinkOption.NOFOLLOW_LINKS)) did |= f.renameTo(to)', s); self.assertNotIn('!Files.exists(', s)


if __name__ == '__main__':
    unittest.main()
