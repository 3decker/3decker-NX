"""The phone Python's _zstd, _lzma and _sha2 built again, optimized (android/ondevice/build_pymods.sh, which build.sh runs): the recipe keeps CPython's library
versions, and the built modules give byte for byte the output of the ones python.org ships.

The second half needs both sets of modules and runs them with t_pymods.c on an arm64 machine or under qemu-aarch64 (also WSL's), with the NDK's clang:
  NX_PYMODS_OLD  lib-dynload of python.org's build (a stage not rebuilt)       NX_PYMODS_NEW  lib-dynload after build_pymods.sh"""
import hashlib
import os
import platform
import random
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ONDEVICE = ROOT / 'android/ondevice'
SO = '.cpython-314-aarch64-linux-android.so'


class Recipe(unittest.TestCase):
    def test_the_build_makes_the_three_modules_again_with_cpythons_library_versions(self):
        build = (ONDEVICE / 'build.sh').read_text(encoding='utf-8')
        self.assertIn('build_pymods.sh', build)
        s = (ONDEVICE / 'build_pymods.sh').read_text(encoding='utf-8')
        self.assertIn('zstd-1.5.7.tar.gz eb33e51f49a15e023950cd7825ca74a4a2b43db8354825ac24fc1b7ee09e6fa3', s)
        self.assertIn('xz-5.4.6.tar.bz2 913851b274e8e1d31781ec949f1c23e8dbcf0ecf6e73a2436dc21769dd3e6f49', s)
        self.assertIn('-O3', s)
        self.assertIn(f'PYV={next(l for l in build.splitlines() if l.startswith("PYV="))[4:]}\n', s)


def clang():
    ndk = os.environ.get('ANDROID_NDK_HOME')
    if not ndk:
        sdk = Path(os.environ.get('LOCALAPPDATA', '')) / 'Android/Sdk/ndk'
        ndk = next(iter(sorted(sdk.glob('*'), reverse=True)), None) if sdk.is_dir() else None
    if not ndk: return None
    found = [p for p in Path(ndk).glob('toolchains/llvm/prebuilt/*/bin/clang*') if p.name in ('clang', 'clang.exe')]
    return str(found[0]) if found else None


def runner():
    """How an arm64 static program runs here: its argv prefix and how it names a path"""
    if platform.machine().lower() in ('aarch64', 'arm64') and os.name == 'posix': return [], str
    if shutil.which('qemu-aarch64'): return ['qemu-aarch64'], str
    if os.name == 'nt' and shutil.which('wsl.exe') and subprocess.run(['wsl.exe', '--', 'which', 'qemu-aarch64'], capture_output=True).returncode == 0:
        return ['wsl.exe', '--', 'qemu-aarch64'], lambda p: f'/mnt/{Path(p).drive[0].lower()}{Path(p).as_posix()[2:]}'
    return None, None


class SameBytes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old, cls.new = (os.environ.get(v) for v in ('NX_PYMODS_OLD', 'NX_PYMODS_NEW'))
        cc = clang(); cls.run_prefix, name = runner()
        if not (cls.old and cls.new and cc and cls.run_prefix is not None): raise unittest.SkipTest('needs NX_PYMODS_OLD, NX_PYMODS_NEW, the NDK and qemu-aarch64')
        cls.name = staticmethod(name)
        cls.tmp = tempfile.TemporaryDirectory(); cls.addClassCleanup(cls.tmp.cleanup)
        cls.d = Path(cls.tmp.name); cls.exe = cls.d / 't_pymods'
        subprocess.run([cc, '--target=aarch64-linux-android33', '-D_GNU_SOURCE', '-static', '-O1', '-Wall', '-Werror', '-o', str(cls.exe),
                        str(Path(__file__).with_name('t_pymods.c'))], check=True)
        r = random.Random(7)
        words = [bytes(r.randrange(256) for _ in range(r.randrange(2, 24))) for _ in range(400)]
        text = b''.join(r.choice(words) for _ in range(120_000))
        cls.inputs = {'empty': b'', 'short': b'3decker' * 3, 'mixed': text[:700_000] + r.randbytes(200_000) + bytes(300_000) + text[:500_000]}

    def call(self, mode, side, module, data, level=0):
        src, dst = self.d / 'in', self.d / 'out'; src.write_bytes(data); dst.unlink(missing_ok=True)
        so = Path(self.new if side == 'new' else self.old).resolve() / (module + SO)
        p = subprocess.run([*self.run_prefix, self.name(self.exe), mode, self.name(so), self.name(src), str(level), self.name(dst)], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, (mode, side, p.stderr))
        return dst.read_bytes()

    def test_zstd_gives_the_same_bytes_at_levels_3_and_19(self):
        for label, data in self.inputs.items():
            for level in (3, 19):
                for mode in ('zstd', 'zstd-chunks'):
                    with self.subTest(input=label, level=level, mode=mode):
                        old = self.call(mode, 'old', '_zstd', data, level)
                        self.assertTrue(old)
                        self.assertEqual(hashlib.sha256(self.call(mode, 'new', '_zstd', data, level)).hexdigest(), hashlib.sha256(old).hexdigest())
                        self.assertEqual(self.call('unzstd', 'new', '_zstd', old), data)

    def test_xz_gives_the_same_bytes(self):
        for label, data in self.inputs.items():
            with self.subTest(input=label):
                old = self.call('xz', 'old', '_lzma', data, 6)
                self.assertEqual(self.call('xz', 'new', '_lzma', data, 6), old)
                self.assertEqual(self.call('unxz', 'new', '_lzma', old), data)

    def test_sha256_with_and_without_the_cpus_instructions(self):
        for n in (0, 1, 55, 56, 63, 64, 65, 127, 128, 4097, 70_000):
            data = self.inputs['mixed'][:n]
            with self.subTest(n=n):
                want = hashlib.sha256(data).digest()
                self.assertEqual(self.call('sha256', 'new', '_sha2', data), want)
                self.assertEqual(self.call('sha256-plain', 'new', '_sha2', data), want)


if __name__ == '__main__': unittest.main()
