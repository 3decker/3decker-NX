package dev.peanuts.mods;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.net.URLEncoder;
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.text.Normalizer;
import java.util.ArrayList;
import java.util.Enumeration;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;
import java.util.zip.ZipOutputStream;

/**
 * Mods to download for a game, from GameBanana's public API: the game is found by its name, its mods come a page at a time, and each mod's files are judged by their own
 * list of contents (RawFileList) before anything is downloaded, so the list shows what this app can install: a zip with romfs/, exefs/ or cheats/ for this game.
 * <ul>
 * <li>A .7z or .rar with such folders is listed too, but opens its page: the app unpacks zips only.</li>
 * <li>A Switch 2 game takes files (romfs) and not code (exefs), as {@link ModImporter}.</li>
 * <li>GameBanana does not say which version of the game a mod is for; the mod's own page does.</li>
 * </ul>
 * No Android classes but org.json (on the device); runs on a worker thread.
 */
public final class ModFetch {
    private ModFetch() {}

    /** The one switch of everything from GameBanana: the list, its photos (ModPhotos) and its downloads. false: no row opens it and nothing asks that site */
    public static final boolean GAMEBANANA = true;

    static final String API = "https://gamebanana.com/apiv11/";
    static final int PAGE = 20;

    /** A folder in a download that holds a mod: path ("" for the top), what is in it, and whether it is under the Switch 1 program's title ID of a Switch 2 Edition */
    public static final class Root {
        public final String path;
        boolean romfs, exefs, cheats, sibling, exact = true;
        Root(String path) { this.path = path; }
    }

    /** What a file's contents are to this game; DECLINED: its author asks apps not to download it ({@link #declines}) */
    public enum Use { OK, DECLINED, ARCHIVE, CODE, OTHER_GAME, NOTHING }

    public static final class Judged {
        public Use use = Use.NOTHING;
        public final List<Root> roots = new ArrayList<>();
        /** The zip goes to the install as it is (ModImporter knows its layout); else one root is taken out of it ({@link #slice}) */
        public boolean whole;
        boolean plugin;   // a code patch or a plugin anywhere in it

        /** Whether something of it changes the game's code */
        public boolean code() { if (plugin) return true; for (Root r : roots) if (r.exefs) return true; return roots.isEmpty(); }

        /** What of it only replaces the game's files (no code, no cheats), for the graphics list; null: nothing */
        Judged files() {
            if (plugin || use != Use.OK && use != Use.ARCHIVE && use != Use.DECLINED) return null;
            Judged j = new Judged();
            j.use = use;
            for (Root r : roots) if (r.romfs && !r.exefs && !r.cheats) j.roots.add(r);
            j.whole = whole && j.roots.size() == roots.size();
            return j.roots.isEmpty() ? null : j;
        }
    }

    public static final class Download {
        public final String file, url, md5, note;
        public final long size;
        public final Judged judged;
        Download(String file, String url, String md5, String note, long size, Judged judged) { this.file = file; this.url = url; this.md5 = md5; this.note = note; this.size = size; this.judged = judged; }
    }

    public static final class Mod {
        public final String name, author, kind, page;
        /** Its small picture's address (ModPhotos.url), empty for none; when it was last updated, in seconds since 1970, 0 when not said */
        public String photo = "";
        public long updated;
        public final List<Download> files = new ArrayList<>();
        Mod(String name, String author, String kind, String page) { this.name = name; this.author = author; this.kind = kind; this.page = page; }
        /** This mod with what of it only replaces files (Judged.files) */
        Mod files() {
            Mod m = new Mod(name, author, kind, page);
            m.photo = photo; m.updated = updated;
            for (Download d : files) { Judged j = d.judged.files(); if (j != null) m.files.add(new Download(d.file, d.url, d.md5, d.note, d.size, j)); }
            return m;
        }
        /** 3DECKER-NX: nothing of it is for apps to download, as its author asks: its page only */
        public boolean declined() { for (Download d : files) if (d.judged.use == Use.DECLINED) return usable().isEmpty(); return false; }
        /** The files that can be installed here */
        public List<Download> usable() { List<Download> l = new ArrayList<>(); for (Download d : files) if (d.judged.use == Use.OK) l.add(d); return l; }
    }

    /** One page of a game's mods: what can be used of it, how many mods it looked at, and whether there are more */
    public static final class Page {
        public final List<Mod> mods = new ArrayList<>();
        public int looked, code;
        public boolean more;
    }

