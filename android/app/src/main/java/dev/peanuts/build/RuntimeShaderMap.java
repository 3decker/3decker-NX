package dev.peanuts.build;

import dev.nxnative.android.PackedTable;
import java.io.BufferedReader;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.RandomAccessFile;
import java.nio.charset.StandardCharsets;
import java.util.HashSet;
import java.util.Set;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

/** Reads the shipped profile without starting the packer's native engine in the launcher process. */
public final class RuntimeShaderMap {
    private RuntimeShaderMap() {}

    /**
     * 3DECKER-NX: the games whose map has rows with an /nvn_shdump/ source: shaders no reader finds in the game files, which the host can only save when the game binds
     * them (vka_shader.c, DM_NVN_SHDUMP). Prepare said the player's files were damaged ("50 of the 4,294 shaders ..."), and Marvel Ultimate Alliance 3 drew no ground
     * after Try anyway (ten reports). Now such a game is prepared without them, saves what it meets into playDir while it is played, and the next Prepare takes those
     */
    public static final Set<String> PLAY = Set.of("010060700AC50000", "010075D00E8BA000", "0100BB8017F24000");
    /** Where the game's own saved shaders go: a folder a game, so that one game's never reach another's split */
    public static File playDir(File ext, String titleId) { return new File(new File(ext, "nvn_shdump"), titleId.toUpperCase(java.util.Locale.ROOT)); }
    /** Whether the folder holds a shader saved after the pack's library was made */
    public static boolean newerSaved(File dir, File library) {
        File[] f = dir.listFiles((d, n) -> n.endsWith(".code")); if (f == null) return false;
        for (File x : f) if (x.lastModified() > library.lastModified()) return true;
        return false;
    }

    static boolean compilesAtRunTime(InputStream tools, String titleId) throws IOException {
        return !runtimeKeys(tools, titleId).isEmpty();
    }

    private static Set<Long> runtimeKeys(InputStream tools, String titleId) throws IOException {
        Set<Long> keys = new HashSet<>();
        String name = "dm/games/" + titleId + "/shader_map.tsv";
        String kitName = "dm/games/" + titleId + "/shader_map.tsv";   // kit format
        boolean profile = false;   // 3DECKER-NX
        try (ZipInputStream zip = new ZipInputStream(tools)) {
            for (ZipEntry e; (e = zip.getNextEntry()) != null; ) {
                if (("dm/games/" + titleId + "/game.tsv").equals(e.getName())) profile = true;
                if (!name.equals(e.getName()) && !kitName.equals(e.getName())) continue;
                BufferedReader r = new BufferedReader(new InputStreamReader(PackedTable.open(zip, name), StandardCharsets.UTF_8));   // 3DECKER-NX: packed in the APK, plain in a kit
                for (String line; (line = r.readLine()) != null; ) {
                    if (line.startsWith("#")) continue;
                    String[] cols = line.split("\t");
                    if (cols.length >= 5 && cols[4].startsWith("/glslc_capture/")) {
                        try { keys.add(Long.parseUnsignedLong(cols[3], 16)); }
                        catch (NumberFormatException ex) { throw new IOException("The app's list for this game is damaged. Install the app again, then tap Retry.\nInvalid run-time shader key in " + name, ex); }
                    }
                }
                return keys;
            }
        }
        if (profile) return keys;   // 3DECKER-NX: a profile shipped without shader tables (ShaderLibs.adoptSplitTables): its dump's split names file-based shaders only
        throw new IOException("The app's list for this game is missing. Install the app again, then tap Retry.\n" + titleId);
    }

