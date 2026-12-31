#!/usr/bin/env python3
"""import_profile.py on made-up profiles: what it changes, what it leaves, and that every imported game is on its lists. Run: python -I tools/profiles/test_import_profile.py"""
import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import import_profile as t

ROW = {'id': '0100000000000AAA', 'switch': '1', 'source': 'nxnative', 'authors': 'someone', 'sdk': '1', 'engine': 'Unity 1', 'date': '2026-01-01', 'reports': '', 'ran': 'the menu',
       'en': '', 'es': '', 'pt': '', 'tested': ''}
GAME = ('# A game\n\nname\tA game\nbuild\tv65536\t1.0.1\tmain=0\npackage\tv65536\nzip_store\t.a:.metallib:.b\nmem_reserve\t0x140000000\nmem_alias\t0x118000000\nsys_resource\t0x1000000\n'
        '# the frame limit\nfps_target\t60\ndepth_mode\tzero\n')


class Import(unittest.TestCase):
    def test_a_unity_profile_of_nxnative(self):
        g = t.game_tsv(ROW, GAME, 'abcdef12').splitlines()
        self.assertEqual(g[0], '# A game'); self.assertIn('nxnative abcdef12', g[1]); self.assertIn('zip_store\t.a:.b', g)
        self.assertIn('mem_reserve\t0x180000000', g); self.assertIn('mem_alias\t0x158000000', g)
        self.assertFalse([l for l in g if l.startswith('fps_target') or l == '# the frame limit']); self.assertIn('depth_mode\tzero', g)

    def test_others_keep_their_values(self):
        for r in (dict(ROW, engine='Unreal Engine 4'), dict(ROW, source='kits')):
            g = t.game_tsv(r, GAME, 'abcdef12').splitlines()
            for l in ('fps_target\t60', 'mem_alias\t0x118000000', 'mem_reserve\t0x140000000', '# the frame limit'): self.assertIn(l, g)

    def test_the_note_says_not_tested(self):
        text = t.readme(ROW, '# A game\n\n[a](../../../docs/no-page.md#x) [b](game.tsv) [c](https://x.y/z)\n', GAME, 'abcdef12')
        self.assertIn('not yet tested in 3decker-NX', text); self.assertIn('never run on Android', text); self.assertIn('the update 1.0.1 (`v65536`)', text)
        self.assertIn('[a](https://github.com/seedds/nxnative/blob/main/docs/no-page.md#x) [b](game.tsv) [c](https://x.y/z)', text)

    def test_a_pull_request_of_the_kits(self):
        r = dict(ROW, source='kits#94')
        text = t.readme(r, '# A game\n\n[a](../../docs/no-page.md#x)\n', GAME, 'abcdef12')
        self.assertIn("[davdxpx/peanuts-kits's open pull request #94](https://github.com/davdxpx/peanuts-kits/pull/94) (abcdef12, by someone; GPL-3.0-only)", text)
        self.assertIn('[a](https://github.com/davdxpx/peanuts-kits/blob/abcdef12/docs/no-page.md#x)', text); self.assertNotIn('never run on Android', text)

    def test_a_kit_nobody_ran_or_ran_in_another_app(self):
        r = dict(ROW, source='kits#1', ran='none: its author has not run it')
        text = t.readme(r, '# A game\n', GAME, 'abcdef12')
        self.assertIn('Nobody says they ran the game with it, on any device:** its author has not run it.', text)
        self.assertNotIn('on Peanuts Native', text)
        text = t.readme(dict(ROW, source='kits#1', ran='a phone, in a Devnuts build: 1 minute'), '# A game\n', GAME, 'abcdef12')
        self.assertIn("The runs below are its author's: a phone, in a Devnuts build: 1 minute.", text)

    def test_a_pull_request_of_peanuts_native(self):
        for source, root in (('peanuts#1', 'games'), ('peanuts-dm#1', 'dm/games')):
            text = t.readme(dict(ROW, source=source), '# A game\n\n[a](other.tsv)\n', GAME, 'abcdef12')
            self.assertIn("[igawa6/peanuts-native's open pull request #1](https://github.com/igawa6/peanuts-native/pull/1) (abcdef12, by someone; GPL-3.0-or-later)", text)
            self.assertIn(f'[a](https://github.com/igawa6/peanuts-native/blob/abcdef12/{root}/0100000000000AAA/other.tsv)', text); self.assertNotIn('never run on Android', text)

    def test_a_game_that_draws_with_vulkan(self):
        g = t.game_tsv(dict(ROW, source='kits#94'), GAME + 'guest_vulkan\tab12\thagi\n', 'abcdef12').splitlines()
        self.assertIn('guest_vulkan\tab12', g)   # pack_android.guest_vulkan_main takes one value
        self.assertTrue(t.empty('# rows\n\n')); self.assertFalse(t.empty('# rows\nx\t1\n'))

    def test_a_game_that_draws_with_opengl(self):
        r = dict(ROW, engine='GameMaker, OpenGL ES'); note = 'A game has no NVN shaders'
        g = t.game_tsv(r, GAME + 'graphics\tgl\nshader_note\tA game shaders\n', 'abcdef12').splitlines()
        self.assertEqual([l for l in g if l.startswith('shader_note')], [f'shader_note\t{note} (its GLSL shaders go through the GL layer)'])
        self.assertFalse([l for l in g if l.startswith('graphics')]); self.assertNotIn('No shader tables', '\n'.join(g))
        self.assertIn('OpenGL driver runs it', t.note(r, GAME, 'abcdef12')); self.assertNotIn('no shader tables', t.note(r, GAME, 'abcdef12'))
        self.assertFalse(t.opengl(dict(ROW, engine='own, NVN and OpenGL ES'))); self.assertFalse(t.opengl(ROW))   # it has NVN shaders too

    def test_a_table_gets_a_row_once(self):
        s = 'x\n| Game | Title ID |\n|---|---|\n| [A](a) | `1` |\n\n| other |\n'
        out = t.table_row(s, '2', '| [B](b) | `2` |', '| Game | Title ID')
        self.assertEqual(out, s.replace('`1` |\n', '`1` |\n| [B](b) | `2` |\n')); self.assertEqual(t.table_row(out, '2', 'no', '| Game | Title ID'), out)

    def test_what_this_app_does_without_is_left_out_and_said(self):
        text = GAME + ('program_of\t0100000000000000\nshader_scan\tfull\nglslc_capture_route\t75\t18:L+R~0.35*9/3\tRacer\npso_protect_outputs\ton\ngame_env\tDM_VK_CLASSIC_RP=1 LANG=en\n'
                       'option\tDM_VK_TU_NOLRZFC\tA\tB\nrecommend\tany\toption.DM_VK_TU_NOLRZFC=on\noption\tDM_VK_TBUF_GW_SB\tA\tB\nrecommend\tany\toption.DM_VK_TBUF_GW_SB=on\n')
        g = t.game_tsv(dict(ROW, source='kits', name='Another name', set='glslc_outputs=2'), text, 'abcdef12').splitlines()
        rows = [l for l in g if not l.startswith('#')]
        self.assertFalse([l for l in rows if l.split('\t')[0] in ('program_of', 'shader_scan', 'glslc_capture_route', 'pso_protect_outputs') or 'TBUF_GW_SB' in l or 'NOLRZFC' in l])
        for l in ('name\tAnother name', 'capture_keys\t18:L+R~0.35*9/3', 'recommend\tany\tpso_async=off', 'game_env\tLANG=en', 'recommend\tany\toption.DM_VK_TU_NO_LRZ_FC=on', 'glslc_outputs\t2'): self.assertIn(l, rows)
        said = t.note(ROW, '\n'.join(g) + '\n', 'abcdef12')
        self.assertIn('`program_of 0100000000000000` left out', said); self.assertIn('takes the dump\'s own', said)
        with self.assertRaises(SystemExit): t.game_tsv(ROW, GAME + 'game_env\tDM_SOMETHING=1\n', 'abcdef12')

    def test_a_launcher_card_of_nx2android(self):
        said, unknown = t.android('name\tx\nenv\tDM_FPS_CHOICE=1\nenv\tDM_NEW_THING=1\npacing\tfixed30\n')
        self.assertEqual(len(said), 2); self.assertEqual(unknown, ['DM_NEW_THING=1'])   # a switch nobody looked at is refused

    def test_every_imported_game_is_on_its_lists(self): self.assertEqual(t.problems(), [])


if __name__ == '__main__': unittest.main()
