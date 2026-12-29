package dev.nxnative.android;

import android.content.Context;
import android.net.Uri;
import android.os.Environment;
import android.os.ParcelFileDescriptor;
import android.provider.DocumentsContract;
import android.util.Log;

import com.swordfish.libretrodroid.VirtualFile;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;

/**
 * 3DECKER-NX: a Sega CD, PlayStation or Dreamcast disc for GbaActivity. A disc is several files (a .cue or .gdi and the tracks it names, an .m3u and its discs) that the core opens
 * itself, by name, while it plays: too large to hand over as bytes. Two ways: by path, when this process can read the files so (a plain path, or a document of the
 * phone's storage with All files access); else each document opened here and given to LibretroDroid as a virtual file, which the cores read through its file
 * interface. Every file named is looked for first, so that a missing track is told by its name and not as a disc that does not start.
 */
final class RetroDiscs {
    private RetroDiscs() {}

    private static final String TAG = "nxgba";
    /** Not a path of the phone's: SwanStation tries a plain one on the storage first, and hands one with "://" to the frontend at once */
    private static final String VIRTUAL = "disc://3decker/";

    static final class Disc {
        String path;                                      // the game's path, or null
        List<VirtualFile> files;                          // or its documents, the game first
        String missing;                                   // or the name of a file that is not beside it
        boolean alone;                                    // or: the provider shows no other file, and this one needs them
        byte[] head;                                      // the first disc's first sector (the start of its data track)
        byte[] mark = {};                                 // its first 17 sectors, the disc's own name among them: which game it is (RetroState.game)
        long size;                                        // and its bytes; 0 when unknown

        void close() { if (files != null) for (VirtualFile f : files) try { f.getFileDescriptor().close(); } catch (IOException ignored) { } }
    }

    /** Off the main thread. name: the game file's name. An IOException: the file itself cannot be read */
    static Disc open(Context c, String path, String name) throws IOException {
        Disc d = new Disc();
        Source from;
        if (path.startsWith("content://")) {
            Uri uri = Uri.parse(path);
            String id = DocumentsContract.isDocumentUri(c, uri) ? DocumentsContract.getDocumentId(uri) : null;
            @SuppressWarnings("deprecation") String plain = "com.android.externalstorage.documents".equals(uri.getAuthority())
                    ? DiscFiles.plainPath(id, Environment.getExternalStorageDirectory().getPath()) : null;
            if (plain != null && readable(new File(plain))) from = new Files(new File(plain));
            else from = new Documents(c, uri, name, id);
        } else from = new Files(new File(path));
        Log.i(TAG, "disc: " + (from instanceof Files ? "by path" : "by documents"));
        try {
            from.add(name);
            List<String> discs = new ArrayList<>();
            String n = name.toLowerCase(Locale.ROOT);
            if (n.endsWith(".m3u")) {
                for (String one : DiscFiles.playlist(from.text(name))) {
                    if (DiscFiles.sibling(one) && !from.add(one)) return missing(d, from, one);
                    discs.add(one);
                }
                if (discs.isEmpty()) throw new IOException("an empty playlist");
            } else discs.add(name);
            String data = null;
            for (String disc : discs) {
                String first = disc;
                if (DiscFiles.sibling(disc) && disc.toLowerCase(Locale.ROOT).endsWith(".cue")) {
                    List<String> tracks = DiscFiles.cueFiles(from.text(disc));
                    if (tracks.isEmpty()) throw new IOException("a cue sheet with no FILE line");
                    for (String t : tracks) if (DiscFiles.sibling(t) && !from.add(t)) return missing(d, from, t);
                    first = tracks.get(0);
                } else if (DiscFiles.sibling(disc) && disc.toLowerCase(Locale.ROOT).endsWith(".gdi")) {   // 3DECKER-NX: Dreamcast
                    String gdi = from.text(disc);
                    List<String> tracks = DcDisc.gdiFiles(gdi);
                    if (tracks.isEmpty()) throw new IOException("a .gdi with no track");
                    for (String t : tracks) if (DiscFiles.sibling(t) && !from.add(t)) return missing(d, from, t);
                    first = DcDisc.gdiGame(gdi);
                }
                if (data == null) data = first;
            }
            if (DiscFiles.sibling(data)) {
                try (InputStream i = from.in(data)) {
                    d.mark = read(i, 17 * 2352);
                    if (i instanceof FileInputStream) d.size = ((FileInputStream) i).getChannel().size();
                }
                d.head = Arrays.copyOf(d.mark, Math.min(d.mark.length, 2352));
            }
            from.give(d);
            return d;
        } catch (IOException | RuntimeException e) {
            from.close();
            throw e;
        }
    }

