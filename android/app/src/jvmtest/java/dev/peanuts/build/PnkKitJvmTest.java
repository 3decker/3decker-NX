// PnkKit on the JVM (peanuts/tests/test_pnk_kit.py compiles it with test_kits.py's stand-ins): a made-up .pnk kit refused with the switch off, taken as an
// unsigned kit with it on, every refusal, and a game it adds. "bundled": an app that takes no kit files. "rows": KitRow's row of each game folder named.
package dev.peanuts.build;

import android.content.Context;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.function.Function;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;

public final class PnkKitJvmTest {
    static final String ID = "0100000000010000", NEW = "0100000000AAA000", G = Kits.KIT_GAMES + ID + "/";
    static final String OWN = "title_id\t" + ID + "\nname\tThe APK's\naspect_plan\t00\tnop\tm0x1\t00000000\n";
    static Context c;
    static String table;
    static Function<String, Map<String, byte[]>> apk;

    private static void check(boolean ok, String what) { if (!ok) throw new AssertionError(what); }

    static String toml(String id, String more) {
        return "format = \"pnk/1\"\ntitle_id = \"" + id + "\"\nname = \"A Made Up Game\"  # a comment\nversion = \"1.2.0\"\n\n[abi]\nshader_chain = 2\n" + more
                + "\n[builds.\"1.0.0\"]\nshaders = \"base\"\n\n[capabilities]\nruntime_tuning = true\ntyped_patches = false\n";
    }

    /** A .pnk kit: kit.toml, profile/game.tsv and a shader table, then name/text pairs that replace or add files */
    static byte[] pnk(String id, String toml, String game, String... more) throws IOException {
        Map<String, byte[]> files = new LinkedHashMap<>();
        files.put("kit.toml", toml.getBytes(StandardCharsets.UTF_8));
        files.put("kit.sig", new byte[] {1, 2, 3});
        files.put("profile/game.tsv", game.getBytes(StandardCharsets.UTF_8));
        files.put("profile/runtime.toml", "x = 1\n".getBytes(StandardCharsets.UTF_8));
        files.put("shaders/base/shader_map.tsv", "a\tb\tc\t0123456789abcdef\n".getBytes(StandardCharsets.UTF_8));
        files.put("seeds/vk_prewarm.bin", new byte[] {4, 5});
        for (int i = 0; i < more.length; i += 2) files.put(more[i], more[i + 1].getBytes(StandardCharsets.ISO_8859_1));
        ByteArrayOutputStream b = new ByteArrayOutputStream();
        try (ZipOutputStream z = new ZipOutputStream(b)) {
            for (Map.Entry<String, byte[]> e : files.entrySet()) { z.putNextEntry(new ZipEntry(e.getKey())); z.write(e.getValue()); }
        }
        return b.toByteArray();
    }

    static Kits.Taken take(byte[] file) throws IOException { return Kits.importFile(c, new ByteArrayInputStream(file), apk, table); }

    static String said(byte[] file) {
        try { take(file); return ""; } catch (IOException e) { return e.getMessage(); }
    }

    static void refused(byte[] file, String words, String what) {
        String s = said(file);
        check(s.contains(words) && s.contains("Nothing was changed"), what + ": " + s);
        String[] left = Kits.dir(c).list((d, n) -> n.startsWith(Kits.PENDING) || n.startsWith("part-") || n.startsWith("unsigned-0"));
        check(left == null || left.length == 0, what + ": something was kept");
    }

