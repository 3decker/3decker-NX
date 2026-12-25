package dev.nxnative.android;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.HashMap;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * The one GPU driver store (DriverStore, DriverZip.importFolder) on the JVM, run by dm/tools/tests/test_android_driver_store.py: content hashes (dot files left
 * out), an import that finds an identical driver instead of copying, an import whose name is taken by another driver (-2, never a replacement), a folder that is
 * not a driver refused with the store unchanged, Switch 2's old store moved in (free names moved, same name and content dropped with its stamp kept, same name
 * and other content renamed -s2 and reported for the picks), the picks rewritten, an emulator's folder mirrored (hard links where they can be made) and
 * cleared, Dolphin's GFX.ini and Cemu's settings.xml edited in place, and the pick-applied rule. Prints "ok &lt;n&gt;" and exits 0, or the first failure and exits 1.
 */
public final class DriverStoreJvmTest {
    private static int n;

    static void check(boolean ok, String what) {
        if (!ok) throw new AssertionError(what);
        n++;
    }

    static String[] meta(byte[] json) {
        String s = new String(json, StandardCharsets.UTF_8).trim();
        if (!s.startsWith("{")) return null;
        return new String[] {field(s, "name"), field(s, "libraryName")};
    }

    static String field(String s, String k) {
        Matcher m = Pattern.compile("\"" + k + "\"\\s*:\\s*\"([^\"]*)\"").matcher(s);
        return m.find() ? m.group(1) : "";
    }

    static File driver(File dir, String name, String lib, String body) throws IOException {
        dir.mkdirs();
        Files.write(new File(dir, "meta.json").toPath(), ("{\"name\": \"" + name + "\", \"libraryName\": \"" + lib + "\"}").getBytes(StandardCharsets.UTF_8));
        Files.write(new File(dir, lib).toPath(), body.getBytes(StandardCharsets.UTF_8));
        return dir;
    }

    static String read(File f) throws IOException { return new String(Files.readAllBytes(f.toPath()), StandardCharsets.UTF_8); }

