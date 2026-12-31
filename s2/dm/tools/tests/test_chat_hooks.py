"""3DECKER-NX: the GameChat takeover Clubhouse Games needs is among the names the Switch 2 host resolves (the call itself is in dm/host/tests/t_pctl.c, which needs a Mac)."""
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'dm/tools'))
import nso_syms


class ChatHooks(unittest.TestCase):
    def test_clear_screen_sharing_disallow_list_is_taken_over(self):
        self.assertIn('_ZN2nn4chat30ClearScreenSharingDisallowListEv', nso_syms.host_hooks(str(REPO / 'dm/host')))


if __name__ == '__main__':
    unittest.main()
