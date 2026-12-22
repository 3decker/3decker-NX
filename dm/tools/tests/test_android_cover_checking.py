"""Home's covers while the pack check runs (Library.checkPacks): a slow check shows a Checking mark, never a Ready it does not know yet; covers' TalkBack words in the app's language"""
import pathlib, unittest

ROOT = pathlib.Path(__file__).resolve().parents[3]
UI = ROOT / 'android/app/src/main/java/dev/peanuts/ui'
I18N = ROOT / 'android/app/src/main/assets/3decker-nx/i18n'


class CoverChecking(unittest.TestCase):
    lib = (UI / 'Library.java').read_text(encoding='utf-8')

    def test_slow_check_marks_covers(self):
        self.assertIn('private static final long SLOW_CHECK_MS = 1500;', self.lib)
        self.assertIn('if (!checkingPacks || slowCheck) return;', self.lib)
        self.assertIn('else if (st == READY && k.checking) m = round(markDp, R.color.bn_tint, 0, "clock", R.color.bn_text_2);', self.lib)
        self.assertIn('return !packFits.containsKey(r.title.packDir.getPath());', self.lib)

    def test_covers_drawn_again_after_slow_check(self):
        self.assertIn('if (stale || wasSlow) l.render();', self.lib)
        self.assertIn('slowCheck = false;', self.lib)

    def test_check_starts_without_a_rebuild(self):
        self.assertIn('if (!checkingPacks && !rows.isEmpty()) offersBuildAll(rows);', self.lib)

    def test_check_starts_after_scan(self):
        self.assertIn('if (!checkingPacks) { List<Row> rs = rows(); if (!rs.isEmpty() && PeanutsPrefs.gameDir(a) != null && PeanutsPrefs.setupDone(a)) tools(rs, true); }', self.lib)

    def test_signature_has_pack_state(self):
        self.assertIn(".append(appUpdate(r) != null ? 'U' : '-').append(packChecking(r) ? 'C' : '-');", self.lib)

    def test_talkback_words_translated_by_part(self):
        self.assertIn('String description() { return name + ", " + spoken(a, state) +', self.lib)
        pui = (UI / 'PUi.java').read_text(encoding='utf-8')
        self.assertIn('public static java.util.List<String> parts(CharSequence s)', pui)

    def test_rows(self):
        for l in ('es', 'pt'):
            rows = {r.split('\t')[0] for r in (I18N / f'{l}.tsv').read_text(encoding='utf-8').split('\n')}
            for w in ('Checking…', 'Ready', 'Quick update', 'Update needed', 'about {} to {} min', 'for later'):
                self.assertIn(w, rows, (l, w))


if __name__ == '__main__':
    unittest.main()
