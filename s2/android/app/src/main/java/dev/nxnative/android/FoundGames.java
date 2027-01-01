package dev.nxnative.android;

import android.content.Context;

import java.io.File;
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;

/** 3DECKER-NX (issue #139): the Switch 2 games the app's library scan found in its game folders, into this launcher's list (FoundList has the rules) */
public final class FoundGames {
    private FoundGames() {}

    private static final String REMOVED = "removed_ids";
    private static volatile List<String[]> imports = List.of();

    /**
     * The app's scan (its S2.found), in the launcher's process, which alone writes the list; not on the main thread. found: {path, title ID} of each. Gives the paths
     * that got no card
     */
    public static List<String> take(Context c, List<String[]> found) {
        FoundList.Result r = FoundList.take(found, new FoundList.Home() {
            @Override public boolean listed(String id) { return FoundGames.listed(c, id); }
            @Override public boolean removed(String id) { return FoundList.has(Prefs.open(c, "games").getString(REMOVED, ""), id); }
            @Override public boolean known(String id) { return Profile.curated(id) != null; }
            @Override public FoundList.Look look(File f) {
                try { return new FoundList.Look(Pack.playableIdOf(f), false); }
                catch (Nsp.Refused e) { return new FoundList.Look(null, Nsp.ENCRYPTED.equals(e.plain) || Nsp.CONVERT.equals(e.plain)); }
                catch (IOException | RuntimeException e) { Logs.i("nxnative", "game folders: " + f.getName() + ": " + e); return new FoundList.Look(null, false); }
            }
            @Override public boolean add(File f, String id) { return FoundGames.add(c, f, id); }
        });
        imports = r.imports;
        return r.left;
    }

    private static boolean listed(Context c, String id) {
        for (Game g : Game.load(c)) if (g.titleId.equalsIgnoreCase(id)) return true;
        return false;
    }

    /** A card as Add game gives a folder's games (MainActivity.addAll): with the pack that plays when there is one, else with Prepare */
    private static boolean add(Context c, File f, String id) {
        try {
            String picked = Folders.pickedPack(c, id);
            File pd = picked == null ? null : new File(picked);
            try { if (pd != null && !Pack.read(pd).titleId.equals(id)) pd = null; } catch (IOException e) { pd = null; }
            PackFind.Found pack = Folders.find(c, pd, f, id);
            if (pack == null && !Pack.isDump(f)) return false;
            String name = pack != null && !pack.pack.name.isEmpty() ? pack.pack.name : Profile.of(id).name;
            Game.put(c, new Game(id, name, f.getPath(), (pack != null ? pack.dir : AppStorage.pack(c, f, id)).getPath()));
            Logs.i("nxnative", "game folders: " + id + " is on the list: " + f + (pack != null ? " (pack " + pack.dir + ")" : " (needs Prepare)"));
            return true;
        } catch (RuntimeException e) { Logs.i("nxnative", "game folders: " + id + " not added: " + e); return false; }
    }

    /** The player took these games off the list (Game.remove) */
    static void removed(Context c, List<String> ids) {
        if (ids.isEmpty()) return;
        android.content.SharedPreferences p = Prefs.open(c, "games");
        p.edit().putString(REMOVED, FoundList.with(p.getString(REMOVED, ""), ids)).commit();
    }

    /** The files the last scan found that have to be imported, for Add game: those still there whose game got no card since */
    static List<File> toImport(Context c) {
        List<File> out = new ArrayList<>();
        for (String[] s : imports) { File f = new File(s[0]); if (f.isFile() && !listed(c, s[1])) out.add(f); }
        return out;
    }

    /** One of them was chosen in Add game: not offered again until the next scan */
    static void chosen(File f) {
        List<String[]> l = new ArrayList<>(imports);
        l.removeIf(s -> s[0].equals(f.getPath()));
        imports = l;
    }
}
