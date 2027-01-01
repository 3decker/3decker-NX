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
public final class Game implements GameList.View {
    public final String titleId, name, gameDir, packDir;
    public final long used;   // when Play last started it (ms), 0: never

    public Game(String titleId, String name, String gameDir, String packDir) { this(titleId, name, gameDir, packDir, 0); }

    Game(String titleId, String name, String gameDir, String packDir, long used) {
        this.titleId = titleId;
        this.name = name;
        this.gameDir = gameDir;
        this.packDir = packDir;
        this.used = used;
    }

    @Override public String titleId() { return titleId; }
    @Override public String gameDir() { return gameDir; }
    @Override public long used() { return used; }

    JSONObject toJson() throws JSONException {
        JSONObject o = new JSONObject().put("title_id", titleId).put("name", name).put("game", gameDir).put("pack", packDir);
        if (used > 0) o.put("used", used);
        return o;
    }

    public static Game fromJson(JSONObject o) throws JSONException {
        return new Game(o.getString("title_id"), o.getString("name"), o.getString("game"), o.getString("pack"), o.optLong("used", 0));
    }

    private static SharedPreferences prefs(Context c) { return Prefs.open(c, "games"); }

    // ---- 3DECKER-NX: the list in memory, and what of it cannot be read ----

    /** What a stored text holds: its entries, and the texts of those that do not read (the whole text when it is no list) */
    private static final class Stored<T> {
        final String text;
        final List<T> items = new ArrayList<>();
        final List<String> bad = new ArrayList<>();
        Stored(String text) { this.text = text; }
    }

    private interface Reader<T> { T read(JSONObject o) throws JSONException; }

    private static <T> Stored<T> read(String text, Reader<T> r) {
        Stored<T> s = new Stored<>(text);
        JSONArray a;
        try { a = new JSONArray(text); } catch (JSONException e) { s.bad.add(text); return s; }
        for (int i = 0; i < a.length(); i++) {
            try { s.items.add(r.read(a.getJSONObject(i))); } catch (JSONException e) { s.bad.add(String.valueOf(a.opt(i))); }   // this one only: those after it stay
        }
        return s;
    }

    private static Stored<Game> last;   // under Game.class

    /**
     * The stored list, read from its text only when the text is another one than last time. The text itself is asked of the preferences every time: Prefs.open looks whether
     * another process wrote the file, so a change of the game's or the Prepare process's shows here as it did when every call read the whole list. Under Game.class
     */
    private static Stored<Game> stored(Context c) {
        String text = prefs(c).getString("list", "[]");
        if (last == null || !last.text.equals(text)) last = read(text, Game::fromJson);
        return last;
    }

    /** What does not read goes from the list it was in to "unreadable" (a list of texts) in the same write: nothing of it is thrown away, and the list reads whole again */
    private static SharedPreferences.Editor keep(Context c, SharedPreferences.Editor e, List<String> bad) {
        if (bad.isEmpty()) return e;
        JSONArray kept = new JSONArray();
        String before = prefs(c).getString("unreadable", "[]");
        try { kept = new JSONArray(before); } catch (JSONException x) { kept.put(before); }
        for (String b : bad) {
            boolean there = false;
            for (int i = 0; i < kept.length() && !there; i++) there = b.equals(kept.optString(i));
            if (!there) kept.put(b);
        }
        android.util.Log.w("nxnative", "Home: " + bad.size() + " entries of the game list do not read; their text is kept apart");
        return e.putString("unreadable", kept.toString());
    }

    /** The games of the list, a list of the caller's own; an entry that does not read is passed over */
    public static List<Game> load(Context c) {
        synchronized (Game.class) { return new ArrayList<>(stored(c).items); }
    }

    public static void save(Context c, List<Game> games) {
        JSONArray a = new JSONArray();
        try {
            for (Game g : games) a.put(g.toJson());
        } catch (JSONException e) {
            throw new IllegalStateException(e);
        }
        synchronized (Game.class) {
            keep(c, prefs(c).edit().putString("list", a.toString()), stored(c).bad).commit();
        }
    }

    // ---- One entry per game ----

    private static final Map<String, String> keys = new HashMap<>();

    /** BuildCheck.gameKey of an entry's dump, cached by its path, size and time (a .nup's TOC and main header are read once) */
    static String key(String gameDir, String titleId) {
        File f = new File(gameDir);
        String id = GameList.canon(gameDir) + "|" + titleId + "|" + f.length() + "|" + f.lastModified();
        synchronized (keys) {
            if (keys.containsKey(id)) return keys.get(id);
        }
        String k = BuildCheck.gameKey(f, titleId);
        synchronized (keys) { keys.put(id, k); }
        return k;
    }

    static String key(Game g) { return key(g.gameDir, g.titleId); }

