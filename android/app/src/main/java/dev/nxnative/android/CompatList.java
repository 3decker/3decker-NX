package dev.nxnative.android;

import java.text.Normalizer;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

/**
 * 3DECKER-NX: the compatible games list, the pure part (no Android: CompatListJvmTest runs it, dm/tools/tests/test_android_compat_list.py). Two tables the
 * APK carries, both generated, never kept by hand:
 *  - games.tsv (tools/compat/games_list.py, from the shipped profiles): every game with a profile, Switch 1 and Switch 2, its versions and our own status
 *  - community.tsv (tools/compat/community.py, a snapshot of the players' reports at release time; GameFinder may take a newer one from the reports Worker
 *    once a day): per game, how many said it works, stars, fps, the newest app version, GPUs and phones
 * GameFinder shows them apart: "Our status" and "Players".
 */
final class CompatList {
    private CompatList() {}

    static final String GAMES_ASSET = "3decker-nx/games.tsv", COMMUNITY_ASSET = "3decker-nx/community.tsv";
    /** The first words of a community.tsv: a fetched file that does not start so is not taken */
    static final String COMMUNITY_MARK = "# 3decker-NX: what players report";
    static final String TESTED = "tested", EXPERIMENTAL = "experimental", UNTESTED = "untested", PROFILE = "profile";

    /** What players report of one game (community.tsv's row) */
    static final class Community {
        String id = "-", console = "", name = "", stars = "-", fps = "-", last = "-", gpus = "-", devices = "-";
        int works, problems, fails, elsewhereYes, elsewhereNo, otherWorks, otherFails;
    }

    /** One game of the list: a profile of ours (status not empty), or one players reported that has none */
    static final class Game {
        final String id, console, name, versions, status;
        String added = "";   // the version that added it, FIRST for 1.4.0 or earlier, "" when the list does not say
        Community community;
        final String key;   // folded name and title ID: the search matches only these

        Game(String id, String console, String name, String versions, String status) {
            this.id = id; this.console = console; this.name = name; this.versions = versions; this.status = status;
            key = fold(name + " " + id);
        }

        boolean ours() { return !status.isEmpty(); }
    }

    /** The rows of a TSV: comment lines skipped, the first other line the header; each row as {column: value} */
    static List<Map<String, String>> rows(String text) {
        List<Map<String, String>> out = new ArrayList<>();
        String[] cols = null;
        for (String line : (text == null ? "" : text).split("\n")) {
            line = line.replace("\r", "");
            if (line.isEmpty() || line.startsWith("#")) continue;
            String[] c = line.split("\t", -1);
            if (cols == null) { cols = c; continue; }
            Map<String, String> m = new HashMap<>();
            for (int i = 0; i < cols.length && i < c.length; i++) m.put(cols[i], c[i].trim());
            out.add(m);
        }
        return out;
    }

    private static int num(String s) { try { return Integer.parseInt(s == null ? "" : s.trim()); } catch (NumberFormatException e) { return 0; } }

    /** games.tsv's "added" for the versions before 1.4.1, which are not told apart (tools/compat/added.py) */
    static final String FIRST = "1.4.0-";

    /** "added in 2.0.4", or "" when the list does not say */
    static String addedLine(Game g, String lang) {
        if (FIRST.equals(g.added)) return pick(lang, "added in 1.4.0 or earlier", "añadido en la 1.4.0 o antes", "adicionado na 1.4.0 ou antes");
        return isVersion(g.added) ? pick(lang, "added in " + g.added, "añadido en la " + g.added, "adicionado na " + g.added) : "";
    }

    /** A version of the app, "2.0.4" or "v2.0.4": typed in the search it asks for the games that version added */
    static boolean isVersion(String typed) { return typed != null && typed.trim().matches("[vV]?\\d\\.\\d{1,2}\\.\\d{1,2}"); }

