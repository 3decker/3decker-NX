"""3decker-NX: tools/release/check_apk_libs.py, the release check that every engine's native libraries are in an APK.

Runs on small zips made here: a complete APK per flavor passes; one missing an engine's library, one with an empty library, and a Switch 1-only APK
checked as standard fail; and the expected list itself stays well formed and names every engine the build can leave out."""
import contextlib
import importlib.util
import io
import re
import struct
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TSV = REPO / 'tools/release/expected_libs.tsv'
spec = importlib.util.spec_from_file_location('check_apk_libs', REPO / 'tools/release/check_apk_libs.py')
cal = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cal)


def libs_for(flavor):
    """the library names a complete APK of the flavor has (each * pattern made concrete)"""
    shown = re.findall(r'^\w+\tyes\t[^\t]+\t([^\t]+)\t', cal.NEW.read_text(encoding='utf-8'), re.M)   # new_consoles.tsv
    return [lib.replace('*', '0100000000000000') for _, lib in cal.expected(TSV, flavor)] + shown


class CheckApkLibs(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def apk(self, names, empty=(), font=True, driver=True):
        p = Path(self.tmp.name) / f'a{len(list(Path(self.tmp.name).iterdir()))}.apk'
        with zipfile.ZipFile(p, 'w') as z:
            z.writestr('AndroidManifest.xml', b'x')
            for n in names:
                z.writestr(cal.ABI + n, b'' if n in empty else b'\x7fELF')
            z.writestr('lib/armeabi-v7a/libCemuAndroid.so', b'\x7fELF')   # another ABI never counts
            if font:
                z.writestr('assets/fonts/nintendo_ext.ttf', b'\x00\x01\x00\x00')
            if driver:
                z.writestr('assets/gpu_drivers/t.zip', b'PK')
        return p

    def test_only_the_legacy_apk_must_carry_a_gpu_driver(self):
        for fl, rc in (('legacy', 1), ('standard', 0), ('mali', 0)):
            with self.subTest(flavor=fl):
                self.assertEqual(cal.main([str(self.apk(libs_for(fl), driver=False)), fl]), rc)

    def test_the_button_font_is_required(self):
        a = self.apk(libs_for('legacy'), font=False)
        self.assertEqual(cal.check_assets(a), ['asset assets/fonts/nintendo_ext.ttf is missing'])
        self.assertEqual(cal.main([str(a), 'legacy']), 1)

    def test_complete_apks_pass(self):
        for fl in ('standard', 'legacy', 'mali'):
            with self.subTest(flavor=fl):
                self.assertEqual(cal.check(self.apk(libs_for(fl)), fl, TSV), [])
                self.assertEqual(cal.main([str(self.apk(libs_for(fl))), fl]), 0)

    def test_a_missing_engine_library_fails(self):
        names = [n for n in libs_for('legacy') if n != 'libCemuAndroid.so']
        self.assertEqual(cal.check(self.apk(names), 'legacy', TSV), ['wiiu: libCemuAndroid.so is missing'])
        self.assertEqual(cal.main([str(self.apk(names)), 'legacy']), 1)

    def test_an_empty_library_fails(self):
        self.assertEqual(cal.check(self.apk(libs_for('mali'), empty={'libcitra-android.so'}), 'mali', TSV),
                         ['3ds: libcitra-android.so is empty'])

    def test_a_switch1_only_apk_is_not_a_standard_one(self):
        problems = cal.check(self.apk(libs_for('mali')), 'standard', TSV)
        self.assertTrue(problems)
        self.assertTrue(all(p.startswith('switch2: ') for p in problems), problems)

    def test_the_list_names_every_engine_the_build_can_leave_out(self):
        engines = {e for e, _ in cal.expected(TSV, 'standard')}
        self.assertEqual(engines, {'switch1', 'gamecube-wii', 'wiiu', '3ds', 'gameboy', 'nintendo-ds', 'nintendo-64', 'nes', 'super-nintendo', 'sega', 'playstation', 'psp', 'dreamcast', 'small-consoles', 'switch2'})
        self.assertEqual({e for e, _ in cal.expected(TSV, 'legacy')}, engines - {'switch2'})
        self.assertEqual({e for e, _ in cal.expected(TSV, 'mali')}, engines - {'switch2'})

    def test_the_release_looks_for_every_engine_the_build_leaves_out(self):
        """build.gradle builds without an engine whose AAR is missing: release.ps1 has to stop first"""
        gradle = (REPO / 'android/app/build.gradle').read_text(encoding='utf-8')
        ps1 = (REPO / 'tools/release/release.ps1').read_text(encoding='utf-8')
        aars = set(re.findall(r"[\w-]+\.aar\b", gradle))
        self.assertIn('n64-mupen64plus.aar', aars)
        self.assertIn('snes-supafaust.aar', aars)
        self.assertIn('sega-blastem.aar', aars)
        self.assertIn('ps1-swanstation.aar', aars)
        self.assertIn('psp-ppsspp.aar', aars)
        self.assertIn('dc-flycast.aar', aars)
        self.assertIn('small-consoles.aar', aars)
        new = (REPO / 'android/app/new_consoles.tsv').read_text(encoding='utf-8')   # release.ps1 reads the rest here, those that are shown
        self.assertIn("'android\\app\\new_consoles.tsv'", ps1)
        self.assertEqual({a for a in aars if a not in ps1 and '/' + a + '\t' not in new}, set())

    def test_a_new_console_is_there_only_when_it_is_shown(self):
        tsv = Path(self.tmp.name) / 'new.tsv'
        for shown, libs, bad in (('no', ['liba.so'], 0), ('no', ['liba.so', 'libx.so'], 1), ('yes', ['liba.so', 'libx.so'], 0), ('yes', ['liba.so'], 1)):
            tsv.write_text(f'# a comment\nx\t{shown}\tandroid/x.aar\tlibx.so\tnxX\n', encoding='utf-8')
            self.assertEqual(len(cal.check_new(self.apk(libs), tsv)), bad, (shown, libs))

    def test_a_malformed_row_is_an_error(self):
        bad = Path(self.tmp.name) / 'bad.tsv'
        bad.write_text('engine\tflavors\tlibrary\nwiiu\tall\n', encoding='utf-8', newline='')
        with self.assertRaises(ValueError):
            cal.expected(bad, 'standard')
        self.assertEqual(cal.main([str(self.apk(libs_for('mali'))), 'mali', '--expected', str(bad)]), 1)

    @staticmethod
    def elf(align, relro=0):
        """a library's header: code at 0, written data at 0x8000 up to 0x9000, and the part of it made read-only after loading"""
        segs = [(1, 5, 0, 0, 0, 0x5000, 0x5000, align), (1, 6, 0x8000, 0x8000, 0, 0x1000, 0x1000, align)]
        if relro:
            segs.append((0x6474E552, 4, 0x8000, 0x8000, 0, relro, relro, 1))
        return b'\x7fELF\x02\x01\x01'.ljust(16, b'\0') + struct.pack('<HHIQQQIHHHHHH', 3, 183, 1, 0, 64, 0, 0, 64, 56, len(segs), 0, 0, 0) + b''.join(struct.pack('<IIQQQQQQ', *s) for s in segs)

    def test_a_library_for_4_kb_pages_is_told_of(self):
        self.assertEqual(cal.elf_pages(self.elf(0x4000)), '')
        self.assertEqual(cal.elf_pages(self.elf(0x10000, 0x1000)), '')   # read-only to its end
        self.assertIn('aligned to 4 KB', cal.elf_pages(self.elf(0x1000)))
        self.assertIn('shares a 16 KB page', cal.elf_pages(self.elf(0x4000, 0x800)))
        self.assertEqual(cal.elf_pages(b'\x7fELF'), '')
        self.assertIn('not read', cal.elf_pages(self.elf(0x4000)[:100]))

    def test_it_warns_and_does_not_fail(self):
        a = self.apk(libs_for('mali'))
        self.assertEqual(cal.page_warnings(a), [])
        with zipfile.ZipFile(a, 'a') as z:
            z.writestr(cal.ABI + 'libfour.so', self.elf(0x1000), zipfile.ZIP_DEFLATED)
            z.writestr(cal.ABI + 'libsixteen.so', self.elf(0x4000), zipfile.ZIP_DEFLATED)
            z.writestr(cal.ABI + 'libstored.so', self.elf(0x4000))   # stored where it fell, not at a 16 KB step
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(cal.main([str(a), 'mali']), 0)
        self.assertEqual([w.split(':')[0] for w in cal.page_warnings(a)], ['libfour.so', 'libstored.so'])
        self.assertIn('WARNING', out.getvalue())
        self.assertIn('libfour.so: its segments are aligned to 4 KB', out.getvalue())


if __name__ == '__main__':
    sys.exit(unittest.main())
