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
        dev.nxnative.android.BuildConfig.NX_PROFILES = table;
        apk = id -> { Map<String, byte[]> m = new LinkedHashMap<>(); m.put(Kits.KIT_GAMES + id + "/game.tsv", OWN.getBytes(StandardCharsets.UTF_8)); return m; };
        String newGame = "title_id\t" + NEW + "\nprogram_id\t" + NEW + "\nname\tA Made Up Game\nbuild\tv0\t1.0.0\tmain=00112233445566778899aabbccddeeff\n"
                + "modules\tmain sdk\nromfs_marker\tData\nmem_reserve\t0x440000000\nmem_alias\t0x400000000\n";
        byte[] known = pnk(ID, toml(ID, ""), OWN.replace("The APK's", "Changed"));
        byte[] added = pnk(NEW, toml(NEW, "needs = [\n  \"kit.options\",\n]\n"), newGame);
        if (args[0].equals("bundled")) { bundled(root, known, added, newGame); return; }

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

    static final String NEW_G = Kits.KIT_GAMES + NEW + "/";

    static byte[] zipKit(String id, String row, String game, String... more) throws IOException {
        String[] all = new String[4 + more.length];
        all[0] = "kit.tsv";
        all[1] = "format\t1\ntitle_id\t" + id + "\nshader_inputs\tffffffffffff\n" + (row == null ? "" : "index\t" + row + "\n");
        all[2] = Kits.KIT_GAMES + id + "/game.tsv";
        all[3] = game;
        System.arraycopy(more, 0, all, 4, more.length);
        return KitsJvmTest.zip(all);
    }

    static String fetchSays() {
        try { Kits.fetch(c, NEW, "A Made Up Game", null, s -> {}); return ""; } catch (IOException e) { return e.getMessage(); }
    }

    static void kept(byte[] file, String words) {
        String s = said(file);
        check(s.contains(words) && s.contains("Nothing was changed"), s);
    }

    /** An APK that brings its games (bundled): the switch off and on, a game it lacks, one it has, an app update that brings the game, the kit removed */
    static void bundled(File root, byte[] known, byte[] added, String newGame) throws Exception {
        check(!Kits.remote() && !Kits.unsignedAllowed(c) && Kits.index(table).equals(table) && Kits.unsignedState(c).isEmpty(), "as today with nothing");
        check(!Kits.takesKit(c, ID) && !Kits.takesKit(c, NEW) && Kits.kit(c, ID) == null && Kits.mark(c, ID, null) == null, "no game takes a kit");
        check(Kits.shareLine(c, ID, null).equals("bundled tables (no build kits)"), Kits.shareLine(c, ID, null));
        byte[] newZip = zipKit(NEW, null, newGame), oldZip = zipKit(ID, null, OWN);

        for (byte[] f : new byte[][] {added, newZip}) refused(f, "Settings › App › Build kits", "off, a new game");
        for (byte[] f : new byte[][] {known, oldZip}) { refused(f, "already brings this game", "off, a known game"); check(!said(f).contains("Settings"), "no setting for a known game"); }

        check(Kits.allowUnsigned(c, true), "on");
        for (byte[] f : new byte[][] {known, oldZip}) refused(f, "already brings this game", "on, a known game");
        String sibling = ID.substring(0, 15) + "1";
        refused(zipKit(sibling, null, newGame.replace(NEW, sibling)), "already brings this game", "another program of a game it brings");
        String s2 = "0400000000AAA000";
        refused(zipKit(s2, null, newGame.replace(NEW, s2)), "Switch 2", "a Switch 2 game");
        refused(zipKit(NEW, null, newGame + "cheats\tx\n"), "game's code: cheats", "a .zip with code rows");
        refused(zipKit(NEW, null, newGame, NEW_G + "patches.tsv", "format\t1\n"), "patches.tsv is not the app's own", "a .zip with patch tables");
        refused(zipKit(NEW, null, newGame, NEW_G + "patches.py", "x = 1\n"), "holds code", "a .zip with Python");
        refused(zipKit(NEW, null, newGame.replace("mem_alias", "xx")), "lacks rows a new game needs", "a .zip without its memory");

        // a .zip's own index row is not used: the row comes from its checked files
        String forged = NEW + "\tFORGED" + table.substring(table.indexOf('\t', table.indexOf('\t') + 1));
        byte[] withRow = zipKit(NEW, forged, newGame, "profiles/" + NEW + ".profile.bin", "FROMTHEKIT");
        Kits.Taken z = take(withRow);
        check(z.ask != null && z.ask.adds && !z.ask.row.contains("FORGED"), "its own row is not used");
        Kits.declineUnsigned(c, z.ask.sha256);
        check(!Kits.takesKit(c, NEW) && Kits.index(table).equals(table), "a no changes nothing");

        PnkKit.Tool tool = (name, argv, log) -> {
            try { Files.write(new File(argv[2]).toPath(), new byte[] {'P', 'N', 'P', 'R'}); } catch (IOException e) { return 1; }
            return 0;
        };
        File pack = new File(root, "pack");
        pack.mkdirs();
        for (byte[] file : new byte[][] {added, withRow}) {
            Kits.Taken a = take(file);
            if (a.ask != null) Kits.acceptUnsigned(c, a.ask.sha256, table);
            String index = Kits.index(table);
            check(index.startsWith(table + "\n" + NEW + "\tA Made Up Game\t") && index.split("\n")[1].split("\t", -1).length == 59, "listed: " + index);
            check(Kits.takesKit(c, NEW) && Kits.fromUnsignedKit(c, NEW) && !Kits.takesKit(c, ID) && Kits.kit(c, ID) == null, "the new game only");
            check(Kits.kit(c, NEW).equals(Kits.unsigned(c, NEW)) && Kits.keyFiles(c, NEW).containsKey(Kits.TOOLS_GAMES + NEW + "/game.tsv"), "built from its kit");
            check(Kits.fetch(c, NEW, "A Made Up Game", null, s -> {}).equals(Kits.unsigned(c, NEW)), "fetch takes it, nothing is downloaded");
            File repo = new File(root, "repo");
            Kits.place(c, repo, NEW);
            check(new File(repo, Kits.TOOLS_GAMES + NEW + "/game.tsv").isFile(), "placed for the packer");
            Kits.place(c, repo, ID);
            check(!new File(repo, Kits.TOOLS_GAMES + ID).exists(), "a game of the app is not touched");
            PnkKit.makeProfile(c, NEW, tool);
            Kits.keep(c, NEW, pack);
            check(new String(Files.readAllBytes(Kits.kept(pack, Kits.PROFILE).toPath()), StandardCharsets.UTF_8).equals("PNPR"), "the profile made here, never the kit's");
            String record = new String(Files.readAllBytes(Kits.kept(pack, Kits.RECORD).toPath()), StandardCharsets.UTF_8);
            check(Kits.builtUnsigned(pack) && !record.contains("shader_inputs"), "no kit's word on the shaders: " + record);
            check(Kits.MARK.equals(Kits.mark(c, NEW, pack)) && Kits.fix(c, NEW, pack) == null, "marked, and no fix asks to prepare again");
        }

        Kits.allowUnsigned(c, false);
        check(Kits.index(table).equals(table) && Kits.notAdded(NEW) != null, "off: not listed, and why");
        check(Kits.MARK_KITS_OFF.equals(Kits.mark(c, NEW, pack)) && Kits.kit(c, NEW) == null && Kits.takesKit(c, NEW), "off: never built as one of the app's");
        check(fetchSays().contains("added with an unsigned build kit"), fetchSays());
        Kits.allowUnsigned(c, true);

        // an app update brings the game: the app's wins and the kit is not used
        String updated = table + "\n" + NEW + table.substring(table.indexOf('\t'));
        dev.nxnative.android.BuildConfig.NX_PROFILES = updated;
        check(!Kits.takesKit(c, NEW) && !Kits.isUnsigned(c, NEW) && Kits.kit(c, NEW) == null && Kits.mark(c, NEW, pack) == null, "the app's wins");
        check(Kits.index(updated).equals(updated) && Kits.keyFiles(c, NEW) == null && Kits.fetch(c, NEW, "x", null, s -> {}) == null, "as any game of the app");
        try { Kits.tables(c, NEW); check(false, "tables"); } catch (IOException e) { check(e.getMessage().contains("pack/tools.zip"), "the app's own tables: " + e.getMessage()); }
        String old = table;
        table = updated;   // the new app's table, which Use a kit file… reads
        kept(added, "already brings this game");
        table = old;
        dev.nxnative.android.BuildConfig.NX_PROFILES = table;

        check(Kits.removeUnsigned(c) == 1, "removed");
        check(Kits.index(table).equals(table) && Kits.kit(c, NEW) == null && Kits.takesKit(c, NEW), "removed: not listed, still not one of the app's");
        check(fetchSays().contains("was removed"), fetchSays());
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
