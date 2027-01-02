"""3DECKER-NX: Arabic pages are laid out from the right (dev.peanuts.ui.Rtl) and nothing else changes: the manifest lets views mirror, every window made by
hand says its direction, a new page places things with start and end, and the hand-made layouts, arrows and D-pad rules go through Rtl."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / 'android/app/src'
JAVA = sorted(p for d in ('main', 'dc', 'gba', 'n64', 'nds', 'ondevice', 'ps1', 'psp', 'sega', 'small', 'snes') for p in (SRC / d / 'java').rglob('*.java'))
# Places given by the screen's own edges: a game's picture and what is over it, the pop-ups' chosen corner, the companion beside the game
PHYSICAL = {'GameActivity.java', 'WebApplet.java', 'RetroPads.java', 'CompanionBeside.java', 'Popups.java', 'TouchControls.java', 'GbaActivity.java', 'N64Activity.java',
            'Slide.java', 'Rtl.java', 'ProfileButton.java', 'Strip.java',
            'StatsOverlay.java', 'Hud.java'}   # the overlay over a game: the corner the player picked, and games stay left to right
WINDOW = re.compile(r'\bnew (?:android\.app\.)?(?:Dialog|AlertDialog\.Builder)\(|\bextends (?:android\.app\.)?(?:Dialog|Presentation)\b')


def read(p):
    return p.read_text(encoding='utf-8')


def code(line):
    return line.split('//')[0]


def args(s, i):
    """The arguments of the call whose ( is before s[i]"""
    depth, out, cur = 0, [], ''
    for ch in s[i:]:
        if ch in '([{':
            depth += 1
        elif ch in ')]}':
            if depth == 0:
                return out + [cur.strip()]
            depth -= 1
        if ch == ',' and depth == 0:
            out.append(cur.strip())
            cur = ''
        else:
            cur += ch
    return []


class Direction(unittest.TestCase):
    def test_manifest_and_arrows(self):
        self.assertIn('android:supportsRtl="true"', read(SRC / 'main/AndroidManifest.xml'))
        for icon in ('ic_back', 'ic_chevron'):
            self.assertIn('android:autoMirrored="true"', read(SRC / f'main/res/drawable/{icon}.xml'))
        turned = [f'{p.name}: {n}' for p in JAVA if p.name != 'Rtl.java' for n, line in enumerate(read(p).split('\n'), 1) if '.setRotation(' in code(line)]
        self.assertEqual(turned, [], 'Rtl.turn, which knows the mirrored chevron')

    def test_the_apps_choice_sets_every_window(self):
        lang = read(SRC / 'main/java/dev/peanuts/ui/Lang.java')
        for hook in ('Rtl.activity(a);', 'Rtl.follow(app);', 'public static void watch(Window w) { Rtl.window(w);'):
            self.assertIn(hook, lang)
        self.assertEqual(lang.count('Rtl.config(a);'), 3)   # before an activity is made, as it is made, and each time it comes back
        missing = [p.name for p in JAVA if p.name not in ('Rtl.java', 'ScreensOff.java')   # ScreensOff is only black
                   and any(WINDOW.search(code(line)) for line in read(p).split('\n')) and 'Rtl.window(' not in read(p) and 'Lang.watch(' not in read(p)]
        self.assertEqual(missing, [])

    def test_games_stay_left_to_right(self):
        rtl = read(SRC / 'main/java/dev/peanuts/ui/Rtl.java')
        for name in ('GameActivity', 'GbaActivity', 'N64Activity', 'CompanionScreen'):
            self.assertIn(f'"{name}"', rtl)
        for name in ('NdsSecond', 'WiiUPad', 'SecondWindow', 'CompanionPresentation', 'CompanionDialog', 'CompanionScreen', 'GameScreen', 'ArrangeScreens'):
            path = next(p for p in JAVA if p.name == name + '.java')
            self.assertRegex(read(path), r'Rtl\.window\((?:getWindow\(\)|p), false\);')

    def test_places_by_start_and_end(self):
        bad = []
        for p in JAVA:
            if p.name in PHYSICAL:
                continue
            for n, line in enumerate(read(p).split('\n'), 1):
                c = code(line)
                hit = re.search(r'\.(left|right)Margin\s*[-+]?=[^=]', c) and not re.search(r'\.leftMargin = \w+\.rightMargin =', c)
                hit = hit or re.search(r'Gravity\.(LEFT|RIGHT)\b|setCompoundDrawables\(', c)
                for m in re.finditer(r'\b(?:setPadding|setMargins)\(', c):
                    a = args(c, m.end())
                    # the window's insets are given by side, and a padding of them is right in both directions
                    sides = len(a) == 4 and re.search(r'\.left\b|InsetLeft', a[0]) and re.search(r'\.right\b|InsetRight', a[2])
                    hit = hit or len(a) == 4 and a[0] != a[2] and not sides
                if hit:
                    bad.append(f'{p.name}:{n}: {line.strip()[:120]}')
        self.assertEqual(bad, [], 'setMarginStart / setPaddingRelative / Gravity.START, or Rtl.margins')

    def test_hand_made_layouts_and_keys(self):
        for p in JAVA:
            s = read(p)
            if 'void onLayout(' in s and p.name not in ('ScreensCard.java', 'HistoryCard.java', 'Rtl.java'):   # a picture of the device's screens; its own rule
                self.assertRegex(s, r'Rtl\.(left|on)\(', p.name)
            if re.search(r'View focusSearch\([^)]*int \w+\) \{', s) and p.name not in ('HomeBar.java', 'MiiEditor.java'):   # HomeBar has the rule itself; the Mii's parts go by place
                self.assertIn('Rtl.focus(', s, p.name)

    def test_progress_bars(self):
        # ProgressBar mirrors its whole drawing itself: a clip by START would be mirrored twice
        for p in JAVA:
            for m in re.finditer(r'new ClipDrawable\([^;]*', read(p)):
                self.assertNotIn('Gravity.START', m[0], p.name)


if __name__ == '__main__':
    unittest.main()
