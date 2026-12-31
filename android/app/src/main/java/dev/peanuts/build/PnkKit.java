package dev.peanuts.build;

import android.content.Context;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileNotFoundException;
import java.io.IOException;
import java.io.InputStream;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.function.Function;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;
import java.util.zip.ZipOutputStream;

/**
 * A Peanuts Native kit (.pnk, BUILD-KITS.md "Peanuts kits"), taken only as an UNSIGNED build kit: its signature (kit.sig, kit.cert) is not checked. It is
 * made into the unsigned kit .zip the app already takes (Kits.importUnsigned: the checks, the player's question, the yes by SHA-256). Data only: what would
 * be code, or rows that write into the game's code, is refused by name, never left out quietly.
 * <p>The format is pnk-1 (pnk-crates by davdxpx, GPL-3.0-only); CODE_KEYS and the rules on what a kit may place follow PnkStore.java of Peanuts Native
 * (GPL-3.0).
 */
public final class PnkKit {
    private PnkKit() {}

    static final int MAX_ENTRIES = 4096;
    /** The newest default-gate epoch of this app (dm/tools/env_switches.py window(); test_pnk_kit.py holds the two equal) */
    static final int EPOCH = 6;

    /** game.tsv keys whose rows change the game's code, write into its memory or set what it is started with (PnkStore.CODE_KEYS) */
    static final List<String> CODE_KEYS = Arrays.asList(
            "fps_decouple", "variant", "variant_romfs", "fpslocker_plan", "fps_plan", "fps_plan_120", "aspect_plan", "ue_malloc", "drs_floor", "fpslocker",
            "fps_memory", "fps_lock", "fps_step_elapsed", "aspect", "skip_layers", "window_fn", "fps_steps", "drs_ctl", "devtools", "option_patch", "cheats",
            "game_args", "game_env", "fastboot_env");

    /** The tables a kit's shader set places (PnkStore.SHADER_TABLES, without vk_delta.tsv: an added game has no older library to update) */
    private static final List<String> SHADER_TABLES = Arrays.asList(
            "shader_map.tsv", "shader_map.tsv.conflicts.tsv", "shader_facts.tsv", "shader_facts_manual.tsv", "shader_pairs.tsv", "shader_pairs_optional.tsv",
            "shader_files.tsv", "shader_optional.tsv", "pso_manifest.tsv", "pso_pairs.tsv", "pso_pairs_optional.tsv", "bf_want.tsv", "dual_want.tsv",
            "gl_capture.tsv", "vk_capture.tsv", "geo_mesh.tsv");

    /** The [abi] needs an added game's index row gives the launcher; a game the app has keeps the app's own row, so a kit that needs them is refused */
    private static final List<String> ROW_FEATURES = Arrays.asList("kit.options", "kit.recommend");

    /** What kit.toml says of the kit: only what this app reads */
    static final class Head {
        String titleId = "", name = "", version = "";
        final List<String> needs = new ArrayList<>(), uses = new ArrayList<>(), shaderSets = new ArrayList<>();
    }

    /** The kit.toml of a .pnk file, null when the file is none (no kit.toml, or a kit.tsv: the app's own kind); Refused when it is one and cannot be read */
    static Head head(File f) throws Kits.Refused {
        byte[] toml = null;
        try (ZipInputStream z = new ZipInputStream(new FileInputStream(f))) {
            long left = Kits.MAX_UNPACKED;   // a zip bomb: every byte passed over is counted
            byte[] b = new byte[1 << 16];
            for (ZipEntry e; left >= 0 && (e = z.getNextEntry()) != null; ) {
                if (e.getName().equals("kit.tsv")) return null;
                if (e.getName().equals("kit.toml")) toml = read(z, 1 << 20);
                else for (int k; left >= 0 && (k = z.read(b)) > 0; ) left -= k;
            }
        } catch (IOException | IllegalArgumentException e) {
            if (toml == null) return null;   // not a zip this app reads: the build kit path says so
        }
        return toml == null ? null : parse(strict(toml));
    }

