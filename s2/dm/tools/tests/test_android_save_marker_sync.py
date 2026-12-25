"""3DECKER-NX: Switch 2's restore puts the names of the journal's markers on the storage before what they guard, as Switch 1's (SaveStore.java) and the host
(plat_android.c swap_dir_sync) do. SaveStore runs on the JVM with its dirSync also noting what the save's folder holds at each call. Skipped without a JDK."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parents[3] / 'android/app/src/main/java/dev/nxnative/android'
HEAD = '    static void dirSync(File f) {\n'
NOTE = HEAD + '''        java.util.StringJoiner j = new java.util.StringJoiner(" ");
        for (String x : new String[] {".restore-set", ".pend1", ".pend2", "/old.bin", "/new.bin"}) if (new File(MarkerRun.save + x).exists()) j.add(x);
        System.out.println("sync " + j);
'''
RUN = '''package dev.nxnative.android;
import java.io.File;
import java.nio.file.Files;
public final class MarkerRun {
    static String save;
    public static void main(String[] a) throws Exception {
        File root = new File(a[0]), s = new File(root, "saves/0400000000010000"), from = new File(root, "other/save");
        save = s.getPath();
        s.mkdirs(); from.mkdirs();
        Files.write(new File(s, "old.bin").toPath(), new byte[] {1});
        Files.write(new File(from, "new.bin").toPath(), new byte[] {2});
        if (a[1].equals("restore")) SaveStore.restore(from, s, new File(root, "backups"), "20261224-000000");
        else {   // a restore stopped after its set file, before the markers
            File copy = new File(save + SaveStore.RESTORE_SUFFIX);
            if (!from.renameTo(copy)) throw new AssertionError("rename");
            Files.write(SaveStore.setFile(s).toPath(), (s.getAbsolutePath() + "\\t" + copy.getAbsolutePath() + "\\n").getBytes("UTF-8"));
            SaveStore.recover(s);
        }
        System.out.println("end " + String.join(" ", s.list()) + (SaveStore.pending(s) ? " pending" : ""));
    }
}
'''


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class MarkerSync(unittest.TestCase):
    def run_java(self, what):
        with tempfile.TemporaryDirectory(prefix='s2_marker_') as t:
            t = Path(t)
            text = (SRC / 'SaveStore.java').read_text(encoding='utf-8')
            self.assertEqual(text.count(HEAD), 1)
            (t / 'SaveStore.java').write_text(text.replace(HEAD, NOTE), encoding='utf-8', newline='')
            (t / 'MarkerRun.java').write_text(RUN, encoding='utf-8', newline='')
            c = subprocess.run(['javac', '-encoding', 'UTF-8', '-d', str(t / 'c'), str(t / 'SaveStore.java'), str(t / 'MarkerRun.java'), str(SRC / 'Words.java')], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = subprocess.run(['java', '-cp', str(t / 'c'), 'dev.nxnative.android.MarkerRun', str(t / 'run'), what], capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stderr)
            return r.stdout.splitlines()

    def check_order(self, out):
        self.assertEqual(out[-1], 'end new.bin', out)
        self.assertEqual(out[:-1], ['sync .restore-set .pend1 /old.bin',   # the marker, before the set file goes and stage 1 deletes anything
                                    'sync .pend1 .pend2',                # the second marker, before the first goes
                                    'sync .pend2'], out)                 # the first gone, before stage 2 moves anything

    def test_restore(self): self.check_order(self.run_java('restore'))

    def test_recovery_of_a_stopped_restore(self): self.check_order(self.run_java('recover'))


if __name__ == '__main__':
    unittest.main()
