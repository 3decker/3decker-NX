"""3DECKER-NX: a save's backup or restore, and a pack's export or import, say what happened, in both apps (SaveUi.run, PackUi.run): an exception without a message is not a
success, and a screen rebuilt meanwhile (a fold) gets a short notice instead of a crash. The real methods run on the JVM with stand-ins for Android."""
import re
import shutil
import tempfile
import unittest
from pathlib import Path
import javarun

REPO = Path(__file__).resolve().parents[3]
PKG = 'android/app/src/main/java/dev/nxnative/android'
STUBS = '''
class Game { String titleId = "x"; }
class Activity { boolean gone; boolean isFinishing() { return false; } boolean isDestroyed() { return gone; } Object getApplicationContext() { return this; }
    void runOnUiThread(Runnable r) { try { r.run(); } catch (Throwable t) { System.out.println("crash " + t); } } }
class MainActivity extends Activity { }
class AlertDialog {
    static MainActivity on;
    static class Builder { Builder(MainActivity a) { on = a; } Builder setMessage(String s) { return this; } Builder setCancelable(boolean b) { return this; } AlertDialog show() { return new AlertDialog(); } }
    boolean isShowing() { return true; }
    void dismiss() { if (on.gone) throw new IllegalArgumentException("not attached to window manager"); }
}
class PadFocus { static class Builder extends AlertDialog.Builder { Builder(MainActivity a) { super(a); } } }
class Sheet extends AlertDialog.Builder { Sheet(MainActivity a) { super(a); } }
class Toast { static final int LENGTH_LONG = 1; String s; static Toast makeText(Object c, String s, int l) { Toast t = new Toast(); t.s = s; return t; } void show() { System.out.println("notice " + s); } }
class Toasts extends Toast { }
class Lang { static String any(Object c, String s) { return s; } }
class UserSaves { static void changed(Object a, Object g) { } }
interface Work { Object run() throws IOException; }
interface Done { void done(Object result, String error); }
'''
MAIN = '''
public final class Run {
    static boolean take(String s) { return true; }
    static void give(String s) { }
    @CLOSED@
    @RUN@
    static void one(boolean gone, Work w) throws Exception {
        MainActivity a = new MainActivity(); a.gone = gone;
        run(a, new Game(), "wait", "Done", "Failed", w, (r, e) -> System.out.println("result " + r + ", error " + e));
        for (Thread t : Thread.getAllStackTraces().keySet()) if (t.getName().startsWith("nx-")) t.join();
    }
    public static void main(String[] x) throws Exception {
        one(false, () -> "ok");
        one(false, () -> { throw new IllegalStateException(); });
        one(false, () -> { throw new IOException("no space"); });
        one(true, () -> "ok");
        one(true, () -> { throw new IOException("no space"); });
    }
}
'''


def cut(text, start, end):
    a = text.index(start)
    return text[a:text.index(end, a) + len(end)]


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class WorkResult(unittest.TestCase):
    def test_each_run(self):
        for app in ('', 's2/'):
            closed = cut((REPO / app / PKG / 'SaveUi.java').read_text(encoding='utf-8'), 'static boolean closed(', '\n    }\n')
            for f in ('SaveUi.java', 'PackUi.java'):
                with self.subTest(app + f), tempfile.TemporaryDirectory(prefix='work_result_') as t:
                    run = re.search(r'static void run\(MainActivity a, Game g.*?\n    }\n', (REPO / app / PKG / f).read_text(encoding='utf-8'), re.S)[0]
                    code = 'import java.io.IOException;\n' + STUBS + MAIN.replace('@CLOSED@', closed).replace('@RUN@', run)
                    code = re.sub(r'\b(?:dev\.peanuts\.ui|android\.widget|SaveUi)\.(?=[A-Za-z])', '', code)
                    (Path(t) / 'Run.java').write_text(code, encoding='utf-8', newline='')
                    c = javarun.run(['javac', '-d', t, str(Path(t) / 'Run.java')], capture_output=True, text=True)
                    self.assertEqual(c.returncode, 0, c.stderr)
                    r = javarun.run(['java', '-cp', t, 'Run'], capture_output=True, text=True)
                    self.assertEqual(r.stdout.splitlines(), ['result ok, error null', 'result null, error java.lang.IllegalStateException', 'result null, error no space',
                                                             'notice Done', 'notice Failed: no space'], r.stderr)

    def test_the_copy_to_a_new_save_folder(self):
        """Folders.savePicked: a copy that failed without a message must not switch the game to the half-copied folder"""
        for app in ('', 's2/'):
            self.assertNotRegex((REPO / app / PKG / 'Folders.java').read_text(encoding='utf-8'), r'err = e\.getMessage\(\);')

    def test_no_bare_dismiss_after_work(self):
        for f in ('SaveUi', 'PackUi', 'StorageUi', 'GameDelete', 'UpdateBackupUi'):
            s = (REPO / 's2' / PKG / f'{f}.java').read_text(encoding='utf-8')
            self.assertNotRegex(s.replace(cut(s, 'static boolean closed(', '\n    }\n') if f == 'SaveUi' else '\0', ''), r'\b(w|d|wait)\.dismiss\(\)', f)


if __name__ == '__main__':
    unittest.main()
