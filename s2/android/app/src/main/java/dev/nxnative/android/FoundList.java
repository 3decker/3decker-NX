package dev.nxnative.android;

import java.io.File;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

/**
 * 3DECKER-NX (issue #139): which of the Switch 2 games in the app's game folders go into this launcher's list. The app's library scan found them, with each file's title ID,
 * so nothing is searched here; a file is opened only when its game is neither on the list nor removed by the player, and once as long as it does not change. A game goes in
 * as a card, as Add game gives every game of a picked folder one: Prepare stays the player's. A file that has to be imported first (an .xci, an .nsz, an encrypted
 * .nsp: a copy of many GB) is only named, for Add game to offer. Pure Java: FoundListJvmTest
 */
final class FoundList {
    private FoundList() {}

    /** What a look at a file says: the title its card is for, or null; imports: it has to be imported first */
    static final class Look {
        final String id;
        final boolean imports;
        Look(String id, boolean imports) { this.id = id; this.imports = imports; }
    }

    /** The launcher (FoundGames) */
    interface Home {
        boolean listed(String id);
        /** The player took this game off the list: it does not come back by itself */
        boolean removed(String id);
        /** This app has a profile of the game: any other goes through Add game, which says what to expect */
        boolean known(String id);
        /** Opens the file: its table and a header */
        Look look(File f);
        /** A card for it; false when it got none */
        boolean add(File f, String id);
    }

    /** left: the files without a card, as they were given; imports: those of them to offer in Add game, one per game, {path, title ID}; added: how many cards were made */
    static final class Result {
        final List<String> left = new ArrayList<>();
        final List<String[]> imports = new ArrayList<>();
        int added;
    }

    private static final Map<String, Look> looked = new HashMap<>();   // by path, size and time: a file that got no card is not opened again at each scan

    /** found: {path, title ID}, from the app's scan. Not on the main thread */
    static synchronized Result take(List<String[]> found, Home home) {
        List<String[]> l = new ArrayList<>(found);
        l.sort(Comparator.comparingInt(x -> rank(x[0])));   // the one that plays as it is before one to import
        Result r = new Result();
        Set<String> importing = new HashSet<>();
        for (String[] x : l) {
            String id = x[1].toUpperCase(Locale.ROOT);
            if (home.listed(id)) continue;
            File f = new File(x[0]);
            if (home.removed(id)) { r.left.add(x[0]); continue; }
            Look k;
            if (PickedPath.importArchive(f.getName())) k = new Look(id, true);
            else {
                String key = x[0] + "|" + f.length() + "|" + f.lastModified();
                k = looked.get(key);
                if (k == null) looked.put(key, k = home.look(f));
            }
            String card = k.id == null ? id : k.id;   // a Switch 2 Edition's program is a title of its own
            if (!card.equals(id) && home.listed(card)) continue;
            if (!k.imports && k.id != null && home.known(card) && !home.removed(card) && home.add(f, card)) { r.added++; continue; }
            r.left.add(x[0]);
            if (k.imports && home.known(card) && importing.add(card)) r.imports.add(new String[] {x[0], card});
        }
        List<String> given = new ArrayList<>();
        for (String[] x : found) given.add(x[0]);
        r.left.sort(Comparator.comparingInt(given::indexOf));
        return r;
    }

    private static int rank(String path) {
        String n = path.toLowerCase(Locale.ROOT);
        return PickedPath.importArchive(n) ? 2 : n.endsWith(Nup.EXT_NSP) ? 1 : 0;
    }

    /** The removed games' title IDs as the settings keep them, with these added */
    static String with(String removed, List<String> ids) {
        Set<String> s = new java.util.TreeSet<>(removed == null || removed.isEmpty() ? List.of() : Arrays.asList(removed.split(" ")));
        for (String id : ids) s.add(id.toUpperCase(Locale.ROOT));
        return String.join(" ", s);
    }

    static boolean has(String removed, String id) { return removed != null && Arrays.asList(removed.split(" ")).contains(id.toUpperCase(Locale.ROOT)); }
}