    /** 3DECKER-NX: whether two files are copies of one build of a game, as the list takes one for the other (GameList.matches) */
    public static boolean sameBuild(String a, String b, String titleId) {
        String k = key(a, titleId);
        return k != null && k.equals(key(b, titleId));
    }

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
                if (drop && at < 0) at = out.size();   // the card keeps its place
                if (!drop) out.add(x);
                else if (same.contains(i)) gone.add(x);   // 3DECKER-NX: not one the player chose to replace
            }
            Game n = new Game(g.titleId, g.name, g.gameDir, g.packDir, used);
            if (at < 0) out.add(n);
            else out.add(at, n);
            save(c, out);
            replaced(c, GameList.replaced(replaced(c), n, gone));   // 3DECKER-NX
            return n;
        }
    }

    public static Game put(Context c, Game g) { return put(c, g, null); }

    /** The entry was just started: it is the one played last (the entry kept when duplicates are merged) */
    static void touch(Context c, Game g) {
        synchronized (Game.class) {
            List<Game> list = load(c);
            for (int i = 0; i < list.size(); i++) {
                Game x = list.get(i);
                if (x.gameDir.equals(g.gameDir) && x.packDir.equals(g.packDir)) list.set(i, new Game(x.titleId, x.name, x.gameDir, x.packDir, System.currentTimeMillis()));
            }
            save(c, list);
        }
    }

    // ---- 3DECKER-NX: the entry an added copy took the place of (GameList.Replaced), kept beside the list ----

    private static Stored<GameList.Replaced<Game>> storedReplaced(Context c) {
        return read(prefs(c).getString("replaced", "[]"), o -> new GameList.Replaced<>(o.getString("by"), fromJson(o.getJSONObject("was"))));
    }

    private static List<GameList.Replaced<Game>> replaced(Context c) { return storedReplaced(c).items; }

    private static void replaced(Context c, List<GameList.Replaced<Game>> l) {
        JSONArray a = new JSONArray();
        try {
            for (GameList.Replaced<Game> r : l) a.put(new JSONObject().put("by", r.by).put("was", r.was.toJson()));
        } catch (JSONException e) {
            throw new IllegalStateException(e);
        }
        Stored<GameList.Replaced<Game>> was = storedReplaced(c);
        if (!a.toString().equals(was.text)) keep(c, prefs(c).edit().putString("replaced", a.toString()), was.bad).commit();
    }

    /**
     * The entries that go leave the list, and a copy one of them had replaced comes back as it was (GameList.without): its pack and its place are remembered, so it is
     * ready if it was. Nothing on the storage changes. True when the list changed
     */
    public static boolean remove(Context c, java.util.function.Predicate<Game> goes) {
        synchronized (Game.class) {
            List<Game> list = load(c);
            List<GameList.Replaced<Game>> kept = replaced(c);
            if (list.stream().noneMatch(goes)) return false;
            List<Game> out = GameList.without(list, goes, kept, x -> new File(x.gameDir).exists() || PickedNup.granted(c, new File(x.gameDir)));
            for (Game g : out) if (!list.contains(g)) android.util.Log.i("nxnative", "Home: back on the list, the copy added after it was removed: " + g.titleId + " " + g.gameDir + " (pack " + g.packDir + ")");
            save(c, out);
            replaced(c, kept);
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
            save(c, after);
        }
        for (Game g : before)
            if (!after.contains(g)) android.util.Log.i("nxnative", "Home: duplicate entry merged: " + g.titleId + " " + g.gameDir + " (pack " + g.packDir + "); nothing deleted");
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

    /**
     * Whether the entry would start as it is (pack of this title, finished, of the dump's build, with a shader library the host plays): the entry a merge keeps.
     * A build of an untested version (Try anyway) or with another version's RomFS is built too: Play starts it after its question (MainActivity.launch's rule),
     * so the game page and the Frontend folder count it as built, as the cover does (#2530)
     */
    public static boolean ready(Game g) {
        try {
            Pack p = Pack.read(new File(g.packDir));
            if (!p.titleId.equalsIgnoreCase(g.titleId) || p.unfinishedModule() != null) return false;
            BuildCheck.Kind k = BuildCheck.build(p, new File(g.gameDir)).kind;
            if (k != BuildCheck.Kind.OK && k != BuildCheck.Kind.UNSUPPORTED && k != BuildCheck.Kind.ROMFS) return false;
            File pd = new File(g.packDir);
            return Pack.libraryProblem(pd, g.titleId) == null || Pack.playableLibrary(pd, g.titleId) != null || Pack.legacyLibrary(pd, g.titleId) != null;
        } catch (IOException | RuntimeException | OutOfMemoryError e) {
            return false;
        }
    }
}
