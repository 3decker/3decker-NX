"""Dreamcast (android/dclib): the files a disc names, whole and damaged (DcDisc, on the JVM; skipped without a JDK), the pins, that every list of consoles in the app, the
release check and the licences has it, its menu and its words for a file that does not start, and what the core's patch keeps."""
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))   # python -I (release.ps1) leaves the script folder out
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / 'android/app/src'
NX = SRC / 'main/java/dev/nxnative/android'
PKG = 'java/dev/nxnative/android'
LIB = REPO / 'android/dclib'
LANGS = ('ar', 'vi', 'ru', 'es', 'fr', 'id', 'ko', 'pt', 'th')


def read(p):
    return Path(p).read_text(encoding='utf-8')


def screen():
    return read(SRC / 'gba' / PKG / 'GbaActivity.java')


def patch():
    """The lines the patch adds, by file"""
    out = {}
    for part in read(LIB / 'patches/flycast-3decker.patch').split('\ndiff --git ')[0:]:
        name = re.search(r'^\+\+\+ b/(\S+)', part, re.M).group(1)
        out[name] = '\n'.join(l[1:] for l in part.split('\n') if l.startswith('+') and not l.startswith('+++'))
    return out


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class OnTheJvm(unittest.TestCase):
    def test_disc_files_names_and_words(self):
        with tempfile.TemporaryDirectory(prefix='dcdisc_') as t:
            srcs = [NX / 'DcDisc.java', SRC / 'jvmtest' / PKG / 'DcDiscJvmTest.java']
            c = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', t] + [str(s) for s in srcs], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = javarun.run(['java', '-cp', t, 'dev.nxnative.android.DcDiscJvmTest'], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr)

    def test_triggers(self):
        with tempfile.TemporaryDirectory(prefix='dctrig_') as t:
            srcs = [NX / 'DcTriggers.java', SRC / 'jvmtest' / PKG / 'DcTriggersJvmTest.java']
            c = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', t] + [str(s) for s in srcs], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = javarun.run(['java', '-cp', t, 'dev.nxnative.android.DcTriggersJvmTest'], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr)