    /** 3DECKER-NX: ShaderLibs.addonsUnlisted of the profile in the app's tools or a kit, before a build unpacks it: a shader map that a split can replace and that names no add-on file */
    static boolean addonsUnlisted(InputStream tools, String titleId) throws IOException {
        String root = "dm/games/" + titleId + "/";
        boolean listed = false;
        try (ZipInputStream zip = new ZipInputStream(tools)) {
            for (ZipEntry e; (e = zip.getNextEntry()) != null; ) {
                String name = e.getName();
                if (name.equals(root + "shader_seen.tsv")) return false;
                if (!name.equals(root + "shader_map.tsv")) continue;
                listed = true;
                BufferedReader r = new BufferedReader(new InputStreamReader(PackedTable.open(zip, name), StandardCharsets.UTF_8));
                for (String line; (line = r.readLine()) != null; ) {
                    if (line.startsWith("#")) continue;
                    String[] cols = line.split("\t");
                    if (cols.length >= 5 && (cols[4].startsWith("/aoc/") || cols[4].startsWith("/ue_shaders/aoc/") || cols[4].startsWith("/glslc_capture/"))) return false;
                }
            }
        }
        return listed;
    }

    /**
     * The profile's capture_keys row (game.tsv): the buttons a capture boot presses, in the host's DM_KEYS form, "" when the profile has none.
     * A capture boot starts on an empty save, and a game that then waits for a button before it compiles its shaders (Crash Team Racing Nitro-Fueled:
     * its Language Select screen) would never compile them (issue #111).
     */
    static String captureKeys(InputStream tools, String titleId) throws IOException {
        String name = "dm/games/" + titleId + "/game.tsv";
        String kitName = "dm/games/" + titleId + "/game.tsv";   // kit format
        try (ZipInputStream zip = new ZipInputStream(tools)) {
            for (ZipEntry e; (e = zip.getNextEntry()) != null; ) {
                if (!name.equals(e.getName()) && !kitName.equals(e.getName())) continue;
                BufferedReader r = new BufferedReader(new InputStreamReader(zip, StandardCharsets.UTF_8));
                for (String line; (line = r.readLine()) != null; ) {
                    String[] cols = line.split("\t");
                    if (cols.length < 2 || !cols[0].equals("capture_keys")) continue;
                    String keys = cols[1].trim();
                    // one environment line of button steps only: no touch of the env file's own syntax
                    if (!keys.matches("[A-Za-z0-9:+~*/.,-]{1,256}")) throw new IOException("The app's list for this game is damaged. Install the app again, then tap Retry.\nInvalid capture_keys in " + name);
                    return keys;
                }
                return "";
            }
        }
        return "";
    }

    /**
     * 3DECKER-NX: the profile's glslc_outputs row (game.tsv): how many programs the game's own compiler makes at its start, 0 without one. For a profile shipped without
     * shader tables, whose map cannot name them: Build starts the game once to save them and prepares again with them (BuildService.stepFirstCapture)
     */
    static int glslcOutputs(InputStream tools, String titleId) throws IOException {
        String name = "dm/games/" + titleId + "/game.tsv";
        try (ZipInputStream zip = new ZipInputStream(tools)) {
            for (ZipEntry e; (e = zip.getNextEntry()) != null; )
                if (name.equals(e.getName())) return glslcOutputs(new BufferedReader(new InputStreamReader(zip, StandardCharsets.UTF_8)));
        }
        return 0;
    }

    /**
     * 3DECKER-NX: the third column of that row, "whole": the game compiles each program when it first draws with it, not all of them at its start, so neither their number nor a
     * pause ends the start, only its time ({@link #captureMs}). Eastward's first scenes need few; those of its title came after more than 20 s and were not in the pack (#8087)
     */
    static boolean glslcWhole(InputStream tools, String titleId) throws IOException {
        String name = "dm/games/" + titleId + "/game.tsv";
        try (ZipInputStream zip = new ZipInputStream(tools)) {
            for (ZipEntry e; (e = zip.getNextEntry()) != null; ) {
                if (!name.equals(e.getName())) continue;
                BufferedReader r = new BufferedReader(new InputStreamReader(zip, StandardCharsets.UTF_8));
                for (String line; (line = r.readLine()) != null; ) {
                    String[] cols = line.split("\t");
                    if (cols.length > 2 && cols[0].equals("glslc_outputs")) return cols[2].trim().equals("whole");
                }
            }
        }
        return false;
    }

