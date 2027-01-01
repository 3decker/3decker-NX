package dev.peanuts.mods;

import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeSet;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * 3DECKER-NX: a texture pack's zip put where its console's core looks: {@code <root>/<the game's ID>/}. Only pictures are taken (and, on the PSP, the pack's list,
 * textures.ini), within the mods' limits (ModImporter.Budget); a pack for another game is refused, with both IDs. Nothing of the pack runs. The player's own earlier pack
 * goes only when the new one is whole. Pure, for the JVM test (dm/tools/tests/test_android_texpacks.py).
 */
public final class TexPackZip {
    private TexPackZip() {}

    public enum Kind {
        PSP("png", "ktx2", "dds", "zim"), DC("png", "jpg", "jpeg"), GC("png", "dds");
        final List<String> types;
        Kind(String... types) { this.types = Arrays.asList(types); }
    }

    /** Why a pack was not added: a whole sentence for the player ({} filled in with args) */
    public static final class Problem extends IOException {
        private static final long serialVersionUID = 1;
        public final String text;
        public final String[] args;
        Problem(String text, String... args) { super(text + " " + Arrays.toString(args)); this.text = text; this.args = args.clone(); }
    }

    public static final String BIG = "This pack is too large, or there is not enough free space for it. Nothing was added. Free up space and try again.",
            NOT_ZIP = "Only .zip packs can be added. Unpack this one on a computer and make a .zip of it.",
            NONE = "This zip has no textures this console can use. Nothing was added.",
            NESTED = "This zip has another compressed file inside. Unpack that one on a computer and make a .zip of its folder.",
            OTHER = "This pack is for another game or region: it is for {}, and your game is {}. Nothing was added.",
            WHICH = "Neither the game's file nor the pack says which game it is for. In the zip, put the textures in a folder named with the game's number, such as {}.",
            DAMAGED = "The zip could not be read: it may be damaged or half downloaded. Nothing was added.";

    public static final class Result {
        public final String id;
        public final int files;
        public final long bytes;
        Result(String id, int files, long bytes) { this.id = id; this.files = files; this.bytes = bytes; }
    }

    // ---- IDs ----

    private static final Pattern PSP_ID = Pattern.compile("[A-Z]{4}\\d{5}"), DC_ID = Pattern.compile("(?:MK-?\\d{4,7}|T-?\\d{3,5}[A-Z]?|HDR-?\\d{4})(?:[-_ ]\\d{2})?"),
            GC_ID = Pattern.compile("[A-Z0-9]{3}[DEFIJKPRSUVWXYZ]\\d[0-9A-Z]");   // the maker's two characters start with a digit in nearly every game: FONTS1 and the like are no ID

    /** An ID as its core names the folder: PPSSPP's without the dash, Flycast's with _ for spaces */
    public static String id(Kind k, String s) {
        if (s == null) return null;
        s = s.trim().toUpperCase(Locale.ROOT);
        if (k == Kind.PSP) s = s.replace("-", "");
        if (k == Kind.DC) s = s.replace(' ', '_');
        return s.matches("[A-Z0-9_-]{3,16}") ? s : null;
    }

    private static boolean isId(Kind k, String name) { return (k == Kind.PSP ? PSP_ID : k == Kind.DC ? DC_ID : GC_ID).matcher(k == Kind.PSP ? name.replace("-", "") : name).matches(); }

    /** Whether what the pack says is this game. A GameCube or Wii pack serves every region of its game: the first three characters */
    static boolean same(Kind k, String pack, String game) { return pack.equals(game) || k == Kind.DC && pack.replaceAll("[-_]", "").equals(game.replaceAll("[-_]", "")) || k == Kind.GC && pack.length() >= 3 && game.length() >= 3 && pack.substring(0, 3).equals(game.substring(0, 3)); }

    // ---- Adding ----

