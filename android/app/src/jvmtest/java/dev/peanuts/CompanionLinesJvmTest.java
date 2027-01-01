// 3DECKER-NX: two companions of one game, the game version a companion is for, the saved list and the installer, on the JVM (peanuts/tests/test_companion_lines.py)
package dev.peanuts;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.net.URLConnection;
import java.net.URLStreamHandler;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;

import dev.peanuts.settings.CompanionSection;

public final class CompanionLinesJvmTest {
    private static final String ZELDA = "0100F2C0115B6000", WONDER = "010015100B514000", MAIN = "TearsOfTheKingdom", PAD = "TearsOfTheKingdomPurahPad";
    private static final String B143 = "277178B7DBA1B6D4", B120 = "6F32C68DD3BC7D77", FULL143 = B143 + "949a84778d4abc58000000000000000000000000000000000000000000000000".substring(0, 48);
    private static final List<String> LINES = Arrays.asList(MAIN, PAD);
    private static final Map<String, byte[]> WEB = new HashMap<>();
    private static boolean offline;

    private static void eq(Object want, Object got) { if (!String.valueOf(want).equals(String.valueOf(got))) throw new AssertionError("want " + want + ", got " + got); }
    private static void ok(boolean b, String what) { if (!b) throw new AssertionError(what); }

    public static void main(String[] a) throws Exception {
        URL.setURLStreamHandlerFactory(p -> p.startsWith("http") ? new URLStreamHandler() { @Override protected URLConnection openConnection(URL u) { return new Con(u); } } : null);
        File d = new File(a[0]);
        fit();
        lines();
        store(new File(d, "store"));
        catalog(new File(d, "files"));
        installs(new File(d, "packs"), d);
        settles(new File(d, "old"));
        System.out.println("ok");
    }

    // ---- which game version ----

    private static void fit() {
        eq("YES", CompanionFit.says("1.2.0 and 1.4.3", "1.4.3", 720896));
        eq("NO", CompanionFit.says("1.1.0", "1.1.4", 131072));
        eq("YES", CompanionFit.says("v589824 and the base game", "1.0.38233", 589824));
        eq("YES", CompanionFit.says("v589824 and the base game", "1.0.0", 0));
        eq("YES", CompanionFit.says("1.7.9b", "1.7.9b", 524288));
        eq("YES", CompanionFit.says("1.7.3", "1.7.3d", 1));
        eq("YES", CompanionFit.says("3.0.60151a", "3.0.60151", 1));
        eq("YES", CompanionFit.says("1.5", "1.5.0", 1));
        for (String t : new String[] {"1.05", "1.0.0 to 1.0.2", "1.0.3 or newer", "", "without updates, English"}) eq("UNKNOWN", CompanionFit.says(t, "1.0.5", 1));
        eq("UNKNOWN", CompanionFit.says("1.4.3", null, -1));
        eq("UNKNOWN", CompanionFit.says("1.4.3", "?", 1));
        Map<Long, String> names = new HashMap<>();
        names.put(589824L, "1.0.38233"); names.put(327680L, "1.0.5");
        eq("1.0.38233 and the base game", CompanionFit.words("v589824 and the base game", names));
        eq("1.0.5, English", CompanionFit.words("1.0.5 (v327680), English", names));
        eq("v1 or v99999999999999999999", CompanionFit.words("v1 or v99999999999999999999", names));
        List<String> builds = Arrays.asList(B120, B143);
        ok(CompanionFit.takes(builds, FULL143), "16 digits of the whole build");
        ok(CompanionFit.takes(Collections.singletonList(FULL143), B143 + "0000000000000000"), "the whole id against a padded host");
        ok(!CompanionFit.takes(builds, "AAAA" + FULL143.substring(4)), "another build");
        ok(CompanionFit.takes(builds, null) && CompanionFit.takes(Collections.emptyList(), FULL143), "not known: no refusal");
        eq("ABCDEF0123456789", CompanionFit.buildId("X=1\n PN_BUILD_ID=ABCDEF0123456789 \nY=2"));
        eq(null, CompanionFit.buildId("PN_BUILD_ID="));
        Map<Long, Map<String, String>> rows = new LinkedHashMap<>();
        rows.put(0L, Collections.singletonMap("main", "00112233445566778899aabbccddeeff"));
        rows.put(720896L, Collections.singletonMap("main", FULL143.substring(0, 32).toLowerCase(java.util.Locale.ROOT)));
        eq(720896L, CompanionFit.version(rows, FULL143));
        eq(null, CompanionFit.version(rows, "FFFF" + FULL143.substring(4)));
    }