    /**
     * 3DECKER-NX: what the build does with the pack of a game with that word: START the game when its last start was not a whole one (cut, or an app that stopped it at the author's
     * number or in a pause, which wrote another word or none), unless it always closes at the same point; RERUN the job when there are saved programs that the pack was not made
     * with (a build that was stopped after its start); else KEEP it. fed: the job's split reads the folder; have: the programs in it; inPack: the pack's shaders
     */
    static int nextWhole(boolean fed, int have, Start s, int inPack, String app) {
        if (have <= 0 || !s.end.equals(LIMIT) && !s.alwaysCloses(app)) return START;
        return s.made(fed, have, inPack) ? KEEP : RERUN;
    }

    /** The same from the profile's own folder, false when it does not read */
    public static boolean compilesAtStart(File profile) {
        try (BufferedReader r = java.nio.file.Files.newBufferedReader(new File(profile, "game.tsv").toPath(), StandardCharsets.UTF_8)) {
            return glslcOutputs(r) > 0;
        } catch (IOException | RuntimeException e) { return false; }
    }

    private static int glslcOutputs(BufferedReader r) throws IOException {
        for (String line; (line = r.readLine()) != null; ) {
            String[] cols = line.split("\t");
            if (cols.length > 1 && cols[0].equals("glslc_outputs") && cols[1].trim().matches("[1-9]\\d{0,3}")) return Integer.parseInt(cols[1].trim());
        }
        return 0;
    }

    /** 3DECKER-NX: whether a first capture start is over: every output is there, or some are and none came for SETTLE_MS (the profile's number is its author's, on a Mac) */
    static final long SETTLE_MS = 30_000;
    static boolean settled(int have, int need, long sinceLastMs) { return have >= need || have > 0 && sinceLastMs >= SETTLE_MS; }

    private static final java.util.regex.Pattern KEY_STEP = java.util.regex.Pattern.compile("(\\d{1,4}(?:\\.\\d{1,3})?):[^*/]*(?:\\*(\\d{1,4})/(\\d{1,4}(?:\\.\\d{1,3})?))?");

    /**
     * How long the capture boot may run, in ms: 150 s, or until 30 s after the last press of capture_keys (a game whose opening cannot be skipped compiles its movie
     * player's shaders after it: Luigi's Mansion 2 HD), ten minutes at most. Steps at a time only; one at a frame (f900:A) does not count.
     */
    static long captureMs(String keys) {
        double last = 0;
        for (String step : keys.split(",")) {
            java.util.regex.Matcher m = KEY_STEP.matcher(step);
            if (!m.matches()) continue;
            double at = Double.parseDouble(m.group(1));
            if (m.group(2) != null) at += (Integer.parseInt(m.group(2)) - 1) * Double.parseDouble(m.group(3));
            last = Math.max(last, at);
        }
        return Math.min(600_000, Math.max(150_000, Math.round(last * 1000) + 30_000));
    }

    // PEANUTS begin: shaders still missing after Build's capture start (issue #1764)
    /**
     * After Build's capture start and the job's second run (BuildService.stepRuntimeShaders): how many shaders to stop the build for, 0 to keep the pack. before: the
     * capture files an earlier build had made; have: the files there now; runtimeLeft: the map's run-time shaders the pack still lacks; inPack: the shaders it has.
     * Run-time shaders: kept when the folder holds at least as many files as are missing. RuntimeShaders.capture starts no game then, so a Retry could not get further;
     * the missing ones are compiled where the profile's capture_keys do not lead (ASTLIBRA Revision: 28 of its 31 in the 150 s, every time), and the host skips their draws. With
     * fewer files a Retry does start the game again (a start cut short: one of Fire Emblem: Three Houses' nine boot shaders), so the build stops; but not when that
     * start got no more than the one before it, and the pack has more shaders than it lacks.
     * 3DECKER-NX: the shaders of the game files that are not there (Mario Kart 8 Deluxe's 135 of another version) never stop it: no start of the game can give them. They
     * were counted with the others, and A.O.T. 2 (29 of them) never got ready once its first build was cut short: 30 missing, 25 files, at every Retry (#7661)
     */
    static int stillMissing(int before, int have, int runtimeLeft, int inPack) {
        if (runtimeLeft <= have || before > 0 && have <= before && inPack > runtimeLeft) return 0;
        return runtimeLeft;
    }