    /** Whether the game is one of those the typed text looks for: a version's new games, else the name and the title ID only */
    static boolean matches(Game g, String typed) {
        if (isVersion(typed)) return typed.trim().replaceFirst("^[vV]", "").equals(FIRST.equals(g.added) ? "1.4.0" : g.added);
        String q = fold(typed == null ? "" : typed.trim());
        return q.isEmpty() || g.key.contains(q);
    }

    static List<Community> community(String text) {
        List<Community> out = new ArrayList<>();
        for (Map<String, String> r : rows(text)) {
            Community c = new Community();
            c.id = r.getOrDefault("id", "-").toUpperCase(Locale.ROOT);
            c.console = r.getOrDefault("console", "");
            c.name = r.getOrDefault("name", "");
            c.works = num(r.get("works")); c.problems = num(r.get("problems")); c.fails = num(r.get("fails"));
            c.stars = r.getOrDefault("stars", "-"); c.fps = r.getOrDefault("fps", "-"); c.last = r.getOrDefault("last", "-");
            c.gpus = r.getOrDefault("gpus", "-"); c.devices = r.getOrDefault("devices", "-");
            c.elsewhereYes = num(r.get("elsewhere_yes")); c.elsewhereNo = num(r.get("elsewhere_no"));
            c.otherWorks = num(r.get("other_works")); c.otherFails = num(r.get("other_fails"));
            if (!c.name.isEmpty()) out.add(c);
        }
        return out;
    }

    /** Whether a fetched text is a community.tsv this app can read (its mark and the columns it needs) */
    static boolean validCommunity(String text) {
        if (text == null || !text.startsWith(COMMUNITY_MARK)) return false;
        for (String line : text.split("\n")) {
            if (line.startsWith("#")) continue;
            return line.startsWith("id\tconsole\tname\tworks\t");
        }
        return false;
    }

    /**
     * The list: every game of games.tsv, then the games players reported working (here, or in another emulator) that have no profile in it; each with its
     * players' row when there is one. extra: profiles this APK has that games.tsv lacks (a build of the work tree), {id, console, name, status} each
     */
    static List<Game> merge(String gamesText, String communityText, List<String[]> extra) {
        Map<String, Game> byId = new LinkedHashMap<>();
        for (Map<String, String> r : rows(gamesText)) {
            String id = r.getOrDefault("id", "").toUpperCase(Locale.ROOT);
            if (id.isEmpty()) continue;
            String st = r.getOrDefault("status", PROFILE);
            Game g = new Game(id, r.getOrDefault("console", ""), r.getOrDefault("name", id), r.getOrDefault("versions", ""), st.isEmpty() ? PROFILE : st);
            g.added = r.getOrDefault("added", "");
            byId.put(id, g);
        }
        if (extra != null) for (String[] e : extra) {
            String id = e[0].toUpperCase(Locale.ROOT);
            if (!byId.containsKey(id)) byId.put(id, new Game(id, e[1], e[2], "", "playable".equals(e[3]) ? TESTED : "bring-up".equals(e[3]) ? EXPERIMENTAL : PROFILE));
        }
        List<Game> out = new ArrayList<>(byId.values());
        for (Community c : community(communityText)) {
            Game g = byId.get(c.id);
            if (g != null) { g.community = c; continue; }
            if (c.works + c.otherWorks == 0) continue;   // no profile and nobody said it runs: not a compatible game
            Game n = new Game("-".equals(c.id) ? "" : c.id, c.console.isEmpty() || "-".equals(c.console) ? "" : c.console, c.name, "", "");
            n.community = c;
            out.add(n);
        }
        return out;
    }

    /** "1.3.0, 1.4.2" for a row's versions ("v0": the game without an update) */
    static String versions(String v, String lang) {
        if (v == null || v.trim().isEmpty()) return "";
        List<String> out = new ArrayList<>();
        for (String s : v.trim().split("\\s+")) out.add("v0".equals(s) ? pick(lang, "base game", "juego base", "jogo base") : s);
        return String.join(", ", out);
    }

