"""The generated licence text of the app's libraries (android/licenses/other_licenses.py and components.tsv): a library without an entry stops the build, every entry's text
is in the repository, and a finished APK is checked against its own text. No game files or Android tools needed."""
import importlib.util
import io
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
import zipfile

REPO = Path(__file__).resolve().parents[2]
TOOL = REPO / 'android/licenses/other_licenses.py'
spec = importlib.util.spec_from_file_location('other_licenses', TOOL)
ol = importlib.util.module_from_spec(spec); spec.loader.exec_module(ol)
MAVEN = {'androidx.core:core': '1.19.0', 'com.nononsenseapps:filepicker': '4.2.1'}


class OtherLicenses(unittest.TestCase):
    def setUp(self):
        self.rows = ol.table()

    def run_tool(self, folder, maven, native, python=()):
        folder = Path(folder)
        (folder / 'maven.txt').write_text('\n'.join(maven) + '\n', encoding='utf-8')
        (folder / 'libs/lib/arm64-v8a').mkdir(parents=True)
        for n in native: (folder / 'libs/lib/arm64-v8a' / n).write_bytes(b'')
        cmd = [sys.executable, '-X', 'utf8', str(TOOL), '--out', str(folder / 'out'), '--maven', str(folder / 'maven.txt'), '--native', str(folder / 'libs')]
        for p in python: cmd += ['--python', str(p)]
        return subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8')

    def test_every_text_is_here_and_used(self):
        keys = {k for r in self.rows for k in r['texts'].split() if not k.startswith('@@')}
        for k in keys: self.assertTrue(ol.text_file(k).is_file(), k)
        self.assertEqual({p.stem for p in ol.TEXTS.glob('*.txt')}, {k for k in keys if not k.startswith('@')})

    def test_every_library_inside_is_in_a_known_file(self):
        for r in self.rows:
            if r['kind'] == 'inside': self.assertIsNotNone(ol.row_for(self.rows, 'native', r['pattern']), r['pattern'])

    def test_the_page(self):
        page, long = ol.compose(self.rows, MAVEN, {'libmain.so', 'libnxhost.so'}, {'lz4'})
        self.assertIn('      - com.nononsenseapps:filepicker 4.2.1', page)
        self.assertIn('https://github.com/spacecowboy/NoNonsense-FilePicker/tree/4.2.1', page)   # MPL-2.0 section 3.2: where its source is
        self.assertIn('Libraries inside libmain.so', page)
        self.assertNotIn('Libraries inside libCemuAndroid.so', page)
        self.assertIn('Bitstream Vera Sans Mono', page)
        self.assertNotIn('CafeStd', page)
        self.assertIn('apache', long)
        for name in re.findall(r'other/([\w.\-]+)\.txt', page): self.assertIn(name, long)
        for name in re.findall(r'"([\w.\-]+)" below', page): self.assertIn(f'--- {name} ---', page)

    def test_a_new_library_stops_the_build(self):
        for maven, native, said in ((['com.example:new:1.0'], [], 'maven library without a licence entry: com.example:new'), (['androidx.core:core:1.0'], ['libnew.so'], 'native library without a licence entry: libnew.so')):
            with self.subTest(said), tempfile.TemporaryDirectory() as d:
                r = self.run_tool(d, maven, native)
                self.assertNotEqual(r.returncode, 0)
                self.assertIn(said, r.stderr)
                self.assertFalse((Path(d) / 'out').exists())

    def test_a_new_python_package_stops_the_build(self):
        with tempfile.TemporaryDirectory() as d:
            z = Path(d) / 'python.zip'
            with zipfile.ZipFile(z, 'w') as f:
                for n in ('lz4/__init__.py', 'README.txt', 'fresh/__init__.py', 'lz4-4.dist-info/METADATA'): f.writestr(f'lib/python3.14/site-packages/{n}', '')
            r = self.run_tool(d, ['androidx.core:core:1.0'], [], [z])
        self.assertIn('python library without a licence entry: fresh', r.stderr)
        self.assertNotIn('lz4', r.stderr); self.assertNotIn('README', r.stderr)

    def test_version_lists_are_no_code(self):
        self.assertEqual(ol.maven_items(['androidx.compose:compose-bom:2026.06.01', '', 'a.b:c:1']), {'a.b:c': '1'})

    def apk(self, folder, extra=()):
        page, long = ol.compose(self.rows, MAVEN, {'libmain.so'}, set())
        path = Path(folder) / 'a.apk'
        with zipfile.ZipFile(path, 'w') as z:
            z.writestr('lib/arm64-v8a/libmain.so', b''); z.writestr('META-INF/androidx.core_core.version', '1.19.0'); z.writestr('assets/Sys/Resources/OSD_Font.ttf', b'')
            z.writestr(f'assets/{ol.NAME}', page)
            for k, v in long.items(): z.writestr(f'assets/licenses/other/{k}.txt', v)
            for n in extra: z.writestr(n, b'')
        return path

    def test_a_finished_apk(self):
        with tempfile.TemporaryDirectory() as d: self.assertEqual(ol.check_apk(self.apk(d), self.rows), [])
        for extra, said in (('lib/arm64-v8a/libnew.so', 'libnew.so'), ('assets/fonts/New.ttf', 'New.ttf'), ('META-INF/com.example_new.version', 'com.example:new'), ('lib/arm64-v8a/libyuv.so', 'libyuv.so is in the APK but not in its')):
            with self.subTest(extra), tempfile.TemporaryDirectory() as d:
                self.assertTrue(any(said in b for b in ol.check_apk(self.apk(d, [extra]), self.rows)))

    def test_about_opens_it(self):
        about = (REPO / 'android/app/src/main/java/dev/peanuts/ui/AboutData.java').read_text(encoding='utf-8')
        self.assertIn('{"Other libraries", ', about)
        self.assertIn('A + "other-libraries.txt"', about)
        gradle = (REPO / 'android/app/build.gradle').read_text(encoding='utf-8')
        self.assertIn('addGeneratedSourceDirectory(other)', gradle)


if __name__ == '__main__':
    unittest.main()
