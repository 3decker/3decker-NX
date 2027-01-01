"""PEANUTS(upstream-candidate): the pieces that put the rewriter and the shader build on every thread where there is no fork (Windows), without game files:
nso_code.count_undecodable against the word-by-word count it replaced, data_blocks with its pieces counted elsewhere, and split_pool.PipePool, whose
workers receive their pipes as handles on Windows. Each runs on any system."""
import os, random, struct, subprocess, sys, tempfile, unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'dm/tools')); sys.path.insert(0, str(REPO / 'dm/gfx/tools'))
import nso_code, rewrite_pool, split_pool
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM


def square(x): return x * x


class Undecodable(unittest.TestCase):
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

    def word_by_word(self, img, s, e):   # the count before: one capstone call a word
        return sum(1 for a in range(s, e, 4) if next(self.md.disasm_lite(bytes(img[a:a + 4]), a), None) is None)

    def test_same_count_as_word_by_word(self):
        rnd = random.Random(5)
        code = [0xD503201F, 0xAA0103E0, 0xD65F03C0, 0x91000421, 0xB9400020]   # nop, mov, ret, add, ldr
        for data_share in (0.0, 0.1, 0.5, 0.9, 1.0):
            words = [rnd.getrandbits(32) if rnd.random() < data_share else rnd.choice(code) for _ in range(40000)]   # > 64 KB: several runs of count_undecodable
            img = bytearray(struct.pack(f'<{len(words)}I', *words))
            for s, e in ((0, len(img)), (4, len(img) - 4), (0x1000, 0x1010), (8, 8)):
                self.assertEqual(nso_code.count_undecodable(img, s, e, self.md), self.word_by_word(img, s, e), (data_share, s, e))

    def test_pieces_counted_elsewhere(self):
        rnd = random.Random(9)
        words = [rnd.getrandbits(32) if 0x40000 <= i * 4 < 0x900000 else 0xD503201F for i in range(0xA00000 // 4)]   # data in the middle, longer than a 4 MB piece
        img = bytearray(struct.pack(f'<{len(words)}I', *words))
        seen, fde = [], nso_code.fde_ranges
        nso_code.fde_ranges = lambda img: []   # no unwind entries: the whole text is one gap
        self.addCleanup(setattr, nso_code, 'fde_ranges', fde)
        def mapper(pieces):
            seen.extend(pieces)
            return [nso_code.count_undecodable(img, s, e, self.md) for s, e in pieces]
        self.assertEqual(nso_code.data_blocks(img, len(img), self.md, mapper), nso_code.data_blocks(img, len(img), self.md))
        self.assertTrue(seen and all(e - s <= 0x400000 for s, e in seen))


class Pool(unittest.TestCase):
    def test_pipe_pool_answers_in_order(self):
        with split_pool.PipePool([sys.executable, '-I'], 3, __file__) as pool:
            self.assertEqual(list(pool.map(square, range(50))), [x * x for x in range(50)])

    @unittest.skipUnless(os.name == 'nt', 'Windows')
    def test_windows_takes_no_pass_fds(self):
        with self.assertRaises(ValueError): split_pool.PipePool([sys.executable, '-I'], 1, __file__, pass_fds=(0,))


class RewritePool(unittest.TestCase):
    """3DECKER-NX: rewrite_pool.py in real spawned workers. Since 2026-12-28 analyse_fn reads PATCHES, which holds functions for the profiles with frame step or stub rows (38 of them,
    Mortal Kombat 1 and Super Mario Odyssey too): every worker failed at its start, the pool started another for ever, and the preparation on Windows never ended"""
    SCRIPT = '''import os
def load(): return {n: {} for n in NAMES}
NAMES = ['JUMP_TABLES', 'FRAME_STEP']
PATCHES = load()
def analyse(n): return PATCHES['JUMP_TABLES'].get('id', {}).get(n)
def reads_step(n): return PATCHES['FRAME_STEP'][n]
NATIVE = {}
def reads_native(n): return sorted(NATIVE)
BROKEN = missing_name
def reads_broken(n): return BROKEN
'''
    DRIVER = '''import multiprocessing, sys
sys.path.insert(0, sys.argv[2])
import rewrite_pool, types
g = {'__name__': 'script'}; src = open(sys.argv[1], encoding='utf-8').read()
exec(compile(src.replace('BROKEN = missing_name', 'BROKEN = (x for x in ())'), sys.argv[1], 'exec'), g)
g['PATCHES'] = {'JUMP_TABLES': {'id': {1: 'one', 2: 'two'}}, 'FRAME_STEP': {'id': lambda s: s}}
g['NATIVE'].update(lib=(x for x in ()), st=4096)
if __name__ == '__main__':
    fn = g[sys.argv[3]]; data, redo = rewrite_pool.state(fn, g); del sys.modules['__main__'].__file__
    with multiprocessing.get_context('spawn').Pool(2, rewrite_pool.init, (sys.argv[1], sys.path, data, redo)) as pool:
        try: print(list(pool.imap(rewrite_pool.call_job, [(fn.__name__, (k,)) for k in (1, 2, 3)])))
        except Exception as e: print(type(e).__name__, e)
'''

    def run_pool(self, fn):
        with tempfile.TemporaryDirectory() as tmp:
            s, d = Path(tmp) / 'script.py', Path(tmp) / 'driver.py'
            s.write_text(self.SCRIPT, encoding='utf-8'); d.write_text(self.DRIVER, encoding='utf-8')
            p = subprocess.Popen([sys.executable, str(d), str(s), str(REPO / 'dm/tools'), fn], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding='utf-8')
            try: out, err = p.communicate(timeout=60)
            except subprocess.TimeoutExpired: p.kill(); p.communicate(); self.fail('the pool did not end')
            self.assertEqual((p.returncode, err), (0, ''))
            return out.strip()

    def test_a_table_with_functions_beside_it(self):
        self.assertEqual(self.run_pool('analyse'), "['one', 'two', None]")

    def test_an_entry_left_out_stops_the_rewrite(self):
        self.assertEqual(self.run_pool('reads_step'), "KeyError 'FRAME_STEP'")

    def test_a_state_of_the_parent_arrives_empty(self):   # spin_nat: the library's pointer without the library would be the parent's own
        self.assertEqual(self.run_pool('reads_native'), '[[], [], []]')

    def test_a_worker_that_cannot_start_stops_the_rewrite(self):
        self.assertIn('a rewriter worker could not start: NameError', self.run_pool('reads_broken'))


if __name__ == '__main__': unittest.main()