    // ---- The game ----

    private static String plain(String s) {
        return Normalizer.normalize(s, Normalizer.Form.NFD).replaceAll("\\p{M}+", "").toLowerCase(Locale.ROOT).replace("&", " and ").replaceAll("[^a-z0-9]+", " ").trim();
    }

    /** The names to ask for: the game's, without its edition, and without its subtitle's dash part */
    static List<String> names(String name) {
        Set<String> out = new LinkedHashSet<>();
        String n = name.replaceAll("[™®©]", "").trim();
        out.add(n);
        String e = n.replaceFirst("(?i)\\s*[\\u2013\\u2014:-]?\\s*Nintendo Switch\\s*2 Edition.*$", "").replaceFirst("\\s*\\([^)]*\\)\\s*$", "").trim();
        if (!e.isEmpty()) out.add(e);
        String d = e.replaceFirst("\\s+[\\u2013\\u2014-]\\s+.*$", "").replaceFirst("(?i)\\s+((the )?(definitive|complete|ultimate|deluxe|remastered)( edition)?)$", "").trim();
        if (d.length() >= 4) out.add(d);
        d = d.replaceFirst("(?i)\\s*[:-]?\\s+[a-z]+ edition$", "").trim();
        if (d.length() >= 4) out.add(d);
        int comma = d.indexOf(',');   // "Pokémon: Let's Go, Eevee!": one page for the pair
        if (comma >= 8) out.add(d.substring(0, comma));
        return new ArrayList<>(out);
    }

    /** What to ask NameMatch for a name: it looks for the words as they stand inside its names, so one other dash or colon finds nothing; the first words find the rest */
    static List<String> questions(String n) {
        Set<String> q = new LinkedHashSet<>();
        q.add(n);
        String head = n.split("\\s*[:+&,\\u2013\\u2014]\\s*|\\s+-\\s*", 2)[0].trim();
        if (head.length() >= 4) q.add(head);
        String[] w = n.split("[\\s:,]+");
        if (w.length > 2 && (w[0] + " " + w[1]).length() >= 5 && !w[0].equalsIgnoreCase("the")) q.add(w[0] + " " + w[1]);
        if (w.length > 3) q.add(w[0] + " " + w[1] + " " + w[2]);   // "Final Fantasy" alone has more games than one answer holds
        if (plain(w[0]).equals("pokemon") && w.length > 1) {   // the second of a pair is at the end of the page's name
            String rest = n.substring(n.indexOf(' ') + 1);
            q.add("& " + rest); q.add("and " + rest);
        }
        return new ArrayList<>(q);
    }

    /** Two versions of a game on one page ("Pokemon Sword & Shield", "Pokemon Brilliant Diamond and Shining Pearl"): whether the game asked for is one of them */
    static boolean pair(String theirs, String asked) {
        int i = theirs.indexOf(" and ");
        if (i < 0 || asked.contains(" and ") || asked.indexOf(' ') < 0) return false;
        String series = asked.substring(0, asked.indexOf(' ') + 1);
        return series.equals("pokemon ") && (theirs.substring(0, i).equals(asked) || theirs.startsWith(series) && asked.equals(series + theirs.substring(i + 5)));
    }

    /** How well a GameBanana game fits: 0 not this game, else more is better. Its name may end in a platform ("(Switch)", "(WiiU)", "(PC)") */
    static int fit(String theirs, String asked, boolean s2) {
        java.util.regex.Matcher m = java.util.regex.Pattern.compile("^(.*?)\\s*\\(([^)]*)\\)\\s*$").matcher(theirs);
        String base = theirs, tag = "";
        if (m.matches() && !plain(theirs).equals(plain(asked))) { base = m.group(1); tag = plain(m.group(2)); }
        if (!plain(base).equals(plain(asked)) && !pair(plain(base), plain(asked))) return 0;
        if (tag.isEmpty() || tag.matches("[0-9]{4}")) return 2;   // a year: the remake's page ("Super Mario RPG (2023)")
        if (tag.contains("switch 2")) return s2 ? 4 : 0;
        return tag.contains("switch") ? 3 : 0;
    }

