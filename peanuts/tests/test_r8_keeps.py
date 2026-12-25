"""R8 (android/app/proguard-rules.pro) must keep the classes a library makes from their names: nothing warns when it merges them, and the feature only fails on the phone."""
import pathlib
import unittest

RULES = (pathlib.Path(__file__).resolve().parents[2] / 'android/app/proguard-rules.pro').read_text(encoding='utf-8')


class Keeps(unittest.TestCase):
    def test_by_name(self):
        for what in ('org.citra.citra_emu.**',
                     'org.ini4j.**',   # Azahar's config.ini: ServiceFinder (report 968)
                     'org.dolphinemu.dolphinemu.**', 'info.cemu.cemu.**'):
            self.assertIn('\n-keep class ' + what + ' { *; }\n', RULES)


if __name__ == '__main__':
    unittest.main()