    // ---- lines ----

    private static Catalog.Item item(String title, String pkg, String version, String day) { return new Catalog.Item(title, pkg, version, "https://x/" + pkg + "-" + version, "t", 1, "Game", day, "", null, null); }

    private static void lines() {
        List<Catalog.Item> all = Arrays.asList(item(ZELDA, PAD, "1.0.0-sickops.3", "2026-12-17"), item(ZELDA, MAIN, "1.0.1", "2026-12-17"), item(ZELDA, PAD, "1.0.0-sickops", "2026-11-30"),
                item(ZELDA, MAIN, "1.0.0", "2026-11-26"), item(ZELDA, PAD, "9.0.0", "2027-02-01"));
        List<List<Catalog.Item>> l = CompanionLines.of(all);
        eq(2, l.size());
        eq(MAIN, l.get(0).get(0).packageName);   // the first published, also when the other has a higher number
        eq("1.0.1", l.get(0).get(0).version);
        eq("9.0.0", l.get(1).get(0).version);
        eq("1.0.0-sickops", l.get(1).get(2).version);
        List<Catalog.Item> tops = Arrays.asList(l.get(0).get(0), l.get(1).get(0));
        eq(MAIN, CompanionLines.pick(tops, null, null).packageName);
        eq(PAD, CompanionLines.pick(tops, null, PAD).packageName);
        eq(MAIN, CompanionLines.pick(tops, MAIN, PAD).packageName);   // the one in use stays, whatever was wanted
        eq(null, CompanionLines.pick(Collections.<Catalog.Item>emptyList(), null, null));
        // a file without a name is the named companion's older one, not a second companion
        List<List<Catalog.Item>> old = CompanionLines.of(Arrays.asList(item(WONDER, "DualScreen-" + WONDER, "1.0.0", "2026-10-01"), item(WONDER, "SuperMarioWonderDS", "1.0.1", "2026-11-01")));
        eq(1, old.size());
        eq("SuperMarioWonderDS", old.get(0).get(0).packageName);
        eq(1, CompanionLines.of(Collections.singletonList(item(WONDER, "DualScreen-" + WONDER, "1.0.0", ""))).size());
        eq("Purah Pad", CompanionLines.label(PAD, MAIN));
        eq("Tears Of The Kingdom", CompanionLines.label(MAIN, MAIN));
        eq(PAD, CompanionLines.lineOf(MAIN, "Tears of the Kingdom Purah Pad", LINES));
        eq(MAIN, CompanionLines.lineOf(MAIN, "Tears of the Kingdom companion", LINES));
        eq(null, CompanionLines.lineOf("DualScreen-" + ZELDA, null, LINES));
        ok(CompanionLines.update(tops.get(0), "1.0.0"), "newer");
        for (String have : new String[] {"1.0.1", "1.0.2-test.1", "1.1.0"}) ok(!CompanionLines.update(tops.get(0), have), have);   // a test version from a file is not put back
        ok(!CompanionLines.update(tops.get(0), null), "not installed is no update");
    }

    // ---- the saved list ----

