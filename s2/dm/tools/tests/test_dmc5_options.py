"""Devil May Cry 5 (Switch 2): what its profile offers for the memory maps at the start."""
import unittest
from pathlib import Path

DM = Path(__file__).resolve().parents[2]


class Options(unittest.TestCase):
    def test_devil_may_cry_5_calm_start_is_off_by_default(self):
        s = (DM / "games/0400CA902660C000/game.tsv").read_text(encoding="utf-8")
        self.assertRegex(s, r"(?m)^option\tDM_VK_PREPARE_SLOTS\t.*\tvalue=2$")
        self.assertNotRegex(s, r"(?m)^recommend\t.*DM_VK_PREPARE_SLOTS")


if __name__ == "__main__":
    unittest.main()
