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
    static final String TESTED = "tested", TESTING = "testing", EXPERIMENTAL = "experimental", UNTESTED = "untested", PROFILE = "profile";

    /** What players report of one game (community.tsv's row) */
    static final class Community {
        String id = "-", console = "", name = "", stars = "-", fps = "-", last = "-", gpus = "-", devices = "-";
        int works, problems, fails, elsewhereYes, elsewhereNo, otherWorks, otherFails;

        int total() { return works + problems + fails; }
    }

    /** One game of the list: a profile of ours (status not empty), or one players reported that has none */
    static final class Game {
        final String id, console, name, versions, status;
        Community community;
        String key;   // folded name, ID and (GameFinder) history words, for the search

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
            byId.put(id, new Game(id, r.getOrDefault("console", ""), r.getOrDefault("name", id), r.getOrDefault("versions", ""), st.isEmpty() ? PROFILE : st));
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
            case TESTING: return pick(lang, "Being tested: changed, not run on a phone yet", "En prueba: cambió, aún sin probar en un teléfono", "Em teste: mudou, ainda não testado num celular");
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
        else if (c.elsewhereYes > 0) parts.add(pick(lang, c.elsewhereYes + " say it runs in another emulator", c.elsewhereYes + " dicen que corre en otro emulador", c.elsewhereYes + " dizem que roda em outro emulador"));
        if (parts.isEmpty()) return null;
        if (!"-".equals(c.last) && !c.last.isEmpty()) parts.add(pick(lang, "tested in " + c.last, "probado en " + c.last, "testado na " + c.last));
        if (c.works > 0 && !"-".equals(c.gpus) && !c.gpus.isEmpty()) parts.add(c.gpus);
        if (c.works > 0 && !"-".equals(c.fps) && !c.fps.isEmpty()) parts.add("~" + c.fps + " fps");
        return String.join(" \u00B7 ", parts);
    }

    /** The search's form of a text: no accents, lower case */
    static String fold(String s) {
        return Normalizer.normalize(s == null ? "" : s, Normalizer.Form.NFD).replaceAll("\\p{M}", "").toLowerCase(Locale.ROOT);
    }

    static String pick(String lang, String en, String es, String pt) { return "pt".equals(lang) ? pt : "es".equals(lang) ? es : en; }
}