    private static Kits.Refused damaged() { return new Kits.Refused("It is damaged or not a kit this app can read."); }

    private static byte[] read(InputStream in, long max) throws IOException {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        byte[] b = new byte[1 << 16];
        for (int k; (k = in.read(b)) > 0; ) {
            if (out.size() + (long) k > max) throw new Kits.Refused("It is too large.");
            out.write(b, 0, k);
        }
        return out.toByteArray();
    }

    private static String strict(byte[] b) throws Kits.Refused {
        try {
            String t = StandardCharsets.UTF_8.newDecoder().onMalformedInput(CodingErrorAction.REPORT).onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(b)).toString();
            if (t.indexOf('\0') >= 0) throw damaged();
            return t;
        } catch (CharacterCodingException e) { throw damaged(); }
    }

    private static final Pattern QUOTED = Pattern.compile("\"((?:[^\"\\\\]|\\\\.)*)\"|'([^']*)'");

    /** kit.toml's tables as kitctl writes them: [section] headers and key = value lines, an array possibly over several lines */
    static Head parse(String toml) throws Kits.Refused {
        Head h = new Head();
        String section = "", key = null;
        StringBuilder value = new StringBuilder();
        boolean format = false;
        for (String raw : toml.split("\n")) {
            String l = uncomment(raw).trim();
            if (l.isEmpty()) continue;
            if (key == null) {
                if (l.startsWith("[")) { section = l.replaceAll("[\\[\\]\"' ]", ""); continue; }
                int eq = l.indexOf('=');
                if (eq < 0) throw damaged();
                key = l.substring(0, eq).trim();
                value.setLength(0);
                value.append(l.substring(eq + 1).trim());
                // abi, game, builds and capabilities written inline or dotted would be missed: not a kit this app reads
                if (section.isEmpty() && key.matches("[\"']?(abi|game|builds|capabilities)\\b.*")) throw damaged();
            } else value.append(' ').append(l);
            String v = value.toString(), bare = QUOTED.matcher(v).replaceAll("");
            if (bare.startsWith("[") && bare.chars().filter(x -> x == '[').count() > bare.chars().filter(x -> x == ']').count()) continue;
            List<String> strings = new ArrayList<>();
            for (Matcher m = QUOTED.matcher(v); m.find(); ) strings.add(m.group(1) != null ? m.group(1) : m.group(2));
            String s = strings.isEmpty() ? "" : strings.get(0);
            if (section.isEmpty() && key.equals("format")) format = s.equals("pnk/1");
            if (section.isEmpty() && key.equals("title_id")) h.titleId = s;
            if (section.isEmpty() && key.equals("name")) h.name = printable(s);
            if (section.isEmpty() && key.equals("version")) h.version = printable(s);
            if (section.equals("abi") && key.equals("needs")) for (String n : strings) h.needs.add(printable(n));
            if (section.equals("capabilities") && v.equals("true") && !key.equals("runtime_tuning")) h.uses.add(printable(key));
            if (section.startsWith("builds.") && key.equals("shaders")) h.shaderSets.add(s.equals("base") && strings.size() == 1 ? "base" : "other");
            key = null;
        }
        if (!format || key != null || !h.titleId.matches("[0-9A-F]{16}")) throw damaged();
        if (h.name.isEmpty()) h.name = h.titleId;
        return h;
    }

    private static String uncomment(String l) {
        char quote = 0;
        for (int i = 0; i < l.length(); i++) {
            char c = l.charAt(i);
            if (quote != 0) { if (c == '\\' && quote == '"') i++; else if (c == quote) quote = 0; }
            else if (c == '"' || c == '\'') quote = c;
            else if (c == '#') return l.substring(0, i);
        }
        return l;
    }

    private static String printable(String s) {
        String t = s.replaceAll("[\\p{Cntrl}\\p{Cf}]", " ").trim();
        return t.length() > Kits.MAX_FIELD ? t.substring(0, Kits.MAX_FIELD) + "…" : t;
    }

    /** The archive's files. Names as pnk-1 has them (no "..", no leading "/", no "\"), none twice in any case, the size limits of unsignedInfo */
    private static Map<String, byte[]> entries(File f) throws IOException {
        Map<String, byte[]> files = new TreeMap<>();
        Set<String> seen = new java.util.HashSet<>();
        try (ZipInputStream z = new ZipInputStream(new FileInputStream(f))) {
            long left = Kits.MAX_UNPACKED;
            for (ZipEntry e; (e = z.getNextEntry()) != null; ) {
                String n = e.getName();
                for (String part : (e.isDirectory() ? n.substring(0, n.length() - 1) : n).split("/", -1))
                    if (!part.matches("[A-Za-z0-9._-]+") || part.endsWith(".")) throw new Kits.Refused("It holds a file outside its folder.");
                if (e.isDirectory()) continue;
                if (!seen.add(n.toLowerCase(Locale.ROOT)) || seen.size() > MAX_ENTRIES) throw damaged();
                byte[] data = read(z, Math.min(left, Kits.MAX_HELD));
                left -= data.length;
                files.put(n, data);
            }
        } catch (IllegalArgumentException e) { throw damaged(); }   // a name that is not UTF-8
        return files;
    }

    private static Kits.Refused code(String what) { return new Kits.Refused("It holds code or things this app does not have: " + what + "."); }

    /**
     * The unsigned build kit .zip made of a .pnk file, Refused with why it cannot be. The same file gives the same bytes, so the player's yes to it is
     * remembered. apkTable: the app's game table; apkFiles: the app's own game.tsv of a game by kit path (null: read from the APK). unsignedInfo still
     * checks the result: patches.tsv only as the app has it, and for an added game its index row
     */
    static byte[] zip(Context c, File pnk, String sha, String apkTable, Function<String, Map<String, byte[]>> apkFiles) throws IOException {
        Head h = head(pnk);
        if (h == null) throw damaged();
        String id = h.titleId;
        boolean adds = !Kits.knows(c, id, apkTable);
        List<String> missing = new ArrayList<>(h.needs);
        if (adds) missing.removeAll(ROW_FEATURES);
        if (!missing.isEmpty()) throw new Kits.Refused("It needs app features this version does not have: " + String.join(", ", missing) + ".");
        if (!h.uses.isEmpty()) throw code(String.join(", ", h.uses));
        String split = "Its shader tables are split by game version, which this app cannot read yet.";
        if (h.shaderSets.contains("other")) throw new Kits.Refused(split);

        Map<String, byte[]> game = new TreeMap<>(), profile = new TreeMap<>();
        byte[] seed = null;
        for (Map.Entry<String, byte[]> e : entries(pnk).entrySet()) {
            String n = e.getKey(), lower = n.toLowerCase(Locale.ROOT), leaf = lower.substring(lower.lastIndexOf('/') + 1);
            String top = n.indexOf('/') < 0 ? n : n.substring(0, n.indexOf('/'));
            if (lower.endsWith(".py") || lower.endsWith(".pyc") || lower.endsWith("/patches.toml") || lower.endsWith("/anchors.toml") || lower.equals("compat.toml")
                    || Arrays.asList("compat", "content", "mods", "readers").contains(top)) throw code(printable(n));
            if ((leaf.equals("game.tsv") || leaf.equals("patches.tsv")) && !n.equals("profile/" + leaf)) throw code(printable(n));
            if (top.equals("profile") && lower.endsWith(".tsv")) profile.put(n.substring(8), e.getValue());
            else if (top.equals("shaders")) {
                String name = n.startsWith("shaders/base/") ? n.substring(13) : "";
                if (name.isEmpty() || name.startsWith("shader_map.part")) throw new Kits.Refused(split);
                if (SHADER_TABLES.contains(name)) game.put(name, e.getValue());
            } else if (n.equals("seeds/vk_prewarm.bin")) seed = e.getValue();
            // the rest is read by no build: kit.toml, the signature, runtime.toml, a compiled profile.bin, licence texts, screen layouts
        }
        game.putAll(profile);   // the profile's tables last, as PnkStore places them
        byte[] gameTsv = game.get("game.tsv");
        if (gameTsv == null) throw damaged();
        check(c, id, gameTsv, adds, apkFiles);

        String head = "format\t1\ntitle_id\t" + id + "\nversion\t" + h.version + "\nsource\tPeanuts kit (.pnk " + sha.substring(0, 16) + "), signature not checked\n";
        try {
            head += Kits.SHADER_INPUTS + "\t" + KitRow.inputs(id, game) + "\n";   // the pack is current with a library of these tables, not the app's
            if (adds) head += "index\t" + KitRow.of(id, game) + "\n";
        } catch (IOException e) { throw new Kits.Refused("Its game.tsv has rows this app cannot build with: " + e.getMessage() + "."); }
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        try (ZipOutputStream z = new ZipOutputStream(out)) {
            put(z, "kit.tsv", head.getBytes(StandardCharsets.UTF_8));
            for (Map.Entry<String, byte[]> e : game.entrySet()) put(z, Kits.KIT_GAMES + id + "/" + e.getKey(), e.getValue());
            if (seed != null) put(z, "profiles/" + id + ".seed", seed);
        }
        return out.toByteArray();
    }

    private static void put(ZipOutputStream z, String name, byte[] data) throws IOException {
        ZipEntry e = new ZipEntry(name);
        e.setTime(315_700_000_000L);   // fixed: the same file makes the same bytes
        z.putNextEntry(e);
        z.write(data);
        z.closeEntry();
    }

    /** game.tsv: of this game; the game's own rows of every CODE_KEYS key (none for a game the app lacks); nothing the packer stops at */
    static void check(Context c, String id, byte[] tsv, boolean adds, Function<String, Map<String, byte[]>> apkFiles) throws IOException {
        String text = strict(tsv);
        for (int i = 0; i < text.length(); i++) {   // game.py reads with splitlines(), which also ends a line at these
            char ch = text.charAt(i);
            boolean crlf = ch == '\r' && i + 1 < text.length() && text.charAt(i + 1) == '\n';
            if (ch < 0x20 && ch != '\t' && ch != '\n' && !crlf || ch == 0x7f || ch == 0x85 || ch == 0x2028 || ch == 0x2029) throw damaged();
        }
        Map<String, List<String>> mine = rows(text), own = new TreeMap<>();
        if (!adds) {
            Map<String, byte[]> app;
            try { app = apkFiles != null ? apkFiles.apply(id) : Kits.apkFiles(c, id); }
            catch (IOException e) { app = new TreeMap<>(); }   // no game.tsv of the app's own: no code row is allowed
            byte[] b = app.get(Kits.KIT_GAMES + id + "/game.tsv");
            if (b != null) own = rows(new String(b, StandardCharsets.UTF_8));
        }
        Set<String> changed = new LinkedHashSet<>();
        for (String key : CODE_KEYS) if (!java.util.Objects.equals(mine.get(key), own.get(key))) changed.add(key);
        if (!changed.isEmpty())
            throw new Kits.Refused("It is not signed and changes rows of game.tsv that write into the game's code: " + String.join(", ", changed) + ".");
        List<String> stops = new ArrayList<>();
        if (mine.containsKey("device_api")) stops.add("device_api");
        List<String> base = mine.get("baseline");
        if (base != null && (base.size() != 1 || !base.get(0).matches("baseline\t[0-9]{1,6}") || Integer.parseInt(base.get(0).substring(9)) > EPOCH)) stops.add("baseline");
        for (String key : new String[] {"title_id", "program_id"}) {
            List<String> v = mine.get(key);
            if (v != null && !(v.size() == 1 && v.get(0).equalsIgnoreCase(key + "\t" + id))) stops.add(key);
        }
        if (!stops.isEmpty()) throw new Kits.Refused("Its game.tsv has rows this app cannot build with: " + String.join(", ", stops) + ".");
        if (!adds) return;
        List<String> lacks = new ArrayList<>();   // what game.py header() needs to make the game's profile.bin (makeProfile)
        for (String key : new String[] {"title_id", "program_id", "name", "build", "modules", "romfs_marker", "mem_reserve", "mem_alias"})
            if (!mine.containsKey(key)) lacks.add(key);
        if (!lacks.isEmpty()) throw new Kits.Refused("Its game.tsv lacks rows a new game needs: " + String.join(", ", lacks) + ".");
    }

    /** game.tsv's rows by key as game.py reads them: key and values stripped */
    private static Map<String, List<String>> rows(String text) {
        Map<String, List<String>> out = new TreeMap<>();
        for (String l : text.split("\r?\n")) {
            if (l.trim().isEmpty() || l.trim().startsWith("#")) continue;
            String[] cells = l.split("\t", -1);
            for (int i = 0; i < cells.length; i++) cells[i] = cells[i].trim();
            out.computeIfAbsent(cells[0], k -> new ArrayList<>()).add(String.join("\t", cells));
        }
        return out;
    }

    // ---- An added game's profile.bin: a .pnk has none this app can use, so the phone's packer makes it from the kit's game.tsv before the build's first step

    static final String MAKER = "dm/peanuts/profile/gen_runtime_profile.py";

    /** Runs a tool of the packer to its end (PackEngine.run) */
    public interface Tool { int run(String tool, String[] argv, String logPath); }

    static File made(Context c, String titleId) { return new File(Kits.dir(c), "made-" + titleId + ".profile.bin"); }

    /**
     * PackService, after Kits.place: for a game the app has no profile.bin of, built with an unsigned kit, makes it (MAKER, a tool of the APK, from the placed
     * game.tsv, which the checks above or unsignedInfo passed). In a remote APK a kit's own profile.bin is taken instead. Nothing for any other game
     */
    public static void makeProfile(Context c, String titleId, Tool tool) throws IOException {
        if (!Kits.isUnsigned(c, titleId)) return;
        try (InputStream in = c.getAssets().open("profiles/" + titleId + ".profile.bin")) { return; }
        catch (FileNotFoundException e) { /* a game the APK lacks */ }
        if (Kits.remote() && Kits.playFiles(Kits.unsigned(c, titleId), titleId).containsKey(Kits.PROFILE)) return;
        File out = made(c, titleId), log = new File(Kits.dir(c), "made-" + titleId + ".log");
        Files.deleteIfExists(out.toPath());
        Files.write(log.toPath(), new byte[0]);
        if (tool.run(MAKER, new String[] {"profile", titleId, out.getPath()}, log.getPath()) != 0 || !out.isFile()) {
            String[] said = new String(Files.readAllBytes(log.toPath()), StandardCharsets.UTF_8).trim().split("\n");
            throw new IOException("This game could not be set up from its unsigned kit: " + said[said.length - 1].trim());
        }
    }

    /** got (Kits.playFiles) with the profile.bin made for an added game: when its unsigned kit brings none, and always in a bundled APK, never the kit's */
    static void addMade(Context c, String titleId, Map<String, byte[]> got) throws IOException {
        if (!Kits.isUnsigned(c, titleId)) return;
        if (!Kits.remote()) got.remove(Kits.PROFILE);
        File f = made(c, titleId);
        if (!got.containsKey(Kits.PROFILE) && f.isFile()) got.put(Kits.PROFILE, Files.readAllBytes(f.toPath()));
    }
}
