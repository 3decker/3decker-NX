package dev.nxnative.android;

import android.content.Context;
import android.content.SharedPreferences;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.File;
import java.io.IOException;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * A game the user added: its folder and its pack folder, as /storage paths, and when it was last started. Remembered in the app's preferences, one entry per
 * game (GameList: an add through {@link #put} replaces the entries of the same file or the same title and build; {@link #collapse} merges duplicates an older
 * version left).
 */
final class Game implements GameList.View {
    final String titleId, name, gameDir, packDir;
    final long used;   // when Play last started it (ms), 0: never

    Game(String titleId, String name, String gameDir, String packDir) { this(titleId, name, gameDir, packDir, 0); }

    Game(String titleId, String name, String gameDir, String packDir, long used) {
        this.titleId = titleId;
        this.name = name;
        this.gameDir = gameDir;
        this.packDir = packDir;
        this.used = used;
    }

    @Override public String titleId() { return titleId; }

    /** The game's place in Home's order (GameOrder): its title ID and pack, never its position in the list */
    String orderId() { return GameOrder.id(titleId, packDir); }
    @Override public String gameDir() { return gameDir; }
    @Override public long used() { return used; }

    JSONObject toJson() throws JSONException {
        JSONObject o = new JSONObject().put("title_id", titleId).put("name", name).put("game", gameDir).put("pack", packDir);
        if (used > 0) o.put("used", used);
        return o;
    }

    static Game fromJson(JSONObject o) throws JSONException {
        return new Game(o.getString("title_id"), o.getString("name"), o.getString("game"), o.getString("pack"), o.optLong("used", 0));
    }

    private static SharedPreferences prefs(Context c) { return Prefs.open(c, "games"); }

    static List<Game> load(Context c) {
        List<Game> out = new ArrayList<>();
        synchronized (Game.class) {
            try {
                JSONArray a = new JSONArray(prefs(c).getString("list", "[]"));
                for (int i = 0; i < a.length(); i++) out.add(fromJson(a.getJSONObject(i)));
            } catch (JSONException e) {
                // a damaged list starts empty
            }
        }
        return out;
    }

    static void save(Context c, List<Game> games) {
        JSONArray a = new JSONArray();
        String names = Prefs.gameNames(c);
        try {
            for (Game g : games) {
                String n = GameNames.apply(names, g.orderId(), g.name);   // a game added again with its own name keeps the player's name (Rename game)
                a.put((n.equals(g.name) ? g : new Game(g.titleId, n, g.gameDir, g.packDir, g.used)).toJson());
            }
        } catch (JSONException e) {
            throw new IllegalStateException(e);
        }
        synchronized (Game.class) {
            prefs(c).edit().putString("list", a.toString()).commit();
        }
    }

    /** Renames the game (wanted from GameNames.clean); an empty name, or the game's own, gives its own name back. Every entry of the same title and pack changes */
    static void rename(Context c, Game g, String wanted) {
        synchronized (Game.class) {
            String data = Prefs.gameNames(c), id = g.orderId(), own = GameNames.original(data, id, g.name), w = GameNames.clean(wanted);
            if (w.isEmpty() || w.equals(own)) { data = GameNames.remove(data, id); w = own; }
            else data = GameNames.put(data, id, own, w);
            Prefs.gameNames(c, data);
            List<Game> list = load(c);
            for (int i = 0; i < list.size(); i++) {
                Game x = list.get(i);
                if (x.orderId().equals(id)) list.set(i, new Game(x.titleId, w, x.gameDir, x.packDir, x.used));
            }
            save(c, list);
        }
    }

    /** True when the game carries a name the player gave it */
    static boolean renamed(Context c, Game g) { return GameNames.renamed(Prefs.gameNames(c), g.orderId(), g.name); }

    // ---- One entry per game ----

    private static final Map<String, String> keys = new HashMap<>();

    /** BuildCheck.gameKey of an entry's dump, cached by its path, size and time (a .nup's TOC and main header are read once) */
    static String key(String gameDir, String titleId) {
        File f = new File(gameDir);
        String imported = Profile.dumpKey(f, titleId);
        if (imported != null) return titleId + ":" + imported;
        String id = GameList.canon(gameDir) + "|" + titleId + "|" + f.length() + "|" + f.lastModified();
        synchronized (keys) {
            if (keys.containsKey(id)) return keys.get(id);
        }
        String k = BuildCheck.gameKey(f, titleId);
        synchronized (keys) { keys.put(id, k); }
        return k;
    }

    static String key(Game g) { return key(g.gameDir, g.titleId); }

    /**
     * The game into the list: it replaces the entries of the same file or of the same title and build (GameList.matches; the latest used time is kept), and the
     * entries in replace (the user chose to replace another dump of the title). Reads the dumps' build keys: call it off the main thread when it can be.
     */
    static Game put(Context c, Game g, List<String> replace) {
        String k = key(g);
        for (Game x : load(c)) if (x.titleId.equalsIgnoreCase(g.titleId)) key(x);   // read outside the lock: inside it the keys come from the cache
        synchronized (Game.class) {
            List<Game> list = load(c);
            List<Integer> same = GameList.matches(list, g.titleId, g.gameDir, k, Game::key);
            long used = g.used;
            for (int i : same) used = Math.max(used, list.get(i).used);
            List<Game> out = new ArrayList<>(), gone = new ArrayList<>();   // 3DECKER-NX: gone
            int at = -1;
            for (int i = 0; i < list.size(); i++) {
                Game x = list.get(i);
                boolean drop = same.contains(i) || replace != null && replace.contains(x.gameDir);
                // Replacing another dump must not orphan an app-owned archive.
                if (drop && !x.gameDir.equals(g.gameDir) && x.nxOnly(c)) drop = false;
                if (drop && at < 0) at = out.size();   // the card keeps its place
                if (!drop) out.add(x);
                else if (same.contains(i)) gone.add(x);   // 3DECKER-NX: not one the player chose to replace
            }
            Game n = new Game(g.titleId, g.name, g.gameDir, g.packDir, used);
            if (at < 0) out.add(n);
            else out.add(at, n);
            save(c, out);
            replaced(c, GameList.replaced(replaced(c), n, gone));   // 3DECKER-NX
            Pack.use(new File(n.packDir), n.titleId);
            return n;
        }
    }

    boolean nxOnly(Context c) {
        return NxPlayback.only(c, titleId, new File(gameDir));
    }

    static Game put(Context c, Game g) { return put(c, g, null); }

    /**
     * The entry was just started: it is the one played last (the entry kept when duplicates are merged; its save is the one AutoBackup copies after the session).
     * 3DECKER-NX: its Switch 2 Edition is a game of its own with another pack (Edition.forPlay): then the card of the same game file, whose save it plays
     */
    static void touch(Context c, Game g) {
        synchronized (Game.class) {
            List<Game> list = load(c);
            boolean own = false;
            for (Game x : list) own |= x.gameDir.equals(g.gameDir) && x.packDir.equals(g.packDir);
            for (int i = 0; i < list.size(); i++) {
                Game x = list.get(i);
                if (x.gameDir.equals(g.gameDir) && (!own || x.packDir.equals(g.packDir))) list.set(i, new Game(x.titleId, x.name, x.gameDir, x.packDir, System.currentTimeMillis()));
            }
            save(c, list);
        }
    }

    // ---- 3DECKER-NX: the entry an added copy took the place of (GameList.Replaced), kept beside the list ----

    private static List<GameList.Replaced<Game>> replaced(Context c) {
        List<GameList.Replaced<Game>> out = new ArrayList<>();
        try {
            JSONArray a = new JSONArray(prefs(c).getString("replaced", "[]"));
            for (int i = 0; i < a.length(); i++) out.add(new GameList.Replaced<>(a.getJSONObject(i).getString("by"), fromJson(a.getJSONObject(i).getJSONObject("was"))));
        } catch (JSONException e) {
            // damaged: a removed copy then leaves the list as before
        }
        return out;
    }

    private static void replaced(Context c, List<GameList.Replaced<Game>> l) {
        JSONArray a = new JSONArray();
        try {
            for (GameList.Replaced<Game> r : l) a.put(new JSONObject().put("by", r.by).put("was", r.was.toJson()));
        } catch (JSONException e) {
            throw new IllegalStateException(e);
        }
        if (!a.toString().equals(prefs(c).getString("replaced", "[]"))) prefs(c).edit().putString("replaced", a.toString()).commit();
    }

    /**
     * The entries that go leave the list, and a copy one of them had replaced comes back as it was (GameList.without): its pack and its place are remembered, so it is
     * ready if it was. Nothing on the storage changes. True when the list changed
     */
    static boolean remove(Context c, java.util.function.Predicate<Game> goes) {
        synchronized (Game.class) {
            List<Game> list = load(c);
            List<GameList.Replaced<Game>> kept = replaced(c);
            if (list.stream().noneMatch(goes)) return false;
            List<Game> out = GameList.without(list, goes, kept, x -> new File(x.gameDir).exists() || PickedNup.granted(c, new File(x.gameDir)));
            for (Game g : out) if (!list.contains(g)) android.util.Log.i("nxnative", "Home: back on the list, the copy added after it was removed: " + g.titleId + " " + g.gameDir + " (pack " + g.packDir + ")");
            save(c, out);
            replaced(c, kept);
            List<String> gone = new ArrayList<>();
            for (Game g : list) if (out.stream().noneMatch(x -> x.titleId.equalsIgnoreCase(g.titleId))) gone.add(g.titleId);
            FoundGames.removed(c, gone);   // a file of it in the app's game folders does not bring it back
            return true;
        }
    }

    /**
     * Merges the list's duplicates (GameList.collapse with the build keys and {@link #ready}); true when it changed the list. Reads the dumps and packs: off the
     * main thread. Saves only when nothing changed the list while it read (else the next call merges).
     */
    static boolean collapse(Context c) {
        List<Game> before = load(c);
        List<Game> after;
        try {
            after = GameList.collapse(before, Game::key, Game::ready);
        } catch (OutOfMemoryError e) {   // never the app's end: the list stays as it is, the next start tries again (Forgejo #214)
            android.util.Log.w("nxnative", "Home: duplicate merge skipped, out of memory: " + e.getMessage());
            return false;
        }
        if (after.size() == before.size()) return false;
        synchronized (Game.class) {
            List<Game> now = load(c);
            if (!sameList(now, before)) return false;
            for (Game g : before) if (!after.contains(g) && g.nxOnly(c)) return false;
            save(c, after);
        }
        for (Game g : before)
            if (!after.contains(g)) Logs.i("nxnative", "Home: duplicate entry merged: " + g.titleId + " " + g.gameDir + " (pack " + g.packDir + "); nothing deleted");
        return true;
    }

    private static boolean sameList(List<Game> a, List<Game> b) {
        if (a.size() != b.size()) return false;
        for (int i = 0; i < a.size(); i++) {
            Game x = a.get(i), y = b.get(i);
            if (!x.gameDir.equals(y.gameDir) || !x.packDir.equals(y.packDir) || !x.titleId.equals(y.titleId)) return false;
        }
        return true;
    }

    /** Whether the entry would start as it is (pack of this title, finished, of the dump's build, with a shader library the host plays): the entry a merge keeps */
    static boolean ready(Game g) {
        try {
            Pack p = Pack.read(new File(g.packDir));
            if (!p.titleId.equalsIgnoreCase(g.titleId) || p.unfinishedModule() != null) return false;
            if (!BuildCheck.build(p, new File(g.gameDir)).ok()) return false;
            File pd = new File(g.packDir);
            return Pack.libraryProblem(pd, g.titleId) == null || Pack.playableLibrary(pd, g.titleId) != null || Pack.legacyLibrary(pd, g.titleId) != null
                    || Pack.shadersOnDemand(pd, g.titleId, null);   // (no context here for the player's lines: a layer switched off by them is not seen; only the merge's preference)
        } catch (IOException | RuntimeException | OutOfMemoryError e) {
            return false;
        }
    }
}
