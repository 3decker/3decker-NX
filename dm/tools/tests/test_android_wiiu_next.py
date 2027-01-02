"""The Wii U work of 2.1.9: the fix of android/wiiulib/fixes-219 (today's Cemu 0.5), the source step to a newer Cemu (android/wiiulib/next) and the copy of the saves before that one first
starts (WiiUCopy.java, with WiiUCopyJvmTest). NX_CEMU_NEXT, a folder made by next/make_tree.py, checks the patched source too."""
import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))   # python -I (release.ps1) leaves the script folder out
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
WIIU, APP = REPO / 'android/wiiulib', REPO / 'android/app/src'
NEXT = sorted((WIIU / 'next').glob('*.patch'))
JAVA = 'java/dev/nxnative/android/'
TREE = os.environ.get('NX_CEMU_NEXT')


def read(p): return p.read_text(encoding='utf-8')
def name(p): return p.stem.split('-', 1)[1]
def added(p): return [l[1:] for l in read(p).split('\n') if l.startswith('+') and not l.startswith('+++')]


class Patches(unittest.TestCase):
    def test_every_fix_of_217_is_kept(self):
        """The ten fixes of today's engine, loader-names (custom drivers on Android 11) among them, have their own in next/, in the same order"""
        before = [name(p) for p in sorted((WIIU / 'fixes-217').glob('*.patch'))]
        self.assertEqual(len(before), 10)
        self.assertEqual([name(p) for p in NEXT if '11' <= p.stem[:2] <= '20'], before)
        a, b = ([l for l in added(d) if l.strip()] for d in (WIIU / 'fixes-217/10-loader-names.patch', WIIU / 'next/20-loader-names.patch'))
        self.assertEqual(a, b)

    def test_the_rectangle_is_the_same_in_both(self):
        a, b = WIIU / 'fixes-219/11-rect-block.patch', WIIU / 'next/31-rect-block.patch'
        self.assertEqual(added(a), added(b))
        code = [l.strip() for l in added(a) if 'append' in l]
        self.assertEqual(len(code), 2)
        for l, block in zip(code, ('in gl_PerVertex', 'out gl_PerVertex')): self.assertRegex(l, re.escape(block) + r'.*vec4 gl_Position;.*\}')
        self.assertFalse([l for l in read(a).split('\n') if l.startswith('-') and not l.startswith('---')])

    def test_each_says_where_it_is_from(self):
        notice = read(REPO / 'NOTICE')
        for p in NEXT + sorted((WIIU / 'fixes-219').glob('*.patch')):
            head = read(p).split('\ndiff --git')[0]
            self.assertIn('MPL-2.0', head, p.name)
            m = re.search(r'From https://github\.com/\S+ commit ([0-9a-f]{40})', head)
            if m: self.assertIn(m[1][:8], notice, p.name)
            for l in added(p): self.assertNotRegex(l, r'[A-Za-z]:[\\/]Users|/home/', p.name)

    def test_the_source_that_was_made(self):
        if not TREE: self.skipTest('NX_CEMU_NEXT')
        t = Path(TREE)
        self.assertEqual(read(t / 'src/android/app/src/main/assets/wiiu-engine.txt').strip(), 'cemu-f1e764ea')
        self.assertIn('out gl_PerVertex', read(t / 'src/Cafe/HW/Latte/Renderer/Vulkan/VulkanPipelineCompiler.cpp'))


class Copy(unittest.TestCase):
    def test_today_s_engine_has_no_name(self):
        """The copy starts only with an engine that has the asset: neither the patches of 0.5 nor the app bring it"""
        for p in [*WIIU.glob('*.patch'), *(WIIU / 'fixes-217').glob('*'), *(WIIU / 'fixes-219').glob('*'), *(WIIU / 'trials').glob('*')]: self.assertNotIn('wiiu-engine.txt', read(p), p.name)
        self.assertFalse([*APP.rglob('wiiu-engine.txt'), *(WIIU / 'assets').rglob('wiiu-engine.txt')])
        self.assertIn('+cemu-f1e764ea\n', read(WIIU / 'next/06-engine-name.patch'))

    def test_before_cemu(self):
        """In both of Cemu's processes, when the process begins: Cemu starts later, in a provider"""
        app, w = read(APP / 'main' / JAVA / 'NxApp.java'), read(APP / 'main' / JAVA / 'WiiU.java')
        attach = app[app.index('void attachBaseContext'):app.index('\n    }', app.index('void attachBaseContext'))]
        self.assertLess(attach.index('super.attachBaseContext'), attach.index('WiiU.copyFirst(this)'))
        self.assertLess(attach.index('WiiU.copyFirst(this)'), attach.index('WiiU.keepLog(this)'))
        body = w[w.index('static void copyFirst'):]
        for p in (':wiiu"', ':wiiu_emu"'): self.assertIn(p, body)

    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
    def test_jvm(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 'files').mkdir()
            javarun.run(['javac', '-Xlint:all', '-Werror', '-d', d, str(APP / 'main' / JAVA / 'WiiUCopy.java'), str(APP / 'jvmtest' / JAVA / 'WiiUCopyJvmTest.java')], check=True, capture_output=True, text=True)
            r = javarun.run(['java', '-cp', d, 'dev.nxnative.android.WiiUCopyJvmTest', str(Path(d) / 'files')], capture_output=True, text=True)
            self.assertEqual(r.stdout.strip(), 'ok', r.stderr)


if __name__ == '__main__':
    unittest.main()