    /** Our status in words */
    static String statusLabel(String status, String lang) {
        switch (status) {
            case TESTED: return pick(lang, "Works (tested by us)", "Funciona (probado por nosotros)", "Funciona (testado por nós)");
            case EXPERIMENTAL: return pick(lang, "Experimental: it may close or draw wrongly", "Experimental: puede cerrarse o verse mal", "Experimental: pode fechar ou aparecer errado");
            case UNTESTED: return pick(lang, "Not tested on Android yet", "Aún no probado en Android", "Ainda não testado no Android");
            default: return pick(lang, "Has a profile, not tested by us yet", "Tiene perfil, aún sin probar por nosotros", "Tem perfil, ainda não testado por nós");
        }
    }

    /** "Works for 5 players · tested in 1.6.3 · Adreno 740, Adreno 750 · ~52 fps", or null without reports */
    static String communityLine(Community c, String lang) {
        if (c == null) return null;
        List<String> parts = new ArrayList<>();
        if (c.works > 0) parts.add(c.works == 1 ? pick(lang, "Works for 1 player", "Funciona según 1 jugador", "Funciona segundo 1 jogador")
                : pick(lang, "Works for " + c.works + " players", "Funciona según " + c.works + " jugadores", "Funciona segundo " + c.works + " jogadores"));
        int bad = c.problems + c.fails;
        if (bad > 0) parts.add(bad == 1 ? pick(lang, "1 report of a problem", "1 reporte de un problema", "1 relatório de problema")
                : pick(lang, bad + " reports of problems", bad + " reportes de problemas", bad + " relatórios de problemas"));
        if (c.otherWorks > 0) parts.add(pick(lang, "runs in another emulator for " + c.otherWorks, "corre en otro emulador según " + c.otherWorks, "roda em outro emulador segundo " + c.otherWorks));
        else if (c.elsewhereYes == 1) parts.add(pick(lang, "1 says it runs in another emulator", "1 dice que corre en otro emulador", "1 diz que roda em outro emulador"));
        else if (c.elsewhereYes > 1) parts.add(pick(lang, c.elsewhereYes + " say it runs in another emulator", c.elsewhereYes + " dicen que corre en otro emulador", c.elsewhereYes + " dizem que roda em outro emulador"));
        if (parts.isEmpty()) return null;
        if (!"-".equals(c.last) && !c.last.isEmpty()) parts.add(pick(lang, "tested in " + c.last, "probado en " + c.last, "testado na " + c.last));
        String gpus = c.works > 0 ? gpus(c.gpus, 4) : "";
        if (!gpus.isEmpty()) parts.add(gpus);
        if (c.works > 0 && !"-".equals(c.fps) && !c.fps.isEmpty()) parts.add("~" + c.fps + " fps");
        return String.join(" \u00B7 ", parts);
    }

    private static final java.util.regex.Pattern GPU = java.util.regex.Pattern.compile("(Adreno|Mali|Xclipse|Immortalis|PowerVR|Maleoon)[^,()]*");

    /** A GPU as players know it: "ANGLE ((Samsung Xclipse 960) on Vulkan 1.4.304)" is "Xclipse 960", "Adreno (TM) 750" is "Adreno 750" (community.py gpu_name) */
    static String gpuName(String s) {
        String t = (s == null ? "" : s).replaceAll("\\((TM|R)\\)|\u2122|\u00AE", "").replaceAll("\\s+", " ").trim();
        java.util.regex.Matcher m = GPU.matcher(t);
        String out = m.find() ? m.group() : t.replaceAll("^(ANGLE|Samsung|Qualcomm|ARM|Google)\\s+", "").replaceAll("^[\\s()]+|[\\s()]+$", "");
        out = out.replaceAll("\\s+", " ").trim();
        return out.length() > 40 ? out.substring(0, 40) : out;
    }

