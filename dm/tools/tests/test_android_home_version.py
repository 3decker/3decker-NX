"""Home's line under its title: "Switch 1 · v<version>" in every flavor (Prefs.homeVersion)"""
import pathlib, unittest

ROOT = pathlib.Path(__file__).resolve().parents[3]
SRC = ROOT / 'android/app/src/main/java/dev/nxnative/android'


class HomeVersion(unittest.TestCase):
    def test_header_shows_short_version_in_every_flavor(self):
        main = (SRC / 'MainActivity.java').read_text(encoding='utf-8')
        self.assertIn('"3decker-NX", (HomeFront.shows(this) ? "" : "Switch 1 · ") + Prefs.homeVersion(), trailing)', main)
        self.assertNotIn('(S2.present() ? "Switch 1 · " : "") + Prefs.buildId()', main)

    def test_home_version(self):
        prefs = (SRC / 'Prefs.java').read_text(encoding='utf-8')
        self.assertIn('return "v" + BuildConfig.VERSION_NAME + (BuildConfig.NX_TEST ? " test" : "");', prefs)
        self.assertIn('if (BuildConfig.NX_PEANUTS_ID.isEmpty()) return buildId();', prefs)


if __name__ == '__main__':
    unittest.main()
