"""The on-screen buttons a player adds in Switch 2 games: OwnButtons on the JVM (OwnButtonsJvmTest), the classes copied from the app's Switch 1 side still equal to
them, TouchControls' wiring (a layout saved before reads and writes as it did), and the host's own touch code (input_map.c) with a macro's controls off the view."""
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'dm/tools'))
SRC = REPO / 'android/app/src/main/java/dev/nxnative/android'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/OwnButtonsJvmTest.java'
APP = REPO.parent / 'android/app/src/main/java/dev/peanuts'


def read(p):
    return p.read_bytes().decode('utf-8').replace('\r\n', '\n')


class Copies(unittest.TestCase):
    """A change on one side goes to the other: copy the file again with these replacements"""
    def test_equal(self):
        if not APP.is_dir():
            self.skipTest('not beside the app')
        js = [('package dev.peanuts.ctl;', 'package dev.nxnative.android;'), ('class Json ', 'class ControlsJson '), ('private Json()', 'private ControlsJson()')]
        doc = [('package dev.peanuts.touch;', 'package dev.nxnative.android;'), ('import dev.peanuts.ctl.Json;\n', ''), ('Json.read(', 'ControlsJson.read('), ('Json.write(', 'ControlsJson.write(')]
        for a, b, subs in (('ctl/Json.java', 'ControlsJson.java', js), ('touch/ControlsDoc.java', 'ControlsDoc.java', doc), ('touch/TimedButtons.java', 'TimedButtons.java', doc[:1])):
            t = read(APP / a)
            for x, y in subs:
                t = t.replace(x, y)
            self.assertEqual(t, read(SRC / b), b)


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Jvm(unittest.TestCase):
    def test_rules(self):
        tmp = Path(tempfile.mkdtemp(prefix='ownbuttons_'))
        try:
            files = [SRC / f'{n}.java' for n in ('OwnButtons', 'ControlsDoc', 'ControlsJson', 'TimedButtons')] + [TEST]
            r = subprocess.run(['javac', '-encoding', 'UTF-8', '-d', str(tmp), *map(str, files)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = subprocess.run(['java', '-cp', str(tmp), 'dev.nxnative.android.OwnButtonsJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(r.stdout.strip(), 'ok')
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class Wiring(unittest.TestCase):
    tc = read(SRC / 'TouchControls.java')

    def body(self, head):
        return self.tc.split(head)[1].split('\n    }\n')[0]

    def test_a_layout_from_before_is_untouched(self):
        save = self.body('private void saveLayout() {')
        self.assertEqual(re.findall(r'putString\("(\w+@?)"', save), ['group', 'hidden@', 'picture@'])   # the same keys as ever
        self.assertEqual(self.tc.count('"own@" + prof'), 3)   # read in load, written or removed in keepOwn
        self.assertIn('own = OwnButtons.parse(prefs().getString("own@" + prof, null), prof);', self.body('private void load() {'))
        self.assertNotIn('own', self.body('private void resetLayout() {'))   # Reset moves the layout's controls; a button goes with its Remove

    def test_no_macro_goes_on_behind(self):
        self.assertIn('stopTimed();', self.body('private void apply() {'))
        ga = read(SRC / 'GameActivity.java')
        for head in ('private void releaseGameInput() {', '    void pause() {', 'protected void onPause() {'):
            self.assertIn('controls.releaseTimed();', ga.split(head)[1].split('\n    }\n')[0], head)

    def test_no_turbo_and_no_toggle(self):
        self.assertNotRegex(self.tc, r'\.(turbo|toggle) *= *')

    def test_the_words_are_the_apps(self):
        one = read(APP.parent / 'nxnative/android/TouchControls.java') if APP.is_dir() else None
        if one is None:
            self.skipTest('not beside the app')
        for s in ('Add a button', 'Presses', 'Pressed while you hold it (default)', 'one tap presses several buttons in turn', 'Macro: tap a step to change it', 'Add a step',
                  'Hold the button for', 'Wait before the next step', ', then the next at once', ': how it presses'):
            self.assertIn(s, one)
            self.assertIn(s, self.tc)

    def allowed(self):   # the pieces listed for the player's own buttons in ui_strings_allow.txt
        part = read(REPO / 'dm/tools/ui_strings_allow.txt').split("# 3DECKER-NX: the player's own buttons")[1].split('\n\n')[0]
        return [ln.split('\t')[1] for ln in part.split('\n') if '\t' in ln]

    def test_every_new_text_goes_through_say(self):   # so the allow list hides no text left in English, now or later
        import ui_strings as U  # noqa: E402
        src, out, i = U.mask_comments(self.tc), [], 0
        for m in re.finditer(r'(?<![\w.])say\(', src):
            if m.start() < i or src[:m.start()].endswith('String '): continue
            out.append(src[i:m.start()])
            i = U.balanced(src, m.end() - 1)
        rest = ''.join(out) + src[i:]
        self.assertIn('String a = say(name) + ": "', src)   # time's names
        self.assertIn(': say(PRESS_NAMES[k])', src)
        self.assertIn('k == 5 ? say(TOOL[k])', src)
        rest = re.sub(r'time\(box, "[^"]*"|PRESS_NAMES = \{[^}]*\}|TOOL = \{[^}]*\}', '', rest)
        texts = self.allowed()
        self.assertGreater(len(texts), 20)
        self.assertEqual([t for t in texts if f'"{t}"' in rest], [])

    def test_every_table_has_the_sentences(self):
        tables = REPO.parent / 'android/app/src/main/assets/3decker-nx/i18n'
        if not tables.is_dir():
            self.skipTest('not beside the app')
        whole = ['No room for this: a screen takes at most {} buttons, sticks and D-pads, and each button that a turbo or macro presses counts too',
                 'Macro: one tap presses several buttons in turn', 'Macro: 1 step played by one tap', 'Macro: {} steps played by one tap', '{}: how it presses', 'Step {} presses', 'Step {}: {}',
                 '{}.  {}:  hold {} ms', '{}.  {}:  hold {} ms, then the next at once', '{}.  {}:  hold {} ms, then wait {} ms', 'None', 'Done']
        pieces = [t for t in self.allowed() if not any(t in w for w in whole)]   # the ones that are a whole text
        self.assertIn('Add a step', pieces)
        for f in sorted(tables.glob('*.tsv')):
            rows = {ln.split('\t')[0] for ln in read(f).split('\n') if '\t' in ln}
            self.assertEqual([t for t in whole + pieces if t not in rows], [], f.name)


C = r'''
#include <stdio.h>
#include <string.h>
#include "input_map.h"
#define CK(x) do { if (!(x)) { printf("line %d: %s\n", __LINE__, #x); return 1; } } while (0)
enum { DOWN, UP, MOVE, CANCEL, PDOWN = 5, PUP = 6 };
static uint64_t b(nxin_touch *t) { uint64_t v; int32_t a[4]; nxin_touch_pad(t, &v, a, a + 1, a + 2, a + 3); return v; }
int main(void) {
    nxin_touch t; nxin_touch_init(&t); t.sw = 2400; t.sh = 1080;
    nxhost_touch_control c[4]; memset(c, 0, sizeof c); int kept;
    for (int i = 0; i < 4; i++) c[i].kind = NXT_BUTTON;
    c[0].buttons = 1 | 2; c[0].x = .5f; c[0].y = .5f; c[0].r = .07f;             // A+B, the player's
    c[1].buttons = 4; c[1].x = .8f; c[1].y = .5f; c[1].r = .07f;                 // X, the layout's
    c[2].buttons = 1; c[2].x = -8; c[2].y = .5f; c[2].r = .05f;                  // a macro's, off the view
    c[3].buttons = 1 << 15; c[3].x = -38; c[3].y = .5f; c[3].r = .05f;
    nxin_touch_set_layout(&t, c, 4, &kept); CK(kept == 4);
    nxin_touch_event(&t, DOWN, 0, .5f, .5f); CK(b(&t) == 3);                     // both at once
    nxin_touch_event(&t, PDOWN, 1, .8f, .5f); CK(b(&t) == 7);
    nxin_touch_event(&t, UP, 0, .5f, .5f); CK(b(&t) == 4);
    nxin_touch_event(&t, PDOWN, 55, -38, .5f); CK(b(&t) == (4 | 1 << 15));       // the macro's step, with a finger on X
    nxin_touch_event(&t, PUP, 55, -38, .5f); nxin_touch_event(&t, PDOWN, 40, -8, .5f); CK(b(&t) == 5);
    nxin_touch_event(&t, PUP, 1, .8f, .5f); CK(b(&t) == 1);
    nxin_touch_event(&t, PUP, 0, .2f, .2f); nxin_touch_event(&t, PDOWN, 0, .8f, .5f); CK(b(&t) == 5);   // a new first finger as TouchControls.send gives it: the step goes on
    nxin_touch_event(&t, UP, 0, .8f, .5f); nxin_touch_event(&t, PUP, 40, -8, .5f); CK(b(&t) == 0);
    nxin_finger f[16]; CK(nxin_touch_fingers(&t, f, 16) == 0);
    nxin_touch_event(&t, PDOWN, 40, -8, .5f); CK(nxin_touch_fingers(&t, f, 16) == 0);   // never a finger on the game's touchscreen
    nxin_touch_event(&t, DOWN, 0, .8f, .5f); CK(b(&t) == 4);                     // why send does not pass it on as it came: the step would be cut
    puts("ok"); return 0;
}
'''


@unittest.skipUnless(shutil.which('clang'), 'no clang')
class Host(unittest.TestCase):
    def test_input_map(self):
        tmp = Path(tempfile.mkdtemp(prefix='ownhost_'))
        try:
            (tmp / 't.c').write_text(C, encoding='utf-8')
            h = REPO / 'dm/host'
            r = subprocess.run(['clang', '-std=gnu11', '-w', '-I', str(h / 'android'), '-I', str(h), '-I', str(REPO / 'dm'), str(tmp / 't.c'), str(h / 'android/input_map.c'), '-o', str(tmp / 't.exe'),
                                *([] if shutil.os.name == 'nt' else ['-lm'])], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            r = subprocess.run([str(tmp / 't.exe')], capture_output=True, text=True)
            self.assertEqual(r.stdout.strip(), 'ok')
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    unittest.main()