class Wired(unittest.TestCase):
    def test_build_and_release(self):
        gradle, rel = read(REPO / 'android/app/build.gradle'), read(REPO / 'tools/release/release.ps1')
        self.assertIn("new File(projectDir, '../dclib/dc-flycast.aar')", gradle)
        self.assertIn("buildConfigField 'boolean', 'NX_DC'", gradle)
        self.assertIn("nxDc ? 'src/dc/java' : 'src/nodc/java'", gradle)
        self.assertIn('if (nxDc) implementation files(nxDcAar)', gradle)
        self.assertIn('android\\dclib\\dc-flycast.aar', rel)
        self.assertIn('test_android_dc.py', rel)
        self.assertIn('dreamcast\tall\tlibflycast_libretro_android.so', read(REPO / 'tools/release/expected_libs.tsv'))

    def test_pins_match(self):
        readme, ps = read(LIB / 'README.md'), read(LIB / 'build_dc.ps1')
        commits = re.findall(r"Commit = '([0-9a-f]{40})'", ps)
        self.assertEqual(len(commits), 2)
        for c in commits:
            self.assertIn(c, readme)
        self.assertIn('Flycast 2.7 ' + commits[0][:10], read(NX / 'OtherGames.java'))   # a report's words name the same commit
        parts = re.findall(r"'(core/deps/[\w-]+)'", ps)
        self.assertEqual(len(parts), 7)
        for part in parts:
            self.assertRegex(readme, r'`' + re.escape(part) + r'` \| `[0-9a-f]{40}`')
        self.assertNotIn('buildbot', ps.lower())
        for w in ('*.aar', 'project/*/jniLibs/'):
            self.assertIn(w, read(LIB / '.gitignore'))

    def test_no_permission_is_asked_for(self):
        self.assertNotIn('uses-permission', read(LIB / 'project/dc/src/main/AndroidManifest.xml'))

    def test_pads(self):
        """The same buttons class whether the engine is in the build or not; L and R are the console's triggers, which the core reads from L2 and R2"""
        sig = [sorted(re.findall(r'^\s*static \w+ \w+\([^)]*\)', read(SRC / d / PKG / 'DcPads.java'), re.M)) for d in ('dc', 'nodc')]
        self.assertTrue(sig[0])
        self.assertEqual(sig[0], sig[1])
        bridge = read(LIB / 'project/dc/src/main/java/dev/nxnative/dc/DcBridge.kt')
        for key, label in (('L2', 'L'), ('R2', 'R'), ('A', 'B'), ('B', 'A'), ('X', 'Y'), ('Y', 'X')):
            self.assertRegex(bridge, r'KEYCODE_BUTTON_%s, "%s"' % (key, label))
        self.assertNotIn('KEYCODE_BUTTON_SELECT', bridge)   # the console has none
        s = screen()
        keys = s[s.index('static int dcKey(int k)'):]
        self.assertRegex(keys[:400], r'BUTTON_L1: case KeyEvent\.KEYCODE_BUTTON_L2: return KeyEvent\.KEYCODE_BUTTON_L2;\s+case KeyEvent\.KEYCODE_BUTTON_R1')
        self.assertIn('dc ? dcKey(k)', s)

    def test_screen_and_menu(self):
        s = screen()
        for w in ('"libflycast_libretro_android.so"', 'if (ownThread) view.onCreate(this); else getLifecycle().addObserver(view);', 'ownThread && view != null) android.os.Process.killProcess',
                  '(ps1 || ps2 || sega || dc) && loaded && view.getAvailableDisks(false) > 1', 'if ((psp || dc) && loaded) { items.add(Lang.any(this, "Frame skip"))',
                  'if (ownThread) view.queueEvent(() -> view.reset(false));', 'if (ps1 || ownThread || sega', 'ownThread = psp || dc || ps2 || x360;', 'if (ownThread) pspLook.run();'):
            self.assertIn(w, s)
        sizes = re.search(r'DC_SIZES = \{([^}]*)\}', s).group(1).count('"') // 2
        self.assertEqual(sizes, len(re.findall(r'"\dx"', re.search(r'SCALES = \{([^}]*)\}', read(NX / 'RetroLook.java')).group(1))))
        self.assertIn('n64 || ps1 || psp || dc', read(NX / 'RetroPicture.java'))

    def test_a_disc_that_does_not_start_is_told(self):
        """The core's reason is cleared before a start, read when the load fails and watched for while the game runs"""
        s = screen()
        name = re.search(r'"(boot-error\.txt)"', s).group(1)
        lib = patch()['shell/libretro/libretro.cpp']
        self.assertIn('"/' + name + '"', lib)
        self.assertEqual(lib.count('writeError(e.what());'), 2)
        self.assertIn('dc ? DcDisc.why(whyNot(), false)', s)
        self.assertIn('dc ? Lang.any(GbaActivity.this, DcDisc.why(why, true))', s)
        self.assertIn('Not a Dreamcast disc', patch()['core/emulator.cpp'])
        self.assertIn('"Not a Dreamcast disc"', read(NX / 'DcDisc.java'))
        discs = read(SRC / 'gba' / PKG / 'RetroDiscs.java')
        self.assertIn('DcDisc.gdiFiles(gdi)', discs)
        self.assertIn('return missing(d, from, t);', discs[discs.index('DcDisc.gdiFiles(gdi)'):][:300])

    def test_the_core_options(self):
        s = screen()
        for k, v in (('hle_bios', 'enabled'), ('per_content_vmus', 'VMU A1'), ('threaded_rendering', 'enabled'), ('emulate_bba', 'disabled'), ('upnp', 'disabled'), ('dcnet', 'disabled'),
                     ('digital_triggers', 'disabled')):
            self.assertIn('new Variable("reicast_%s", "%s", null)' % (k, v), s)

    def test_how_far_a_trigger_is_pressed(self):
        """The app sends L and R as the right stick's X and Y, and the core's patch reads them there; the on-screen ones and a controller's buttons are L2 and R2"""
        s, lib = screen(), patch()['shell/libretro/libretro.cpp']
        self.assertIn('view.sendMotionEvent(GLRetroView.MOTION_SOURCE_ANALOG_RIGHT, DcTriggers.travel(l), DcTriggers.travel(r), 0);', s)
        self.assertIn('!dcTravel.buttons(e.getDeviceId())', s)
        for side, axis in (('l', 'X'), ('r', 'Y')):
            self.assertIn('int %s = input_cb(port, RETRO_DEVICE_ANALOG, RETRO_DEVICE_INDEX_ANALOG_RIGHT, RETRO_DEVICE_ID_ANALOG_%s);' % (side, axis), lib)
            self.assertIn('%st[port] = (ret & (1 << RETRO_DEVICE_ID_JOYPAD_%s2)) ? 0xFFFF : std::max(%s, 0) * 2;' % (side, side.upper(), side), lib)
        away = s[s.index('private void letGo()'):][:900]   # the menu opens with a trigger held: it is put at rest
        self.assertIn('\n        view.sendMotionEvent(GLRetroView.MOTION_SOURCE_ANALOG_RIGHT, 0, 0, 0);', away)

    def test_the_memory_stays_where_it_was(self):
        """The library has Android's shared memory (a weak name in Flycast: only the link brings it); without it, a game that loads does not move what the recompiler keeps the address of"""
        text = read(LIB / 'patches/flycast-3decker.patch')
        part = {x.split(' b/')[1].split('\n')[0]: x for x in text.split('diff --git ')[1:]}
        cmake = part['CMakeLists.txt']
        self.assertIn('+\t\tif(ANDROID)\n+\t\t\ttarget_link_libraries(${PROJECT_NAME} PRIVATE android)', cmake)
        mem = [l[1:] for l in part['core/hw/mem/addrspace.cpp'].split('\n') if l[:1] in ('+', ' ') and not l.startswith('+++')]
        term, rest = '\n'.join(mem).split('void initMappings()')
        init, release = rest.split('virtmem::destroy', 1) if 'virtmem::destroy' in rest else rest.split('unprotectVram(0, VRAM_SIZE);', 1)
        self.assertNotIn('p_sh4rcb', term)   # freed only by release()
        self.assertLess(init.index('if (p_sh4rcb == nullptr)'), init.index('p_sh4rcb = (Sh4RCB*)malloc_pages'))
        self.assertLess(init.index('if (memcmp(sizes, heapSizes, sizeof(sizes)) != 0)'), init.index('termMappings();'))
        self.assertLess(release.index('free_pages(p_sh4rcb);'), release.index('p_sh4rcb = nullptr;'))

    def test_the_screen_is_drawn_without_a_buffer_of_the_core(self):
        """LibretroDroid draws from plain memory: a vertex buffer the core leaves bound makes every game black"""
        gl = patch()['core/deps/libretro-common/glsm/glsm.c']
        self.assertRegex(read(LIB / 'patches/flycast-3decker.patch'), r'b/core/deps/libretro-common/glsm/glsm\.c\n@@ .*static void glsm_state_unbind\(void\)')
        for name in ('GL_ARRAY_BUFFER', 'GL_ELEMENT_ARRAY_BUFFER'):
            self.assertIn(f'glBindBuffer({name}, 0);', gl)

    def test_a_direct_picture_keeps_its_place(self):
        """A picture written to video memory has the console's size: its shift is not the chosen resolution's"""
        gl = patch()['core/rend/gles/gldraw.cpp']
        for axis in 'XY':
            self.assertIn(f'gl.ofbo.shift{axis} /= config::RenderResolution / 480.f;', gl)

    def test_the_patch(self):
        p = patch()
        self.assertIn('audio_taken.wait(', p['shell/libretro/audiostream.cpp'])
        self.assertIn('std::fflush(file)', p['core/hw/maple/maple_devs.cpp'])   # the process ends without closing the memory card
        self.assertIn('.damaged', p['core/hw/maple/maple_devs.cpp'])
        self.assertIn('is_writeable = false', p['shell/libretro/storage.cpp'])
        self.assertIn('if (!gdi)', p['core/imgread/gdi.cpp'])
        self.assertIn('if (!cuesheet)', p['core/imgread/cue.cpp'])
        self.assertNotRegex(p['core/imgread/chd.cpp'], r'%s')
        self.assertIn('return false;', p['core/network/netservice.cpp'])
        self.assertIn('naomi_no_roms.cpp', p['core/hw/naomi/CMakeLists.txt'])

    def test_two_discs_gdi_keep_their_own_states(self):   # by the folder's name, while the disc still opens by its real one
        self.assertIn('dc ? DcDisc.fileName(fileName, path) : fileName);', screen())
        lst = read(NX / 'OtherGames.java')
        dc = lst[lst.index('} else if (DC.equals(console)) {'):]
        self.assertIn('g.file = name;', dc[:dc.index('if (N64K.equals(console))')])

    def test_every_list_has_it(self):
        for f, words in (('OtherGames.java', ('case DC:', 'Dc.folders(c)', 'PSP, DC})')), ('AllGamesActivity.java', ('PICK_DC', 'case OtherGames.DC: return Dc.present()', 'Dc.foldersSheet')),
                         ('ConsolesSheet.java', ('ConsoleIntro.DC', 'dcCount')), ('ConsoleIntro.java', ('keys.add(DC)', 'dcText(es)')), ('MainActivity.java', ('ConsoleIntro.DC',)),
                         ('EmuReportActivity.java', ('OtherGames.DC',)), ('UpdateSavesUi.java', ('Dc.dir(c)',)), ('ShortcutLaunch.java', ('Dc.present()',)), ('ShortcutKeys.java', ('case DC:',)),
                         ('ConsoleShortcuts.java', ('R.drawable.ic_dc',)), ('HomeFront.java', ('R.drawable.ic_dc',)), ('OwnConsoles.java', ('Dc.FOLDERS',)), ('GameArt.java', ('Sega_-_Dreamcast',)),
                         ('Feedback.java', ('|gdi|cdi|',))):
            for w in words:
                self.assertIn(w, read(NX / f), f)
        for x in ('backup_rules.xml', 'data_extraction_rules.xml'):
            self.assertIn('"dc/system"', read(SRC / 'main/res/xml' / x), x)
        self.assertRegex(read(NX / 'Dc.java'), r'EXT = \{"\.gdi", "\.cue", "\.chd", "\.cdi", "\.m3u"\}')

    def test_covers_are_told(self):
        """Its covers are asked for by the game's name: PRIVACY.md says so, in both languages"""
        s = read(REPO / 'PRIVACY.md')
        self.assertIn('PlayStation, Dreamcast y las consolas', s)
        self.assertIn('PlayStation, Dreamcast and the small', s)

    def test_licences(self):
        about, notice = read(SRC / 'main/java/dev/peanuts/ui/AboutData.java'), read(REPO / 'android/NOTICE.md')
        for f in ('flycast-GPL-2.0.txt', 'dc-libraries.txt'):
            self.assertIn(f, about)
            self.assertIn(f, notice)
            self.assertGreater((SRC / 'main/assets/licenses' / f).stat().st_size, 4000, f)
        self.assertIn('Copyright 1989 by Sony Corp.', read(SRC / 'main/assets/licenses/dc-libraries.txt'))   # one of the letters' three fonts asks for it

    def test_texts(self):
        """Every text of the console in every language"""
        words = set(re.findall(r'Lang\.any\((?:this|a|c), "((?:[^"\\]|\\.)*)"', read(NX / 'Dc.java')))
        words |= {'Dreamcast', 'Dreamcast games', 'The Dreamcast emulator stopped (error {}).'}
        words |= set(re.findall(r'return "((?:[^"\\]|\\.)* .*?)";', read(NX / 'DcDisc.java')))
        words |= set(re.findall(r'"(Dreamcast games \([^"]*)"', read(NX / 'AllGamesActivity.java')))
        words |= set(re.findall(r'"(This disc also needs [^"]*\.gdi[^"]*)"', screen()))
        words |= set(re.findall(r'"((?:Dreamcast games, by|Libraries in Flycast|libcdio \(in Flycast|What the disc format|libchdr, vixl)[^"]*)"', read(SRC / 'main/java/dev/peanuts/ui/AboutData.java')))
        self.assertEqual(len(words), 14, sorted(words))
        intro = read(NX / 'ConsoleIntro.java')
        intro = intro[intro.index('static String dcText'):]
        intro = ''.join(re.findall(r'"((?:[^"\\]|\\.)*)"', intro[intro.index(' : "'):intro.index('";\n    }') + 1]))
        for lang in LANGS:
            keys = {l.split('\t')[0] for l in read(SRC / 'main/assets/3decker-nx/i18n' / (lang + '.tsv')).split('\n') if '\t' in l}
            self.assertEqual(sorted((words if lang == 'es' else words | {intro}) - keys), [], lang)   # the page has its own Spanish


if __name__ == '__main__':
    unittest.main()