    // 3DECKER-NX begin: what the last capture start and the job after it did
    /** How a capture start ended: CUT, the game ended, the build was stopped or the app was killed before it was over; ENOUGH, as many files as were asked for; QUIET, no new one
     *  for a while; LIMIT, all its time. An empty word: a start of an app that did not write it */
    static final String CUT = "cut", ENOUGH = "enough", QUIET = "quiet", LIMIT = "limit";

    /** &lt;work&gt;/capture-start.tsv: how the last start ended, and the finished pack: with how many of the saved programs it was made (used) and how many shaders it has (pack);
     *  -1 before there is one. Counted, not taken from the files' times, which a changed clock or a copied pack makes wrong. closed: how many starts in a row the game ended by
     *  itself with the same number of files (at), in the same app version (app) */
    static final class Start {
        String end = "";
        int used = -1, pack = -1, closed = 0, at = -1;
        String app = "";

        static Start read(File f) {
            Start s = new Start();
            try {
                for (String l : java.nio.file.Files.readAllLines(f.toPath(), StandardCharsets.UTF_8)) {
                    String[] c = l.split("\t");
                    if (c.length < 2) continue;
                    if (c[0].equals("end") && java.util.Arrays.asList(CUT, ENOUGH, QUIET, LIMIT).contains(c[1])) s.end = c[1];
                    if (c[0].equals("used")) s.used = Integer.parseInt(c[1]);
                    if (c[0].equals("pack")) s.pack = Integer.parseInt(c[1]);
                    if (c[0].equals("closed") && c.length > 3) { s.closed = Integer.parseInt(c[1]); s.at = Integer.parseInt(c[2]); s.app = c[3]; }
                }
            } catch (IOException | RuntimeException e) { return new Start(); }   // none yet, or not readable: nothing is known
            return s;
        }

        void write(File f) throws IOException {
            File tmp = new File(f.getPath() + ".tmp");
            java.nio.file.Files.write(tmp.toPath(), ("end\t" + end + "\nused\t" + used + "\npack\t" + pack + "\n" + (closed > 0 ? "closed\t" + closed + "\t" + at + "\t" + app + "\n" : "")).getBytes(StandardCharsets.UTF_8));
            java.nio.file.Files.move(tmp.toPath(), f.toPath(), java.nio.file.StandardCopyOption.REPLACE_EXISTING);
        }

        /** The game ended by itself with have files, before the start was over */
        void closes(int have, String version) { closed = at == have && app.equals(version) ? closed + 1 : 1; at = have; app = version; }

        /** Whether another start would end the same way: the last two did. Another app version tries again */
        boolean alwaysCloses(String version) { return end.equals(CUT) && closed >= 2 && app.equals(version); }

        /** Whether the finished pack, with inPack shaders, was made with all of the have files: another run of the job adds nothing */
        boolean made(boolean fed, int have, int inPack) { return fed && have > 0 && used == have && pack == inPack; }
    }

    static final int KEEP = 0, RERUN = 1, START = 2;
    static final String[] NEXT = {"keep", "rerun", "start"};   // for the log

