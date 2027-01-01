"""tools/release/make_patches.py: the patches it makes give the new APK byte for byte in the app's own reader (Patch.java), with and without bsdiff4, and a release goes on whatever
cannot be made. Small pieces of two real APKs (android/app/src/jvmtest/resources/patch). Skipped without a JDK."""
import argparse
import contextlib
import io
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_patches as mp  # noqa: E402

FIX = mp.ROOT / 'android/app/src/jvmtest/resources/patch'
OLD, NEW = FIX / 'old.zip', FIX / 'new.zip'


def byte_diff(a, b):
    """bsdiff4.core.diff's answer for the same place in both files: enough for the steps it leads to"""
    import struct
    n = min(len(a), len(b))
    return struct.pack('<QQQ', n, len(b) - n, 1 << 63 | 7), bytes((y - x) & 255 for x, y in zip(a[:n], b[:n])), b[n:]


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Make(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix='makepatches_'); cls.dir = Path(cls.tmp.name)
        cls.tool = mp.compile_tool(cls.dir / 'tool')

    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()

    def test_rebuilt_byte_for_byte(self):
        for name, diff in (('without bsdiff4', None), ('with differences', byte_diff)):
            with self.subTest(name):
                out = self.dir / 'a.patch'
                self.assertIn('byte for byte', mp.make_file(OLD, NEW, out, diff, self.tool))
                self.assertLess(out.stat().st_size, NEW.stat().st_size * 0.5)
                self.assertFalse(Path(str(out) + '.part').exists())
        with mp.Mapped(OLD) as a, mp.Mapped(NEW) as b: self.assertEqual(mp.make(a, b), mp.make(a, b), 'the same bytes each time')

    def test_the_committed_one_is_still_read(self):
        self.assertIn('byte for byte', mp.check(self.tool, OLD, FIX / 'update.patch', mp.sha(NEW), NEW.stat().st_size))

    def test_a_wrong_one_is_not_kept(self):
        """A patch the app's reader does not turn into the APK never becomes a file"""
        out = self.dir / 'wrong.patch'
        with self.assertRaises(ValueError): mp.make_file(OLD, NEW, out, lambda a, b: (byte_diff(a, b)[0], bytes(min(len(a), len(b))), byte_diff(a, b)[2]), self.tool)
        self.assertEqual(list(self.dir.glob('wrong*')), [])

    def release(self, releases, flavors=mp.FLAVORS, **k):
        d = Path(tempfile.mkdtemp(dir=self.dir)); apks = []
        for f in flavors: apks.append(d / mp.apk_name(f, '2.1.8')); shutil.copyfile(NEW, apks[-1])
        a = argparse.Namespace(version='2.1.8', repo='x/y', cache=d / 'cache', out=d / 'out', last=k.pop('last', 1), bsdiff=None, apks=apks)
        with contextlib.redirect_stdout(io.StringIO()) as said: code = mp.release(a, releases)
        return code, (d / 'out/patches.txt').read_text().split(), said.getvalue(), a

    @staticmethod
    def listed(tag, flavors=mp.FLAVORS, digest=None, **k):
        h = mp.sha(OLD)
        return {'tag_name': tag, 'draft': False, 'assets': [{'name': mp.apk_name(f, tag.lstrip('v')), 'size': OLD.stat().st_size, 'digest': f'sha256:{digest or h}', 'browser_download_url': OLD.as_uri()}
                                                            for f in flavors], **k}

    def test_a_release(self):
        """One for each flavor, from the version before (not the own one, a driver's release or a draft), named as the app asks for them"""
        code, names, said, a = self.release([self.listed('v2.1.8'), self.listed('turnip-2026.12.28'), self.listed('v2.1.9', draft=True), self.listed('v2.1.6'), self.listed('v2.1.7')])
        h = mp.sha(OLD)[:16]
        self.assertEqual((code, names), (0, [f'update-2.1.7-to-2.1.8-{h}.patch', f'update-legacy-2.1.7-to-2.1.8-{h}.patch', f'update-mali-2.1.7-to-2.1.8-{h}.patch']), said)
        java = (mp.ROOT / 'android/app/src/main/java/dev/peanuts/update/SmallUpdate.java').read_text(encoding='utf-8')
        pattern = re.search(r'NAME = Pattern\.compile\("([^"]+)"\)', java).group(1).replace('\\\\', '\\')
        for n in names:
            self.assertRegex(n, f'^{pattern}$'); self.assertFalse(n.endswith('.apk'))
            self.assertIn('byte for byte', mp.check(self.tool, OLD, a.out / n, mp.sha(NEW), NEW.stat().st_size))
        for f in names: (a.out / f).write_bytes(b'x')   # a broken one of an earlier run is made again
        with contextlib.redirect_stdout(io.StringIO()): self.assertEqual(mp.release(a, [self.listed('v2.1.7')]), 0)
        self.assertEqual(len(self.release([self.listed('v2.1.7'), self.listed('v2.1.7.1')], last=2)[1]), 6)

    def test_what_cannot_be_made_is_left_out(self):
        code, names, said, _ = self.release([self.listed('v2.1.7', ('standard', 'mali'))])
        self.assertEqual((code, len(names)), (3, 2), said); self.assertIn('no such APK', said)
        code, names, said, a = self.release([self.listed('v2.1.7', digest='0' * 64)])
        self.assertEqual((code, names), (3, []), said); self.assertEqual(list(a.cache.iterdir()), [], 'a download that is another file is not kept')
        self.assertEqual(self.release([self.listed('v2.1.6')])[:2], (0, []), 'an app before 2.1.7 takes none')


class Script(unittest.TestCase):
    """release.ps1: a small update is never in a release's way"""
    def test_never_a_stop(self):
        s = (mp.ROOT / 'tools/release/release.ps1').read_text(encoding='utf-8-sig')
        made = s[s.index("Step 'Small updates'"):s.index('if (-not $Publish) {\n' if '\r' not in s else 'if (-not $Publish) {\r\n')]
        sent = s[s.index("Step 'Uploading the small updates'"):s.index('# ---- 6. The public pages')]
        for part in (made, sent):
            self.assertNotRegex(part, r'\b(Fail|Run|throw|exit)\b')
            self.assertIn("$ErrorActionPreference = 'Continue'", part); self.assertIn('catch', part)
        self.assertLess(s.index("Step 'Checking the APKs'"), s.index("Step 'Small updates'"))
        self.assertLess(s.index('is published (branch'), s.index("Step 'Uploading the small updates'"), 'the APKs are out first')


if __name__ == '__main__': unittest.main()
