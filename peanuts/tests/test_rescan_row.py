"""Settings › Library › Rescan, against the sources: the row says that the folders are being read and then what the scan found, where a toast
used to say "Looking in the folders again" and go."""
import re
import unittest
from pathlib import Path

UI = Path(__file__).resolve().parents[2] / 'android/app/src/main/java/dev/peanuts/ui'


class RescanRow(unittest.TestCase):
    def setUp(self):
        self.settings = (UI / 'LibrarySettings.java').read_text(encoding='utf-8')
        self.library = (UI / 'Library.java').read_text(encoding='utf-8')

    def test_the_row_follows_the_scan(self):
        self.assertIn('v -> { rescanAsked = true; Library.rescan(a); scanned(); }', self.settings)
        self.assertNotIn('Looking in the folders again', self.settings, 'no toast: the row says it')
        value = self.settings[self.settings.index('private static String rescanValue('):self.settings.index('static CharSequence keysValue(')]
        self.assertIn('lib.scanningNow()', value)
        self.assertIn('"Looking in " + n + (n == 1 ? " folder…" : " folders…")', value, "Home's own words while it reads")
        self.assertIn('int n = lib.gamesShown();', value, "the number Home's All shows, not only what the folders hold")
        self.assertIn('if (!rescanAsked || lib == null) return "Reads the folders again";', value)
        self.assertIn('int gamesShown() { return rows().size(); }', self.library)

    def test_library_says_when_a_scan_ends(self):
        scan = self.library[self.library.index('    private void scan() {'):self.library.index('The lightweight half of')]
        self.assertEqual(scan.count('LibrarySettings.scanned();'), 2, 'a scan that ends, and one that failed')
        # each end: the scan is marked done, then the library that shows is told, and only then the row; a scan that ended well empties the companions' list before the row
        thread, good, failed = scan.split('    private void scanned(')[0], *scan.split('    private void scanned(')[1].split('    private void scanFailed() {')
        handed, caught = thread.split('} catch (RuntimeException e) {   // a failed scan')
        for end, told, body in ((handed, 'current.scanned(t);', good), (caught, 'current.scanFailed();', failed)):
            done = re.findall(r'scanning = (?:pageScan = )?false;', end)
            self.assertEqual(len(done), 1, told)
            self.assertLess(end.index(done[0]), end.index(told), 'after the scan is marked done')
            self.assertEqual(body.count('LibrarySettings.scanned();'), 1, told)
        self.assertEqual(good.count('companions.clear();'), 1)
        self.assertLess(good.index('titles = t;'), good.index('companions.clear();'))
        self.assertLess(good.index('companions.clear();'), good.index('LibrarySettings.scanned();'), 'emptied before the row and the rest are told')


if __name__ == '__main__':
    unittest.main()