    /**
     * What the build does with a finished pack that lacks left run-time shaders of the map: KEEP it, RERUN the job with the have files that are there, or START the game.
     * keepsAll: the game's map does not name every program of its start ({@link #keepsAll}), so their number says nothing: only a start that ran its course has them all. One cut
     * after 4 of A.O.T. 2's 25 left 4 rows missing, as many as there were files, and counted as complete. adopted: the pack was made with the saved programs' own list. fed: the
     * job's split reads the folder. counted: how many programs the profile's author saw a whole start make, 0 when it does not say: as many files of an app that did not write how
     * its start ended are taken for a whole one's. app: this app's version; a game that closed by itself twice at the same point is not started again by it, when its pack can draw.
     * A start that is known to have been cut is made again for any game, and one that got fewer files than are missing, as before
     */
    static int next(int left, int have, boolean keepsAll, boolean adopted, boolean fed, Start s, int inPack, int counted, String app) {
        boolean cut = s.end.equals(CUT);
        if (left <= 0 && !(keepsAll && (have > 0 && !adopted || cut))) return KEEP;
        if (s.alwaysCloses(app) && inPack > left) return have <= 0 || s.made(fed, have, inPack) ? KEEP : RERUN;
        if (have <= 0 || have < left || cut || keepsAll && s.end.isEmpty() && !(counted > 0 && have >= counted)) return START;
        return s.made(fed, have, inPack) ? KEEP : RERUN;
    }
    // 3DECKER-NX end

    /** 3DECKER-NX: the profile's glslc_keep_all row (game.tsv): the library also takes the programs the game compiled at its start that its map does not name (ShaderLibs.addsRuntime) */
    static boolean keepsAll(InputStream tools, String titleId) throws IOException { return keepAll(tools, titleId) >= 0; }

    /** That row's count of the programs of a whole start, 0 when it has none; -1: no such row */
    static int keepAll(InputStream tools, String titleId) throws IOException {
        try (ZipInputStream zip = new ZipInputStream(tools)) {
            for (ZipEntry e; (e = zip.getNextEntry()) != null; ) {
                if (!e.getName().equals("dm/games/" + titleId + "/game.tsv")) continue;
                BufferedReader r = new BufferedReader(new InputStreamReader(zip, StandardCharsets.UTF_8));
                for (String line; (line = r.readLine()) != null; ) {
                    String[] c = line.trim().split("\t");
                    if (c.length > 1 && c[0].equals("glslc_keep_all") && c[1].equals("1")) return c.length > 2 && c[2].matches("\\d{1,5}") ? Integer.parseInt(c[2]) : 0;
                }
                return -1;
            }
        }
        return -1;
    }
    // PEANUTS end

    /** Check the pack itself: an adopted job may have lost its shaders_missing count (issue #81). Reads only the library's entry table. */
    static int missing(InputStream tools, String titleId, File library) throws IOException {
        return missingKeys(runtimeKeys(tools, titleId), titleId, library);
    }

    /** A first build may lack only boot-generated outputs; every file-based key must still be present. Null preserves normal failure handling. */
    public static java.util.List<String> missingRuntime(File profile, File found) throws IOException { return missingRuntime(profile, found, false); }

    /**
     * 3DECKER-NX: sameBuild: the dump is the one version the profile's tables were made from. A split may then also hold shaders the map does not name (a reader newer than
     * the map, or a capture's own): with every file-based key there it is not another build, and the extra ones are left out, as the library takes the map's keys only.
     * FINAL FANTASY VIII Remastered and L.A. Noire (#951, #950) stopped before their capture start for them, and the player was told that DLC was missing.
     * An empty list: nothing is missing, the split only holds more. Only for a map with run-time rows; any other keeps the exact comparison
     */
    public static java.util.List<String> missingRuntime(File profile, File found, boolean sameBuild) throws IOException {
        Set<String> expected = new HashSet<>(), runtime = new HashSet<>(), have = new HashSet<>();
        for (File file : new File[] {profile, found}) {
            try (BufferedReader r = java.nio.file.Files.newBufferedReader(file.toPath(), StandardCharsets.UTF_8)) {
                for (String line; (line = r.readLine()) != null; ) {
                    String[] cols = line.split("\t");
                    if (cols.length < 5 || !cols[0].endsWith(".bin")) continue;
                    if (file == profile) {
                        expected.add(cols[3]);
                        if (cols[4].startsWith("/glslc_capture/") || cols[4].startsWith("/nvn_shdump/")) runtime.add(cols[3]);   // 3DECKER-NX: or made while playing (PLAY)
                    } else have.add(cols[3]);
                }
            }
        }
        boolean more = !expected.containsAll(have);
        if (more && (!sameBuild || runtime.isEmpty())) return null;   // a changed or different build
        expected.removeAll(have);
        if (expected.isEmpty() && !more || !runtime.containsAll(expected)) return null;
        return new java.util.ArrayList<>(new java.util.TreeSet<>(expected));
    }