    private static void store(File d) throws Exception {
        File f = new File(d, "list.tsv");
        List<String[]> rows = Arrays.asList(new String[] {"a\tb", "line\nline\\n", null}, new String[] {"", "\\0", "Pokémon\r"});
        ok(CompanionStore.save(f, 1234, rows), "saved");
        CompanionStore.Saved s = CompanionStore.read(f, 3);
        eq(1234L, s.at);
        for (int i = 0; i < 2; i++) eq(Arrays.toString(rows.get(i)), Arrays.toString(s.rows.get(i)));
        ok(!CompanionStore.save(f, 9, Collections.emptyList()), "an empty list");
        eq(1234L, CompanionStore.read(f, 3).at);
        eq(1, d.list().length);   // no half-written file is left
        byte[] b = Files.readAllBytes(f.toPath());
        Files.write(f.toPath(), Arrays.copyOf(b, b.length - 3));
        eq(null, CompanionStore.read(f, 3));
        eq(null, CompanionStore.read(new File(d, "none"), 3));
    }

    private static String release(String tag, String file, boolean pre, String day) {
        return "{\"tag_name\": \"" + tag + "\", \"draft\": false, \"prerelease\": " + pre + ", \"published_at\": \"" + day + "\", \"body\": \"Notes of " + tag + "\", \"assets\": [{\"name\": \"" + file
                + "\", \"size\": 5, \"browser_download_url\": \"https://x/" + file + "\", \"digest\": \"sha256:" + String.join("", Collections.nCopies(64, "a")) + "\"}]}";
    }

    private static void catalog(File files) throws Exception {
        files.mkdirs();
        offline = true;
        Catalog.attach(new android.content.ContextWrapper(null) { @Override public File getFilesDir() { return files; } });
        try { Catalog.fetch(); ok(false, "no list anywhere"); } catch (IOException e) { /* said so */ }
        offline = false;
        WEB.put(Catalog.NAMES, bytes("[{\"titleId\": \"" + ZELDA + "\", \"name\": \"Zelda\"}]"));
        WEB.put(Catalog.RELEASES, bytes("[" + release("pad-3", ZELDA + "-" + PAD + "-1.0.0-sickops.3.dsmod.zip", false, "2026-12-17") + ", " + release("totk-2", ZELDA + "-" + MAIN + "-1.0.2-test.1.dsmod.zip", true, "2026-12-20")
                + ", " + release("totk-1", ZELDA + "-" + MAIN + "-1.0.1.dsmod.zip", false, "2026-12-16") + "]"));
        check("live");
        eq(0L, Catalog.savedAt());
        offline = true;   // no internet: the same list, with its date
        check("saved");
        ok(Catalog.savedAt() > 0, "says it is the saved one");
        offline = false;
        for (String bad : new String[] {"[]", "{\"message\": \"rate limit\"}", "not json"}) {   // GitHub answers with nothing, or badly
            WEB.put(Catalog.RELEASES, bytes(bad));
            check(bad);
            ok(Catalog.savedAt() > 0, bad);
        }
    }

    private static void check(String when) throws IOException {
        List<Catalog.Item> l = Catalog.fetch();
        eq(2, l.size());
        eq(MAIN + " 1.0.1", l.get(0).packageName + " " + l.get(0).version);   // no test version, the first published first: here by date, both are kept
        eq(PAD + " 1.0.0-sickops.3", l.get(1).packageName + " " + l.get(1).version);
        eq("Zelda", l.get(0).gameName);
        eq("Notes of totk-1", l.get(0).notes);
        eq(5L, l.get(0).size);
        ok(l.get(0).sha256 != null && l.get(0).sha256Url == null, when + ": the checksum is kept");
    }

    // ---- the installer: one in use, nothing lost ----

    private static byte[] bytes(String s) { return s.getBytes(StandardCharsets.UTF_8); }

    private static byte[] zip(String title, String name, String version, String... builds) throws IOException {
        ByteArrayOutputStream o = new ByteArrayOutputStream();
        try (ZipOutputStream z = new ZipOutputStream(o)) {
            z.putNextEntry(new ZipEntry("package.json"));
            z.write(bytes("{\"title_id\": \"" + title + "\", \"name\": \"" + name + "\", \"version\": \"" + version + "\", \"min_runtime\": 22}"));
            z.putNextEntry(new ZipEntry("dualscreen/manifest.json"));
            z.write(bytes("{\"title_id\": \"" + title + "\", \"module\": {\"abi\": 1, \"build_ids\": [\"" + String.join("\", \"", builds) + "\"]}}"));
        }
        return o.toByteArray();
    }

