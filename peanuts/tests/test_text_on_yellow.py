"""3DECKER-NX: the words on a filled button and on a picked choice read well in every look, accent and launcher, by day and by night, also under the glass look's light"""
import pathlib
import re
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'peanuts/tests'))
from test_themes import attr_of, classic, contrast, layered, lum, styles   # noqa: E402

APP, S2 = ROOT / 'android/app/src', ROOT / 's2/android/app/src/main'
UI = APP / 'main/java/dev/peanuts/ui'
BUILDERS = [UI / 'PUi.java', APP / 'main/java/dev/nxnative/android/Ui.java', S2 / 'java/dev/nxnative/android/Ui.java']


def pairs():
    out = {n: (c['pnOnBanana'], c['pnBanana']) for n, c in {**styles(), **layered('PeanutsAccent')}.items() if n != 'Classic'}
    for n, night in (('Classic day', False), ('Classic night', True)):
        c = classic(night)
        out[n] = (c['on_banana'], c['banana'])
    for v in ('values', 'values-night'):
        t = (S2 / 'res' / v / 'colors.xml').read_text(encoding='utf-8')
        c = dict(re.findall(r'<color name="(bn_\w+)">(#[0-9A-Fa-f]{8})</color>', t))
        out['Switch 2 ' + v] = (c['bn_on_banana'], c['bn_banana'])
    return out


class TextOnYellow(unittest.TestCase):
    def test_every_look_plain_and_under_the_light(self):
        glass = (UI / 'Glass.java').read_text(encoding='utf-8')
        m = re.search(r'sheen\(r, Color\.luminance\(fill\.getColor\(\)\) < ([0-9.]+)f \? (0x\w+) : (0x\w+)\)', glass)
        dark, weak, full = float(m[1]), int(m[2], 16), int(m[3], 16)
        self.assertIn('r.top + r.height() * 0.55f', glass)
        found = pairs()
        self.assertGreater(len(found), 30)
        for name, (ink, fill) in found.items():
            self.assertGreaterEqual(contrast(ink, fill), 4.5, name)
            # the light fades from the top to 55 % of the height; a line of 15 sp in 48 dp starts at about 35 %
            a = (weak if lum(fill) < dark else full) / 255 * (1 - 0.35 / 0.55)
            lit = '#FF' + ''.join('%02X' % round(c + (255 - c) * a) for c in (int(fill[i:i + 2], 16) for i in (3, 5, 7)))
            self.assertGreaterEqual(contrast(ink, lit), 4.5, name + ' under the light')

    def test_the_colours_do_not_follow_the_phones_dark_mode(self):
        for n in ('bn_banana', 'bn_on_banana'):
            for v in ('color', 'color-night'):
                self.assertIn('?attr/' + attr_of(n), (APP / 'peanuts/res' / v / (n + '.xml')).read_text(encoding='utf-8'))

    def test_the_builders_take_the_pair_and_a_heavy_face(self):
        for f in BUILDERS:
            t = f.read_text(encoding='utf-8')
            self.assertIn('case PRIMARY: fill = col(c, R.color.bn_banana); break;', t, f)
            self.assertIn('case PRIMARY: return R.color.bn_on_banana;', t, f)
            self.assertIn('face(k == Kind.PRIMARY ? 800 : 600)', t, f)
            self.assertIn('items[i].setTextColor(col(c, on ? R.color.bn_on_banana : R.color.bn_text_2));', t, f)
            self.assertIn('items[i].setTypeface(face(on ? 800 : 700));', t, f)

    def test_no_filled_button_is_given_another_colour(self):
        for root in (APP / 'main/java', S2 / 'java'):
            for f in root.rglob('*.java'):
                t = f.read_text(encoding='utf-8')
                for v in re.findall(r'\b(\w+) = P?Ui\.button\([^;]*?Kind\.PRIMARY', t):
                    for c in re.findall(r'\b%s\.setTextColor\(([^;]*)\);' % v, t):
                        self.assertIn('bn_on_banana', c, '%s: %s' % (f.name, v))
                # a surface filled with it that holds words or an icon has their colour beside it
                for m in re.finditer(r'(\w+)\.setBackground\((?:ThemeParts\.surface\(\w+, ThemeParts\.Part\.PILL, |P?Ui\.round\()P?Ui\.col\(\w+, R\.color\.bn_banana\)', t):
                    near = t[max(0, m.start() - 900):m.end() + 500]
                    if re.search(r'(?:TextView|ImageButton|ImageView|Button) %s\b' % m[1], near) and not (f.name == 'LocalPage.java' or 'mark' == m[1]):
                        self.assertIn('bn_on_banana', near, '%s: %s' % (f.name, m[1]))


if __name__ == '__main__':
    unittest.main()