    // PEANUTS begin: a profile whose shaders are all compiled by the game at run time (The Binding of Isaac: Afterbirth+, 43 GLSLC outputs at boot)
    /**
     * Whether every shader row of the profile's map (profileMap: dm/games/&lt;title ID&gt;/shader_map.tsv) is a GLSLC run-time capture (/glslc_capture/ source), and it has
     * one at least. Its game files hold no shader, so the first pass of an on-device build splits none: that pass builds an empty library and Build's capture boot
     * (RuntimeShaders) feeds the second pass (PackService.emptySplit, the shaders step; vk_android_delta.py package_keys). A map with one file-based row is not
     */
    public static boolean allRuntime(File profileMap) throws IOException {
        boolean any = false;
        try (BufferedReader r = java.nio.file.Files.newBufferedReader(profileMap.toPath(), StandardCharsets.UTF_8)) {
            for (String line; (line = r.readLine()) != null; ) {
                String[] cols = line.split("\t");
                if (cols.length < 5 || !cols[0].endsWith(".bin")) continue;
                if (!cols[4].startsWith("/glslc_capture/")) return false;
                any = true;
            }
        }
        return any;
    }
    // PEANUTS end

    /**
     * 3DECKER-NX: the version the shipped map describes: the package build, or the last of shader_versions when the package is a registered build that shader_versions
     * leaves out (a game that gained an update: the map is still the older version's)
     */
    private static String mapVersion(String pkg, java.util.List<String> versions, Set<String> builds) {
        return pkg == null || versions.isEmpty() || versions.contains(pkg) || !builds.contains(pkg) ? pkg : versions.get(versions.size() - 1);
    }

    private static void versions(String row, java.util.List<String> into) { for (String v : row.trim().split("\\s+")) if (v.matches("v[0-9]+")) into.add(v); }

    /** The shipped shader map describes the package build, not every registered older game version. */
    static boolean matchesBuild(InputStream tools, String titleId, java.util.List<String> actual) throws IOException {
        String name = "dm/games/" + titleId + "/game.tsv";
        String kitName = "dm/games/" + titleId + "/game.tsv";   // kit format
        String primary = null;
        java.util.Map<String, String[]> builds = new java.util.HashMap<>();
        java.util.List<String> listed = new java.util.ArrayList<>();   // 3DECKER-NX
        try (ZipInputStream zip = new ZipInputStream(tools)) {
            for (ZipEntry e; (e = zip.getNextEntry()) != null; ) {
                if (!name.equals(e.getName()) && !kitName.equals(e.getName())) continue;
                BufferedReader r = new BufferedReader(new InputStreamReader(zip, StandardCharsets.UTF_8));
                for (String line; (line = r.readLine()) != null; ) {
                    String[] cols = line.split("\t");
                    if (cols.length > 1 && cols[0].equals("package")) primary = cols[1];
                    if (cols.length > 3 && cols[0].equals("build")) builds.put(cols[1], cols);
                    if (cols.length > 1 && cols[0].trim().equals("shader_versions")) versions(cols[1], listed);   // 3DECKER-NX
                }
                break;
            }
        }
        String[] expected = builds.get(mapVersion(primary, listed, builds.keySet()));   // 3DECKER-NX: mapVersion
        if (expected == null) return false;
        boolean checked = false;
        for (int i = 3; i < expected.length; i++) {
            String[] pair = expected[i].split("=", 2);
            if (pair.length != 2 || pair[1].length() < 32) continue;
            boolean found = false;
            for (String value : actual) {
                String[] a = value.split("=", 2);
                if (a.length == 2 && a[0].equals(pair[0]) && a[1].length() >= 32 && a[1].substring(0, 32).equalsIgnoreCase(pair[1].substring(0, 32))) found = true;
            }
            if (!found) return false;
            checked = true;
        }
        return checked;
    }

