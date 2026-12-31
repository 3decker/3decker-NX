"""The "<game>: starting..." line over a Switch 2 game (GameActivity.tail) goes once the host has presented a game frame (report 6548). The log's
first-frame lines alone are not enough: tail() looks at the last 2 KB once a second, and they can scroll past between two looks."""
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
ACTIVITY = REPO / 'android/app/src/main/java/dev/nxnative/android/GameActivity.java'


class StartNotice(unittest.TestCase):
    def test_a_presented_frame_ends_the_starting_line(self):
        src = ACTIVITY.read_text(encoding='utf-8')
        tail = src[src.index('private void tail()'):]
        tail = tail[:tail.index('ui.postDelayed(this::tail, 1000)')]
        decided = [line for line in tail.split('\n') if 'drawing = true' in line]
        self.assertTrue(any('Native.gamePresent() > 0' in line for line in decided), 'the starting line waits for a log line only')
        self.assertLess(tail.index('drawing = true'), tail.index('overlay.setVisibility'))


if __name__ == '__main__':
    unittest.main()