    /** GameBanana's game for a title; 0: it has none. IOException: no answer */
    public static long game(String name, String titleId) throws IOException {
        boolean s2 = titleId.toUpperCase(Locale.ROOT).startsWith("04");
        List<String> names = names(name);
        Map<Long, String> seen = new LinkedHashMap<>();
        Set<String> asked = new java.util.HashSet<>();
        for (String n : names) for (String q : questions(n)) {
            if (!asked.add(q.toLowerCase(Locale.ROOT))) continue;
            try {
                JSONArray l = object(API + "Util/Game/NameMatch?_sName=" + enc(q)).optJSONArray("_aRecords");
                for (int i = 0; l != null && i < l.length(); i++) { JSONObject o = l.getJSONObject(i); seen.put(o.optLong("_idRow"), o.optString("_sName")); }
            } catch (JSONException e) { throw new IOException("an answer that is not a list of games"); }
            long best = 0; int score = 0;
            for (Map.Entry<Long, String> e : seen.entrySet()) { int f = fit(e.getValue(), n, s2); if (f > score) { score = f; best = e.getKey(); } }
            if (score > 2 || score == 2 && asked.size() > 1) return best;   // a page without a platform: one more question first, the Switch's own may go by another spelling
        }
        for (String n : names) for (Map.Entry<Long, String> e : seen.entrySet()) if (fit(e.getValue(), n, s2) > 0) return e.getKey();
        return 0;
    }

    // ---- Asking less when the site does not answer ----

    /** The site did not answer, or asked to slow down: seconds until it is asked again */
    public static final class Wait extends IOException {
        private static final long serialVersionUID = 1;
        public final int seconds;
        Wait(int seconds) { super("asked again in " + seconds + " s"); this.seconds = seconds; }
    }

    /** The pause after a failure: 3 s, twice as long after each one more up to a minute, what the site asks for (up to 5 minutes) when it says so */
    static final class Backoff {
        private int fails;
        private long until;
        synchronized int left(long now) { return until <= now ? 0 : (int) ((until - now + 999) / 1000); }
        synchronized void fail(long now, int asked) {
            if (asked <= 0 && until > now) return;   // requests that ran together fail together: one failure
            long s = asked > 0 ? Math.min(300, asked) : Math.min(60, 3L << Math.min(fails, 5));
            fails++;
            until = Math.max(until, now + s * 1000);
        }
        synchronized void ok() { fails = 0; }
    }

    static final Backoff PAUSE = new Backoff();

    private static long now() { return System.nanoTime() / 1_000_000; }

    private static byte[] ask(String url) throws IOException {
        if (!GAMEBANANA) throw new IOException("off");
        int left = PAUSE.left(now());
        if (left > 0) throw new Wait(left);
        try { return CheatFetch.get(url); } catch (CheatFetch.Http e) {
            if (e.code == 429 || e.code == 503) { PAUSE.fail(now(), e.retry > 0 ? e.retry : 30); throw new Wait(PAUSE.left(now())); }
            throw e;
        }
    }

    // ---- The mods ----

    private static final java.util.regex.Pattern LOOKS = java.util.regex.Pattern.compile("texture|visual|graphic|shad(e|ing)|effect|light|weather|model|skin|tileset|\\b(g?ui|hud)s?\\b");
    private static final Map<Long, List<Long>> CATEGORIES = new java.util.concurrent.ConcurrentHashMap<>();

    /** Whether a category of GameBanana's is about how the game looks. The names are each game's own ("Textures", "Visual Overhaul", "ReShade Presets", "Skins", "GUIs") */
    static boolean looks(String category) { return LOOKS.matcher(category.toLowerCase(Locale.ROOT)).find(); }

    /** The game's categories about how it looks, those with the most mods first, eight at most: each is one question a page */
    private static List<Long> categories(long game) throws IOException, JSONException {
        List<Long> known = CATEGORIES.get(game);
        if (known != null) return known;
        JSONArray l = new JSONArray(new String(ask(API + "Mod/Categories?_idGameRow=" + game + "&_sSort=a_to_z&_bShowEmpty=false"), StandardCharsets.UTF_8));
        List<JSONObject> c = new ArrayList<>();
        for (int i = 0; i < l.length(); i++) { JSONObject o = l.getJSONObject(i); if (looks(o.optString("_sName")) && !o.optBoolean("_bIsObsolete")) c.add(o); }
        c.sort((x, y) -> Long.compare(y.optLong("_nItemCount"), x.optLong("_nItemCount")));
        List<Long> out = new ArrayList<>();
        for (JSONObject o : c) if (out.size() < 8) out.add(o.optLong("_idRow"));
        CATEGORIES.put(game, out);
        return out;
    }

