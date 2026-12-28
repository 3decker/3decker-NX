"""The settings search of the Switch 2 side (s2's SettingsFind, S2Hooks.search, Tx.english): it matches with the app's own SettingsSearch, by the texts of the module's
own strings.xml in the player's language and in English, its rows are read from the pages' views and not from a list, and a row picked opens the page at its
place. The JVM parts are skipped without a JDK; how it looks and moves is checked on a phone."""
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.append(str(REPO / 'dm/tools/tests'))
import javarun  # noqa: E402  (UTF-8 javac/java and a timeout on every OS)

APP = REPO / 'android/app/src/main/java/dev'
S2 = REPO / 's2/android/app/src/main'
J = S2 / 'java/dev/nxnative/android'


def read(name): return (J / name).read_text(encoding='utf-8')


def strings(folder):
    t = (S2 / 'res' / folder / 'strings.xml').read_text(encoding='utf-8')
    return {k: v.replace("\\'", "'") for k, v in re.findall(r'<string name="([a-z0-9_]+)">(.*?)</string>', t, re.S)}


FIND = '''
import java.nio.file.*;
import java.util.*;
public class Find {
    public static void main(String[] a) throws Exception {
        List<String> titles = new ArrayList<>(), texts = new ArrayList<>();
        for (String l : Files.readAllLines(Paths.get(a[0]))) { String[] c = l.split("\\t", -1); titles.add(c[0]); texts.add(c[1]); }
        for (String q : Files.readAllLines(Paths.get(a[1]))) {
            List<Integer> r = dev.peanuts.ui.SettingsSearch.find(titles, texts, q);
            StringBuilder o = new StringBuilder();
            for (int i : r) o.append(titles.get(i)).append('\\t');
            System.out.println(o);
        }
    }
}
'''

