package dev.peanuts;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * The companion catalog: the Eden Duo companions' GitHub releases, whose assets are `<TITLEID>-<Name>-<version>.dsmod.zip` (older ones `<TITLEID>.dsmod.zip`); every
 * release is kept (found in review: same GitHub Releases API as today, just stop discarding older releases), newest version first per title, so a game's companion
 * can be installed, switched between versions or rolled back (dev.peanuts.ui.CompanionVersions). Names come from the repository's catalog.json (title id → game name).
 * Same packages, same format as Eden Duo (PACKAGE_FORMAT.md).
 */
public final class Catalog {
    public static final String RELEASES = "https://api.github.com/repos/igawa6/eden-duo-companions/releases?per_page=100";
    public static final String NAMES = "https://raw.githubusercontent.com/igawa6/eden-duo-companions/main/catalog.json";
    private static final Pattern ASSET = CompanionFile.ASSET;   // one rule for the catalog's asset names and a picked file's name
    private static final Pattern SHA256_DIGEST = Pattern.compile("sha256:([0-9A-Fa-f]{64})");

    /** One release of one title's companion. sha256/sha256Url: see Installer.verify - at most one of them is set, both null means no digest was published anywhere */
    public static final class Item implements CompanionLines.Release {
        public final String titleId, packageName, version, url, tag, gameName, date, notes, sha256, sha256Url;
        public final long size;
        Item(String titleId, String packageName, String version, String url, String tag, long size, String gameName, String date, String notes, String sha256, String sha256Url) {
            this.titleId = titleId; this.packageName = packageName; this.version = version; this.url = url; this.tag = tag; this.size = size; this.gameName = gameName;
            this.date = date == null ? "" : date; this.notes = notes == null ? "" : notes; this.sha256 = sha256; this.sha256Url = sha256Url;
        }
        @Override public String title() { return titleId; }
        @Override public String line() { return packageName; }
        @Override public String number() { return version; }
        @Override public String day() { return date; }

        private static final int FIELDS = 11;
        private String[] fields() { return new String[] {titleId, packageName, version, url, tag, Long.toString(size), gameName, date, notes, sha256, sha256Url}; }
        private static Item of(String[] f) { return new Item(f[0], f[1], f[2], f[3], f[4], Long.parseLong(f[5]), f[6], f[7], f[8], f[9], f[10]); }
    }

    private Catalog() {}

    // ---- 3DECKER-NX: the last good list, kept on the device (CompanionStore): used when GitHub cannot be reached, answers badly or answers with nothing ----

    private static volatile File saved;
    private static volatile long savedAt;

    /** Where the last good list is kept (NxApp, in every process) */
    public static void attach(android.content.Context c) { saved = new File(c.getFilesDir(), "companion-list.tsv"); }

    /** When the list given last was saved, in milliseconds, for a list from the device; 0 for one that came from the internet just now */
    public static long savedAt() { return savedAt; }

    /** The newest release of every companion, a game's first companion before its second (CompanionLines); network, call off the main thread */
    public static List<Item> fetch() throws IOException {
        List<Item> out = new ArrayList<>();
        for (List<Item> versions : fetchVersions().values()) for (List<Item> line : CompanionLines.of(versions)) out.add(line.get(0));
        return out;
    }

    /** Every release of every title with a companion, a game's first companion before its second and newest first in each (dev.peanuts.ui.CompanionVersions'
     *  version history). From the network (call off the main thread), else the last good list on the device ({@link #savedAt}); throws only without both */
    public static Map<String, List<Item>> fetchVersions() throws IOException {
        File keep = saved;
        try {
            List<Item> all = fetchAll();
            if (all.isEmpty()) throw new IOException("releases: the list came back empty");   // GitHub answers so now and then: no reason to forget the companions
            List<String[]> rows = new ArrayList<>();
            for (Item i : all) rows.add(i.fields());
            try { if (keep != null) CompanionStore.save(keep, System.currentTimeMillis(), rows); }
            catch (IOException e) { android.util.Log.w(Companion.TAG, "companion list not saved: " + e); }
            savedAt = 0;
            return byTitle(all);
        } catch (IOException | RuntimeException e) {
            CompanionStore.Saved s = CompanionStore.read(keep, Item.FIELDS);
            if (s == null) throw e;
            List<Item> all = new ArrayList<>();
            try { for (String[] r : s.rows) all.add(Item.of(r)); } catch (RuntimeException bad) { throw e; }
            android.util.Log.w(Companion.TAG, "companion list from the device (" + all.size() + " releases): " + e);
            savedAt = s.at;
            return byTitle(all);
        }
    }

    /** The last good list as it lies on the device, every release of every companion; empty without one. No network */
    public static List<Item> kept() {
        CompanionStore.Saved s = CompanionStore.read(saved, Item.FIELDS);
        List<Item> all = new ArrayList<>();
        try { if (s != null) for (String[] r : s.rows) all.add(Item.of(r)); } catch (RuntimeException e) { all.clear(); }
        return all;
    }

    private static Map<String, List<Item>> byTitle(List<Item> all) {
        Map<String, List<Item>> by = new LinkedHashMap<>(), out = new LinkedHashMap<>();
        for (Item i : all) by.computeIfAbsent(i.titleId, k -> new ArrayList<>()).add(i);
        for (Map.Entry<String, List<Item>> e : by.entrySet()) {
            List<Item> l = new ArrayList<>();
            for (List<Item> line : CompanionLines.of(e.getValue())) l.addAll(line);   // newest first, independent of release listing order
            out.put(e.getKey(), l);
        }
        return out;
    }