    private static Catalog.Item put(String title, String pkg, String name, String version, String... builds) throws Exception {
        byte[] z = zip(title, name, version, builds);
        String url = "https://x/" + pkg + "-" + version;
        WEB.put(url, z);
        StringBuilder sha = new StringBuilder();
        for (byte b : MessageDigest.getInstance("SHA-256").digest(z)) sha.append(String.format("%02x", b));
        return new Catalog.Item(title, pkg, version, url, "t", z.length, "Game", "2026-12-01", "", sha.toString(), null);
    }

    private static String state(File root) { return CompanionSection.packagesFor(root, ZELDA) + " " + Installer.localVersions(root, MAIN) + " " + Installer.localVersions(root, PAD); }

    private static void installs(File root, File cache) throws Exception {
        Catalog.Item main = put(ZELDA, MAIN, "Tears of the Kingdom companion", "1.0.1", B143), old = put(ZELDA, MAIN, "Tears of the Kingdom companion", "1.0.0", B143),
                pad = put(ZELDA, PAD, "Tears of the Kingdom Purah Pad", "1.0.0-sickops.3", B120, B143), wonder = put(WONDER, "SuperMarioWonderDS", "Wonder", "1.0.3", "D4B150B29A931CD3");
        root.mkdirs();
        Installer.install(wonder, root, cache, null, null, false, null);
        try { Installer.install(main, root, cache, null, B120 + "00", false, null); ok(false, "another game version"); }
        catch (Installer.OtherGameVersion e) { eq("[] [] []", state(root)); }
        Installer.install(main, root, cache, null, B120 + "00", true, null);   // the player said yes
        eq("[" + MAIN + "] [1.0.1] []", state(root));
        Installer.install(pad, root, cache, null, FULL143, false, null);   // the other one: one in use, the first kept
        eq("[" + PAD + "] [1.0.1] [1.0.0-sickops.3]", state(root));
        eq(PAD, Installer.inUse(root, LINES));
        Installer.activateLocalVersion(root, MAIN, "1.0.1", FULL143, false, null);   // and back, without a download
        eq("[" + MAIN + "] [1.0.1] [1.0.0-sickops.3]", state(root));
        try { Installer.activateLocalVersion(root, PAD, "1.0.0-sickops.3", "ABCDABCDABCDABCD", false, null); ok(false, "another game version from this device"); }
        catch (Installer.OtherGameVersion e) { eq("[" + MAIN + "] [1.0.1] [1.0.0-sickops.3]", state(root)); }
        Installer.install(old, root, cache, null, FULL143, false, null);
        eq("[" + MAIN + "] [1.0.1, 1.0.0] [1.0.0-sickops.3]", state(root));
        eq("[SuperMarioWonderDS]", CompanionSection.packagesFor(root, WONDER));   // the other games' companions in the same folder stay
        // a download that fails leaves the one in use
        WEB.remove(pad.url);
        try { Installer.install(pad, root, cache, null, FULL143, false, null); ok(false, "no download"); } catch (IOException e) { eq("[" + MAIN + "] [1.0.1, 1.0.0] [1.0.0-sickops.3]", state(root)); }
        // a picked file with any name goes to its own line, and asks before it takes the other's place
        File f = new File(cache, "picked.zip");
        Files.write(f.toPath(), zip(ZELDA, "Tears of the Kingdom Purah Pad", "1.0.0-sickops.4", B143));
        CompanionFile.Info info = CompanionFile.read(f, "my purah pad.zip");
        try { Installer.installFile(f, info, root, ZELDA, "Zelda", false, LINES, FULL143, false, false, null, null); ok(false, "not asked"); }
        catch (Installer.OtherInUse e) { eq("Tears Of The Kingdom, Purah Pad", e.now + ", " + e.next); eq("[" + MAIN + "] [1.0.1, 1.0.0] [1.0.0-sickops.3]", state(root)); }
        eq(PAD, Installer.installFile(f, info, root, ZELDA, "Zelda", false, LINES, FULL143, false, true, null, null).packageName);
        eq("[" + PAD + "] [1.0.1, 1.0.0] [1.0.0-sickops.4, 1.0.0-sickops.3]", state(root));
    }

