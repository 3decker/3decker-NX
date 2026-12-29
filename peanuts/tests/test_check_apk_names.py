"""3decker-NX: tools/release/check_apk_names.py, the release check that an APK does not tell who built it, and neutral_paths.py, the cure for a built library.

The account here is a made-up one, given through the environment as the real one is."""
import io
import os
import struct
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
REL = REPO / 'tools/release'
sys.path.insert(0, str(REL))
import check_apk_names as can   # noqa: E402
import neutral_paths as neu   # noqa: E402

ME = {'USERNAME': 'Marlo', 'USERPROFILE': 'C:\\People\\marlo'}


def p(text):
    """home folders are written U~ and h~ here: check-publish.sh stops on a real-looking one"""
    return text.replace(b'U~', b'Users').replace(b'h~', b'home')


def zipped(files):
    b = io.BytesIO()
    with zipfile.ZipFile(b, 'w', zipfile.ZIP_DEFLATED) as z:
        for n, d in files.items():
            z.writestr(n, d)
    return b.getvalue()


class Names(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        env = mock.patch.dict(os.environ, ME, clear=True)
        env.start()
        self.addCleanup(env.stop)

    def file(self, name, data):
        path = Path(self.tmp.name) / name
        path.write_bytes(data)
        return str(path)

    def rc(self, files):
        return can.main([self.file('a.apk', zipped(files))])

    def test_a_clean_apk_passes(self):
        self.assertEqual(self.rc({'lib/arm64-v8a/a.so': b'\x7fELF\0/build/src/a.c\0', 'classes.dex': b'dev.threemarlo.nx 3marloNX marlon'}), 0)

    def test_a_planted_string_fails_wherever_it_is(self):
        so = b'\x7fELF' + bytes(64)
        for what, files in {
                'library, C path': {'lib/arm64-v8a/a.so': so + p(b'C:/U~/marlo/src/a.cpp\0')},
                'library, Rust path': {'lib/arm64-v8a/a.so': so + p(b'C:\\U~\\Marlo\\.cargo\\registry\0')},
                'escaped path': {'assets/a.json': p(b'"C:\\\\U~\\\\marlo\\\\x"')},
                'WSL path': {'assets/a.txt': p(b'/mnt/c/U~/marlo/x')},
                'the name alone': {'assets/a.txt': b'built by MARLO.'},
                'UTF-16': {'resources.arsc': b'\1\0' + 'by marlo'.encode('utf-16-le')},
                'zip in a zip': {'assets/pack.zip': zipped({'inner.zip': zipped({'x.py': p(b'# /h~/marlo/x')})})},
                'an entry name': {'assets/marlo/x.txt': b'x'},
                "somebody else's folder": {'lib/arm64-v8a/a.so': so + p(b'/h~/anna/src/a.c\0')},
                "somebody else's Mac": {'assets/a.txt': p(b'"/U~/anna/x"')}}.items():
            with self.subTest(what):
                self.assertEqual(self.rc(files), 1)

    def test_the_signature_block_is_read(self):
        data = zipped({'a.txt': b'x'})
        cut = struct.unpack('<I', data[-6:-2])[0]
        data = data[:cut] + b'CN=marlo ' + data[cut:-6] + struct.pack('<I', cut + 9) + data[-2:]
        self.assertEqual(can.main([self.file('s.apk', data)]), 1)

    def test_folders_of_nobody_pass(self):
        self.assertEqual(self.rc({'a': p(b'/h~/runner/work/x /U~/runner/x C:\\U~\\user\\AppData https://a.example/h~/anna C:\\U~\\%s\\x')}), 0)

    def test_without_an_account_it_does_not_pass(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(self.rc({'a': b'x'}), 1)

    def test_the_name_is_not_printed(self):
        err = io.StringIO()
        with mock.patch('sys.stderr', err):
            self.assertEqual(self.rc({'a.txt': p(b'C:/U~/marlo/x')}), 1)
        self.assertNotIn('marlo', err.getvalue().lower())

    def test_the_cure_changes_only_the_paths(self):
        so = p(b'\x7fELF\1\2C:/U~/marlo/src/a.c:%d\0\3C:\\U~\\marlo\\.cargo\\b.rs\0C:/U~/marlon/x\0')
        src = self.file('in.aar', zipped({'classes.jar': p(b'C:/U~/marlo'), 'jni/arm64-v8a/a.so': so, 'R.txt': b''}))
        out = str(Path(self.tmp.name) / 'out.aar')
        self.assertEqual(neu.main([src, out]), 0)
        with zipfile.ZipFile(out) as z:
            new = z.read('jni/arm64-v8a/a.so')
            self.assertEqual(z.read('classes.jar'), p(b'C:/U~/marlo'))   # only native libraries
            self.assertEqual(z.namelist(), ['classes.jar', 'jni/arm64-v8a/a.so', 'R.txt'])
        self.assertEqual(new, p(b'\x7fELF\1\2/build/machine/src/a.c:%d\0\3/build/machine\\.cargo\\b.rs\0C:/U~/marlon/x\0'))
        self.assertEqual(neu.main([src, out]), 1)   # never over a file that is there

    def test_the_release_runs_it_on_every_apk(self):
        ps1 = (REL / 'release.ps1').read_text(encoding='utf-8')
        loop = ps1[ps1.index('foreach ($fl in $Flavors) {\n  $f = Join-Path'):]
        self.assertIn('tools/release/check_apk_names.py', loop[:loop.index('$apks += $f')])
        self.assertIn("'peanuts/tests/test_check_apk_names.py'", ps1)

    def test_the_builds_use_neutral_paths(self):
        cm = (REPO / 's2/android/host/CMakeLists.txt').read_text(encoding='utf-8')
        self.assertIn('--remap-path-prefix=', cm)
        self.assertIn('-ffile-prefix-map=', (REPO / 'android/ndslib/build_nds.ps1').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
