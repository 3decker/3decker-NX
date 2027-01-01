"""3DECKER-NX: the smallest letters of Statistics and of the Mods panel (PUi.smallest): 12 sp in place of 11, and never larger than before where the system font is large."""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
J = ROOT / 'android/app/src/main/java/dev/peanuts'


class SmallLetters(unittest.TestCase):
    def setUp(self):
        t = (J / 'ui/PUi.java').read_text(encoding='utf-8')
        m = re.search(r'static float smallest\(float sp11, float sp12, float density\) \{ return Math\.max\(sp11, Math\.min\(sp12, ([\d.]+)f \* density\)\); \}', t)
        self.assertIsNotNone(m)
        self.size = lambda scale, density=3.0: max(11 * scale * density, min(12 * scale * density, float(m[1]) * density)) / density

    def test_sizes(self):
        self.assertAlmostEqual(self.size(1.0), 12)
        self.assertAlmostEqual(self.size(0.85), 12 * 0.85)
        for s in (1.2, 1.3, 1.5, 1.8, 2.0): self.assertAlmostEqual(self.size(s), 11 * s, msg=f'font scale {s}: as it was, so nothing new is cut')
        for s in (0.85, 1.0, 1.1, 1.15, 1.2): self.assertLessEqual(self.size(s), 11 * 1.2 + 1e-6, 'no larger than these letters already were at a font scale of 1.2')

    def test_no_smaller_letters_left(self):
        for f in ('ui/StatsView.java', 'mods/ModsTab.java'):
            t = (J / f).read_text(encoding='utf-8')
            self.assertIsNone(re.search(r'setTextSize\((?:[0-9]|1[01])\)|PUi\.text\([^;]*?, (?:[0-9]|1[01]), R\.color', t), f)
            self.assertIn('PUi.smallest(', t)


if __name__ == '__main__':
    unittest.main()
