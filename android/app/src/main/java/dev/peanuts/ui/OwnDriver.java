package dev.peanuts.ui;

import dev.peanuts.ctl.Json;

import java.util.ArrayList;
import java.util.Collection;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * 3DECKER-NX: the project's own GPU driver, a test build of Mesa's Turnip, as a download source on Adreno phones (DriverActivity, DriverFetch.sources). It is published
 * in the app's own repository as pre-releases tagged turnip-YYYY.MM.DD, between the app's releases: they are found by their tag's prefix (one request for the tags, one
 * for each of the newest SHOWN), however many app releases came after them. Of a release only the driver's zip is taken, never the zip with its source, and only with
 * GitHub's SHA-256. Nothing here picks it: DriverAdvice.fits and Recommend.resolveDriver leave it out. No Android classes: the JVM test runs it.
 */
public final class OwnDriver {
    private OwnDriver() {}

    // ---- What the app says about it: to correct an advice, change it here, and its row in the language tables (assets/3decker-nx/i18n) ----

    public static final String LABEL = "3decker-NX Turnip (test)";
    static final String ABOUT = "Our own Turnip build for Snapdragon phones, for Switch 1 and Switch 2 games. It is a test build, and the app never picks it by itself.";

    /** How an advice is coloured: the GPU it was tested on, one it was not tested on, one that has a better driver */
    static final int TESTED = 0, UNTESTED = 1, NO = 2;

    static final class Advice {
        final int kind; final String text; final int[] adreno;
        Advice(int kind, String text, int... adreno) { this.kind = kind; this.text = text; this.adreno = adreno; }
    }

    /** By Adreno model, from the published notes of 2026.12.28; the last one is for every other model */
    static final Advice[] ADVICE = {
        new Advice(TESTED, "Your GPU is the only one this driver has been tested on.", 750),
        new Advice(NO, "For your GPU we recommend staying on Turnip R2.", 650),
        new Advice(NO, "For your GPU we recommend staying on Turnip R4.", 825, 830, 840),
        new Advice(NO, "We do not recommend it for your GPU yet.", 620, 810, 845, 850),
        new Advice(UNTESTED, "Not tested on your GPU: it may work, run slower, draw wrongly or close the game."),
    };
    static final String GAMES = "In Mario Kart World, 2026.12.28 shows a large texture with less detail: use a newer date or Turnip R2.";

    static Advice advice(String gpu) {
        int n = DriverAdvice.adreno(gpu);
        for (Advice a : ADVICE) for (int m : a.adreno) if (m == n) return a;
        return ADVICE[ADVICE.length - 1];
    }

    // ---- Where it is ----

    public static final String REPO = "3decker/3decker-NX";
    static final int SHOWN = 5;   // the newest dates offered
    private static final String API = "https://api.github.com/repos/" + REPO, FILES = "https://github.com/" + REPO + "/releases/download/";
    private static final String DATE = "\\d{4}\\.\\d{2}\\.\\d{2}(?:\\.[2-9])?";   // (a second build of one day: 2026.12.28.2)
    private static final Pattern TAG = Pattern.compile("turnip-(" + DATE + ")"), NAME = Pattern.compile("(?i)3decker-NX[ _]Turnip[ _](" + DATE + ")");
    private static final Pattern DIGEST = Pattern.compile("sha256:([0-9a-fA-F]{64})");

    /** Whether the source is listed for this GPU: Adreno only; not while the GPU is unknown */
    public static boolean offered(String gpu) { return gpu != null && gpu.toLowerCase(Locale.ROOT).contains("adreno"); }

    static String tagsUrl() { return API + "/git/matching-refs/tags/turnip-?per_page=100"; }
    static String releaseUrl(String date) { return API + "/releases/tags/turnip-" + date; }

    /** A release tag's date ("turnip-2026.12.28" → "2026.12.28"), null for any other tag */
    static String date(String tag) {
        Matcher m = tag == null ? null : TAG.matcher(tag);
        return m != null && m.matches() ? m.group(1) : null;
    }

    /** An installed driver's date by its name ("3decker-NX Turnip 2026.12.28"), null when it is another driver */
    public static String installedDate(String name) {
        Matcher m = name == null ? null : NAME.matcher(name);
        return m != null && m.matches() ? m.group(1) : null;
    }

    /** The newest date among release tags or installed drivers' names, null when none is this driver's */
    public static String newest(Collection<String> names) {
        String best = null;
        for (String n : names) {
            String d = date(n) != null ? date(n) : installedDate(n);
            if (d != null && (best == null || d.compareTo(best) > 0)) best = d;
        }
        return best;
    }

    /** The date to offer as new: published, when a driver of this source is installed and every installed one is older; else null */
    static String newer(String published, Collection<String> installed) {
        String have = newest(installed);
        return published != null && have != null && published.compareTo(have) > 0 ? published : null;
    }

    /** The dates of the tags' answer (tagsUrl), newest first, SHOWN at most; IllegalArgumentException when it is no list */
    static List<String> dates(String json) {
        Object root = Json.read(json);
        if (!(root instanceof List)) throw new IllegalArgumentException("not a list of tags");
        List<String> out = new ArrayList<>();
        for (Object o : (List<?>) root) {
            String ref = o instanceof Map ? Json.str((Map<?, ?>) o, "ref") : null;
            String d = ref != null && ref.startsWith("refs/tags/") ? date(ref.substring(10)) : null;
            if (d != null && !out.contains(d)) out.add(d);
        }
        out.sort(Collections.reverseOrder());
        return out.size() > SHOWN ? new ArrayList<>(out.subList(0, SHOWN)) : out;
    }

    static final class Found {
        final String date, notes, file, url, sha256; final boolean prerelease; final long size;
        Found(String date, String notes, boolean prerelease, String file, String url, long size, String sha256) {
            this.date = date; this.notes = notes; this.prerelease = prerelease; this.file = file; this.url = url; this.size = size; this.sha256 = sha256;
        }
    }

    /** A release's answer (releaseUrl) as its driver zip; null when it is not this driver's release, a draft, or has no such zip with GitHub's SHA-256 */
    static Found found(String json) {
        Object root = Json.read(json);
        if (!(root instanceof Map)) throw new IllegalArgumentException("not a release");
        Map<?, ?> r = (Map<?, ?>) root;
        String tag = Json.str(r, "tag_name"), date = date(tag), notes = Json.str(r, "body");
        Object as = r.get("assets");
        if (date == null || Json.bool(r, "draft") || !(as instanceof List)) return null;
        for (Object o : (List<?>) as) {
            if (!(o instanceof Map)) continue;
            Map<?, ?> a = (Map<?, ?>) o;
            String name = Json.str(a, "name"), url = Json.str(a, "browser_download_url"), dg = Json.str(a, "digest");
            if (name == null || url == null || dg == null || !name.equalsIgnoreCase("3decker-NX-Turnip-" + date + ".zip") || !url.equals(FILES + tag + "/" + name)) continue;
            Matcher m = DIGEST.matcher(dg);
            if (m.matches()) return new Found(date, notes == null ? "" : notes, Json.bool(r, "prerelease"), name, url, Json.num(a, "size"), m.group(1).toLowerCase(Locale.ROOT));
        }
        return null;
    }
}