    /** Page n of the game's mods as GameBanana lists them: every category's (graphics: those about how the game looks, the most seen first) into records; whether there are more */
    private static boolean index(long game, int n, String search, boolean graphics, List<JSONObject> records) throws IOException, JSONException {
        List<Long> cats = graphics ? categories(game) : java.util.Collections.singletonList(0L);
        int each = cats.isEmpty() ? PAGE : Math.max(5, (PAGE + cats.size() - 1) / cats.size());
        boolean more = false;
        for (long c : cats) {
            JSONObject o = new JSONObject(new String(ask(API + "Mod/Index?_nPerpage=" + each + "&_nPage=" + n + "&_aFilters%5BGeneric_Game%5D=" + game
                    + (c == 0 ? "" : "&_aFilters%5BGeneric_Category%5D=" + c)
                    + (search == null || search.isEmpty() ? "" : "&_aFilters%5BGeneric_Name%5D=contains%2C" + enc(search)) + "&_sSort=Generic_MostDownloaded"), StandardCharsets.UTF_8));
            JSONArray l = o.optJSONArray("_aRecords");
            JSONObject meta = o.optJSONObject("_aMetadata");
            for (int i = 0; l != null && i < l.length(); i++) records.add(l.getJSONObject(i));
            more |= meta != null && (long) n * each < meta.optLong("_nRecordCount");
        }
        if (cats.size() > 1) records.sort((x, y) -> Long.compare(y.optLong("_nViewCount"), x.optLong("_nViewCount")));
        return more;
    }

    /** Whether a record may be listed: not marked as sensitive there, nor behind a warning, and with files */
    static boolean listed(JSONObject r) {
        return !r.optBoolean("_bHasContentRatings") && "show".equals(r.optString("_sInitialVisibility", "show")) && r.optBoolean("_bHasFiles", true);
    }

    /** Page n (from 1) of the game's mods, the most downloaded first; search: words in the name, or null; graphics: only what changes how the game looks and nothing of its code */
    public static Page page(long game, int n, String search, boolean graphics, String titleId) throws IOException {
        Page p = new Page();
        List<JSONObject> l = new ArrayList<>();
        try { p.more = index(game, n, search, graphics, l); } catch (JSONException e) { throw new IOException("an answer that is not a list of mods"); }
        catch (Wait e) { throw e; } catch (IOException e) { PAUSE.fail(now(), 0); throw e; }
        ExecutorService ex = Executors.newFixedThreadPool(6);
        try {
            p.looked = l.size();
            List<Future<Mod>> run = new ArrayList<>();
            for (JSONObject r : l) if (listed(r)) run.add(ex.submit(() -> mod(r, titleId)));
            int failed = 0;
            for (Future<Mod> f : run) {
                Mod m;
                try { m = f.get(); } catch (java.util.concurrent.ExecutionException e) { failed++; continue; } catch (InterruptedException e) { throw new IOException("stopped"); }
                if (graphics) m = m.files();
                boolean show = false;
                for (Download d : m.files) { show |= d.judged.use == Use.OK || d.judged.use == Use.ARCHIVE || d.judged.use == Use.DECLINED; }
                if (show) p.mods.add(m);
                else for (Download d : m.files) if (d.judged.use == Use.CODE) { p.code++; break; }
            }
            int left = PAUSE.left(now());
            if (left > 0) throw new Wait(left);   // the site asked to slow down half way: part of a page would pass for all of it
            if (failed > 0 && failed == run.size()) { PAUSE.fail(now(), 0); throw new IOException("none of the mods' files could be read"); }
            PAUSE.ok();
        } finally { ex.shutdownNow(); }
        return p;
    }

