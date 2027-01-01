// 3DECKER-NX: the last good list of companions, kept on the device for when GitHub cannot be reached
package dev.peanuts;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.util.ArrayList;
import java.util.List;

/**
 * Rows of text fields in one file: a first line with the format, when it was saved and how many rows follow, then one line a row, its fields apart by tabs. A
 * file that was cut off or changed does not read, and nothing half-written takes the place of a good one (written beside it, then renamed). It holds only
 * what the catalog publishes, no package. No Android class: CompanionStoreJvmTest runs it.
 */
public final class CompanionStore {
    private static final String HEAD = "3decker-companions-1";

    private CompanionStore() {}

    public static final class Saved {
        public final long at;
        public final List<String[]> rows;
        Saved(long at, List<String[]> rows) { this.at = at; this.rows = rows; }
    }

    /** Saves rows; an empty list is refused (GitHub sometimes answers with an empty page): false, and the file stays as it was */
    public static boolean save(File f, long at, List<String[]> rows) throws IOException {
        if (rows.isEmpty()) return false;
        StringBuilder b = new StringBuilder(HEAD).append('\t').append(at).append('\t').append(rows.size()).append('\n');
        for (String[] r : rows) {
            for (int i = 0; i < r.length; i++) b.append(i == 0 ? "" : "\t").append(r[i] == null ? "\\0" : escape(r[i]));
            b.append('\n');
        }
        File dir = f.getAbsoluteFile().getParentFile();
        if (!dir.isDirectory() && !dir.mkdirs()) throw new IOException("cannot create " + dir);
        File tmp = File.createTempFile(f.getName(), ".tmp", dir);
        try {
            Files.write(tmp.toPath(), b.toString().getBytes(StandardCharsets.UTF_8));
            Files.move(tmp.toPath(), f.toPath(), StandardCopyOption.REPLACE_EXISTING, StandardCopyOption.ATOMIC_MOVE);
        } finally {
            Files.deleteIfExists(tmp.toPath());
        }
        return true;
    }

    /** What was saved, null when there is nothing or it does not read whole */
    public static Saved read(File f, int fields) {
        if (f == null || !f.isFile()) return null;
        try {
            String[] lines = new String(Files.readAllBytes(f.toPath()), StandardCharsets.UTF_8).split("\n", -1);
            String[] head = lines[0].split("\t");
            if (head.length != 3 || !head[0].equals(HEAD)) return null;
            int n = Integer.parseInt(head[2]);
            if (n < 1 || lines.length != n + 2 || !lines[n + 1].isEmpty()) return null;
            List<String[]> rows = new ArrayList<>();
            for (int i = 1; i <= n; i++) {
                String[] r = lines[i].split("\t", -1);
                if (r.length != fields) return null;
                for (int k = 0; k < r.length; k++) r[k] = r[k].equals("\\0") ? null : unescape(r[k]);
                rows.add(r);
            }
            return new Saved(Long.parseLong(head[1]), rows);
        } catch (IOException | RuntimeException e) {
            return null;
        }
    }

    private static String escape(String s) { return s.replace("\\", "\\\\").replace("\t", "\\t").replace("\n", "\\n").replace("\r", "\\r"); }

    private static String unescape(String s) {
        if (s.indexOf('\\') < 0) return s;
        StringBuilder b = new StringBuilder();
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            if (c != '\\' || i + 1 == s.length()) { b.append(c); continue; }
            char d = s.charAt(++i);
            b.append(d == 't' ? '\t' : d == 'n' ? '\n' : d == 'r' ? '\r' : d);
        }
        return b.toString();
    }
}