    public static void main(String[] args) throws Exception {
        if (args[0].equals("rows")) { rows(args); return; }
        File root = new File(args[1]);
        c = new Context();
        c.files = new File(root, "files");
        Kits.attach(c);
        String[] cols = new String[59];
        Arrays.fill(cols, "");
        cols[0] = ID; cols[1] = "The APK's"; cols[4] = "1 @1.0.0 main=00";
        table = String.join("\t", cols);
        apk = id -> { Map<String, byte[]> m = new LinkedHashMap<>(); m.put(Kits.KIT_GAMES + id + "/game.tsv", OWN.getBytes(StandardCharsets.UTF_8)); return m; };
        String newGame = "title_id\t" + NEW + "\nprogram_id\t" + NEW + "\nname\tA Made Up Game\nbuild\tv0\t1.0.0\tmain=00112233445566778899aabbccddeeff\n"
                + "modules\tmain sdk\nromfs_marker\tData\nmem_reserve\t0x440000000\nmem_alias\t0x400000000\n";
        byte[] known = pnk(ID, toml(ID, ""), OWN.replace("The APK's", "Changed"));
        byte[] added = pnk(NEW, toml(NEW, "needs = [\n  \"kit.options\",\n]\n"), newGame);
        if (args[0].equals("bundled")) {
            refused(added, "does not take build kit files", "bundled, a .pnk");
            check(said(added).contains("Peanuts kit") && said(added).contains(NEW) && !said(added).contains("Settings"), "no setting to point at: " + said(added));
            System.out.println("ok");
            return;
        }

        // the switch off: what it is, of which game, where the setting is; the same for an old .zip of a game the app lacks
        for (byte[] f : new byte[][] {known, added}) refused(f, "Settings › App › Build kits", "switch off");
        check(said(added).contains("Peanuts kit (.pnk) of A Made Up Game (" + NEW + ")"), "what and which: " + said(added));
        byte[] oldZip = KitsJvmTest.zip("kit.tsv", "format\t1\ntitle_id\t" + NEW + "\n", Kits.KIT_GAMES + NEW + "/game.tsv", "name\tOld Kit Game\n");
        refused(oldZip, "Settings › App › Build kits", "an old .zip of a game the app lacks");
        check(said(oldZip).contains("Old Kit Game") && said(oldZip).contains(NEW), "names it: " + said(oldZip));

        check(Kits.allowUnsigned(c, true), "on");
        Kits.Taken t = take(known);
        check(t.ask != null && !t.checked && !t.unsigned && !t.ask.adds && t.ask.titleId.equals(ID) && t.ask.version.equals("1.2.0")
                && t.ask.source.startsWith("Peanuts kit") && t.ask.source.endsWith("signature not checked"), "asked, labelled unsigned");
        check(!Kits.isUnsigned(c, ID), "not used before the yes");
        Kits.acceptUnsigned(c, t.ask.sha256, table);
        Map<String, byte[]> in = Kits.entries(Kits.unsigned(c, ID), new java.util.HashSet<>(Arrays.asList("kit.tsv", G + "game.tsv", G + "shader_map.tsv",
                "profiles/" + ID + ".seed", G + "runtime.toml", "kit.sig")));
        check(in.size() == 4 && !in.containsKey("kit.sig") && !in.containsKey(G + "runtime.toml"), "the .zip it was made into: " + in.keySet());
        check(take(known).unsigned, "the same file again: the yes is remembered");
        File kpack = new File(root, "kpack");
        kpack.mkdirs();
        Kits.keep(c, ID, kpack);
        String record = new String(Files.readAllBytes(Kits.kept(kpack, Kits.RECORD).toPath()), StandardCharsets.UTF_8);
        check(record.matches("(?s).*\nshader_inputs\t[0-9a-f]{12}\n.*"), "the pack records the shader tables it was built from: " + record);
        Kits.removeUnsigned(c);

        String k = toml(ID, "");
        refused(pnk(ID, k, OWN.replace("00000000", "11111111")), "game's code: aspect_plan", "a changed code row");
        refused(pnk(ID, k, OWN + "game_env\tA=1\ncheats\tx\n"), "game's code: cheats, game_env", "added code rows, all named");
        refused(pnk(ID, k, "title_id\t" + ID + "\n"), "aspect_plan", "a dropped code row");
        refused(pnk(ID, k, OWN + "device_api\t1\n"), "cannot build with: device_api", "a key the packer stops at");
        refused(pnk(ID, k, OWN + "baseline\t99\n"), "cannot build with: baseline", "a newer baseline");
        refused(pnk(ID, k, OWN.replace("title_id\t" + ID, "title_id\t" + NEW)), "title_id", "another game's game.tsv");
        refused(pnk(ID, k, OWN, "profile/patches.tsv", "format\t1\n"), "patches.tsv is not the app's own", "patch tables");
        refused(pnk(ID, k, OWN, "profile/patches.py", "x"), "holds code", "Python");
        refused(pnk(ID, k, OWN, "profile/patches.toml", "x"), "holds code", "typed patches");
        refused(pnk(ID, k, OWN, "readers/a.tsv", "x"), "holds code", "readers");
        refused(pnk(ID, k, OWN, "shaders/base/game.tsv", "x"), "holds code", "a second game.tsv");
        refused(pnk(ID, k.replace("typed_patches = false", "typed_patches = true"), OWN), "typed_patches", "a capability");
        refused(pnk(ID, toml(ID, "needs = [\"kit.magic\"]\n"), OWN), "does not have: kit.magic", "a feature it lacks");
        refused(pnk(ID, toml(ID, "needs = [\"kit.options\"]\n"), OWN), "kit.options", "a game the app has keeps its row: the feature would do nothing");
        refused(pnk(ID, k.replace("shaders = \"base\"", "shaders = \"base+v2\""), OWN), "split by game version", "shader sets");
        refused(pnk(ID, k, OWN, "shaders/v2/shader_map.tsv", "x"), "split by game version", "a second shader folder");
        for (String bad : new String[] {"profile/../x.tsv", "/x.tsv", "profile\\x.tsv"})
            refused(pnk(ID, k, OWN, bad, "x"), "outside its folder", "the path " + bad);
        refused(pnk(ID, k, OWN, "PROFILE/game.tsv", OWN), "damaged", "twice in another case");
        refused(pnk(ID, k, OWN, "profile/game.tsv", "name\t\u00c3(\n"), "damaged", "not UTF-8");
        refused(pnk(ID, "format = \"pnk/2\"\ntitle_id = \"" + ID + "\"\n", OWN), "damaged", "another format");
        refused(pnk(ID, k, OWN, "shaders/base/shader_map.tsv", "\0".repeat((int) Kits.MAX_HELD + 1)), "too large", "a zip bomb");
        refused(pnk(NEW, toml(NEW, ""), newGame + "cheats\tx\n"), "game's code: cheats", "a new game has no code rows");
        refused(pnk(NEW, toml(NEW, ""), newGame.replace("mem_reserve", "xx")), "lacks rows a new game needs: mem_reserve", "a new game without its memory");
        refused(pnk(NEW, toml(NEW, ""), newGame, "profile/patches.tsv", "format\t1\n"), "patches.tsv is not the app's own", "a new game brings no patch tables");

        // a game the app lacks: added after the yes, its profile.bin made on the phone
        Kits.Taken a = take(added);
        check(a.ask != null && a.ask.adds && a.ask.name.equals("A Made Up Game"), "a new game is asked about");
        Kits.acceptUnsigned(c, a.ask.sha256, table);
        String index = Kits.index(table);
        check(index.startsWith(table + "\n" + NEW + "\tA Made Up Game\t1\t") && index.split("\n")[1].split("\t", -1).length == 59, "listed: " + index);
        String[] ran = new String[2];
        PnkKit.Tool tool = (name, argv, log) -> {
            ran[0] = name; ran[1] = argv[1];
            try { Files.write(new File(argv[2]).toPath(), new byte[] {'P', 'N', 'P', 'R'}); } catch (IOException e) { return 1; }
            return 0;
        };
        PnkKit.makeProfile(c, NEW, tool);
        check(PnkKit.MAKER.equals(ran[0]) && NEW.equals(ran[1]), "the packer's tool made the profile");
        File pack = new File(root, "pack");
        pack.mkdirs();
        Kits.keep(c, NEW, pack);
        check(Kits.kept(pack, Kits.PROFILE) != null && Kits.kept(pack, Kits.SEED) != null && Kits.builtUnsigned(pack), "the pack keeps the made profile and the seed");
        try { PnkKit.makeProfile(c, NEW, (name, argv, log) -> 1); check(false, "a tool that fails"); }
        catch (IOException e) { check(e.getMessage().startsWith("This game could not be set up from its unsigned kit:"), e.getMessage()); }
        System.out.println("ok");
    }

    /** rows <out> <dm/games> <title ID>...: each game's row from its folder's data files, as a .pnk kit could bring them */
    static void rows(String[] args) throws IOException {
        StringBuilder out = new StringBuilder();
        for (int i = 3; i < args.length; i++) {
            Map<String, byte[]> files = new LinkedHashMap<>();
            File[] l = new File(args[2], args[i]).listFiles();
            for (File f : l) if (f.isFile() && (f.getName().endsWith(".tsv") || f.getName().endsWith(".bin"))) files.put(f.getName(), Files.readAllBytes(f.toPath()));
            out.append(KitRow.of(args[i], files)).append('\n');
        }
        Files.write(new File(args[1]).toPath(), out.toString().getBytes(StandardCharsets.UTF_8));
        System.out.println("ok");
    }
}
