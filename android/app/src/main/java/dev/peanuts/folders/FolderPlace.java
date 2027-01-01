package dev.peanuts.folders;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

/**
 * 3DECKER-NX: where a folder of the list is now, for its screen (LibraryFolders.folderSheet): there, or which of the ways it is not. An SD card or USB drive is
 * known by its ID, the name of its folder under /storage. Plain data and plain Java (no android.*): the volumes come from the caller, the files through
 * {@link Files}; peanuts/tests/test_folder_list.py runs FolderPlaceJvmTest on it. It only tells: nothing is switched, removed or written here.
 */
public final class FolderPlace {
    private FolderPlace() {}

    public enum State {
        THERE,
        NO_CARD,        // on a card or drive, and Android has none in
        OTHER_CARD,     // on a card or drive that is not in, and another one is
        NOT_ON_CARD,    // its card is in and reads, and this folder is not on it
        NOT_READABLE,   // its card is in, or the folder is, and it does not open
        NOT_ON_PHONE    // in the phone's own storage, and not there
    }

    /** A volume as Android lists it. id: a card's or drive's (null: none given); root: its folder (null while it is not mounted); own: the phone's own storage; faulty: in, and Android cannot mount it */
    public static final class Volume {
        final String id, root; final boolean own, faulty;
        public Volume(String id, String root, boolean own, boolean faulty) { this.id = id; this.root = FolderList.clean(root); this.own = own; this.faulty = faulty; }
    }

    /** What is asked of the files: a folder that is there, and one that opens */
    public interface Files {
        boolean isDirectory(String path);
        boolean opens(String path);
    }

    public static State look(String path, List<Volume> volumes, Files f) {
        String p = FolderList.clean(path);
        if (p == null) return State.NO_CARD;
        if (f.isDirectory(p)) return f.opens(p) ? State.THERE : State.NOT_READABLE;
        Volume on = of(p, volumes);
        if (on == null) {
            if (cardId(p) == null) return State.NOT_ON_PHONE;
            boolean other = false, faulty = false;
            for (Volume v : volumes) if (!v.own) { other |= v.root != null; faulty |= v.faulty; }
            return other ? State.OTHER_CARD : faulty ? State.NOT_READABLE : State.NO_CARD;
        }
        if (on.own) return State.NOT_ON_PHONE;
        if (on.root == null) return on.faulty ? State.NOT_READABLE : State.NO_CARD;
        return f.opens(on.root) ? State.NOT_ON_CARD : State.NOT_READABLE;
    }

    /**
     * The same folder (its path within its volume) on another mounted card or drive, when exactly one has it: what the screen offers, never taken by itself. Its own
     * card counts when Android mounts it in another place than the path says. null: none, more than one, or the path is a card's root (every card has one)
     */
    public static String elsewhere(String path, List<Volume> volumes, Files f) {
        String p = FolderList.clean(path), rel = p == null ? null : relative(p, volumes), one = null;
        if (rel == null) return null;
        for (Volume v : volumes) {
            if (v.own || v.root == null) continue;
            String c = v.root + rel;
            if (FolderList.same(c, p) || one != null && FolderList.same(c, one) || !f.isDirectory(c) || !f.opens(c)) continue;
            if (one != null) return null;
            one = c;
        }
        return one;
    }

    /** The card or drive the picker opens at for this folder: its own while it is mounted, else the only other one; null: the phone's storage */
    public static String pickerCard(String path, List<Volume> volumes) {
        Volume on = of(FolderList.clean(path), volumes);
        if (on != null && !on.own && on.root != null && on.id != null) return on.id;
        String one = null;
        for (Volume v : volumes) {
            if (v.own || v.root == null || v.id == null) continue;
            if (one != null) return null;
            one = v.id;
        }
        return one;
    }

    /** Whether the folder is in the phone's own storage */
    public static boolean onPhone(String path, List<Volume> volumes) {
        Volume on = of(FolderList.clean(path), volumes);
        return on != null && on.own;
    }

    /** Whether the folder is in the phone's own storage while a card is in: one picked there by mistake holds no game */
    public static boolean ownWithCard(String path, List<Volume> volumes) {
        Volume on = of(FolderList.clean(path), volumes);
        if (on == null || !on.own) return false;
        for (Volume v : volumes) if (!v.own && v.root != null) return true;
        return false;
    }

    /** The volume that holds the path: by its folder, else by the card's ID in the path (Android can mount a card in another place); null when none listed does */
    private static Volume of(String p, List<Volume> volumes) {
        if (p == null) return null;
        for (Volume v : volumes) if (v.root != null && under(p, v.root)) return v;
        String id = cardId(p);
        if (id == null) { for (Volume v : volumes) if (v.own && ownName(p) != null) return v; return null; }
        for (Volume v : volumes) if (!v.own && id.equalsIgnoreCase(v.id)) return v;
        return null;
    }

    private static boolean under(String p, String root) {
        String a = p.toLowerCase(Locale.ROOT), b = root.toLowerCase(Locale.ROOT);
        return a.equals(b) || a.startsWith(b + "/");
    }

    private static final String[] MOUNTS = {"/storage/", "/mnt/media_rw/"};
    private static final String[] OWN = {"/storage/emulated/0", "/storage/self/primary", "/sdcard"};

    /** The start of the path that names the phone's own storage; null when it does not */
    private static String ownName(String p) {
        for (String o : OWN) if (under(p, o)) return o;
        return null;
    }

    /** The card's or drive's ID in a path; null for the phone's storage and any other path */
    static String cardId(String p) {
        for (String m : MOUNTS) {
            if (!p.startsWith(m)) continue;
            int end = p.indexOf('/', m.length());
            String id = end < 0 ? p.substring(m.length()) : p.substring(m.length(), end);
            return id.isEmpty() || id.equals("emulated") || id.equals("self") ? null : id;
        }
        return null;
    }

    /** "/Games/Switch" of "/storage/1A2B-3C4D/Games/Switch"; null for a volume's root or a path on none */
    private static String relative(String p, List<Volume> volumes) {
        String root = null, id = cardId(p);
        for (Volume v : volumes) if (v.root != null && under(p, v.root)) root = v.root;
        if (root == null && id != null) root = p.substring(0, p.indexOf(id) + id.length());
        if (root == null) root = ownName(p);
        return root == null || p.length() <= root.length() ? null : p.substring(root.length());
    }

    /** The list with one folder's entry replaced by another in its place (a copy); already in the list under another entry: null, nothing to change */
    public static List<String> replace(List<String> list, String old, String path) {
        String c = FolderList.clean(path);
        if (c == null || !c.startsWith("/")) return null;
        List<String> out = new ArrayList<>();
        boolean done = false;
        for (String o : list) {
            if (FolderList.same(o, old)) { if (!done) out.add(c); done = true; }
            else if (FolderList.same(o, c)) return null;
            else out.add(o);
        }
        if (!done) out.add(c);   // the old one left the list meanwhile
        return out;
    }
}