    /**
     * Required file-based shaders: optional keys and deliberately selected libraries are not incomplete packs. Nor are the rows a map that is the union of
     * several versions (game.tsv shader_versions) tags with a version other than its package build's: the caller checked the pack is of that build
     * (matchesBuild), and the packer leaves those rows out for it (ShaderLibs.otherVersionKeys, pack_android.py may_lack). Counted, they asked for a build
     * after every build: 1,185 for Breath of the Wild 1.9.0, 451 for DRAGON BALL: Sparking! ZERO 2.0.76 (#658, #1819)
     */
    static int missingStatic(InputStream tools, String titleId, File library, File saved) throws IOException { return missingStatic(tools, titleId, library, saved, null); }

    /** 3DECKER-NX: split: the shader_map.tsv of the job's split, null to count all: then only those it lacks too. One that it has was in the game files and could not be made */
    static int missingStatic(InputStream tools, String titleId, File library, File saved, File split) throws IOException {   // 3DECKER-NX: saved: playDir
        Set<Long> keys = new HashSet<>(), optional = new HashSet<>();
        java.util.List<String[]> tagged = new java.util.ArrayList<>();   // {key, source} of the rows whose source may name a version
        java.util.List<String> versions = new java.util.ArrayList<>();
        String root = "dm/games/" + titleId + "/";
        String kitRoot = "dm/games/" + titleId + "/";   // kit format
        String pkg = null;
        Set<String> builds = new HashSet<>();   // 3DECKER-NX
        boolean found = false, selected = false;
        try (ZipInputStream zip = new ZipInputStream(tools)) {
            for (ZipEntry e; (e = zip.getNextEntry()) != null; ) {
                String name = e.getName();
                String base = name.startsWith(root) ? root : name.startsWith(kitRoot) ? kitRoot : null;
                if (base == null) continue;
                if (name.equals(base + "shader_seen.tsv")) selected = true;
                boolean map = name.equals(base + "shader_map.tsv"), opt = name.equals(base + "shader_optional.tsv"), game = name.equals(base + "game.tsv");
                if (!map && !opt && !game) continue;
                if (map) found = true;
                BufferedReader r = new BufferedReader(new InputStreamReader(map ? PackedTable.open(zip, name) : zip, StandardCharsets.UTF_8));   // 3DECKER-NX: as in runtimeKeys
                for (String line; (line = r.readLine()) != null; ) {
                    if (game) {
                        String[] c = line.split("\t", 2);
                        if (c.length < 2) continue;
                        if (c[0].trim().equals("package")) pkg = c[1].trim();
                        if (c[0].trim().equals("shader_versions")) versions(c[1], versions);
                        if (c[0].trim().equals("build")) builds.add(c[1].split("\t", 2)[0].trim());   // 3DECKER-NX
                        continue;
                    }
                    if (line.isEmpty() || line.startsWith("#") || line.startsWith("package\t")) continue;
                    String[] cols = line.split("\t");
                    try {
                        if (map && cols.length >= 5 && cols[4].startsWith("/nvn_shdump/") && (saved == null || !new File(saved, cols[3] + ".code").isFile())) continue;   // 3DECKER-NX: not seen on this phone yet
                        if (map && cols.length >= 5 && cols[0].endsWith(".bin") && !cols[4].startsWith("/glslc_capture/")) {
                            keys.add(Long.parseUnsignedLong(cols[3], 16));
                            if (cols[4].startsWith("/v") || cols[4].contains("@v")) tagged.add(new String[] {cols[3], cols[4]});
                        }
                        else if (opt) optional.add(Long.parseUnsignedLong(cols[0], 16));
                    } catch (NumberFormatException ex) { throw new IOException("Invalid shader key in " + name, ex); }
                }
            }
        }
        if (!found) return 0;   // a generated profile may live only with its pack: no shipped map to compare
        keys.removeAll(optional);
        pkg = mapVersion(pkg, versions, builds);   // 3DECKER-NX
        if (pkg != null && versions.contains(pkg))
            for (String v : versions) if (!v.equals(pkg)) for (String[] t : tagged) if (taggedWith(t[1], v)) keys.remove(Long.parseUnsignedLong(t[0], 16));
        if (split != null) try (BufferedReader r = java.nio.file.Files.newBufferedReader(split.toPath(), StandardCharsets.UTF_8)) {   // 3DECKER-NX
            for (String l; (l = r.readLine()) != null; ) {
                String[] c = l.split("\t");
                if (c.length > 4 && c[3].matches("[0-9a-fA-F]{16}")) keys.remove(Long.parseUnsignedLong(c[3], 16));
            }
        }
        return selected ? 0 : missingKeys(keys, titleId, library);
    }