    /** What earlier versions of the app could leave behind */
    private static void settles(File d) throws Exception {
        // the Purah Pad in the other one's folder
        File root = new File(d, "a");
        folder(new File(root, MAIN), "Tears of the Kingdom Purah Pad", "1.0.0-sickops.3", 2000);
        folder(new File(root, ".peanuts-versions/" + MAIN + "/1.0.1"), "Tears of the Kingdom companion", "1.0.1", 1000);
        folder(new File(root, ".peanuts-versions/" + MAIN + "/1.0.0-sickops.2"), "Tears of the Kingdom Purah Pad", "1.0.0-sickops.2", 500);
        eq(PAD, Installer.settle(root, ZELDA, LINES, null));
        eq("[" + PAD + "] [1.0.1] [1.0.0-sickops.3, 1.0.0-sickops.2]", state(root));
        // Prepare over that folder (BuildService.stepCompanion: settle, then find): the Purah Pad stays the one to update, the usual one is not put over it
        root = new File(d, "prepare");
        folder(new File(root, MAIN), "Tears of the Kingdom Purah Pad", "1.0.0-sickops.3", 2000);
        List<dev.peanuts.build.Companions.Item> all = dev.peanuts.build.Companions.fetch();
        eq(MAIN, dev.peanuts.build.Companions.find(all, ZELDA, root, MAIN).packageName);   // what the lookup alone says
        Installer.settle(root, ZELDA, CompanionLines.names(CompanionLines.ofTitle(all, ZELDA)), null);
        eq(PAD, dev.peanuts.build.Companions.find(all, ZELDA, root, MAIN).packageName);
        eq("[" + PAD + "] [] [1.0.0-sickops.3]", state(root));
        // both in place at once: the last installed stays
        root = new File(d, "b");
        folder(new File(root, MAIN), "Tears of the Kingdom companion", "1.0.1", 1000);
        folder(new File(root, PAD), "Tears of the Kingdom Purah Pad", "1.0.0-sickops.3", 2000);
        eq(PAD, Installer.settle(root, ZELDA, LINES, null));
        eq("[" + PAD + "] [1.0.1] [1.0.0-sickops.3]", state(root));
        eq(PAD, Installer.settle(root, ZELDA, LINES, null));
        // one companion, nothing to put right; none at all
        root = new File(d, "c");
        folder(new File(root, MAIN), "Tears of the Kingdom companion", "1.0.1", 1000);
        eq(MAIN, Installer.settle(root, ZELDA, LINES, null));
        eq("[" + MAIN + "] [1.0.1] []", state(root));
        eq(null, Installer.settle(new File(d, "none"), ZELDA, LINES, null));
    }

    private static void folder(File p, String name, String version, long at) throws IOException {
        new File(p, "dualscreen").mkdirs();
        Files.write(new File(p, "package.json").toPath(), bytes("{\"title_id\": \"" + ZELDA + "\", \"name\": \"" + name + "\", \"version\": \"" + version + "\"}"));
        Files.write(new File(p, "dualscreen/manifest.json").toPath(), bytes("{\"title_id\": \"" + ZELDA + "\"}"));
        File i = new File(p, "installed.json");
        Files.write(i.toPath(), bytes("{\"version\": \"" + version + "\"}"));
        ok(i.setLastModified(at * 1000), "time");
    }

    private static final class Con extends HttpURLConnection {
        Con(URL u) { super(u); }
        private byte[] body() throws IOException {
            byte[] b = offline ? null : WEB.get(url.toString());
            if (b == null) throw new IOException("no internet");
            return b;
        }
        @Override public InputStream getInputStream() throws IOException { return new ByteArrayInputStream(body()); }
        @Override public int getResponseCode() throws IOException { body(); return 200; }
        @Override public String getHeaderField(String n) { return null; }
        @Override public void connect() { }
        @Override public void disconnect() { }
        @Override public boolean usingProxy() { return false; }
    }
}