    private static Disc missing(Disc d, Source from, String name) {
        d.missing = name;
        d.alone = from.alone();
        from.close();
        return d;
    }

    private static boolean readable(File f) {
        try (InputStream in = new FileInputStream(f)) { return in.read() >= 0; } catch (IOException | RuntimeException e) { return false; }
    }

    static byte[] read(InputStream in, int max) throws IOException {
        ByteArrayOutputStream o = new ByteArrayOutputStream();
        byte[] b = new byte[4096];
        for (int n; o.size() < max && (n = in.read(b, 0, Math.min(b.length, max - o.size()))) > 0; ) o.write(b, 0, n);
        return o.toByteArray();
    }

    /** The folder the game is in */
    private interface Source {
        /** The file is there and is part of the game; false when it is not */
        boolean add(String name);
        InputStream in(String name) throws IOException;
        boolean alone();
        void give(Disc d);
        void close();
        default String text(String name) throws IOException { try (InputStream i = in(name)) { return new String(read(i, 1 << 16), StandardCharsets.UTF_8); } }
    }

    private static final class Files implements Source {
        final File game;
        Files(File game) { this.game = game; }
        private File of(String name) { return name.equals(game.getName()) ? game : new File(game.getParentFile(), name); }
        @Override public boolean add(String name) { return of(name).isFile(); }
        @Override public InputStream in(String name) throws IOException { return new FileInputStream(of(name)); }
        @Override public boolean alone() { return false; }
        @Override public void give(Disc d) { d.path = game.getAbsolutePath(); }
        @Override public void close() { }
    }

    private static final class Documents implements Source {
        final Context c;
        final Uri game;
        final String name, folder;
        final List<String> names = new ArrayList<>();
        final List<VirtualFile> files = new ArrayList<>();

        Documents(Context c, Uri game, String name, String id) {
            this.c = c;
            this.game = game;
            this.name = name;
            // only the phone's storage provider's ids are paths: another one's say nothing of the files beside this one
            folder = "com.android.externalstorage.documents".equals(game.getAuthority()) && DocumentsContract.isTreeUri(game) ? DiscFiles.folderOf(id) : null;
        }

        private Uri of(String n) {
            return n.equals(name) ? game : folder == null ? null : DocumentsContract.buildDocumentUriUsingTree(game, DiscFiles.beside(folder, n));
        }

        @Override public boolean add(String n) {
            if (names.contains(n)) return true;
            Uri u = of(n);
            if (u == null) return false;
            try {
                ParcelFileDescriptor fd = c.getContentResolver().openFileDescriptor(u, "r");
                if (fd == null) return false;
                names.add(n);
                files.add(new VirtualFile(VIRTUAL + n, fd));
                return true;
            } catch (IOException | RuntimeException e) {
                return false;
            }
        }

        @Override public InputStream in(String n) throws IOException {
            Uri u = of(n);
            InputStream i = u == null ? null : c.getContentResolver().openInputStream(u);
            if (i == null) throw new IOException("not opened");
            return i;
        }

        @Override public boolean alone() { return folder == null; }

        @Override public void give(Disc d) { d.files = files; }

        @Override public void close() {
            for (VirtualFile f : files) try { f.getFileDescriptor().close(); } catch (IOException ignored) { }
        }
    }
}