    /**
     * in: the zip (closed here). gameId: what the game's file says, null when it says nothing. root: the core's texture folder; the work is done beside it, in
     * {@code <root>.new}, gone at the end. off: where the game's switched-off pack would be (TexPacks): the new one takes its place too
     */
    public static Result add(InputStream in, Kind k, String gameId, File root, File off, ModImporter.Progress progress) throws IOException {
        return add(in, k, gameId, root, off, progress, new ModImporter.Budget(root));
    }

    static Result add(InputStream in, Kind k, String gameId, File root, File off, ModImporter.Progress progress, ModImporter.Budget budget) throws IOException {
        File work = new File(root.getPath() + ".new");
        ModImporter.deleteTree(work);   // what a phone that ran out of battery left
        try {
            File all = new File(work, "zip");
            if (!all.mkdirs()) throw new Problem(BIG);
            in = new java.io.BufferedInputStream(in);
            in.mark(16);
            byte[] head = new byte[8];
            int got = 0;
            for (int n; got < head.length && (n = in.read(head, got, head.length - got)) > 0; ) got += n;
            in.reset();
            if (got < 4 || head[0] != 'P' || head[1] != 'K') throw new Problem(NOT_ZIP);
            try { ModImporter.extractZip(in, all, 0, progress, budget); }
            catch (ModImporter.TooMuch e) { throw new Problem(BIG); }
            catch (IOException | RuntimeException e) { throw new Problem(budget.free() < ModImporter.KEEP_FREE ? BIG : DAMAGED); }   // RuntimeException: a name in another code page
            return place(k, id(k, gameId), all, new File(work, "pack"), root, off, new File(work, "old"));
        } finally {
            try { in.close(); } catch (IOException ignored) { /* read whole, or given up */ }
            ModImporter.deleteTree(work);
        }
    }

    private static Result place(Kind k, String game, File all, File pack, File root, File off, File old) throws IOException {
        List<File> files = new ArrayList<>();
        walk(all, files);
        boolean nested = false;
        TreeSet<String> ids = new TreeSet<>();
        Map<String, File> folders = new LinkedHashMap<>();   // the pack's folders named with an ID
        for (File f : files) {
            nested |= Arrays.asList("zip", "7z", "rar").contains(type(f));
            if (k == Kind.PSP && f.getName().equalsIgnoreCase("textures.ini")) ids.addAll(iniGames(f));
            if (k == Kind.GC && type(f).equals("txt") && f.getParentFile().getName().equalsIgnoreCase("gameids")) { String s = stem(f).toUpperCase(Locale.ROOT); if (s.matches("[A-Z0-9]{3}|[A-Z0-9]{6}")) ids.add(s); }
            for (File d = f.getParentFile(); d != null && !d.equals(all); d = d.getParentFile()) {
                String n = d.getName().toUpperCase(Locale.ROOT);
                String s = id(k, n);
                if (isId(k, n) || s != null && game != null && same(k, s, game) && (k != Kind.GC || s.length() == 3 || s.equals(game))) { ids.add(s); folders.putIfAbsent(s, d); }
            }
        }
        if (game == null) {
            if (ids.size() != 1 || ids.first().length() < 4) throw new Problem(WHICH, k == Kind.PSP ? "ULUS10000" : k == Kind.DC ? "MK-51000" : "GZLE01");
            game = ids.first();
        } else if (!ids.isEmpty()) {
            boolean ok = false;
            for (String s : ids) ok |= same(k, s, game);
            if (!ok) throw new Problem(OTHER, String.join(", ", new ArrayList<>(ids).subList(0, Math.min(3, ids.size()))), game);
        }

        File from = all;
        for (Map.Entry<String, File> e : folders.entrySet()) if (e.getKey().equals(game)) from = e.getValue();
        if (from == all) for (Map.Entry<String, File> e : folders.entrySet()) if (same(k, e.getKey(), game)) { from = e.getValue(); break; }
        if (k == Kind.PSP) from = iniFolder(from);

        List<File> in = new ArrayList<>();
        walk(from, in);
        int n = 0;
        long bytes = 0;
        String base = from.getPath() + File.separator;
        for (File f : in) {
            String rel = f.getPath().substring(base.length());
            if (hidden(rel)) continue;
            boolean list = k == Kind.PSP && f.getName().equalsIgnoreCase("textures.ini");
            if (!list && !k.types.contains(type(f))) continue;
            if (k == Kind.DC) {   // Flycast: each picture is named with the texture's number, in one folder
                if (!stem(f).matches("[0-9a-fA-F]{1,16}")) continue;
                rel = f.getName();
            }
            File to = new File(pack, list && rel.equalsIgnoreCase("textures.ini") ? "textures.ini" : rel);
            if (to.exists()) continue;
            to.getParentFile().mkdirs();
            bytes += f.length();
            if (!f.renameTo(to)) throw new Problem(BIG);
            if (!list) n++;
        }
        if (n == 0) throw new Problem(nested ? NESTED : NONE);

        File at = new File(root, game), was = new File(off, game);
        root.mkdirs();
        if (at.exists() && !at.renameTo(old)) throw new Problem(BIG);
        if (!pack.renameTo(at)) { old.renameTo(at); throw new Problem(BIG); }
        ModImporter.deleteTree(was);
        return new Result(game, n, bytes);
    }