    private static Mod mod(JSONObject r, String titleId) throws IOException, JSONException {
        JSONObject by = r.optJSONObject("_aSubmitter"), cat = r.optJSONObject("_aRootCategory");
        long id = r.getLong("_idRow");
        Mod m = new Mod(r.optString("_sName").trim(), by == null ? "" : by.optString("_sName"), cat == null ? "" : cat.optString("_sName"), "https://gamebanana.com/mods/" + id);
        m.photo = ModPhotos.url(r.optJSONObject("_aPreviewMedia"));
        m.updated = Math.max(r.optLong("_tsDateUpdated"), r.optLong("_tsDateAdded"));
        JSONArray files = object(API + "Mod/" + id + "/DownloadPage").optJSONArray("_aFiles");
        for (int i = 0; files != null && i < files.length() && m.files.size() < 12; i++) {
            JSONObject f = files.getJSONObject(i);
            String name = f.optString("_sFile"), low = name.toLowerCase(Locale.ROOT), url = f.optString("_sDownloadUrl");
            boolean zip = low.endsWith(".zip");
            if (f.optBoolean("_bIsArchived") || !zip && !low.endsWith(".7z") && !low.endsWith(".rar") || !url.startsWith("https://gamebanana.com/") || "infected".equals(f.optString("_sAvResult"))) continue;
            Judged j;
            try { j = judge(java.util.Arrays.asList(new String(ask(API + "File/" + f.getLong("_idRow") + "/RawFileList"), StandardCharsets.UTF_8).split("\r?\n")), titleId, zip); }
            catch (IOException e) { continue; }
            m.files.add(new Download(name, url, f.optString("_sMd5Checksum"), f.optString("_sDescription"), f.optLong("_nFilesize"), j));
        }
        return m;
    }

    /**
     * 3DECKER-NX: a file named .disable_gb1click anywhere in a download is its author's request that no app installs it, GameBanana's rule for installers
     * (its wiki page "1-Click Mod Installers"). With "_" and a name after it, it is for that app alone: another app's is not for this one
     */
    static boolean declines(List<String> paths) {
        for (String raw : paths) {
            String p = raw.trim().replace('\\', '/').toLowerCase(Locale.ROOT), name = p.substring(p.lastIndexOf('/') + 1);
            if (name.equals(".disable_gb1click") || name.startsWith(".disable_gb1click_3decker")) return true;
        }
        return false;
    }

    /** What a download is to this game, by its paths */
    static Judged judge(List<String> paths, String titleId, boolean zip) {
        Judged j = contents(paths, titleId, zip);
        if ((j.use == Use.OK || j.use == Use.ARCHIVE) && declines(paths)) j.use = Use.DECLINED;
        return j;
    }

    private static Judged contents(List<String> paths, String titleId, boolean zip) {
        Judged j = new Judged();
        boolean s2 = titleId.toUpperCase(Locale.ROOT).startsWith("04"), patches = false, other = false, atmosphere = false, addOn = false;
        Map<String, Root> roots = new LinkedHashMap<>();
        for (String raw : paths) {
            j.plugin |= raw.trim().toLowerCase(Locale.ROOT).matches(".*\\.(ips|ips32|pchtxt|nro|nso)");
            String[] part = raw.trim().replace('\\', '/').split("/");
            boolean theirs = true, sibling = false;
            for (int i = 0; i + 1 < part.length; i++) {
                String s = part[i];
                if (s.matches("0[14][0-9A-Fa-f]{14}")) {
                    if (s.equalsIgnoreCase(titleId)) sibling = false;
                    else if (ModImporter.isSwitch1Sibling(s, titleId)) sibling = true;
                    else if (ModStore.addOnIndex(s, titleId) > 0) addOn = true;
                    else { theirs = false; other = true; break; }
                }
                if (s.equalsIgnoreCase("exefs_patches")) { patches |= part[part.length - 1].toLowerCase(Locale.ROOT).matches(".*\\.(ips|ips32|pchtxt)"); break; }
                String k = s.toLowerCase(Locale.ROOT);
                boolean cheat = k.equals("cheats") && part[part.length - 1].toLowerCase(Locale.ROOT).matches("[0-9a-f]{16}\\.txt");
                if (!k.equals("romfs") && !k.equals("exefs") && !cheat) continue;
                String at = String.join("/", java.util.Arrays.asList(part).subList(0, i));
                Root r = roots.computeIfAbsent(at, Root::new);
                r.sibling = sibling; r.exact &= s.equals(k);
                if (k.equals("romfs")) r.romfs = true; else if (k.equals("exefs")) r.exefs = true; else r.cheats = true;
                atmosphere |= part[0].equals("atmosphere") && at.startsWith("atmosphere/contents/");
                break;
            }
            if (!theirs) continue;
        }
        boolean code = patches;
        for (Root r : roots.values()) {
            if (s2 && (r.exefs && !r.sibling)) { code = true; continue; }
            if (r.sibling && !r.romfs) continue;   // the Switch 1 program's code or cheats: not this game's
            j.roots.add(r);
        }
        if (s2 && patches) j.roots.clear();
        if (j.roots.isEmpty()) {
            j.use = code ? s2 ? Use.CODE : zip ? Use.OK : Use.ARCHIVE : other ? Use.OTHER_GAME : Use.NOTHING;
            j.whole = true;   // patches alone
            return j;
        }
        j.use = zip ? Use.OK : Use.ARCHIVE;
        if (j.roots.size() == 1) {
            Root r = j.roots.get(0);
            String last = r.path.substring(r.path.lastIndexOf('/') + 1);
            j.whole = r.exact && !r.sibling && (patches || addOn || atmosphere || r.path.isEmpty() || r.path.indexOf('/') < 0 && !last.matches("0[14][0-9A-Fa-f]{14}"));
        }
        return j;
    }

