"""DM_AUDREN_FX_DRY (dm/host/hle_audren_svc.c fx_apply): an option of the four ACA NEOGEO games of SDK 1.3.1, on by default only in METAL SLUG 2 (silent for two players). What it does: dm/host/tests/t_peanuts_audren_svc.c."""
import unittest
from pathlib import Path

GAMES = Path(__file__).resolve().parents[2] / 'games'


class FxDry(unittest.TestCase):
    def test_only_the_aca_games_of_sdk_1(self):
        text = {p.parent.name: p.read_text(encoding='utf-8') for p in GAMES.glob('*/game.tsv')}
        have = {i for i, t in text.items() if '\noption\tDM_AUDREN_FX_DRY\tSound fix\t' in t}
        self.assertEqual(have, {i for i, t in text.items() if '\nname\tACA NEOGEO' in t and 'sdk=9f841a65' in t})
        self.assertEqual(len(have), 4)
        self.assertEqual([i for i, t in text.items() if 'DM_AUDREN_FX_DRY=' in t], ['010086300486E000'])


if __name__ == '__main__':
    unittest.main()
