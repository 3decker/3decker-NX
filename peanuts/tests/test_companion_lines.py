"""3DECKER-NX: a game with two companions (Tears of the Kingdom: its own and the Purah Pad), each compared with its own line and only one in use; the game version a
companion is for, said before it goes in and never passed over by itself; the list kept on the device for when there is no internet; Update all. On the JVM with the
app's own Catalog, Installer and helpers, a small org.json and answers made here (no network). Skipped without a JDK or android.jar."""
import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.append(str(REPO / 'dm/tools/tests'))
import javarun  # noqa: E402
from test_android_hud import jar  # noqa: E402

JAVA = REPO / 'android/app/src/main/java/dev/peanuts'
TEST = REPO / 'android/app/src/jvmtest/java/dev/peanuts/CompanionLinesJvmTest.java'

JSON = {
    'JSONException': 'public class JSONException extends Exception { public JSONException(String s) { super(s); } }',
    'JSONObject': r'''import java.util.*;
public class JSONObject {
    final Map<String, Object> m = new LinkedHashMap<>();
    public JSONObject() { }
    public JSONObject(String s) throws JSONException { Object v = new JSONArray.Reader(s).all(); if (!(v instanceof JSONObject)) throw new JSONException("not an object"); m.putAll(((JSONObject) v).m); }
    public JSONObject put(String k, Object v) throws JSONException { m.put(k, v); return this; }
    public JSONObject put(String k, boolean v) throws JSONException { m.put(k, v); return this; }
    public boolean has(String k) { return m.containsKey(k); }
    public boolean isNull(String k) { return m.get(k) == null; }
    public JSONArray optJSONArray(String k) { Object v = m.get(k); return v instanceof JSONArray ? (JSONArray) v : null; }
    public JSONObject optJSONObject(String k) { Object v = m.get(k); return v instanceof JSONObject ? (JSONObject) v : null; }
    public String optString(String k) { return optString(k, ""); }
    public String optString(String k, String d) { Object v = m.get(k); return v == null ? d : String.valueOf(v); }
    public int optInt(String k, int d) { Object v = m.get(k); return v instanceof Long ? ((Long) v).intValue() : d; }
    public long optLong(String k) { Object v = m.get(k); return v instanceof Long ? (Long) v : 0; }
    public boolean optBoolean(String k) { return optBoolean(k, false); }
    public boolean optBoolean(String k, boolean d) { Object v = m.get(k); return v instanceof Boolean ? (Boolean) v : d; }
    public String toString(int n) throws JSONException { StringBuilder b = new StringBuilder("{"); for (Map.Entry<String, Object> e : m.entrySet()) { if (b.length() > 1) b.append(", "); b.append('"').append(e.getKey()).append("\": "); if (e.getValue() instanceof String) b.append('"').append(e.getValue()).append('"'); else b.append(e.getValue()); } return b.append("}").toString(); }
}''',
    'JSONArray': r'''import java.util.*;
public class JSONArray {
    final List<Object> l = new ArrayList<>();
    JSONArray() { }
    public JSONArray(String s) throws JSONException { Object v = new Reader(s).all(); if (!(v instanceof JSONArray)) throw new JSONException("not an array"); l.addAll(((JSONArray) v).l); }
    public int length() { return l.size(); }
    public String optString(int i, String d) { return i < l.size() ? String.valueOf(l.get(i)) : d; }
    public JSONObject getJSONObject(int i) throws JSONException { if (l.get(i) instanceof JSONObject) return (JSONObject) l.get(i); throw new JSONException("not an object"); }
    static final class Reader {
        private final String s; private int at;
        Reader(String s) { this.s = s; }
        Object all() throws JSONException { Object v = value(); ws(); if (at != s.length()) throw new JSONException("more"); return v; }
        private void ws() { while (at < s.length() && s.charAt(at) <= ' ') at++; }
        private char next() throws JSONException { ws(); if (at >= s.length()) throw new JSONException("end"); return s.charAt(at++); }
        private Object value() throws JSONException {
            char c = next();
            if (c == '"') { StringBuilder b = new StringBuilder(); while ((c = s.charAt(at++)) != '"') b.append(c == '\\' ? s.charAt(at++) : c); return b.toString(); }
            if (c == '[') { JSONArray a = new JSONArray(); ws(); if (s.charAt(at) == ']') { at++; return a; } do a.l.add(value()); while ((c = next()) == ','); return a; }
            if (c == '{') { JSONObject o = new JSONObject(); ws(); if (s.charAt(at) == '}') { at++; return o; } do { Object k = value(); next(); o.m.put((String) k, value()); } while ((c = next()) == ','); return o; }
            int from = at - 1; while (at < s.length() && ",]} \n".indexOf(s.charAt(at)) < 0) at++;
            String w = s.substring(from, at);
            if (w.equals("true") || w.equals("false")) return w.equals("true");
            try { return Long.valueOf(w); } catch (NumberFormatException e) { throw new JSONException(w); }
        }
    }
}''',
}
LOG = 'package android.util; public class Log { public static int w(String t, String m) { return 0; } public static int i(String t, String m) { return 0; } }'
CONTEXT = 'package android.content; public class ContextWrapper extends Context { public ContextWrapper(Context c) { } }'


