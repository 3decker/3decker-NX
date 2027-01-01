"""A game opened again during a phone call is not silent after the hang-up (both launchers' GameActivity): Android refuses the audio focus then and sends no gain when the call
ends, so the activity follows the audio mode until a later return gets the focus. The activity's own code runs here against a small AudioManager. Skipped without a JDK."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / 'dm/tools/tests'))
import javarun  # noqa: E402

SRC = 'app/src/main/java/dev/nxnative/android/'
SCREEN = '''package dev.nxnative.android;
public class GameActivity {
    static class Build { static class VERSION { static int SDK_INT = 34; } }
    static class AudioFocusRequest {}
    static class AudioManager {
        static final int AUDIOFOCUS_LOSS = -1, AUDIOFOCUS_REQUEST_GRANTED = 1;
        interface OnModeChangedListener { void onModeChanged(int mode); }
        OnModeChangedListener listener; int mode, requests; boolean endsInRequest, endsInRegistration;
        int requestAudioFocus(AudioFocusRequest f) { requests++; int r = AudioFocus.interrupts(mode) ? 0 : 1; if (endsInRequest) mode = 0; return r; }
        int getMode() { return mode; }
        void addOnModeChangedListener(Object x, OnModeChangedListener l) { check(listener == null, "two listeners"); listener = l; if (endsInRegistration) mode = 0; }
        void removeOnModeChangedListener(OnModeChangedListener l) { check(l == listener, "another listener removed"); listener = null; }
        void change(int m) { mode = m; if (listener != null) listener.onModeChanged(m); }
    }
    static class Native { static boolean silent; static void note(String s) {} static void audioFocus(Object a, boolean b) { silent = b; } }
    static void check(boolean ok, String what) { if (!ok) throw new AssertionError(what); }
    Object getMainExecutor() { return this; }
    boolean stopped;
    AudioManager audio = new AudioManager();
%s
    void change(int f) { %s }
    void back() { stopped = false;
%s
    }
    static GameActivity lost() {   // another app's music took the focus while the game was away
        GameActivity a = new GameActivity(); a.focus = new AudioFocusRequest(); check(a.requestFocus(), "granted"); a.stopped = true; a.change(-1); check(Native.silent, "away"); return a; }
    public static void main(String[] x) {
        GameActivity a = lost(); a.audio.change(2); a.back();
        check(Native.silent && a.audio.requests == 2, "silent in the call");
        a.change(1); check(Native.silent, "a gain from before ends no call");
        a.audio.change(0); check(!Native.silent, "still silent after the hang-up");
        a.audio.change(1); check(Native.silent, "the next call rings");
        AudioManager.OnModeChangedListener old = a.audio.listener; a.audio.change(0);
        a.stopped = true; a.back(); check(a.audio.listener == null && !Native.silent, "the focus again");
        a.change(-2); old.onModeChanged(0); check(Native.silent, "a late mode change after the focus came back");
        a = lost(); a.audio.mode = 2; a.audio.endsInRequest = true; a.back(); check(!Native.silent, "the call ended during the request");
        a = lost(); a.audio.mode = 2; a.audio.endsInRegistration = true; a.back(); check(!Native.silent, "the call ended during the registration");
        Build.VERSION.SDK_INT = 30; a = lost(); a.audio.mode = 2; a.back(); check(%s, "no listener before Android 12");
        System.out.println("ok");
    }
}
'''


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class CallFocus(unittest.TestCase):
    def check(self, root, guarded):
        t = (root / SRC / 'GameActivity.java').read_text(encoding='utf-8')
        fields = t[t.index('    private AudioFocusRequest focus;'):]
        fields = fields[:fields.index('\n', fields.index('private AudioManager.OnModeChangedListener audioMode;')) + 1]
        if 'private void focusChanged(' in t:
            change = 'focusChanged(f);'
        else:
            change = t[t.index('.setOnAudioFocusChangeListener(f -> ') + len('.setOnAudioFocusChangeListener(f -> '):]
            change = change[:change.index(', ui)')].strip('{} ').rstrip(';') + ';'
        back = t[t.index('        if (audio != null && focus != null && focusState.askAgain()) {'):]
        line = 'if (audio != null && audioMode != null) Native.audioFocus(this, AudioFocus.interrupts(audio.getMode()));'
        back = back[:back.index(line) + len(line)]
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / 'GameActivity.java'
            f.write_text(SCREEN % (fields, change, back, 'a.audio.listener == null' if guarded else 'true'), encoding='utf-8')
            c = javarun.run(['javac', '-encoding', 'UTF-8', '-d', d, str(f), str(root / SRC / 'AudioFocus.java')], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = javarun.run(['java', '-cp', d, 'dev.nxnative.android.GameActivity'], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr)

    def test_switch_1(self):
        self.check(REPO / 'android', True)

    def test_switch_2(self):
        self.check(REPO / 's2/android', False)


if __name__ == '__main__':
    unittest.main()