    /** The folder of the pack's list nearest the top; without a list, past folders that hold only one folder */
    private static File iniFolder(File from) {
        List<File> level = new ArrayList<>();
        level.add(from);
        for (int depth = 0; depth < 6 && !level.isEmpty(); depth++) {
            List<File> next = new ArrayList<>();
            for (File d : level) for (File f : sorted(d)) {
                if (f.isFile() && f.getName().equalsIgnoreCase("textures.ini")) return d;
                if (f.isDirectory()) next.add(f);
            }
            level = next;
        }
        for (File[] in; (in = sorted(from)).length == 1 && in[0].isDirectory(); ) from = in[0];
        return from;
    }

    private static final Pattern INI_GAME = Pattern.compile("^\\s*([A-Z]{4}-?\\d{5})\\s*=");

    /** textures.ini's [games]: the IDs the pack is for */
    private static List<String> iniGames(File ini) throws IOException {
        List<String> out = new ArrayList<>();
        if (ini.length() > 32 << 20) return out;
        boolean in = false;
        for (String l : new String(Files.readAllBytes(ini.toPath()), StandardCharsets.ISO_8859_1).split("\r?\n")) {
            String t = l.trim();
            if (t.startsWith("[")) { in = t.equalsIgnoreCase("[games]"); continue; }
            Matcher m = in ? INI_GAME.matcher(l.toUpperCase(Locale.ROOT)) : null;
            if (m != null && m.find()) out.add(m.group(1).replace("-", ""));
        }
        return out;
    }

    private static File[] sorted(File d) { File[] f = d.listFiles(x -> !x.getName().startsWith(".") && !x.getName().equals("__MACOSX")); if (f == null) return new File[0]; Arrays.sort(f); return f; }
    private static void walk(File d, List<File> out) { for (File f : sorted(d)) if (f.isDirectory()) walk(f, out); else out.add(f); }
    private static boolean hidden(String rel) { for (String p : rel.replace('\\', '/').split("/")) if (p.startsWith(".")) return true; return false; }
    private static String type(File f) { String n = f.getName(); int i = n.lastIndexOf('.'); return i < 0 ? "" : n.substring(i + 1).toLowerCase(Locale.ROOT); }
    private static String stem(File f) { String n = f.getName(); int i = n.lastIndexOf('.'); return i < 0 ? n : n.substring(0, i); }

    /** A game's pack gone for good */
    public static void delete(File folder) { ModImporter.deleteTree(folder); }
}