    // ---- The download ----

    /** The file to a zip of the cache that {@link dev.peanuts.settings.ModsSection#installPicked} takes; root: the folder taken out of it, null for the zip as it is */
    public static void download(Download d, Root root, File to, CheatFetch.Step step) throws IOException {
        if (!GAMEBANANA || d.judged.use != Use.OK) throw new IOException("not for apps to download");
        CheatFetch.download(d.url, to, step);
        if (d.md5.matches("[0-9a-fA-F]{32}") && !d.md5.equalsIgnoreCase(md5(to))) { to.delete(); throw new IOException("the file arrived damaged"); }
        if (root == null) return;
        File cut = new File(to.getPath() + ".cut");
        try {
            slice(to, root, cut);
            Files.move(cut.toPath(), to.toPath(), java.nio.file.StandardCopyOption.REPLACE_EXISTING);
        } finally { cut.delete(); }
    }

    /** One mod folder of a zip as a zip of its own, with romfs/, exefs/ and cheats/ at the top (a Switch 1 sibling's: its romfs alone) */
    static void slice(File zip, Root root, File out) throws IOException {
        String at = root.path.isEmpty() ? "" : root.path + "/";
        int n = 0;
        ModImporter.Budget budget = new ModImporter.Budget(out);   // 3DECKER-NX: as the unpacking after it
        try (ZipFile z = open(zip); ZipOutputStream o = new ZipOutputStream(new java.io.BufferedOutputStream(Files.newOutputStream(out.toPath()), 1 << 16))) {
            o.setLevel(1);
            byte[] b = new byte[1 << 16];
            Set<String> made = new java.util.HashSet<>();
            for (Enumeration<? extends ZipEntry> e = z.entries(); e.hasMoreElements(); ) {
                ZipEntry x = e.nextElement();
                String name = x.getName().replace('\\', '/');
                if (x.isDirectory() || name.endsWith("/") || !name.startsWith(at)) continue;
                String rest = name.substring(at.length());
                int c = rest.indexOf('/');
                String top = c < 0 ? "" : rest.substring(0, c).toLowerCase(Locale.ROOT);
                if (!top.equals("romfs") && (root.sibling || !top.equals("exefs") && !top.equals("cheats"))) continue;
                String as = top + rest.substring(c);
                if (!made.add(as)) continue;
                budget.entry();
                o.putNextEntry(new ZipEntry(as));
                try (InputStream in = z.getInputStream(x)) { for (int r; (r = in.read(b)) > 0; ) { budget.bytes(r); o.write(b, 0, r); } }
                o.closeEntry();
                n++;
            }
        }
        if (n == 0) throw new IOException("the zip does not hold the folder " + (root.path.isEmpty() ? "romfs" : root.path));
    }

    private static ZipFile open(File f) throws IOException {
        try { return new ZipFile(f); } catch (IllegalArgumentException | java.util.zip.ZipException e) {
            try { return new ZipFile(f, Charset.forName("IBM437")); } catch (IllegalArgumentException x) { throw new IOException("the zip cannot be read"); }   // names in a Windows code page
        }
    }

    private static String md5(File f) throws IOException {
        try (InputStream in = Files.newInputStream(f.toPath())) {
            java.security.MessageDigest m = java.security.MessageDigest.getInstance("MD5");
            byte[] b = new byte[1 << 16];
            for (int r; (r = in.read(b)) > 0; ) m.update(b, 0, r);
            StringBuilder s = new StringBuilder();
            for (byte x : m.digest()) s.append(String.format("%02x", x & 0xff));
            return s.toString();
        } catch (java.security.NoSuchAlgorithmException e) { throw new IOException(e); }
    }

    private static String enc(String s) throws IOException { return URLEncoder.encode(s, "UTF-8"); }

    private static JSONObject object(String url) throws IOException, JSONException { return new JSONObject(new String(ask(url), StandardCharsets.UTF_8)); }
}