    private static List<Item> fetchAll() throws IOException {
        Map<String, String> names = new HashMap<>();
        try {
            JSONArray a = new JSONArray(get(NAMES));
            for (int i = 0; i < a.length(); i++) { JSONObject o = a.getJSONObject(i); names.put(o.optString("titleId").toUpperCase(Locale.ROOT), o.optString("name")); }
        } catch (Exception e) { android.util.Log.w(Companion.TAG, "catalog names: " + e); }
        if (names.isEmpty()) {   // 3DECKER-NX: the names did not come: the ones of the last good list, rather than title IDs
            for (Item i : kept()) names.put(i.titleId, i.gameName);
        }
        List<Item> out = new ArrayList<>();
        try {
            for (JSONObject r : allReleases()) {   // every page, newest first
                if (r.optBoolean("draft") || r.optBoolean("prerelease")) continue;
                JSONArray assets = r.optJSONArray("assets");
                if (assets == null) continue;
                Map<String, JSONObject> byName = new HashMap<>();
                for (int j = 0; j < assets.length(); j++) { JSONObject as = assets.getJSONObject(j); byName.put(as.optString("name"), as); }
                String date = r.optString("published_at", r.optString("created_at", ""));
                String notes = r.optString("body", "");
                for (int j = 0; j < assets.length(); j++) {
                    JSONObject as = assets.getJSONObject(j);
                    Matcher m = ASSET.matcher(as.optString("name"));
                    if (!m.matches()) continue;
                    String title = m.group(1).toUpperCase(Locale.ROOT);
                    String pkg = m.group(2) != null ? m.group(2) : "DualScreen-" + title;
                    String ver = m.group(3) != null ? m.group(3) : r.optString("tag_name").replaceAll(".*-(\\d[\\d.]*)$", "$1");
                    if (!ver.matches("[0-9A-Za-z.\\-]{1,32}") || ver.contains("..")) continue;   // the version names a folder (Installer.versionDir): nothing but a plain version string
                    String sha256 = digestOf(as);
                    String sha256Url = null;
                    if (sha256 == null) {
                        JSONObject sib = byName.get(as.optString("name") + ".sha256");
                        if (sib != null) sha256Url = sib.optString("browser_download_url");
                    }
                    Item it = new Item(title, pkg, ver, as.optString("browser_download_url"), r.optString("tag_name"), as.optLong("size"), names.getOrDefault(title, title), date, notes, sha256, sha256Url);
                    out.add(it);
                }
            }
        } catch (org.json.JSONException e) { throw new IOException("releases: " + e.getMessage()); }
        return out;
    }

    /** Every release across every page of the Releases API, following the "Link: ...; rel=\"next\"" header rather than relying on per_page=100 holding everything
     * forever (today's 46 releases fit in one page; this stops silently dropping the oldest ones once that is no longer true). Capped at 20 pages (2000
     * releases) against a malformed/looping Link header. */
    private static List<JSONObject> allReleases() throws IOException {
        List<JSONObject> out = new ArrayList<>();
        try {
            String url = RELEASES;
            for (int page = 0; url != null && page < 20; page++) {
                String[] next = new String[1];
                JSONArray a = new JSONArray(getPage(url, next));
                for (int i = 0; i < a.length(); i++) out.add(a.getJSONObject(i));
                url = next[0];
            }
        } catch (org.json.JSONException e) { throw new IOException("releases: " + e.getMessage()); }
        return out;
    }

    private static String getPage(String url, String[] nextUrlOut) throws IOException {
        HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
        c.setRequestProperty("User-Agent", "PeanutsNative");
        c.setRequestProperty("Accept", "application/vnd.github+json");
        c.setConnectTimeout(15000); c.setReadTimeout(30000);
        try (InputStream in = c.getInputStream()) {
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] buf = new byte[16384]; int n;
            while ((n = in.read(buf)) > 0) out.write(buf, 0, n);
            if (c.getResponseCode() != 200) throw new IOException("HTTP " + c.getResponseCode() + " for " + url);
            nextUrlOut[0] = nextLink(c.getHeaderField("Link"));
            return out.toString("UTF-8");
        } finally { c.disconnect(); }
    }

    /** The "rel=\"next\"" URL out of a GitHub "Link" response header (RFC 8288), or null without one (the last/only page) */
    private static String nextLink(String linkHeader) {
        if (linkHeader == null) return null;
        for (String part : linkHeader.split(",")) {
            String[] bits = part.split(";");
            if (bits.length < 2) continue;
            String u = bits[0].trim();
            if (!u.startsWith("<") || !u.endsWith(">")) continue;
            for (int i = 1; i < bits.length; i++) if (bits[i].trim().replace(" ", "").equals("rel=\"next\"")) return u.substring(1, u.length() - 1);
        }
        return null;
    }

    /** GitHub's optional asset "digest" field, "sha256:<hex>", when present (no extra network call) */
    private static String digestOf(JSONObject asset) {
        String d = asset.optString("digest", null);
        if (d == null) return null;
        Matcher m = SHA256_DIGEST.matcher(d);
        return m.find() ? m.group(1).toLowerCase(Locale.ROOT) : null;
    }

    /** CompanionFile.compareVersions: one rule for the catalog and a companion file */
    public static int compareVersions(String a, String b) { return CompanionFile.compareVersions(a, b); }

    public static String get(String url) throws IOException {
        HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
        c.setRequestProperty("User-Agent", "PeanutsNative");
        c.setRequestProperty("Accept", "application/vnd.github+json");
        c.setConnectTimeout(15000); c.setReadTimeout(30000);
        try (InputStream in = c.getInputStream()) {
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] buf = new byte[16384]; int n;
            while ((n = in.read(buf)) > 0) out.write(buf, 0, n);
            if (c.getResponseCode() != 200) throw new IOException("HTTP " + c.getResponseCode() + " for " + url);
            return out.toString("UTF-8");
        } finally { c.disconnect(); }
    }
}
