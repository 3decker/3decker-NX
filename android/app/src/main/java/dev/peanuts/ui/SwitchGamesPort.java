package dev.peanuts.ui;

import android.graphics.Bitmap;

import java.util.ArrayList;
import java.util.List;

/**
 * Home's Switch games for a page outside this package (dev.nxnative.android.AllGamesActivity, the games of every console on one page): the titles Home listed
 * last and the covers it loaded. Empty, and no covers, before Home has listed the library once in this process.
 */
public final class SwitchGamesPort {
    private SwitchGamesPort() {}

    public static final class Entry {
        public final String titleId, name;
        /** Built and ready to play: a tap starts it; otherwise its game page opens (build it, or see why it cannot be) */
        public final boolean ready;
        Entry(String titleId, String name, boolean ready) { this.titleId = titleId; this.name = name; this.ready = ready; }
    }

    public static List<Entry> list() {
        List<Entry> out = new ArrayList<>();
        List<LibraryScanner.Title> l = Library.titlesNow();
        if (l == null) return out;
        for (LibraryScanner.Title t : new ArrayList<>(l)) {
            if (t == null || t.titleId == null) continue;
            String name = t.name == null || t.name.isEmpty() ? t.titleId : t.name;
            out.add(new Entry(t.titleId, name, t.status == LibraryScanner.Status.READY));
        }
        return out;
    }

    /** Whether Home has listed the library in this process yet: before that, list() is empty even with games (the app opened straight on All consoles) */
    public static boolean listed() { return Library.scannedOnce(); }

    /** 3DECKER-NX: there are games folders this process has not listed yet: a page with list() in it is not whole. Main thread, as the two below */
    public static boolean unlisted(android.content.Context c) { return Library.unlisted(c); }
    /** 3DECKER-NX: the folders are being read now */
    public static boolean listing() { return Library.listing(); }
    /** 3DECKER-NX: has them read when nobody has and nobody does (the page is there without Home) */
    public static void listFor(android.app.Activity a) { Library.listFor(a); }

    /** The cover Home shows for the game, or null when it has none loaded */
    public static Bitmap cover(String titleId) { return Library.iconNow(titleId); }

    /** The game's page (build, settings, play) */
    public static void open(android.app.Activity a, String titleId) { GameSheet.open(a, titleId); }
}
