"""3DECKER-NX: Download mods, the list with photos. On the JVM, with a small org.json and GameBanana's answers made here (no network): ModFetch's pages (the
Graphics list, what is not listed, the pause after an error) and ModPhotos (only GameBanana's own pictures, their limits, the cache, no connection). In the
source: one constant takes GameBanana out."""
import os
import re
import shutil
import sys as _sys
import tempfile
import unittest
from pathlib import Path
_sys.path.append(str(Path(__file__).resolve().parents[2] / 'dm/tools/tests'))
import javarun  # noqa: E402  (UTF-8 javac/java and a timeout on every OS)

REPO = Path(__file__).resolve().parents[2]
JAVA = REPO / 'android/app/src/main/java'
MODS = JAVA / 'dev/peanuts/mods'
STUBS = {
    'JSONException': 'public class JSONException extends Exception { private static final long serialVersionUID = 1; public JSONException(String m) { super(m); } }',
    'JSONObject': '''import java.util.*;
public class JSONObject {
    final Map<String, Object> m = new LinkedHashMap<>();
    JSONObject() { }
    public JSONObject(String s) throws JSONException { Object v = new JSONArray.Reader(s).all(); if (!(v instanceof JSONObject)) throw new JSONException("not an object"); m.putAll(((JSONObject) v).m); }
    public JSONArray optJSONArray(String k) { Object v = m.get(k); return v instanceof JSONArray ? (JSONArray) v : null; }
    public JSONObject optJSONObject(String k) { Object v = m.get(k); return v instanceof JSONObject ? (JSONObject) v : null; }
    public String optString(String k) { return optString(k, ""); }
    public String optString(String k, String d) { Object v = m.get(k); return v == null ? d : String.valueOf(v); }
    public long optLong(String k) { Object v = m.get(k); return v instanceof Long ? (Long) v : 0; }
    public long getLong(String k) throws JSONException { if (!(m.get(k) instanceof Long)) throw new JSONException(k); return (Long) m.get(k); }
    public boolean optBoolean(String k) { return optBoolean(k, false); }
    public boolean optBoolean(String k, boolean d) { Object v = m.get(k); return v instanceof Boolean ? (Boolean) v : d; }
    public Iterator<String> keys() { return m.keySet().iterator(); }
}''',
    'JSONArray': '''import java.util.*;
public class JSONArray {
    final List<Object> l = new ArrayList<>();
    JSONArray() { }
    public JSONArray(String s) throws JSONException { Object v = new Reader(s).all(); if (!(v instanceof JSONArray)) throw new JSONException("not an array"); l.addAll(((JSONArray) v).l); }
    public int length() { return l.size(); }
    public JSONObject getJSONObject(int i) throws JSONException { if (l.get(i) instanceof JSONObject) return (JSONObject) l.get(i); throw new JSONException("not an object"); }
    public JSONObject optJSONObject(int i) { return i < l.size() && l.get(i) instanceof JSONObject ? (JSONObject) l.get(i) : null; }
    static final class Reader {
        private final String s; private int at;
        Reader(String s) { this.s = s; }
        Object all() throws JSONException { Object v = value(); ws(); if (at != s.length()) throw new JSONException("more"); return v; }
        private void ws() { while (at < s.length() && s.charAt(at) <= ' ') at++; }
        private char next() throws JSONException { ws(); if (at >= s.length()) throw new JSONException("end"); return s.charAt(at++); }
        private Object value() throws JSONException {
            char c = next();
            if (c == '"') { StringBuilder b = new StringBuilder(); while ((c = s.charAt(at++)) != '"') b.append(c == '\\\\' ? s.charAt(at++) : c); return b.toString(); }
            if (c == '[') { JSONArray a = new JSONArray(); ws(); if (s.charAt(at) == ']') { at++; return a; } do a.l.add(value()); while ((c = next()) == ','); return a; }
            if (c == '{') { JSONObject o = new JSONObject(); ws(); if (s.charAt(at) == '}') { at++; return o; } do { Object k = value(); next(); o.m.put((String) k, value()); } while ((c = next()) == ','); return o; }
            int from = at - 1; while (at < s.length() && ",]} \\n".indexOf(s.charAt(at)) < 0) at++;
            String w = s.substring(from, at);
            if (w.equals("true") || w.equals("false")) return w.equals("true");
            try { return Long.valueOf(w); } catch (NumberFormatException e) { throw new JSONException(w); }
        }
    }
}''',
}
RUNNER = r'''
package dev.peanuts.mods;
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.*;
public final class ModListRun {
    static final String ID = "0100F2C0115B6000", PIC = "https://images.gamebanana.com/img/ss/mods/";
    static final Map<String, byte[]> WEB = new java.util.concurrent.ConcurrentHashMap<>();
    static final List<String> ASKED = Collections.synchronizedList(new ArrayList<>());
    static final Set<String> HEADERS = Collections.synchronizedSet(new TreeSet<>());
    static volatile int status = 200; static volatile String retry;

    static final class Con extends HttpURLConnection {
        private final String k; private boolean follow = true;
        Con(URL u) { super(u); k = u.toString(); }
        @Override public void setInstanceFollowRedirects(boolean b) { follow = b; }
        @Override public void setRequestProperty(String a, String b) { HEADERS.add(a + "=" + b); }
        @Override public int getResponseCode() { if (ASKED.isEmpty() || !ASKED.get(ASKED.size() - 1).equals(k)) ASKED.add(k); if (k.startsWith("https://images.") && follow) throw new AssertionError("follows redirects"); return status != 200 ? status : WEB.containsKey(k) ? 200 : 404; }
        @Override public int getHeaderFieldInt(String n, int d) { return n.equals("Retry-After") && retry != null ? Integer.parseInt(retry) : d; }
        @Override public InputStream getInputStream() { return new ByteArrayInputStream(WEB.get(k)); }
        @Override public void disconnect() { } @Override public boolean usingProxy() { return false; } @Override public void connect() { }
    }
    static void web(String u, String s) { WEB.put(u, s.getBytes(StandardCharsets.UTF_8)); }
    static void check(boolean ok, String what) { if (!ok) throw new AssertionError(what); }

    static String mod(int id, String name, String more, long seen) {
        return ("{'_idRow':" + id + ",'_sName':'" + name + "','_aSubmitter':{'_sName':'Maker " + id + "'},'_aRootCategory':{'_sName':'Textures'},'_nViewCount':" + seen
                + ",'_tsDateAdded':1700000000,'_tsDateUpdated':1750000000,'_aPreviewMedia':{'_aImages':[{'_sBaseUrl':'https://images.gamebanana.com/img/ss/mods','_sFile':'big" + id + ".jpg','_sFile220':'220-90_" + id + ".jpg'}]}" + more + "}").replace('\'', '"');
    }
    static void files(int id, String... paths) {
        web(ModFetch.API + "Mod/" + id + "/DownloadPage", ("{'_aFiles':[{'_idRow':" + id + ",'_sFile':'m" + id + ".zip','_nFilesize':1000,'_sDownloadUrl':'https://gamebanana.com/dl/" + id + "'}]}").replace('\'', '"'));
        web(ModFetch.API + "File/" + id + "/RawFileList", String.join("\n", paths));
    }
    static String list(String of, int total) { return "{\"_aRecords\":[" + of + "],\"_aMetadata\":{\"_nRecordCount\":" + total + "}}"; }
    static String names(ModFetch.Page p) { StringJoiner j = new StringJoiner(","); for (ModFetch.Mod m : p.mods) j.add(m.name); return j.toString(); }

    static byte[] png(int w, int h, int bytes) {
        byte[] b = new byte[Math.max(64, bytes)];
        byte[] top = {(byte) 0x89, 'P', 'N', 'G', 13, 10, 26, 10, 0, 0, 0, 13, 'I', 'H', 'D', 'R', (byte) (w >> 24), (byte) (w >> 16), (byte) (w >> 8), (byte) w, (byte) (h >> 24), (byte) (h >> 16), (byte) (h >> 8), (byte) h};
        System.arraycopy(top, 0, b, 0, top.length);
        return b;
    }

    public static void main(String[] a) throws Exception {
        URL.setURLStreamHandlerFactory(p -> p.equals("https") ? new URLStreamHandler() { @Override protected URLConnection openConnection(URL u) { return new Con(u); } } : null);
        // the names of GameBanana's categories
        for (String s : new String[] {"Textures", "Models and Textures", "Visual Overhaul", "ReShade Presets", "Reshades", "Skins", "Course Skins", "GUIs", "UI", "UI Edits", "Effects", "Weather", "Tilesets"}) check(ModFetch.looks(s), s);
        for (String s : new String[] {"Code Patches", "Gameplay", "Music Packs", "Courses", "Saves", "Other/Misc", "Guides", "Quests", "Game files", "Builds"}) check(!ModFetch.looks(s), s);

        String idx = ModFetch.API + "Mod/Index?_nPerpage=", game = "&_aFilters%5BGeneric_Game%5D=7", sort = "&_sSort=Generic_MostDownloaded";
        String all = mod(1, "Tex", "", 5) + "," + mod(2, "Code", "", 9) + "," + mod(3, "Rated", ",'_bHasContentRatings':true", 9) + "," + mod(4, "Warned", ",'_sInitialVisibility':'warn'", 9) + "," + mod(5, "Both", ",'_sInitialVisibility':'show'", 7) + "," + mod(6, "Plugin", "", 1);
        files(1, "M/romfs/a.bin"); files(2, "M/romfs/a.bin", "M/exefs/main.npdm"); files(3, "romfs/a"); files(4, "romfs/a"); files(5, "Look/romfs/a", "Faster/exefs/subsdk9"); files(6, "romfs/skyline/plugins/x.nro", "romfs/b");
        web(idx + "20&_nPage=1" + game + sort, list(all, 50));
        ModFetch.Page p = ModFetch.page(7, 1, null, false, ID);
        check(names(p).equals("Tex,Code,Both,Plugin") && p.more, "every mod but the sensitive ones: " + names(p));
        check(!p.mods.get(0).usable().get(0).judged.code() && p.mods.get(1).usable().get(0).judged.code() && p.mods.get(3).usable().get(0).judged.code(), "code is said");
        check(p.mods.get(0).photo.equals(PIC + "220-90_1.jpg") && p.mods.get(0).updated == 1750000000L && p.mods.get(0).author.equals("Maker 1") && p.mods.get(0).page.equals("https://gamebanana.com/mods/1"), "photo, date, author, page");
        for (String u : ASKED) check(!u.contains("/3/") && !u.contains("/4/"), "a sensitive mod is not even asked about: " + u);

        // Graphics: the categories about looks, files only, the most seen first
        web(ModFetch.API + "Mod/Categories?_idGameRow=7&_sSort=a_to_z&_bShowEmpty=false", "[{\"_idRow\":70,\"_sName\":\"Textures\",\"_nItemCount\":3},{\"_idRow\":71,\"_sName\":\"Gameplay\",\"_nItemCount\":99},{\"_idRow\":72,\"_sName\":\"GUIs\",\"_nItemCount\":9}]");
        web(idx + "10&_nPage=1" + game + "&_aFilters%5BGeneric_Category%5D=70" + sort, list(mod(1, "Tex", "", 5) + "," + mod(2, "Code", "", 9) + "," + mod(6, "Plugin", "", 1), 3));
        web(idx + "10&_nPage=1" + game + "&_aFilters%5BGeneric_Category%5D=72" + sort, list(mod(5, "Both", "", 7), 1));
        p = ModFetch.page(7, 1, null, true, ID);
        check(names(p).equals("Both,Tex") && !p.more, "graphics: " + names(p));
        ModFetch.Judged j = p.mods.get(0).usable().get(0).judged;
        check(j.roots.size() == 1 && j.roots.get(0).path.equals("Look") && !j.whole, "only the folder of files is taken out of a zip with code beside it");
    }
}
'''
SECOND = RUNNER[:RUNNER.index('    public static void main(')].replace('ModListRun', 'ModPhotosRun') + r'''
    public static void main(String[] a) throws Exception {
        URL.setURLStreamHandlerFactory(p -> p.equals("https") ? new URLStreamHandler() { @Override protected URLConnection openConnection(URL u) { return new Con(u); } } : null);
        for (String s : new String[] {"http://images.gamebanana.com/a.jpg", "https://images.gamebanana.com.evil.example/a.jpg", "https://images.gamebanana.com@evil.example/a.jpg", "https://images.gamebanana.com:8443/a.jpg",
                PIC + "../../a.jpg", PIC + "a.jpg?x=1", PIC + "a.jpg#x", PIC + "a.svg", PIC + "a%2e.jpg", PIC, "", "https://evil.example/a.jpg"}) check(!ModPhotos.ours(s), s);
        check(ModPhotos.ours(PIC + "220-90_65f2.jpg") && ModPhotos.ours(PIC + "220-90_65f2.webp"), "GameBanana's");
        File cache = new File(a[0], "cache");
        WEB.put(PIC + "ok.png", png(220, 124, 2000));
        WEB.put(PIC + "wide.png", png(30000, 30000, 2000));
        WEB.put(PIC + "minus.png", png(-5, 10, 2000));
        WEB.put(PIC + "big.png", png(220, 124, ModPhotos.MAX_BYTES + 1));
        WEB.put(PIC + "text.png", new byte[500]);
        ModPhotos p = new ModPhotos(cache);
        check(p.get(PIC + "ok.png") != null, "a photo");
        check(HEADERS.toString().equals("[User-Agent=3decker-NX]"), "nothing else is sent: " + HEADERS);
        int n = ASKED.size();
        check(p.get(PIC + "ok.png") != null && ASKED.size() == n, "the second time from the cache");
        for (String s : new String[] {"wide.png", "minus.png", "text.png", "big.png"}) check(p.get(PIC + s) == null, s);
        check(new File(cache, "mod_photos").listFiles().length == 1, "only what passed is kept");
        check(p.get("https://evil.example/a.jpg") == null && !ASKED.contains("https://evil.example/a.jpg"), "another host is not asked");
        // the sizes of the three kinds
        byte[] jpg = new byte[64]; byte[] jh = {(byte) 0xff, (byte) 0xd8, (byte) 0xff, (byte) 0xe0, 0, 4, 1, 1, (byte) 0xff, (byte) 0xc0, 0, 11, 8, 0, 124, 0, (byte) 220}; System.arraycopy(jh, 0, jpg, 0, jh.length);
        check(Arrays.equals(ModPhotos.size(jpg), new int[] {220, 124}), "jpeg " + Arrays.toString(ModPhotos.size(jpg)));
        byte[] w = new byte[64]; byte[] wh = "RIFF....WEBPVP8X".getBytes(StandardCharsets.US_ASCII); System.arraycopy(wh, 0, w, 0, 16); w[24] = (byte) 219; w[27] = 123;
        check(Arrays.equals(ModPhotos.size(w), new int[] {220, 124}), "webp");
        check(ModPhotos.size(new byte[] {(byte) 0xff, (byte) 0xd8}) == null, "short");
        // the cap of the cache: the oldest go
        File dir = new File(cache, "mod_photos");
        for (int i = 0; i < 40; i++) { File f = new File(dir, "old" + i); Files.write(f.toPath(), new byte[250 << 10]); f.setLastModified(1000L * (i + 1)); }
        WEB.put(PIC + "new.png", png(220, 124, 2000));
        check(p.get(PIC + "new.png") != null, "new");
        long all = 0; for (File f : dir.listFiles()) all += f.length();
        check(all <= ModPhotos.KEEP_BYTES && !new File(dir, "old0").exists() && new File(dir, "old39").exists(), "the cap: " + all);
        // no answer: a few tries, then none until the list opens again; closed: none
        ModPhotos q = new ModPhotos(cache); status = 500; n = ASKED.size();
        for (int i = 0; i < 20; i++) check(q.get(PIC + "x" + i + ".png") == null, "no answer");
        check(ASKED.size() == n + ModPhotos.MAX_FAILS, "asked " + (ASKED.size() - n));
        check(q.get(PIC + "ok.png") != null, "the cache still shows");
        q = new ModPhotos(cache); q.close(); n = ASKED.size();
        check(q.get(PIC + "y.png") == null && ASKED.size() == n, "closed");

        // the pause
        ModFetch.Backoff b = new ModFetch.Backoff();
        StringBuilder s = new StringBuilder(); long t = 0;
        for (int i = 0; i < 7; i++) { b.fail(t, 0); b.fail(t, 0); s.append(b.left(t)).append(' '); t += b.left(t) * 1000L; check(b.left(t) == 0, "over"); }
        check(s.toString().equals("3 6 12 24 48 60 60 "), s.toString());
        b.ok(); b.fail(t, 0); check(b.left(t) == 3, "anew"); b.fail(t, 9999); check(b.left(t) == 300, "five minutes at most");
        status = 429; retry = "40"; n = ASKED.size();
        try { ModFetch.page(7, 1, null, false, ID); check(false, "no list"); } catch (ModFetch.Wait e) { check(e.seconds >= 39 && e.seconds <= 40, "waits " + e.seconds); }
        check(ASKED.size() == n + 1, "asked once");
        status = 200;
        try { ModFetch.page(7, 1, null, false, ID); check(false, "no list"); } catch (ModFetch.Wait e) { check(ASKED.size() == n + 1, "not asked while it waits"); }
    }
}
'''


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class ModList(unittest.TestCase):
    def go(self, name, src):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
            d = Path(t)
            (d / 'org/json').mkdir(parents=True)
            files = [d / (name + '.java')]
            files[0].write_text(src, encoding='utf-8')
            for n, s in STUBS.items():
                files.append(d / 'org/json' / (n + '.java'))
                files[-1].write_text('package org.json; ' + s, encoding='utf-8')
            c = javarun.run(['javac', '-encoding', 'UTF-8', '-sourcepath', os.pathsep.join(map(str, [d, JAVA, REPO / 'dm/third_party/mistel/java'])), '-d', str(d / 'c'), str(MODS / 'ModFetch.java'), *map(str, files)], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stdout + c.stderr)
            r = javarun.run(['java', '-cp', str(d / 'c'), 'dev.peanuts.mods.' + name, str(d)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_the_pages(self):
        self.go('ModListRun', RUNNER)

    def test_the_photos_and_the_pause(self):
        self.go('ModPhotosRun', SECOND)

    def test_one_constant_takes_it_out(self):
        src = {p.name: p.read_text(encoding='utf-8') for p in JAVA.rglob('*.java')}
        self.assertEqual(len(re.findall(r'boolean GAMEBANANA = ', src['ModFetch.java'])), 1)
        # who asks GameBanana, and who opens the list: nobody else, each behind the constant
        self.assertEqual(sorted(n for n, s in src.items() if re.search(r'"https://[a-z.]*gamebanana\.com', s)), ['ModFetch.java', 'ModPhotos.java'])
        self.assertEqual(sorted(n for n, s in src.items() if re.search(r'\bModListUi\.open\(', s)), ['CheatImportUi.java'])
        self.assertEqual(sorted(n for n, s in src.items() if 'CheatImportUi.downloadMods(' in s), ['ModsSection.java'])
        for name, start in (('ModFetch.java', 'private static byte[] ask('), ('ModFetch.java', 'public static void download('), ('ModPhotos.java', 'public byte[] get('), ('ModListUi.java', 'static void open('),
                            ('CheatImportUi.java', 'public static void downloadMods(')):
            s = src[name]
            self.assertIn('GAMEBANANA', s[s.index(start):][:420], start)
        self.assertEqual(src['ModFetch.java'].count('CheatFetch.get('), 1)
        self.assertIn('else if (dev.peanuts.mods.ModFetch.GAMEBANANA)', src['ModsSection.java'])
        add = src['CheatImportUi.java']
        self.assertLess(add.index('if (ModFetch.GAMEBANANA) {'), add.index('"Download mods"'))
        self.assertFalse([n for n, s in src.items() if 'CookieHandler' in s or 'CookieManager' in s], 'cookies')


if __name__ == '__main__':
    unittest.main()
