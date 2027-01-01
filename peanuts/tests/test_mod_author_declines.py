"""3DECKER-NX: a download with .disable_gb1click in it, GameBanana's way for a mod's author to refuse installs by apps: ModFetch.judge says DECLINED, the
list offers its page, and download() refuses it before any connection. ModFetch's own judge on the JVM, with empty stand-ins for org.json."""
import os
import shutil
import sys as _sys
import tempfile
import unittest
from pathlib import Path
_sys.path.append(str(Path(__file__).resolve().parents[2] / 'dm/tools/tests'))
import javarun  # noqa: E402  (UTF-8 javac/java and a timeout on every OS)

REPO = Path(__file__).resolve().parents[2]
MODS = REPO / 'android/app/src/main/java/dev/peanuts/mods'
SRC_PATH = [REPO / 'android/app/src/main/java', REPO / 'dm/third_party/mistel/java']
STUBS = {
    'JSONException': 'public class JSONException extends Exception { public JSONException(String m) { super(m); } }',
    'JSONObject': '''public class JSONObject {
    public JSONObject(String s) throws JSONException { }
    public JSONArray optJSONArray(String k) { return null; } public JSONObject optJSONObject(String k) { return null; }
    public JSONArray getJSONArray(String k) throws JSONException { return null; } public JSONObject getJSONObject(String k) throws JSONException { return null; }
    public String optString(String k) { return ""; } public String optString(String k, String d) { return d; } public String getString(String k) throws JSONException { return ""; }
    public long optLong(String k) { return 0; } public long getLong(String k) throws JSONException { return 0; } public Object opt(String k) { return null; }
    public boolean optBoolean(String k) { return false; } public boolean optBoolean(String k, boolean d) { return d; }
    public boolean has(String k) { return false; } public java.util.Iterator<String> keys() { return null; }
}''',
    'JSONArray': '''public class JSONArray {
    public JSONArray() { } public JSONArray(String s) throws JSONException { }
    public int length() { return 0; } public JSONObject getJSONObject(int i) throws JSONException { return null; } public JSONObject optJSONObject(int i) { return null; }
    public String optString(int i) { return ""; } public String getString(int i) throws JSONException { return ""; }
}''',
}
RUNNER = r'''
package dev.peanuts.mods;
import java.util.*;
public final class DeclinesRun {
    static final String ID = "0100F2C0115B6000";
    static ModFetch.Judged j(boolean zip, String... p) { return ModFetch.judge(Arrays.asList(p), ID, zip); }
    public static void main(String[] a) throws Exception {
        System.out.println(j(true, "M/romfs/a.bin", "M/.disable_gb1click").use);
        System.out.println(j(true, ".Disable_GB1Click", "romfs\\a.bin").use);
        System.out.println(j(false, "M/romfs/a.bin", ".disable_gb1click").use);
        System.out.println(j(true, "romfs/a.bin", ".disable_gb1click_3decker-nx").use);
        System.out.println(j(true, "romfs/a.bin", ".disable_gb1click_another").use);
        System.out.println(j(true, "romfs/a.bin", "romfs/not.disable_gb1click.txt").use);
        System.out.println(j(true, "readme.txt", ".disable_gb1click").use);
        ModFetch.Judged no = j(true, "romfs/a.bin", ".disable_gb1click"), yes = j(true, "romfs/a.bin");
        ModFetch.Mod m = new ModFetch.Mod("m", "", "", "");
        m.files.add(new ModFetch.Download("a.zip", "https://127.0.0.1:1/", "", "", 1, no));
        System.out.println(m.declined() + " " + m.usable().size());
        boolean[] asked = {false};
        try { ModFetch.download(m.files.get(0), null, new java.io.File(a[0], "out.zip"), n -> { asked[0] = true; return true; }); System.out.println("downloaded"); }
        catch (java.io.IOException e) { System.out.println(asked[0] + " " + e.getMessage()); }
        m.files.add(new ModFetch.Download("b.zip", "", "", "", 1, yes));
        System.out.println(m.declined() + " " + m.usable().size());
    }
}
'''


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class AuthorDeclines(unittest.TestCase):
    def test_the_judge_and_the_download(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
            d = Path(t)
            (d / 'org/json').mkdir(parents=True)
            files = []
            for n, s in STUBS.items():
                files.append(d / 'org/json' / (n + '.java'))
                files[-1].write_text('package org.json; ' + s, encoding='utf-8')
            files.append(d / 'DeclinesRun.java')
            files[-1].write_text(RUNNER, encoding='utf-8')
            c = javarun.run(['javac', '-encoding', 'UTF-8', '-sourcepath', os.pathsep.join(map(str, [d] + SRC_PATH)), '-d', str(d / 'c'), *map(str, [MODS / 'ModFetch.java'] + files)], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stdout + c.stderr)
            r = javarun.run(['java', '-cp', str(d / 'c'), 'dev.peanuts.mods.DeclinesRun', str(d)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.split('\n')[:-1], ['DECLINED', 'DECLINED', 'DECLINED', 'DECLINED', 'OK', 'OK', 'NOTHING',
                                                       'true 0', 'false not for apps to download', 'false 1'])

    def test_the_list_says_it_and_offers_the_page(self):
        s = (MODS / 'ModListUi.java').read_text(encoding='utf-8')
        pick = s[s.index('private static void pickMod('):s.index('private static void page(')]
        self.assertIn('m.declined() ? "The author of this mod asks apps not to download it.', pick)
        self.assertIn('setPositiveButton("Open page"', pick)
        self.assertIn('m.declined() ? "Only on its page, as its author asks"', s)


if __name__ == '__main__':
    unittest.main()