    public static void main(String[] args) throws Exception {
        File work = new File(args[0]);
        File root = new File(work, "files/gpu_drivers");
        root.mkdirs();
        DriverZip.MetaReader m = DriverStoreJvmTest::meta;

        // hash: the content, not the folder's name or a stamp
        File a = driver(new File(root, "Turnip_A"), "Turnip A", "libvulkan_freedreno.so", "AAAA");
        File other = driver(new File(work, "elsewhere/x"), "Turnip A", "libvulkan_freedreno.so", "AAAA");
        Files.write(new File(other, ".bundled").toPath(), "7".getBytes(StandardCharsets.UTF_8));
        check(DriverStore.hash(a) != null && DriverStore.hash(a).equals(DriverStore.hash(other)), "same files, same hash (dot file left out)");
        File diff = driver(new File(work, "elsewhere/y"), "Turnip A", "libvulkan_freedreno.so", "BBBB");
        check(!DriverStore.hash(a).equals(DriverStore.hash(diff)), "other bytes, other hash");

        // adopt: an identical driver is found, nothing copied
        Map<String, String> known = DriverStore.byHash(root);
        check(known.size() == 1, "one driver in the store");
        check(DriverStore.adopt(root, other, null, m, known).equals("Turnip_A"), "identical driver found by content");
        check(root.list().length == 1, "nothing copied for an identical driver");
        // adopt: same name, other content: imported beside it, never replacing it
        String got = DriverStore.adopt(root, diff, null, m, known);
        check(got.equals("Turnip_A-2"), "a taken name gets -2: " + got);
        check(read(new File(root, "Turnip_A/libvulkan_freedreno.so")).equals("AAAA"), "the installed driver of that name is unchanged");
        check(read(new File(root, "Turnip_A-2/libvulkan_freedreno.so")).equals("BBBB"), "the import has its own bytes");
        check(new File(diff, "meta.json").isFile(), "the source is left where it was");
        check(DriverStore.adopt(root, diff, null, m, known).equals("Turnip_A-2"), "a second import of it finds the first");
        // not a driver: refused, the store unchanged
        File bad = new File(work, "elsewhere/bad");
        bad.mkdirs();
        Files.write(new File(bad, "meta.json").toPath(), "{\"name\": \"Bad\", \"libraryName\": \"libmissing.so\"}".getBytes(StandardCharsets.UTF_8));
        int before = root.list().length;
        try { DriverStore.adopt(root, bad, null, m, known); check(false, "a folder without its library must be refused"); }
        catch (IOException e) { check(e.getMessage().contains("libmissing.so"), "the reason names the library: " + e.getMessage()); }
        check(root.list().length == before && !new File(root, DriverZip.IMPORTING).exists(), "a refused import leaves no folder");
        check(!DriverStore.isDriver(bad, m) && DriverStore.isDriver(a, m), "isDriver");
        check(DriverStore.library(a, m).equals("libvulkan_freedreno.so"), "library");

        // Switch 2's old store moved in
        File s2 = new File(work, "files/s2/gpu_drivers");
        driver(new File(s2, "Turnip_c5ef4bd_universal_oq"), "Turnip bundled", "libvulkan_freedreno.so", "THOR");
        Files.write(new File(s2, "Turnip_c5ef4bd_universal_oq/.bundled").toPath(), "300".getBytes(StandardCharsets.UTF_8));
        driver(new File(s2, "Turnip_A"), "Turnip A", "libvulkan_freedreno.so", "AAAA");   // the same driver Switch 1 has
        Files.write(new File(s2, "Turnip_A/.bundled").toPath(), "301".getBytes(StandardCharsets.UTF_8));
        driver(new File(s2, "Turnip_A-2"), "Turnip A", "libvulkan_freedreno.so", "CCCC");   // same name as the import above, other bytes
        new File(s2, ".installing").mkdirs();
        Map<String, String> renames = DriverStore.moveInto(s2, root, m);
        check(new File(root, "Turnip_c5ef4bd_universal_oq/libvulkan_freedreno.so").isFile(), "a free name is moved in");
        check(read(new File(root, "Turnip_c5ef4bd_universal_oq/.bundled")).equals("300"), "its stamp comes along");
        check(!new File(s2, "Turnip_c5ef4bd_universal_oq").exists() && !new File(s2, "Turnip_A").exists(), "moved and dropped folders leave the old store");
        check(read(new File(root, "Turnip_A/.bundled")).equals("301"), "a dropped duplicate's stamp is kept on the store's copy");
        check(!renames.containsKey("Turnip_A") && !renames.containsKey("Turnip_c5ef4bd_universal_oq"), "kept names are not renames");
        check("Turnip_A-2-s2".equals(renames.get("Turnip_A-2")), "same name, other bytes: -s2 " + renames);
        check(read(new File(root, "Turnip_A-2-s2/libvulkan_freedreno.so")).equals("CCCC"), "renamed with its own bytes");
        check(read(new File(root, "Turnip_A-2/libvulkan_freedreno.so")).equals("BBBB"), "the store's driver of that name unchanged");
        check(DriverStore.moveInto(s2, root, m).isEmpty(), "a second move finds nothing");
        // the picks follow
        check(DriverStore.renamed("Turnip_A-2", renames).equals("Turnip_A-2-s2"), "a pick of a renamed folder follows it");
        check(DriverStore.renamed("Turnip_A", renames).equals("Turnip_A"), "other picks stay");
        check(DriverStore.renamed(null, renames) == null, "no pick stays none");

        // mirror into an emulator's folder (Dolphin's Extracted, Azahar's gpu_driver_3ds), then clear it
        File ext = new File(work, "files/dolphin/GPUDrivers/Extracted");
        ext.mkdirs();
        Files.write(new File(ext, "old.so").toPath(), "OLD".getBytes(StandardCharsets.UTF_8));
        int copied = DriverStore.mirror(new File(root, "Turnip_c5ef4bd_universal_oq"), ext);
        check(!new File(ext, "old.so").exists(), "the folder emptied first");
        check(read(new File(ext, "libvulkan_freedreno.so")).equals("THOR") && new File(ext, "meta.json").isFile(), "the driver's files are there");
        check(!new File(ext, ".bundled").exists(), "a stamp is not mirrored");
        if (copied == 0) check(Files.isSameFile(new File(ext, "libvulkan_freedreno.so").toPath(), new File(root, "Turnip_c5ef4bd_universal_oq/libvulkan_freedreno.so").toPath()), "hard-linked");
        DriverZip.deleteTree(ext);   // the emulator's own uninstall: the store's copy stays
        check(read(new File(root, "Turnip_c5ef4bd_universal_oq/libvulkan_freedreno.so")).equals("THOR"), "deleting the emulator's copy keeps the store's");
        ext.mkdirs();
        DriverStore.mirror(a, ext);
        DriverStore.clear(ext);
        check(ext.isDirectory() && ext.list().length == 0 && new File(a, "libvulkan_freedreno.so").isFile(), "clear empties the folder only");

        // Dolphin's GFX.ini
        String ini = "[Hardware]\nVSync = True\n[Settings]\nInternalResolution = 2\nDriverLibName = libold.so\n[Enhancements]\nMaxAnisotropy = 0\n";
        String ini2 = DriverStore.iniSet(ini, "Settings", "DriverLibName", "libvulkan_freedreno.so");
        check(ini2.equals(ini.replace("DriverLibName = libold.so", "DriverLibName = libvulkan_freedreno.so")), "replaced in place: " + ini2);
        check("libvulkan_freedreno.so".equals(DriverStore.iniGet(ini2, "Settings", "DriverLibName")), "iniGet");
        String ini3 = DriverStore.iniSet("[Settings]\r\nInternalResolution = 2\r\n[Enhancements]\r\nMaxAnisotropy = 0\r\n", "Settings", "DriverLibName", "");
        check(ini3.equals("[Settings]\r\nInternalResolution = 2\r\nDriverLibName = \r\n[Enhancements]\r\nMaxAnisotropy = 0\r\n"), "added at the section's end, CRLF kept: " + ini3);
        check("".equals(DriverStore.iniGet(ini3, "Settings", "DriverLibName")), "an empty value reads empty");
        check(DriverStore.iniSet("", "Settings", "DriverLibName", "x.so").equals("[Settings]\nDriverLibName = x.so\n"), "a new file");
        check(DriverStore.iniSet("[Hardware]\nVSync = True", "Settings", "DriverLibName", "x.so").equals("[Hardware]\nVSync = True\n[Settings]\nDriverLibName = x.so\n"), "a new section");
        check(DriverStore.iniGet("[Hardware]\nDriverLibName = no\n", "Settings", "DriverLibName") == null, "another section's key is not read");

        // Cemu's settings.xml
        String xml = "<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n<content>\n    <logflag>0</logflag>\n    <custom_driver_path>/old/path</custom_driver_path>\n</content>\n";
        String xml2 = DriverStore.xmlSet(xml, "content", "custom_driver_path", "/data/files/gpu_drivers/Turnip & co");
        check(xml2.equals(xml.replace("/old/path", "/data/files/gpu_drivers/Turnip &amp; co")), "replaced and escaped: " + xml2);
        check("/data/files/gpu_drivers/Turnip & co".equals(DriverStore.xmlGet(xml2, "custom_driver_path")), "xmlGet unescapes");
        String xml3 = DriverStore.xmlSet("<?xml version=\"1.0\"?>\n<content>\n    <logflag>0</logflag>\n    <custom_driver_path/>\n</content>\n", "content", "custom_driver_path", "/p");
        check(xml3.contains("<custom_driver_path>/p</custom_driver_path>") && !xml3.contains("<custom_driver_path/>"), "an empty element filled: " + xml3);
        String xml4 = DriverStore.xmlSet("<?xml version=\"1.0\"?>\n<content>\n    <logflag>0</logflag>\n</content>\n", "content", "custom_driver_path", "");
        check(xml4.equals("<?xml version=\"1.0\"?>\n<content>\n    <logflag>0</logflag>\n    <custom_driver_path></custom_driver_path>\n</content>\n"), "added before </content>: " + xml4);
        check("".equals(DriverStore.xmlGet(xml4, "custom_driver_path")), "an empty path reads empty");
        check(DriverStore.xmlSet("<other/>", "content", "custom_driver_path", "/p") == null, "no <content>: nothing written");
        check(DriverStore.xmlGet("<content></content>", "custom_driver_path") == null, "absent reads null");

        // the pick-applied rule
        check(DriverStore.pending(null, null) == null && DriverStore.pending(null, "x") == null, "no pick: the emulator's own setting, never touched");
        check("x".equals(DriverStore.pending("x", null)) && "x".equals(DriverStore.pending("x", "y")), "a new pick is applied");
        check(DriverStore.pending("x", "x") == null, "an applied pick is not applied again");
        // one driver for the other consoles too: only where the player never chose one; an undo leaves each as it was
        int free = DriverStore.FREE, same = DriverStore.SAME, own = DriverStore.OWN;
        check(DriverStore.shareState(null, "x", false, false, null) == free, "never chosen: may take it");
        check(DriverStore.shareState(null, "x", true, false, null) == own, "chosen in the emulator's own screen: kept");
        check(DriverStore.shareState("y", "x", false, false, "y") == own && DriverStore.shareState(":system", "x", false, false, null) == own, "chosen here, System too: kept");
        check(DriverStore.shareState("x", "x", true, false, "x") == same, "has it already");
        check(DriverStore.shareState(":system", "x", false, true, ":system") == free && DriverStore.shareState(":system", "x", true, true, null) == free, "after an undo, taken by the emulator or not yet");
        check(DriverStore.shareState(":system", "x", true, true, ":system") == own, "after an undo the player picked one in the emulator");
        check(DriverStore.unshared("x", "x", false, false, ":system") == null, "undone before the emulator took it: as before");
        check(":system".equals(DriverStore.unshared("x", "x", true, true, ":system")), "undone after: the app's driver is taken out");
        check(DriverStore.unshared("x", "x", true, false, ":system") == null, "undone after the player picked another in the emulator: that one stays");
        check("y".equals(DriverStore.unshared("y", "x", true, true, ":system")), "undone after another pick here: that pick stays");

        // a name map for the pickers' values
        Map<String, String> r = new HashMap<>();
        r.put("a", "b");
        check(DriverStore.renamed(":system", r).equals(":system"), "System stays");
        System.out.println("ok " + n);
    }
}
