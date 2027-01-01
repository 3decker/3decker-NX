"""3decker-NX: every libretro core the APKs carry (tools/release/expected_libs.tsv) is credited: in android/NOTICE.md, in About > Licenses (AboutData) and with its
licence text in assets/licenses. A new core without a row here fails, so it cannot ship without its notice."""
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MAIN = REPO / 'android/app/src/main'
LICENSES = MAIN / 'assets/licenses'
# library: the name its notices use, its licence files
CORES = {
    'mgba': ('mGBA', 'mgba-MPL-2.0.txt'),
    'melondsds': ('melonDS DS', 'melondsds-LICENSE.txt'),
    'mupen64plus_next': ('Mupen64Plus-Next', 'mupen64plus-GPL-2.0.txt', 'n64-libraries.txt'),
    'nestopia': ('Nestopia', 'nestopia-GPL-2.0.txt'),
    'supafaust': ('Supafaust', 'supafaust-GPL-2.0.txt'),
    'blastem': ('BlastEm', 'blastem-GPL-3.0.txt', 'sega-ps1-libraries.txt'),
    'swanstation': ('SwanStation', 'swanstation-GPL-3.0.txt', 'sega-ps1-libraries.txt'),
    'ppsspp': ('PPSSPP', 'ppsspp-GPL-2.0.txt', 'psp-libraries.txt'),
    'flycast': ('Flycast', 'flycast-GPL-2.0.txt', 'dc-libraries.txt'),
    'mednafen_wswan': ('Beetle WonderSwan', 'beetle-GPL-2.0.txt', 'small-consoles-libraries.txt'),
    'mednafen_ngp': ('Beetle NeoPop', 'beetle-GPL-2.0.txt', 'small-consoles-libraries.txt'),
    'handy': ('Handy', 'small-consoles-libraries.txt'),
    'mednafen_pce_fast': ('Beetle PCE Fast', 'beetle-GPL-2.0.txt', 'small-consoles-libraries.txt'),
}
# android/app/new_consoles.tsv's, shown or not: their own notices come in their AAR
NEW = {
    'armsx2': ('ARMSX2', 'ps2lib/project/ps2', 'ps2-libraries.txt'),
    'yabasanshiro': ('YabaSanshiro', 'saturnlib/project/saturn', 'saturn-libraries.txt'),
    'xenia_edge': ('Xenia Edge', 'x360lib/project/x360', 'x360-libraries.txt'),
}


def read(p):
    return p.read_text(encoding='utf-8')


class CoreNotices(unittest.TestCase):
    def test_every_core_is_listed(self):
        shipped = set(re.findall(r'\tlib(\S+)_libretro_android\.so$', read(REPO / 'tools/release/expected_libs.tsv'), re.M))
        self.assertEqual(shipped, set(CORES))

    def test_every_core_is_credited(self):
        notice, about = read(REPO / 'android/NOTICE.md'), read(MAIN / 'java/dev/peanuts/ui/AboutData.java')
        third = about[about.index('THIRD_PARTY = {'):]
        for lib, (name, *files) in CORES.items():
            with self.subTest(core=lib):
                self.assertIn(f'[{name}](https://', notice)
                self.assertIn(f'{{"{name}", "', third)
                for f in files:
                    self.assertIn(f'A + "{f}"', third)
                    self.assertIn(f'`assets/licenses/{f}`', notice)
                    self.assertGreater((LICENSES / f).stat().st_size, 1000, f)

    def test_the_new_consoles_are_credited(self):
        cores = re.findall(r'\tlib(\S+)_libretro_android\.so\t', read(REPO / 'android/app/new_consoles.tsv'))
        self.assertEqual(set(cores), set(NEW))
        notice, about = read(REPO / 'android/NOTICE.md'), read(MAIN / 'java/dev/peanuts/ui/AboutData.java')
        for lib, (name, folder, f) in NEW.items():
            with self.subTest(core=lib):
                self.assertIn(f'[{name}](https://', notice)
                self.assertIn(f'`assets/licenses/{f}`', notice)
                self.assertIn(f'{{"{name}", "', about)
                self.assertIn(f'A + "{f}"', about)
                self.assertGreater((REPO / 'android' / folder / 'src/main/assets/licenses' / f).stat().st_size, 1000)
                lib_dir = REPO / 'android' / folder.split('/')[0]
                patch = next((lib_dir / 'patches').glob('*-3decker.patch'))   # the source of what is changed, as the GPL asks
                self.assertIn(f'`{patch.relative_to(REPO).as_posix()}`', notice)
        self.assertIn('for (String[] l : AboutData.thirdParty())', read(MAIN / 'java/dev/peanuts/ui/AboutPage.java'))

    def test_the_nintendo_64_notices(self):
        """What android/n64lib/README.md says is inside, and that it names nobody's address"""
        t = read(LICENSES / 'n64-libraries.txt')
        for part in ('paraLLEl-RDP', 'paraLLEl-RSP', 'CEN64', 'volk', 'Vulkan headers', 'zlib', 'minizip', 'MD5', 'xxHash', 'n64_cic_nus_6105', 'libretro-common', 'CXD4', 'GNU Lightning'):
            self.assertRegex(t, r'={78}\n' + re.escape(part) + r'[^\n]*\n={78}\n')
        self.assertNotIn('@', t)
        self.assertIn('GNU LESSER GENERAL PUBLIC LICENSE', t)
        self.assertIn('CC0 1.0 Universal', t)
        self.assertIn('Version 2, June 1991', read(LICENSES / 'mupen64plus-GPL-2.0.txt'))

    def test_gliden64_stays_out(self):
        """GLideN64 is GPL-2.0 only: jni/Android.mk drops all its sources but the Mupen64Plus file helper"""
        mk = read(REPO / 'android/n64lib/jni/Android.mk')
        self.assertEqual(re.search(r'^N64_GLIDEN64_KEEP := (.*)$', mk, re.M)[1], '$(ROOT_DIR)/GLideN64/src/osal/osal_files_unix.c')
        self.assertIn('N64_DROPPED := $(filter $(ROOT_DIR)/GLideN64/% $(ROOT_DIR)/custom/GLideN64/%,$(SOURCES_C) $(SOURCES_CXX))', mk)


if __name__ == '__main__':
    unittest.main()