    /** The GPUs of a row ("A, B, ..."), cleaned, each once, the first max of them and "+N" for the rest; "" for none */
    static String gpus(String list, int max) {
        java.util.LinkedHashSet<String> seen = new java.util.LinkedHashSet<>();
        if (list != null && !"-".equals(list.trim())) for (String g : list.split(",")) { String n = gpuName(g); if (!n.isEmpty() && !"-".equals(n)) seen.add(n); }
        List<String> out = new ArrayList<>();
        for (String g : seen) { if (out.size() == max) break; out.add(g); }
        String s = String.join(", ", out);
        return seen.size() > max ? s + " +" + (seen.size() - max) : s;
    }

    /**
     * Our status for a row: the profile's own (games.tsv), except that a game we have not tested ourselves that at least 3 players say works on a
     * current app (its newest works report in this version's series or the one before: 1.6.x or 1.7.x for 1.7.0) is never called "not tested"
     */
    static String ourLabel(Game g, String lang, String appVersion) {
        boolean ourOwnRun = TESTED.equals(g.status) || EXPERIMENTAL.equals(g.status);
        if (!ourOwnRun && g.community != null && g.community.works >= 3 && current(g.community.last, appVersion))
            return pick(lang, "Has a profile; players confirm it works", "Tiene perfil; los jugadores confirman que funciona", "Tem perfil; os jogadores confirmam que funciona");
        return statusLabel(g.status, lang);
    }

    /** Whether a report's app version is this app's series or the one before (major equal, minor at most one behind) */
    static boolean current(String reported, String app) {
        int[] r = series(reported), a = series(app);
        return r != null && a != null && r[0] == a[0] && r[1] >= a[1] - 1;
    }

    /**
     * The line under a game whose newest change was never run by us on a phone (history status "en prueba"): the version is out, so it is not "being tested in 1.6.1"
     * for ever. null once players with that version or a later one say, on the whole, that the game works
     */
    static String unconfirmed(String changed, Community c, String lang) {
        if (c != null && c.works > c.problems + c.fails && since(c.last, changed)) return null;
        return pick(lang, "Changed in " + changed + ", not confirmed yet: tell us how it runs", "Cambió en la " + changed + ", aún sin confirmar: cuéntanos cómo va",
                "Mudou na " + changed + ", ainda sem confirmação: conte como está");
    }

    /** Version a is b or later ("1.7.0" and "1.6.10"); false when either is no version */
    static boolean since(String a, String b) {
        if (series(a) == null || series(b) == null) return false;
        String[] x = a.trim().split("[^0-9]+"), y = b.trim().split("[^0-9]+");
        for (int i = 0; i < Math.max(x.length, y.length); i++) {
            int p = i < x.length ? num(x[i]) : 0, q = i < y.length ? num(y[i]) : 0;
            if (p != q) return p > q;
        }
        return true;
    }

    private static int[] series(String v) {
        java.util.regex.Matcher m = java.util.regex.Pattern.compile("^(\\d+)\\.(\\d+)").matcher(v == null ? "" : v.trim());
        return m.find() ? new int[] {Integer.parseInt(m.group(1)), Integer.parseInt(m.group(2))} : null;
    }

    /** The search's form of a text: no accents, lower case, Arabic letters in one form */
    static String fold(String s) {
        return dev.peanuts.ui.ArabicText.fold(Normalizer.normalize(s == null ? "" : s, Normalizer.Form.NFD).replaceAll("\\p{M}", "").toLowerCase(Locale.ROOT));
    }

    /** 3DECKER-NX: the words for an English text from the app's table, for Indonesian, Korean, Thai, French, Arabic, Vietnamese and Russian (GameFinder sets it): this class builds alone for the JVM tests */
    static java.util.function.UnaryOperator<String> fromTable = s -> s;

    static String pick(String lang, String en, String es, String pt) { return "pt".equals(lang) ? pt : "es".equals(lang) ? es : "id".equals(lang) || "ko".equals(lang) || "th".equals(lang) || "fr".equals(lang) || "ar".equals(lang) || "vi".equals(lang) || "ru".equals(lang) ? fromTable.apply(en) : en; }
}