def read(name):
    return (JAVA / name).read_text(encoding='utf-8')


@unittest.skipUnless(shutil.which('javac') and jar(), 'no JDK or android.jar')
class Jvm(unittest.TestCase):
    def test_jvm(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
            d = Path(t)
            files = []

            def put(name, text):
                p = d / 'src' / name
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(text, encoding='utf-8')
                files.append(p)
            for n, s in JSON.items():
                put(f'org/json/{n}.java', 'package org.json; ' + s)
            put('android/util/Log.java', LOG)
            # android.jar's classes throw when they run: the few the code under test meets are made here
            put('android/content/Context.java', 'package android.content; public abstract class Context { public static final String ACTIVITY_SERVICE = "activity"; public java.io.File getFilesDir() { return null; } '
                                                'public String getPackageName() { return ""; } public Object getSystemService(String n) { return null; } }')
            put('android/content/ContextWrapper.java', CONTEXT)
            put('dev/peanuts/Companion.java', 'package dev.peanuts; public final class Companion { static final String TAG = "peanuts"; }')
            # CompanionSection's reading of the folders, as it is, without its rows
            sec = read('settings/CompanionSection.java')
            part = sec[sec.index('    public static String packageFor('):sec.index('    public static String secondScreen(')]
            put('dev/peanuts/settings/CompanionSection.java', 'package dev.peanuts.settings; import java.io.File; import java.io.IOException; import java.util.List; public final class CompanionSection {\n' + part + '}')
            files += [JAVA / (n + '.java') for n in ('Catalog', 'CompanionFile', 'CompanionFit', 'CompanionLines', 'CompanionStore', 'Installer', 'build/Companions')] + [TEST]
            c = javarun.run(['javac', '-encoding', 'UTF-8', '-cp', str(jar()), '-d', str(d / 'c'), *map(str, files)], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stdout + c.stderr)
            r = javarun.run(['java', '-cp', str(d / 'c') + os.pathsep + str(jar()), 'dev.peanuts.CompanionLinesJvmTest', str(d / 'work')], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(r.stdout.strip(), 'ok')


class Wiring(unittest.TestCase):
    def test_nobody_puts_one_in_for_another_version_unasked(self):
        """Every install says whether the player was asked; the build and Update all never say yes by themselves"""
        build = read('build/BuildService.java')
        step = build[build.index('private void stepCompanion('):build.index('private static String companionStep(')]
        self.assertIn('CompanionGame.of(this, r.titleId).build, false, null)', step)
        self.assertIn('catch (dev.peanuts.Installer.OtherGameVersion e)', step)
        find = step.index('Companions.find(catalog, r.titleId, root, r.companionPackage)')
        self.assertLess(step.index('dev.peanuts.Installer.settle(root, r.titleId, '), find)   # before the lookup: one left in the other's folder is found as itself
        cat = read('CatalogActivity.java')
        every = cat[cat.index('private void updateAll('):cat.index('private void render()')]
        self.assertIn('CompanionGame.of(this, n.game.titleId).build, false, this)', every)
        self.assertNotIn('true, this)', every)
        for name in ('CatalogActivity.java', 'settings/CompanionSection.java', 'ui/CompanionVersions.java'):
            src = read(name)
            self.assertIn('askOtherVersion(', src, name)
            self.assertIn('askChange(', src, name)

    def test_updates_are_newer_versions_of_the_same_line(self):
        cat = read('CatalogActivity.java')
        self.assertNotIn('installed.equals(item.version)', cat)
        self.assertEqual(cat.count('CompanionLines.update('), 2)
        self.assertNotIn('companion.version.equals(installed)', read('ui/GameSheet.java'))

    def test_one_place_swaps(self):
        """swap() is only reached through activate(), which files the game's other companion away first"""
        inst = read('Installer.java')
        self.assertEqual(len(re.findall(r'(?<![\w.])swap\(root', inst)), 1)
        self.assertEqual(len(re.findall(r'(?<![\w.])activate\(root', inst)), 2)

    def test_no_prerelease(self):
        self.assertIn('if (r.optBoolean("draft") || r.optBoolean("prerelease")) continue;', read('Catalog.java'))

    def test_a_failed_fetch_keeps_the_library_s_list(self):
        lib = read('ui/Library.java')
        at = lib.index('List<CompanionPort.Item> c = CompanionPort.fetch();')
        self.assertLess(lib.index('if (c.isEmpty()) return;', at), lib.index('catalog = c; catalogFetched = true;', at))


if __name__ == '__main__':
    unittest.main()
