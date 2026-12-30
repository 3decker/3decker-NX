"""A Switch 2 game's update and DLC as .nup files of their own beside its .nup (3DECKER-NX), also when the update's record has the update's own title ID, as the
app's importer writes it: the launcher (Nup.companions, DumpLayout, PackFind, Pack) and the packer
(scripts/pack_dump.py) join them by title ID and version, whatever the files are called; a game that is prepared stays as it is until it is prepared again, and no
file of the player's is written. Made-up files, no game data. The Java part is skipped without a JDK."""
import hashlib
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]   # s2/
sys.path.insert(0, str(REPO / 'scripts'))
sys.path.insert(0, str(REPO / 'dm/tools'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import javarun  # noqa: E402  (UTF-8 javac/java and a timeout on every OS)
import nup  # noqa: E402
import pack_dump  # noqa: E402

TID = 0x0400AAAA00002000
OTHER = 0x0400BBBB00002000
DLC = TID + 0x1001
V1, V2, V3 = 65536, 131072, 196608   # V1 is a build the profile lists; V2 has the base's code with other game files; V3 is of no listed build
APP = REPO / 'android/app/src'
CLASSES = ('Nup', 'Lz4b', 'Nsp', 'Zstd', 'Pack', 'DumpLayout', 'BuildCheck', 'RomfsCheck', 'Profile', 'ShaderLibs', 'PickedPath', 'CopyPlan', 'PackFind', 'NspCrypto', 'Nacp', 'Words')
BUILD = {0: 1, V1: 2, V2: 1, V3: 9}


def nso(k): return b'NSO0' + bytes(60) + bytes([k]) * 32


def npdm(tid):
    d = bytearray(0x100)
    d[:4] = b'META'
    struct.pack_into('<II', d, 0x70, 0x80, 0x20)
    d[0x80:0x84] = b'ACI0'
    struct.pack_into('<Q', d, 0x90, tid)
    return bytes(d)


def put(folder, files):
    for name, data in files.items():
        p = folder / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)


def version(tid, v): return {'exefs/main': nso(BUILD[v]), 'exefs/main.npdm': npdm(tid), 'romfs/data.txt': f'version {v}'.encode()}


def own_id(path):
    """The update's record with the update's own title ID (0x800 more), as the app's importer writes it; the table of contents signed again"""
    b = bytearray(path.read_bytes())
    toc, size = struct.unpack_from('<QQ', b, 8)
    for i in range(struct.unpack_from('<I', b, 0x48)[0]):
        at = toc + 0x30 + 0x40 * i
        if b[at + 0x18] == nup.UPDATE: struct.pack_into('<Q', b, at, struct.unpack_from('<Q', b, at)[0] | 0x800)
    b[0x18:0x38] = hashlib.sha256(b[toc:toc + size]).digest()
    path.write_bytes(bytes(b))


def fixture(root):
    """root/games: the game's .nup with only its base, its updates and its DLC each a .nup of its own with names that say nothing, and what is not of it"""
    d = root / 'games'
    d.mkdir()
    def pack(name, files):
        src = root / ('src-' + name)
        put(src, files)
        subprocess.run([sys.executable, str(REPO / 'dm/tools/nup_pack.py'), str(src), str(d / (name + '.nup')), '--raw'], check=True, capture_output=True, text=True)
    def of(folder, files): return {f'{folder}/{k}': v for k, v in files.items()}
    pack('game', of('base', version(TID, 0)))
    pack('one', of(f'updates/{V1}', version(TID, V1)))
    pack('two', of(f'updates/{V2}', version(TID, V2)))
    pack('extra', of(f'dlc/{DLC:016X}/0', {'romfs/dlc.txt': b'dlc'}))
    pack('another update', of(f'updates/{V3}', version(OTHER, V3)))   # of another game
    pack('another dlc', of(f'dlc/{OTHER + 0x1001:016X}/0', {'romfs/dlc.txt': b'other'}))
    pack('whole', {**of('base', version(OTHER, 0)), **of(f'updates/{V1}', version(OTHER, V1))})   # a game of its own
    own_id(d / 'one.nup')
    cut = (d / 'two.nup').read_bytes()
    (d / 'copying.nup').write_bytes(cut[:len(cut) - 64])   # a copy that is not finished
    return d


class Packer(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = fixture(Path(t.name))

    def test_scan_joins_by_content(self):
        before = {p.name: p.read_bytes() for p in self.d.iterdir()}
        app, vers, dlc = pack_dump.scan(self.d / 'game.nup')
        self.assertEqual(app, TID)
        self.assertEqual(sorted(vers), [V1, V2])
        self.assertEqual((vers[V1] / 'romfs/data.txt').read_bytes(), b'version 65536')
        self.assertIn('one.nup:update/65536', str(vers[V1]).replace('\\', '/'))
        self.assertEqual({k: (v / 'dlc.txt').read_bytes() for k, v in dlc.items()}, {DLC: b'dlc'})
        self.assertEqual({p.name: p.read_bytes() for p in self.d.iterdir()}, before)

    def test_own_packages_come_first(self):
        app, vers, dlc = pack_dump.scan(self.d / 'whole.nup')
        self.assertEqual(app, OTHER)
        self.assertEqual(sorted(vers), [V1, V3])
        self.assertIn('whole.nup:', str(vers[V1]))

    def test_an_update_alone_takes_no_other(self):   # without a base package each update .nup is a game of its own
        app, vers, dlc = pack_dump.scan(self.d / 'one.nup')
        self.assertEqual((app, sorted(vers), sorted(dlc)), (TID, [V1], [DLC]))


class Said(unittest.TestCase):
    def test_without_all_files_access(self):   # a picked .nup is used where it is, and what lies beside it cannot be seen: said, with the way to allow it
        main = (APP / 'main/java/dev/nxnative/android/MainActivity.java').read_text(encoding='utf-8')
        self.assertIn('boolean more = ff != null && !Environment.isExternalStorageManager() && Nup.mayHaveMore(ff);', main)
        self.assertIn('else if (more) besideUnseen(ff, u);', main)
        said = main.split('private void besideUnseen(')[1].split('\n    }\n')[0]
        self.assertIn('accessFor = u; openAccessSettings();', said)   # back with the access on, the game is added by its path (onResume)
        self.assertIn('addAll(List.of(game), true)', said)


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Launcher(unittest.TestCase):
    STUB = '''package dev.nxnative.android;
public final class BuildConfig {
    public static final String NX_PROFILES = "%016X\\tFixture\\t0\\tunknown\\t0 main=%s;65536 main=%s";
    public static final String NX_FPS_PLANS = "";
    public static final String NX_DMSH_VK_CHAIN = "c0ffee000001", NX_DMSH_VK_ABI = "abc123abc123", NX_DMSH_VK_ABI_COMPAT = "", NX_DMSH_VK_ABI_SAME = "";
}
''' % (TID, '01' * 16, '02' * 16)

    def test_launcher(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            d = fixture(t)
            (t / 'BuildConfig.java').write_text(self.STUB, encoding='utf-8', newline='')
            src = APP / 'main/java/dev/nxnative/android'
            r = javarun.run(['javac', '-d', str(t / 'classes'), *(str(src / f'{c}.java') for c in CLASSES), str(APP / 'jvmtest/java/dev/nxnative/android/NupBesideJvmTest.java'), str(t / 'BuildConfig.java')],
                            capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            before = {p.name: p.read_bytes() for p in d.iterdir()}
            r = javarun.run(['java', '-cp', str(t / 'classes'), 'dev.nxnative.android.NupBesideJvmTest', str(d), str(t / 'packs')], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertTrue(r.stdout.startswith('ok '), r.stdout)
            self.assertEqual({p.name: p.read_bytes() for p in d.iterdir()}, before)


if __name__ == '__main__':
    unittest.main()
