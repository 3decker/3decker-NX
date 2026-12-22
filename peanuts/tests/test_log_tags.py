"""The app's logcat tags in one place (dev.peanuts.LogTags): the strings players' logs, the build log bundle (BuildLogShare.TAGS) and the test pages' logcat
filters rely on stay as they are, and a class's own TAG constant takes its part's tag from LogTags instead of spelling it."""
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
JAVA = REPO / 'android/app/src/main/java'
TAGS = JAVA / 'dev/peanuts/LogTags.java'


class LogTags(unittest.TestCase):
    def setUp(self):
        self.tags = dict(re.findall(r'public static final String (\w+) = "([^"]+)";', TAGS.read_text(encoding='utf-8')))

    def test_strings_kept(self):
        self.assertEqual(self.tags, {'NXNATIVE': 'nxnative', 'PEANUTS': 'peanuts', 'APP': '3decker-NX'})
        self.assertIn('#define TAG "nxnative"', (REPO / 'android/app/src/main/cpp/nxlaunch.c').read_text(encoding='utf-8'))
        self.assertIn('nxnative:V', (REPO / 'peanuts-docs/development/android/TESTING.md').read_text(encoding='utf-8'))
        share = (JAVA / 'dev/peanuts/build/BuildLogShare.java').read_text(encoding='utf-8')
        self.assertIn('dev.peanuts.LogTags.PEANUTS', re.search(r'TAGS = new LinkedHashSet<>\(Arrays\.asList\(([^)]*)\)', share).group(1))

    def test_class_tags_from_log_tags(self):
        for f in sorted(JAVA.rglob('*.java')):
            s = f.read_text(encoding='utf-8')
            self.assertNotRegex(s, r'static final String TAG = "(peanuts|nxnative|3decker-NX)"[,;]', f.name)
            self.assertNotRegex(s, r'Log\.[dewiv]\("3decker(-NX)?"', f.name)


if __name__ == '__main__':
    unittest.main()
