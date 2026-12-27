"""dm/peanuts/reuse/steady_shaders.py (report 1084): the phone's shaders step sends its library, and the library's copies, to storage as they are
written. Every byte must be as it was."""
import os, shutil, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / 'dm/peanuts/reuse'))
import steady_shaders as ss   # noqa: E402

BUILD = (REPO / 'dm/gfx/tools/vk_android_build.py').read_text(encoding='utf-8')


class Steady(unittest.TestCase):
    def test_a_copy_of_the_library_is_synced_to_its_last_byte(self):
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, 'dmsh_vk.lib'); dst = os.path.join(d, 'dmsh_vk.tmp'); data = os.urandom((20 << 20) + 7); Path(src).write_bytes(data)
            real = mock.Mock(side_effect=shutil.copyfile); copy = ss.steady_copyfile(real)
            made = []
            class Noted(ss.SteadyWriter):
                def __init__(self, path): super().__init__(path, 8 << 20); made.append(self)
            with mock.patch.object(ss, 'SteadyWriter', Noted), mock.patch.object(ss.gc, 'collect') as gc: self.assertEqual(copy(src, dst), dst)
            self.assertEqual(Path(dst).read_bytes(), data)
            self.assertEqual((made[0].synced, made[0].waiting), (3, 0))   # two whole steps and the rest
            gc.assert_called_once_with(); real.assert_not_called()
            copy(src, dst, follow_symlinks=True); other = os.path.join(d, 'x'); copy(dst, other)   # another way of calling it, another file: Python's own
            self.assertEqual(real.call_count, 2); self.assertEqual(Path(other).read_bytes(), data)

    def test_a_full_storage_still_stops_the_copy(self):
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, 'dmsh_vk.lib'); Path(src).write_bytes(b'a' * 100)
            with mock.patch.object(ss.SteadyWriter, 'write', side_effect=OSError(28, 'No space left on device')), self.assertRaises(OSError) as e:
                ss.steady_copyfile(shutil.copyfile)(src, os.path.join(d, 't'))
            self.assertEqual(e.exception.errno, 28)

    def test_library_same_bytes_and_synced_on_the_way(self):
        with tempfile.TemporaryDirectory() as d:
            pieces = [os.urandom(n) for n in (0, 1, 70_000, 3 << 20, 5, 2 << 20, 9 << 20)] * 3
            p = os.path.join(d, ss.LIBRARY); q = os.path.join(d, 'plain')
            opened = ss.steady_open(open)
            with mock.patch.object(ss, 'STEP', 4 << 20), mock.patch.object(ss.SteadyWriter.__init__, '__defaults__', (4 << 20,)):
                with opened(p, 'wb') as f, open(q, 'wb') as g:
                    for b in pieces: self.assertEqual(f.write(b), len(b)); g.write(b); self.assertEqual(f.tell(), g.tell()); self.assertLess(f.waiting, 4 << 20)
                    f.flush(); os.fsync(f.fileno()); n = f.synced
            self.assertEqual(Path(p).read_bytes(), Path(q).read_bytes())
            self.assertGreaterEqual(n, 6)
            for name, mode in ((ss.LIBRARY, 'rb'), ('dmsh_vk.lib', 'rb+'), ('x', 'wb')):
                (Path(d) / name).touch()
                with opened(os.path.join(d, name), mode) as f: self.assertNotIsInstance(f, ss.SteadyWriter)

    def test_a_sync_that_fails_stops_nothing(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(ss.os, 'fdatasync', side_effect=OSError(22, 'x'), create=True):
            p = os.path.join(d, 'f')
            with ss.SteadyWriter(p, 10) as f: f.write(b'a' * 100)
            self.assertEqual(os.path.getsize(p), 100)

    def test_run_puts_everything_back(self):
        import builtins
        before = builtins.open, shutil.copyfile
        with tempfile.TemporaryDirectory() as d:
            t = Path(d) / 'tool.py'
            t.write_text(f"import sys\nf = open({os.path.join(d, ss.LIBRARY)!r}, 'wb')\nprint(type(f).__name__); f.close()\nsys.exit(3)\n", encoding='utf-8')
            with self.assertRaises(SystemExit) as e: ss.run(t)
        self.assertEqual(e.exception.code, 3)
        self.assertEqual(before, (builtins.open, shutil.copyfile))

    def test_the_tool_still_does_what_this_counts_on(self):
        self.assertIn("path = os.path.join(out, VK['LIB_FILE']); tmp = path + '.tmp'\n    with open(tmp, 'wb') as f:", BUILD)
        abi = (REPO / 'dm/gfx/nvn/dmsh_abi_vk.h').read_text(encoding='utf-8')
        self.assertIn(ss.LIBRARY[:-4], BUILD + abi)
        reuse = (REPO / 'dm/peanuts/reuse/shader_reuse.py').read_text(encoding='utf-8')
        self.assertIn("else: shutil.copyfile(src, tmp); os.replace(tmp, dst)", reuse)   # keep_library
        self.assertIn("shutil.copyfile(new_dir / 'dmsh_vk.lib', tmp)", reuse)   # the full check's
        self.assertNotRegex(reuse, r'from shutil import')
        svc = (REPO / 'android/app/src/ondevice/java/dev/nxnative/android/PackService.java').read_text(encoding='utf-8')
        self.assertIn('"dm/peanuts/reuse/steady_shaders.py"', svc)


if __name__ == '__main__': unittest.main()
