"""DM_AUDREN_FX_DRY (dm/host/hle_audren_svc.c fx_apply): on only for the ACA NEOGEO games of SDK 1.3.1, all four of them. What it does: dm/host/tests/t_peanuts_audren_svc.c."""
import unittest
from pathlib import Path

GAMES = Path(__file__).resolve().parents[2] / 'games'


class FxDry(unittest.TestCase):
    def test_only_the_aca_games_of_sdk_1(self):
        text = {p.parent.name: p.read_text(encoding='utf-8') for p in GAMES.glob('*/game.tsv')}
        on = {i for i, t in text.items() if 'option.DM_AUDREN_FX_DRY=on' in t}
        self.assertEqual(on, {i for i, t in text.items() if '\nname\tACA NEOGEO' in t and 'sdk=9f841a65' in t})
        self.assertEqual(len(on), 4)
        for i in on: self.assertIn('\noption\tDM_AUDREN_FX_DRY\tSound fix\t', text[i])


if __name__ == '__main__':
    unittest.main()
