"""The games an APK carries by default: android/app/gradle.properties' nxGames is every game supported on Android (PEANUTS: peanuts/release-titles.txt, Switch 1 only)
(upstream: the profiles whose readiness.tsv has a status row), so a build made without -PnxGames never lacks one (a player's card once said "Could not prepare" for a game the APK did not have).
Each listed game has what build.gradle reads of it: game.tsv with build rows, and shader_map.tsv for Prepare's shaders."""
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
PROPS = REPO / 'android/app/gradle.properties'


def default_games():
    for line in PROPS.read_text(encoding='utf-8').splitlines():
        if line.startswith('nxGames='): return [g.strip() for g in line[len('nxGames='):].split(',') if g.strip()]
    return []


def release_titles():   # PEANUTS: Switch 1 games only (owner, 2026-11-26): nxGames is the release list, not upstream's readiness rows
    return set((REPO / 'peanuts/release-titles.txt').read_text(encoding='utf-8').split())


class Games(unittest.TestCase):
    def test_every_supported_game_by_default(self):
        games = default_games()
        self.assertTrue(games, 'gradle.properties has no nxGames row')
        self.assertEqual(len(games), len(set(games)), 'a game twice in nxGames')
        self.assertEqual(set(games), release_titles(), 'nxGames must be peanuts/release-titles.txt')   # PEANUTS begin: Switch 1 only
        self.assertEqual(games[0], '01007EF00011E000', 'the first (the default game, the self-test\'s host) stays Breath of the Wild')
        # 3DECKER-NX: one Switch 2 game on purpose, Yoshi and the Mysterious Book (its own profile, run by this engine)
        self.assertFalse([g for g in games if not g.startswith('01') and g != '0400245021D2C000'], 'a Switch 2 title ID in nxGames (Peanuts Native is Switch 1 only)')   # PEANUTS end

    def test_listed_games_have_what_the_build_reads(self):
        for g in default_games():
            d = REPO / 'dm/games' / g
            self.assertTrue((d / 'game.tsv').is_file(), f'{g}: no game.tsv')
            self.assertTrue(any(l.startswith('build\t') for l in (d / 'game.tsv').read_text(encoding='utf-8').splitlines()), f'{g}: no build row (Prepare checks dumps against them)')
            rows = [l.split('\t') for l in (d / 'game.tsv').read_text(encoding='utf-8').splitlines()]
            note = ' '.join(c[1] for c in rows if c[0] == 'shader_note' and len(c) > 1).lower()   # pack_android.py no_nvn_shaders, as test_kits_tools reads it
            no_nvn = 'no nvn shaders' in note or any((d / f).is_file() for f in ('vk_capture.tsv', 'gl_capture.tsv'))
            # 3DECKER-NX: a profile without a map takes the dump's tables at Prepare (ShaderLibs.adoptSplitTables). FIFA 21 and Life is Strange keep their pairs on purpose, for the preparing step (test_fifa21_tables, test_life_is_strange_tables)
            tables = [t for t in ('shader_map.tsv', 'shader_facts.tsv', 'shader_pairs.tsv', 'pso_pairs.tsv') if (d / t).is_file() and (g, t) not in (('01000A001171A000', 'shader_pairs.tsv'), ('0100DC301186A000', 'shader_pairs.tsv'))]
            self.assertTrue(no_nvn or not tables or (d / 'shader_map.tsv').is_file(), f'{g}: no shader_map.tsv (Prepare builds its shaders from it)')

    def test_no_single_game_default(self):   # the old one-game default (nxGame) is gone: build.gradle reads nxGames
        self.assertNotIn('\nnxGame=', '\n' + PROPS.read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
