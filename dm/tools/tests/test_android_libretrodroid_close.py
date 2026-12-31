"""LibretroDroid's 7e3f6a728 (android/gbalib/patches/libretrodroid-vfs-close.patch): the descriptor of a disc opened by documents is closed once. Both LibretroDroid
builds apply it. NX_LRD_SRC (a pinned checkout with the two earlier patches applied) makes it a dry run of git apply too."""
import os
import re
import subprocess
import unittest
from pathlib import Path

ANDROID = Path(__file__).resolve().parents[3] / 'android'
LRD = ANDROID / 'gbalib/patches/libretrodroid-vfs-close.patch'


def read(p):
    return p.read_bytes().decode('utf-8').replace('\r\n', '\n')


def files(patch):
    """name -> the patch's text for that file"""
    return {part.split('\n', 1)[0].split(' b/')[-1]: part for part in re.split(r'^diff --git ', read(patch), flags=re.M)[1:]}


def lines(text, sign):
    return [l[1:].strip() for l in text.split('\n') if l.startswith(sign) and not l.startswith(sign * 3)]


class LibretroDroid(unittest.TestCase):
    def test_one_line(self):
        part = files(LRD)['libretrodroid/src/main/cpp/vfs/vfs.cpp']
        self.assertEqual(lines(part, '-'), ['stream->fd = duplicateFD;'])
        self.assertEqual(lines(part, '+'), ['stream->fd = 0;'])

    def test_both_builds_apply_it(self):
        for script in ('gbalib/build_gba.ps1', 'n64lib/build_n64.ps1'):
            s = read(ANDROID / script)
            self.assertIn('libretrodroid-vfs-close.patch', s, script)
            self.assertIn('apply --whitespace=nowarn $vfs', s, script)
            self.assertIn('(Get-FileHash $vfs -Algorithm SHA256).Hash', s, script)   # an older checkout is patched again


class Pinned(unittest.TestCase):
    def test_applies(self):
        src = os.environ.get('NX_LRD_SRC')
        if not src:
            self.skipTest('NX_LRD_SRC not set')
        r = subprocess.run(['git', '-C', src, 'apply', '--check', str(LRD)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == '__main__':
    unittest.main()
