"""Ocarina of Time's map page for the second screen: what it makes of the host's answers (OcarinaMap.java with android/app/src/jvmtest's OcarinaMapJvmTest), and that it is off until the
player opens it, has its texts in every language, and keeps nothing of the game (no picture, no place) in the app. The host's side is dm/host/tests/t_android_ootmap.c"""
import re, subprocess, tempfile, unittest
from pathlib import Path

from javarun import run

REPO = Path(__file__).resolve().parents[3]
APP = REPO / 'android/app/src'
SRC = APP / 'main/java/dev/nxnative/android'
LANGS = ('ar', 'es', 'fr', 'id', 'ko', 'pt', 'th')


def read(p):
    return p.read_text(encoding='utf-8')


class OcarinaMap(unittest.TestCase):
    def test_answers(self):
        with tempfile.TemporaryDirectory() as tmp:
            run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', tmp, str(SRC / 'OcarinaMap.java'), str(APP / 'jvmtest/java/dev/nxnative/android/OcarinaMapJvmTest.java')], check=True)
            r = subprocess.run(['java', '-cp', tmp, 'dev.nxnative.android.OcarinaMapJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn('OcarinaMapJvmTest ok', r.stdout)

    def test_off_until_opened(self):
        self.assertIn('Prefs.gameKey(CHOICE, titleId), false)', read(SRC / 'OcarinaMapView.java'))
        self.assertIn('OcarinaMapView.CHOICE', read(SRC / 'Prefs.java'))   # Reset to defaults turns it off again

    def test_one_build(self):
        c, h = read(REPO / 'dm/host/android/oot_map.c'), read(REPO / 'dm/host/android/oot_map.h')
        self.assertIn('#define OOT_MAP_BUILD "e0f3ccfaf50065ae4ea01eb5aeb13b1a"', h)
        for f in ('nxhost_oot_live', 'nxhost_oot_area'):
            self.assertRegex(c[c.index('int %s(' % f):].split('\n}')[0], r'!known\(\)')

    def test_texts(self):
        want = set(re.findall(r'\bt\("([^"]+)"\)', read(SRC / 'OcarinaMapView.java')))
        want |= set(re.findall(r'"([^"]+)"', re.search(r'NAMES = \{(.*?)\}', read(SRC / 'OcarinaMapView.java')).group(1)))
        want |= {'Map', 'Map on the lower screen', 'Where you are and what is left to find in each area', "The lower screen's usual page"}
        self.assertGreater(len(want), 15)
        tables = REPO.parent / 'android/app/src/main/assets/3decker-nx/i18n'
        for lang in LANGS:
            have = {l.split('\t')[0] for l in read(tables / (lang + '.tsv')).splitlines() if '\t' in l}
            self.assertEqual(sorted(want - have), [], lang)


if __name__ == '__main__':
    unittest.main()
