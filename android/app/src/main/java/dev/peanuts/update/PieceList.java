package dev.peanuts.update;
// 3DECKER-NX: new file

import java.io.IOException;
import java.util.Map;
import java.util.TreeMap;
import java.util.TreeSet;

/** What PieceStore reads and decides, without Android (PieceListJvmTest) */
public final class PieceList {
    private PieceList() {}

    /** A row of the index: the piece's key (BASE for the base), its file, size and SHA-256 */
    public static final class Piece {
        public final String key, file, sha256;
        public final long size;
        Piece(String key, String file, long size, String sha256) { this.key = key; this.file = file; this.size = size; this.sha256 = sha256; }
    }

    /** The index, by key. Untrusted: a name that is a path, a bad number or digest, or another version than wanted throws */
    static Map<String, Piece> index(String text, long versionCode) throws IOException {
        Map<String, Piece> m = new TreeMap<>();
        boolean version = false;
        for (String l : text.split("\r?\n")) {
            if (l.isEmpty() || l.startsWith("#")) continue;
            String[] c = l.split("\t", -1);
            if (c[0].equals("version") && c.length == 2) {
                if (!c[1].equals(Long.toString(versionCode))) throw new IOException("the pieces are of version code " + c[1] + ", this app is " + versionCode);
                version = true;
                continue;
            }
            if (c.length != 4 || !c[0].matches("[a-z0-9]{2,16}") || !c[1].matches("[A-Za-z0-9][A-Za-z0-9._-]{0,120}\\.split") || !c[2].matches("[1-9][0-9]{0,9}") || !c[3].matches("[0-9a-f]{64}"))
                throw new IOException("a row of the index cannot be read");
            if (m.put(c[0], new Piece(c[0], c[1], Long.parseLong(c[2]), c[3])) != null) throw new IOException(c[0] + " is twice in the index");
        }
        if (!version) throw new IOException("the index gives no version");
        return m;
    }

    /** What one step does: the files that go in and the splits that leave. From the full app everything wanted goes in, over the base */
    static final class Plan {
        final boolean full;
        final TreeSet<String> add = new TreeSet<>(), remove = new TreeSet<>();
        Plan(boolean full, TreeSet<String> have, TreeSet<String> want) {
            this.full = full;
            add.addAll(want);
            if (!full) { add.removeAll(have); remove.addAll(have); remove.removeAll(want); }
        }
        boolean nothing() { return !full && add.isEmpty() && remove.isEmpty(); }
    }
}
