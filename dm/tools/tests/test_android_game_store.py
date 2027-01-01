"""The launcher's stored list of games (Game.java) on the JVM, with GameStoreJvmTest (its header) and small stand-ins for Android's preferences and org.json: one entry that does not read no
longer cuts the list, nor loses the ones after it at the next save, and its text is kept; the list in memory follows every write of another process. Skipped without a JDK."""
import re
import shutil
import tempfile
import unittest
from pathlib import Path
import javarun

REPO = Path(__file__).resolve().parents[3]
MAIN = REPO / 'android/app/src/main/java/dev/nxnative/android'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/GameStoreJvmTest.java'

STUBS = {
    'android/content/Context.java': 'package android.content; public class Context { }',
    'android/util/Log.java': 'package android.util; public final class Log { public static int i(String t, String m) { return 0; } public static int w(String t, String m) { return 0; } }',
    'android/content/SharedPreferences.java': '''package android.content;
import java.util.*;
public class SharedPreferences {
    public static final Map<String, String> DISK = new HashMap<>();   // the file, which every process reads
    public String getString(String k, String none) { String v = DISK.get(k); return v == null ? none : new String(v); }
    public Editor edit() { return new Editor(); }
    public static class Editor {
        private final Map<String, String> m = new HashMap<>();
        public Editor putString(String k, String v) { m.put(k, v); return this; }
        public boolean commit() { DISK.putAll(m); return true; }
    }
}''',
    'dev/nxnative/android/Prefs.java': '''package dev.nxnative.android;
final class Prefs { static android.content.SharedPreferences open(android.content.Context c, String n) { return new android.content.SharedPreferences(); } }''',
    'dev/nxnative/android/PickedNup.java': '''package dev.nxnative.android;
final class PickedNup { static boolean all; static boolean granted(android.content.Context c, java.io.File f) { return all; } }''',
    'dev/nxnative/android/BuildConfig.java': '''package dev.nxnative.android;
public final class BuildConfig { public static final String NX_PROFILES = "", NX_DMSH_VK_CHAIN = "", NX_DMSH_VK_ABI = "", NX_DMSH_VK_ABI_COMPAT = ""; }''',
    'org/json/JSONException.java': 'package org.json; public class JSONException extends Exception { private static final long serialVersionUID = 1; public JSONException(String m) { super(m); } }',
    'org/json/JSONObject.java': '''package org.json;
import java.util.*;
public class JSONObject {
    final Map<String, Object> m = new LinkedHashMap<>();
    private Object get(String k) throws JSONException { Object v = m.get(k); if (v == null) throw new JSONException("No value for " + k); return v; }
    public String getString(String k) throws JSONException { return String.valueOf(get(k)); }
    public JSONObject getJSONObject(String k) throws JSONException { Object v = get(k); if (v instanceof JSONObject) return (JSONObject) v; throw new JSONException(k); }
    public long optLong(String k, long none) { Object v = m.get(k); return v instanceof Long ? (Long) v : none; }
    public JSONObject put(String k, Object v) throws JSONException { m.put(k, v); return this; }
    public JSONObject put(String k, long v) throws JSONException { m.put(k, v); return this; }
    static String text(Object v) { return v instanceof String ? '"' + ((String) v).replace("\\\\", "\\\\\\\\").replace("\\"", "\\\\\\"") + '"' : String.valueOf(v); }
    @Override public String toString() { StringJoiner j = new StringJoiner(",", "{", "}"); m.forEach((k, v) -> j.add(text(k) + ":" + text(v))); return j.toString(); }
}''',
    'org/json/JSONArray.java': '''package org.json;
import java.util.*;
public class JSONArray {
    public static int parsed;
    private final List<Object> l = new ArrayList<>();
    private String s; private int at;
    public JSONArray() { }
    public JSONArray(String text) throws JSONException { parsed++; s = text; Object v = value(); if (!(v instanceof JSONArray) || at != s.length()) throw new JSONException("not an array"); l.addAll(((JSONArray) v).l); }
    private char next() throws JSONException { if (at >= s.length()) throw new JSONException("End of input"); return s.charAt(at++); }
    private Object value() throws JSONException {
        char c = next();
        if (c == '"') { StringBuilder b = new StringBuilder(); while ((c = next()) != '"') b.append(c == '\\\\' ? next() : c); return b.toString(); }
        if (c == '[') { JSONArray a = new JSONArray(); if (s.startsWith("]", at)) { at++; return a; } do a.l.add(value()); while ((c = next()) == ','); if (c != ']') throw new JSONException("]"); return a; }
        if (c == '{') { JSONObject o = new JSONObject(); do { Object k = value(); if (next() != ':') throw new JSONException(":"); o.m.put((String) k, value()); } while ((c = next()) == ','); if (c != '}') throw new JSONException("}"); return o; }
        int from = at - 1; while (at < s.length() && Character.isDigit(s.charAt(at))) at++;
        try { return Long.valueOf(s.substring(from, at)); } catch (NumberFormatException e) { throw new JSONException("value"); }
    }
    public int length() { return l.size(); }
    public Object opt(int i) { return l.get(i); }
    public String optString(int i) { return String.valueOf(l.get(i)); }
    public JSONObject getJSONObject(int i) throws JSONException { if (l.get(i) instanceof JSONObject) return (JSONObject) l.get(i); throw new JSONException("not an object"); }
    public JSONArray put(Object v) { l.add(v); return this; }
    @Override public String toString() { StringJoiner j = new StringJoiner(",", "[", "]"); for (Object v : l) j.add(JSONObject.text(v)); return j.toString(); }
}''',
}


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class GameStore(unittest.TestCase):
    def test_the_stored_list(self):
        with tempfile.TemporaryDirectory(prefix='gamestore_', ignore_cleanup_errors=True) as t:
            tmp = Path(t); stubs = []
            for name, text in STUBS.items():
                p = tmp / 'stub' / name; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(text, encoding='utf-8'); stubs.append(str(p))
            srcs = [str(MAIN / f'{n}.java') for n in ('Game', 'GameList', 'BuildCheck', 'DumpLayout', 'RomfsCheck', 'Frontend', 'Nup', 'Lz4b', 'Nsp', 'Zstd', 'Pack', 'Profile', 'ShaderLibs')]
            r = javarun.run(['javac', '-Xlint:all,-try', '-Werror', '-d', str(tmp / 'classes'), *srcs, str(TEST), *stubs], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = javarun.run(['java', '-cp', str(tmp / 'classes'), 'dev.nxnative.android.GameStoreJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertRegex(r.stdout, r'^ok \d+')


class EveryProcess(unittest.TestCase):
    def test_the_text_is_asked_of_the_file_each_time(self):
        """The list in memory is right only while its text comes from preferences that look at the file again at every opening"""
        game = (MAIN / 'Game.java').read_text(encoding='utf-8')
        stored = re.search(r'private static Stored<Game> stored\(Context c\) \{\n(.*?)\n    \}', game, re.S)[1]
        self.assertTrue(stored.strip().startswith('String text = prefs(c).getString("list", "[]");'), stored)
        self.assertIn('private static SharedPreferences prefs(Context c) { return Prefs.open(c, "games"); }', game)
        self.assertIn('return lock(c).open(() -> c.getSharedPreferences(name, Context.MODE_MULTI_PROCESS)); }', (MAIN / 'Prefs.java').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
