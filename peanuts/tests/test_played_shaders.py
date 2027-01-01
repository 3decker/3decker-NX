"""dm/peanuts/mods/played_shaders.py: the shaders saved while a game ran go into a library of their own. Only whole ones the game's library lacks are translated, each once; a failed or stopped run
changes nothing; the game's library is never written. The build is stood in for, as in test_mod_shaders.py. Synthetic bytes only."""
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO / 'dm/peanuts/mods'), str(REPO / 'peanuts/tests'), str(REPO / 'dm/gfx/tools')]
import played_shaders as ps   # noqa: E402
import test_mod_shaders as tm   # noqa: E402
import test_shader_reuse as tsr   # noqa: E402

CHAIN = tm.ms.chain_version()


class Played(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='played_')); self.addCleanup(shutil.rmtree, self.tmp, True)
        prof = self.tmp / 'profiles' / tm.GAME; prof.mkdir(parents=True)
        (prof / 'game.tsv').write_text(f'title_id\t{tm.GAME}\nshader_note\tTest shaders\n', encoding='utf-8', newline='')
        self.saved, self.out, self.game = self.tmp / 'saved', self.tmp / 'lib', self.tmp / 'pack/dmsh_vk.lib'
        self.saved.mkdir()
        tsr.write_lib(self.game, [(tm.key(tm.vs(9)), tsr.spirv_of('g'))], 'game', CHAIN, tm.GAME)
        self.before = self.game.read_bytes()
        p = mock.patch.dict(os.environ, {'DM_GAME': str(prof), 'J': '1', 'TMPDIR': str(self.tmp)}); p.start(); self.addCleanup(p.stop)
        self.built, self.fail = [], set()

    def save(self, st, name=None):
        k = name or tm.key(st); (self.saved / f'{k}.ctl').write_bytes(st[0]); (self.saved / f'{k}.code').write_bytes(st[1]); return k

    def build(self, argv, env):
        self.built.append(argv[4:]); self.assertEqual(env['DMSH_VK_REQUIRE_ALL'], '')
        tsr.write_lib(Path(argv[3]) / f'v-{CHAIN}' / 'dmsh_vk.lib', [(k, tsr.spirv_of(k)) for k in argv[4:] if k not in self.fail], 'played', CHAIN, tm.GAME)
        (Path(argv[3]) / 'index.json').write_text('{}')
        return 0

    def run_tool(self, build=None):
        with mock.patch.object(tm.ms, 'run_build', build or self.build): r = ps.main([str(self.saved), str(self.game), str(self.out)])
        self.assertEqual(self.game.read_bytes(), self.before)   # never written
        self.assertFalse((self.out / 'new').exists())
        return r

    def seen(self): return dict(l.split('\t') for l in (self.out / f'seen-{CHAIN}.tsv').read_text().splitlines())
    def libs(self): return {n: ps.ms.library_keys(str(p)) for n, p in ps.libraries(self.out, CHAIN).items()}

    def test_only_whole_new_ones(self):
        a, b, had = self.save(tm.vs(1)), self.save(tm.ps(1)), self.save(tm.vs(9))
        bad = self.save(tm.ps(3), '0123456789abcdef'); cut = self.save(tm.vs(4)); p = self.saved / f'{cut}.code'; p.write_bytes(p.read_bytes()[:40])
        self.assertEqual(self.run_tool(), 0)
        self.assertEqual(self.built, [sorted([a, b])])
        self.assertEqual(self.seen(), {a: 'added', b: 'added', had: 'game', bad: 'retry', cut: 'retry'})
        self.assertEqual(self.libs(), {1: {a, b}})
        self.assertEqual(sorted(os.listdir(self.out / '1')), [f'v-{CHAIN}'])

    def test_later_ones_alone_then_all_in_one(self):
        keys = []
        for i in range(1, 6):
            keys.append(self.save(tm.vs(i))); self.assertEqual(self.run_tool(), 0)
            self.assertEqual(self.built[-1], [keys[-1]] if i < 5 else sorted(keys))
            self.assertEqual(set().union(*self.libs().values()), set(keys))
        self.assertEqual(list(self.libs()), [5])
        self.assertEqual(self.run_tool(), 0); self.assertEqual(len(self.built), 5)   # nothing new: nothing built

    def test_one_that_does_not_translate_is_left_out(self):
        a, b = self.save(tm.vs(1)), self.save(tm.ps(1)); self.fail = {b}
        self.assertEqual(self.run_tool(), 0)
        self.assertEqual(self.libs(), {1: {a}}); self.assertEqual(self.seen(), {a: 'added', b: 'failed'})

    def test_failed_or_stopped_run_changes_nothing(self):
        a = self.save(tm.vs(1)); self.run_tool(); tree = {p: p.read_bytes() for p in self.out.rglob('*') if p.is_file()}
        self.save(tm.vs(2))
        self.assertEqual(self.run_tool(lambda argv, env: 1), 1)
        def stop(argv, env): (Path(argv[3])).mkdir(); raise KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt): self.run_tool(stop)
        self.assertEqual({p: p.read_bytes() for p in self.out.rglob('*') if p.is_file()}, tree)
        self.assertEqual(self.libs(), {1: {a}})

    def test_an_app_with_other_shaders_makes_them_again(self):
        a = self.save(tm.vs(1)); old = self.out / '1/v-000000000000'; old.mkdir(parents=True); (old / 'dmsh_vk.lib').write_bytes(b'old')
        self.assertEqual(self.run_tool(), 0)
        self.assertEqual(self.libs(), {2: {a}}); self.assertFalse((self.out / '1').exists())

    def test_a_damaged_one_may_come_again_once(self):   # cut by a power loss: the engine saves it whole in a later run of the game
        k = self.save(tm.vs(4)); p = self.saved / f'{k}.code'; whole = p.read_bytes(); p.write_bytes(bytes(len(whole)))
        self.assertEqual(self.run_tool(), 0)
        self.assertEqual(self.seen(), {k: 'retry'}); self.assertEqual(os.listdir(self.saved), [])   # the same length: the engine would take it as saved
        other = self.save(tm.vs(5)); self.assertEqual(self.run_tool(), 0); self.assertEqual(self.seen(), {k: 'retry', other: 'added'})
        self.save(tm.vs(4)); self.assertEqual(self.run_tool(), 0); self.assertEqual(self.seen(), {k: 'added', other: 'added'})
        bad = self.save(tm.ps(3), '0123456789abcdef'); self.run_tool(); self.save(tm.ps(3), bad); self.run_tool()
        self.assertEqual(self.seen()[bad], 'bad'); self.assertTrue((self.saved / f'{bad}.code').is_file())   # twice: not asked about again

    def test_stopped_before_the_joined_ones_are_deleted(self):   # five libraries, and the host opens four
        keys = [self.save(tm.vs(i)) for i in range(1, 6)]
        for n, k in enumerate(keys[:4], 1): tsr.write_lib(self.out / str(n) / f'v-{CHAIN}/dmsh_vk.lib', [(k, tsr.spirv_of(k))], 'played', CHAIN, tm.GAME)
        tsr.write_lib(self.out / f'5/v-{CHAIN}/dmsh_vk.lib', [(k, tsr.spirv_of(k)) for k in keys], 'played', CHAIN, tm.GAME)
        self.assertEqual(self.run_tool(), 0)
        self.assertEqual(self.built, []); self.assertEqual(self.libs(), {5: set(keys)}); self.assertEqual(set(self.seen().values()), {'added'})
        new = self.save(tm.vs(6)); self.assertEqual(self.run_tool(), 0)
        self.assertEqual(self.built, [[new]]); self.assertEqual(self.libs(), {5: set(keys), 6: {new}})   # one more, not all again

    def test_a_game_of_another_version_is_left_alone(self):   # the host would leave the added ones out
        self.save(tm.vs(1)); tsr.write_lib(self.game, [(tm.key(tm.vs(9)), tsr.spirv_of('g'))], 'game', '000000000000', tm.GAME); self.before = self.game.read_bytes()
        with self.assertRaises(SystemExit) as e: self.run_tool()
        self.assertIn('another version', str(e.exception)); self.assertEqual(self.built, []); self.assertFalse((self.out / f'seen-{CHAIN}.tsv').exists())

    def test_numbers_agree_with_the_engine(self):
        for e in ('vk_android', 'vk_android_mali'): self.assertIn(f'#define VKA_PLAYED_LIBS {ps.LIBS} ', (REPO / 'dm/gfx' / e / 'vka_shader.c').read_text(encoding='utf-8'))


if __name__ == '__main__': unittest.main()