# Tx's memory of where a text came from, on stand-ins for the few Android classes it uses: resource n reads "es<n>" in Spanish and "en<n>" in English
STUBS = {
    'android/content/res/Configuration.java': 'package android.content.res; public class Configuration { public java.util.Locale l; public Configuration() {} public Configuration(Configuration c) {} public void setLocale(java.util.Locale x) { l = x; } }',
    'android/content/res/Resources.java': '''package android.content.res; public class Resources { public String l = "es"; public Configuration getConfiguration() { return new Configuration(); }
        public String getString(int id) { return id == 7 && l.equals("es") ? "es1" : l + id; } public String getString(int id, Object... a) { return l + id + a[0]; }
        public String[] getStringArray(int id) { return new String[0]; } public String getQuantityString(int id, int n, Object... a) { return ""; } }''',
    'dev/nxnative/android/Stand.java': '''package dev.nxnative.android;
        class App { android.content.res.Resources r = new android.content.res.Resources(); android.content.res.Resources getResources() { return r; }
            App createConfigurationContext(android.content.res.Configuration c) { App a = new App(); a.r.l = c.l.getLanguage(); return a; } }
        class NxApp { static App app = new App(); }
        class BuildConfig { static final boolean NX_FSR4 = true; }
        class R { static class array { static final int arr_upscaler_modes = 1, arr_dlss_modes = 2; } }
        public class Stand { static void eq(String a, String b) { if (!a.equals(b)) throw new AssertionError(a + " != " + b); }
            public static void main(String[] x) {
                eq(Tx.s(1), "es1"); eq(Tx.english("es1"), "en1");
                eq(Tx.english("never asked"), "");
                Tx.s(2); eq(Tx.english("es1 \\u00b7 es2"), "en1 en2");
                Tx.s(7); String both = Tx.english("es1"); if (!both.contains("en1") || !both.contains("en7")) throw new AssertionError(both);
                eq(Tx.keep("Informar", "Report"), "Informar"); eq(Tx.english("Informar"), "Report");
                Tx.s(3, "arg"); eq(Tx.english("es3arg"), "");
                for (int i = 100; i < 20000; i++) eq(Tx.s(i), "es" + i);
                eq(Tx.english("es19999"), ""); eq(Tx.english("es1"), both);
            } }''',
}


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Jvm(unittest.TestCase):
    def test_found_in_both_languages_without_accents(self):
        en = strings('values')
        keys = [k for k in en if re.match(r'(game|common|settings)_', k) and len(en[k]) < 40 and '%' not in en[k]]
        with tempfile.TemporaryDirectory(prefix='s2search_') as t:
            t = Path(t)
            (t / 'Find.java').write_text(FIND, encoding='utf-8')
            javarun.run(['javac', '-encoding', 'UTF-8', '-d', str(t)] + [str(APP / 'peanuts/ui' / f) for f in ('SettingsSections.java', 'DeviceScreens.java', 'SettingsHelp.java', 'SettingsSearch.java', 'ArabicText.java')] + [str(t / 'Find.java')], check=True)
            for folder, asked in (('values-es', {'common_resolution': 'RESOLUCION', 'common_rumble': 'vibracion', 'common_screen_rotation': 'rotacion'}),
                                  ('values-pt-rBR', {'common_resolution': 'resolucao', 'common_rumble': 'VIBRACAO'}), ('values-in', {'common_resolution': 'resolusi'})):
                own = strings(folder)
                wanted = [(own[k], w) for k, w in asked.items()] + [(own['common_resolution'], 'Resolution'), (own['common_rumble'], 'rumbl')]
                (t / 'rows').write_text('\n'.join(f'{own[k]}\t{own[k]} {en[k]}' for k in keys if k in own), encoding='utf-8')
                (t / 'q').write_text('\n'.join(q for _, q in wanted) + '\nzzzqq', encoding='utf-8')
                r = javarun.run(['java', '-Dstdout.encoding=UTF-8', '-Dfile.encoding=UTF-8', '-cp', str(t), 'Find', str(t / 'rows'), str(t / 'q')], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stderr)
                got = r.stdout.split('\n')
                for (title, q), g in zip(wanted, got): self.assertIn(title, g.split('\t'), f'{folder}: {q}')
                self.assertEqual(got[len(wanted)].strip(), '', 'no match, no row')

    def test_english_of_a_text(self):
        with tempfile.TemporaryDirectory(prefix='s2tx_') as t:
            for f, src in STUBS.items():
                (Path(t) / f).parent.mkdir(parents=True, exist_ok=True)
                (Path(t) / f).write_text(src, encoding='utf-8')
            javarun.run(['javac', '-encoding', 'UTF-8', '-d', t, str(J / 'Tx.java')] + [str(Path(t) / f) for f in STUBS], check=True)
            r = javarun.run(['java', '-cp', t, 'dev.nxnative.android.Stand'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


class Wiring(unittest.TestCase):
    def test_one_matching(self):
        s2 = (APP / 'nxnative/android/S2.java').read_text(encoding='utf-8')
        self.assertIn('return dev.peanuts.ui.SettingsSearch.find(titles, texts, query);', s2)
        self.assertIn('getField("search").set(null, search)', s2)
        self.assertIn('BiFunction<List<String[]>, String, List<Integer>> search;', read('S2Hooks.java'))
        find = read('SettingsFind.java')
        self.assertIn('S2Hooks.search.apply(index, query)', find)
        self.assertNotIn('Normalizer', find, 'no second copy of the matching')

    def test_rows_come_from_the_pages(self):
        self.assertIn('view.setTag(this);', read('Ui.java').split('static final class Setting {')[1].split('private void line()')[0])
        gs, find = read('GameSettings.java'), read('SettingsFind.java')
        self.assertIn('tag instanceof Ui.Setting', find)
        rows = gs.split('static List<SettingsFind.Found> rows(')[1].split('\n    }\n')[0]
        self.assertIn('body(a, page, g, missing, ', rows, 'the tabs are built by the same code as the page')
        self.assertIn('tab = was;', rows.split('finally')[1], 'the page keeps its tab')
        self.assertIn('searching = false;', rows.split('finally')[1])
        ma = read('MainActivity.java')
        self.assertIn('SettingsFind.rows(this, foundViews.get(i), String.valueOf(i), null, rows)', ma)
        self.assertIn('foundViews = groups;', ma)

    def test_background_reads_stay_out(self):
        ma = read('MainActivity.java')
        self.assertIn('if (GameSettings.searching) return;', ma.split('void nxAdvice(')[1][:300])
        tab = ma.split('void gameTab(LinearLayout content, Game g, boolean savesTab) {')[1].split('\n    }\n')[0]
        self.assertIn('if (!GameSettings.searching) new Thread(', tab)
        self.assertIn('if (history != null && !GameSettings.searching)', tab)

    def test_titles_have_their_english(self):
        """A row's title comes from Tx.s or S2Hooks.t (Tx.keep), which know its English; a plain getString would be found in the player's language only"""
        for f in ('GameSettings', 'MainActivity', 'CheatsUi', 'ModsUi', 'Covers', 'PictureFx', 'Cores', 'NpuSettings', 'Updater'):
            self.assertIsNone(re.search(r'new Ui\.Setting\(\w+, "[^"]+", \w+\.getString\(', read(f + '.java')), f)
        for k in ('render_res_title', 'render_upscale_title', 'render_gfx_title'): self.assertIn(f'Tx.s(R.string.{k})', read('RenderLabels.java'))
        self.assertIn('Tx.keep(r, s)', read('S2Hooks.java'))

    def test_search_opens_and_lands(self):
        ma, gs, find = read('MainActivity.java'), read('GameSettings.java'), read('SettingsFind.java')
        self.assertIn('v -> a.findSettings()', gs.split('private static void topBar(')[1].split('\n    }\n')[0], "in the game page's bar, wide or narrow")
        self.assertIn('addFindBar(left);', ma); self.assertIn('addFindBar(target);', ma)
        go = ma.split('void findSettings() {')[1].split('\n    }\n')[0]
        for s in ('GameSettings.place(f);', 'settingsGroup = settingsOpen = Integer.parseInt(f.place);', 'if (f.folded) defaultsOpen = true;', 'SettingsFind.reveal(pageRoot(), f)'): self.assertIn(s, go)
        self.assertIn('if (f.folded) advancedOpen = true;', gs)
        self.assertIn('Ui.sheet(a, Tx.s(R.string.settings_search), box)', find, 'PadFocus.Builder: B closes it')
        self.assertIn('if (!isBack(k)) return false;', read('PadFocus.java'))
        self.assertNotIn('performClick', find, 'landing on a setting never changes it')
        for hidden in (ma.split('private void addFindBar(')[1][:120], ma.split('void findSettings() {')[1][:80]): self.assertIn('S2Hooks.search == null', hidden)

    def test_texts_in_every_language(self):
        for d in sorted((S2 / 'res').glob('values*')):
            if not (d / 'strings.xml').is_file(): continue
            s = strings(d.name)
            for k in ('settings_search', 'settings_search_hint', 'settings_search_none'): self.assertTrue(s.get(k), f'{d.name}: {k}')


if __name__ == '__main__':
    unittest.main()