    /** Whether a map row's source is tagged with version v (shader_split.py: /v1507328/Common/..., main@v1507328), as ShaderLibs.otherVersionKeys reads it */
    private static boolean taggedWith(String source, String v) {
        int at = source.indexOf("@" + v), end = at + v.length() + 1;
        return source.startsWith("/" + v + "/") || at >= 0 && (end >= source.length() || !Character.isDigit(source.charAt(end)));
    }

    /** 3DECKER-NX: how many shaders the library has (its header's entry count), 0 when it does not read */
    static int libraryCount(File library) {
        try (RandomAccessFile f = new RandomAccessFile(library, "r")) {
            if (f.length() < 128 || Integer.reverseBytes(f.readInt()) != 0x4B56534D) return 0;
            f.seek(72);
            return Math.max(0, Integer.reverseBytes(f.readInt()));
        } catch (IOException e) { return 0; }
    }

    private static int missingKeys(Set<Long> keys, String titleId, File library) throws IOException {
        if (keys.isEmpty()) return 0;
        // dmsh_abi_vk.h: 128-byte header; entry_count/off at 72/76; 64-byte entries, key at 0 and module count at 17.
        try (RandomAccessFile f = new RandomAccessFile(library, "r")) {
            if (f.length() < 128 || Integer.reverseBytes(f.readInt()) != 0x4B56534D || Integer.reverseBytes(f.readInt()) != 1)
                throw new IOException("Cannot read the run-time shader library: " + library.getName());
            byte[] game = new byte[16]; f.seek(40); f.readFully(game);
            if (!titleId.equalsIgnoreCase(new String(game, StandardCharsets.US_ASCII)))
                throw new IOException("The shader library belongs to another game.");
            f.seek(72);
            long count = Integer.toUnsignedLong(Integer.reverseBytes(f.readInt()));
            long offset = Integer.toUnsignedLong(Integer.reverseBytes(f.readInt()));
            if (offset < 128 || offset > f.length() || count > (f.length() - offset) / 64)
                throw new IOException("The shader library's entry table is incomplete.");
            for (long i = 0; i < count && !keys.isEmpty(); i++) {
                f.seek(offset + i * 64);
                long key = Long.reverseBytes(f.readLong());
                f.seek(offset + i * 64 + 17);
                if (f.readUnsignedByte() != 0) keys.remove(key);
            }
        }
        return keys.size();
    }
}
