"""dm/peanuts/reuse/steady_shaders.py (report 1084): the phone's shaders step with one copy of each text of the reflections, and its library sent to storage as it
is written. Both must leave every byte as it was."""
import json, os, re, sys, tempfile, tracemalloc, unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / 'dm/peanuts/reuse'))
import steady_shaders as ss   # noqa: E402

BUILD = (REPO / 'dm/gfx/tools/vk_android_build.py').read_text(encoding='utf-8')


def head(i):
    b = [{'kind': 'ubo', 'set': 0, 'binding': n, 'name': f'fp_c{n}', 'flags': n, 'size': 65536, 'skind': None} for n in range(12)]
    return json.dumps({'vk': 'a' * 12, 'key': f'{i:016x}', 'refl': {'stage': 'fs', 'c1': '', 'flags': i, 'precise': True, 'scale': 1.0, 'one': 1, 'bindings': b}, 'modules': [[0, 1, 2, 3]]},
                      separators=(',', ':')).encode()


class Steady(unittest.TestCase):
    def test_reflections_equal_and_smaller(self):
        heads = [head(i) for i in range(2000)]
        def size(load):
            tracemalloc.start(); r = [load(h) for h in heads]; n = tracemalloc.get_traced_memory()[0]; tracemalloc.stop()
            return n, r
        plain, a = size(json.loads); shared, b = size(ss.sharing_loads(json.loads))
        self.assertEqual([json.dumps(x) for x in a], [json.dumps(x) for x in b])   # order and types too (True, 1 and 1.0 are equal to Python)
        self.assertLess(shared, plain * 0.75)
        a[0]['refl']['bindings'][0]['kind_num'] = 5; b[0]['refl']['bindings'][0]['kind_num'] = 5   # no dict is shared: the tool writes into them
        self.assertNotIn('kind_num', b[1]['refl']['bindings'][0])

    def test_other_json_is_left_alone(self):
        real = mock.Mock(side_effect=json.loads); loads = ss.sharing_loads(real)
        self.assertEqual(loads('{"vk": 1}'), {'vk': 1})
        self.assertEqual(loads('[1.5]', parse_float=str), ['1.5'])
        with self.assertRaises(ValueError): loads(b'{"vk":')   # a cut head: the tool counts on the ValueError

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
        before = builtins.open, json.loads
        with tempfile.TemporaryDirectory() as d:
            t = Path(d) / 'tool.py'
            t.write_text(f"import json, sys\nf = open({os.path.join(d, ss.LIBRARY)!r}, 'wb')\nprint(type(f).__name__); f.close()\nsys.exit(3)\n", encoding='utf-8')
            with self.assertRaises(SystemExit) as e: ss.run(t)
        self.assertEqual(e.exception.code, 3)
        self.assertEqual(before, (builtins.open, json.loads))

    def test_the_tool_still_does_what_this_counts_on(self):
        self.assertIn("path = os.path.join(out, VK['LIB_FILE']); tmp = path + '.tmp'\n    with open(tmp, 'wb') as f:", BUILD)
        abi = (REPO / 'dm/gfx/nvn/dmsh_abi_vk.h').read_text(encoding='utf-8')
        self.assertIn(ss.LIBRARY[:-4], BUILD + abi)
        self.assertRegex(BUILD, r"h = \{'vk': TOOLS,")
        self.assertIn('h = json.loads(f.read(n))', BUILD)
        self.assertNotRegex(BUILD, r'from json import')
        svc = (REPO / 'android/app/src/ondevice/java/dev/nxnative/android/PackService.java').read_text(encoding='utf-8')
        self.assertIn('"dm/peanuts/reuse/steady_shaders.py"', svc)


if __name__ == '__main__': unittest.main()
