package dev.nxnative.android;

import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.SequenceInputStream;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Arrays;

/**
 * 3DECKER-NX: a profile's shader_pairs.tsv or pso_pairs.tsv out of the APK's tools.zip, where the build packed it: each row as the places of its two keys among the keys of
 * the folder's shader_map.tsv (tools/pc-prep/packed_table.py, which describes the form). The bytes read are the table's own, exactly: at the end their count and SHA-256 are
 * compared with the ones the build recorded, and a table with others is an IOException that names it, never a wrong table. So a reader must read to the end before it uses
 * what it read. A table that is not packed (a build kit's) is read as it is, without its map. No Android classes: peanuts/tests/test_packed_table.py runs it. The Switch 2
 * side has the same file (the test compares them).
 */
public final class PackedPairs extends InputStream {
    private static final byte[] MAGIC = {(byte) 0x93, '3', 'D', 'P', 1};
    private static final int MAX = 1 << 24;   // the most one part of a block may take
    private static final int ROW = 34;

    /** The keys of the table's map ({@link #keys}), asked for only when the table is packed */
    public interface Keys { long[] get() throws IOException; }

    private final InputStream in;
    private final String name;
    private final MessageDigest sha;
    private final long size;
    private final byte[] want = new byte[32];
    private final long[] keys;
    private long made;
    private boolean end;
    private byte[] out = new byte[ROW << 12];   // the text ready to be read: [at, to)
    private int at, to;
    private long x, y;   // the row before's places
    // the block being read: its rows from row to rows
    private int row, rows;
    private byte[] both = {};   // its first numbers up to split, its second ones up to ends
    private int firstAt, split, secondAt, ends, next;

    /** Whether these first bytes of a table are a packed pairs table's */
    public static boolean packed(byte[] head, int n) { return n >= 4 && head[0] == MAGIC[0] && head[1] == MAGIC[1] && head[2] == MAGIC[2] && head[3] == MAGIC[3]; }

    /** The table's text, read from in's place to its end: unpacked when the zip has it packed, as it is when not. in is not closed */
    public static InputStream open(InputStream in, String name, Keys keys) throws IOException {
        byte[] head = new byte[MAGIC.length];
        int n = 0;
        for (int k; n < head.length && (k = in.read(head, n, head.length - n)) > 0; ) n += k;
        if (!packed(head, n)) return new SequenceInputStream(new ByteArrayInputStream(head, 0, n), new Kept(in));
        return new PackedPairs(in, name, n == head.length && head[4] == MAGIC[4], keys);
    }

    /** in, which stays open when its reader closes this */
    private static final class Kept extends java.io.FilterInputStream {
        Kept(InputStream in) { super(in); }
        @Override public void close() {}
    }

    /** The keys of a map's text (packed_table.py map_keys): what its fourth column has of 16 lower case hexadecimal digits, each once, in order. Read to its end, not closed */
    public static long[] keys(InputStream map) throws IOException {
        long[] all = new long[1 << 12];
        int n = 0, column = 0, digits = 0;   // digits: of the fourth column so far, -1 when it is no key
        long key = 0;
        byte[] buf = new byte[1 << 16];
        boolean last = false;
        while (!last) {
            int got = map.read(buf);
            if (got <= 0) { last = true; buf[0] = '\n'; got = 1; }   // the last line may have no end
            for (int i = 0; i < got; i++) {
                int b = buf[i];
                if (b == '\t' || b == '\n') {
                    if (column == 3 && digits == 16) {
                        if (n == all.length) all = Arrays.copyOf(all, 2 * n);
                        all[n++] = key ^ Long.MIN_VALUE;   // sorted as unsigned numbers
                    }
                    column = b == '\n' ? 0 : column + 1;
                    digits = 0;
                    key = 0;
                } else if (column == 3 && digits >= 0) {
                    int d = b >= '0' && b <= '9' ? b - '0' : b >= 'a' && b <= 'f' ? b - 'a' + 10 : -1;
                    if (d < 0 || digits == 16) digits = -1;
                    else { key = key << 4 | d; digits++; }
                }
            }
        }
        Arrays.sort(all, 0, n);
        int m = 0;
        for (int i = 0; i < n; i++) if (i == 0 || all[i] != all[i - 1]) all[m++] = all[i];
        long[] keys = Arrays.copyOf(all, m);
        for (int i = 0; i < m; i++) keys[i] ^= Long.MIN_VALUE;
        return keys;
    }

    private PackedPairs(InputStream in, String name, boolean known, Keys from) throws IOException {
        this.in = in;
        this.name = name;
        if (!known) throw bad("a form this version does not know");
        try { sha = MessageDigest.getInstance("SHA-256"); } catch (NoSuchAlgorithmException e) { throw new IOException(e); }
        size = (long) number() << 32 | number() & 0xffffffffL;
        fill(want, want.length);
        int n = number();
        keys = from.get();
        if (keys == null) throw bad("its map is missing");
        if (keys.length != n) throw bad("its map has " + keys.length + " keys, not " + (n & 0xffffffffL));
    }

    private IOException bad(String why) {
        return new IOException("The app's list for this game is damaged. Install the app again, then tap Retry.\n" + name + " (packed shader pairs): " + why);
    }

    private int one() throws IOException {
        int b = in.read();
        if (b < 0) throw bad("it ends early");
        return b;
    }

    private int number() throws IOException { return one() << 24 | one() << 16 | one() << 8 | one(); }

    private int part() throws IOException {
        int n = number();
        if (n < 0 || n > MAX) throw bad("a block of " + (n & 0xffffffffL) + " bytes");
        return n;
    }

    private void fill(byte[] b, int n) throws IOException {
        for (int k, i = 0; i < n; i += k) if ((k = in.read(b, i, n - i)) <= 0) throw bad("it ends early");
    }

    /** More text into out, which has none left; false at the table's end, checked */
    private boolean more() throws IOException {
        if (end) return false;
        at = to = 0;
        while (to == 0) {
            if (row < rows) { rows(); break; }
            int what = one();
            if (what == 'E') { finish(); return false; }
            else if (what == 'L') {
                int n = part();
                if (out.length < n) out = new byte[n];
                fill(out, n);
                to = n;
            } else if (what == 'R') {
                int n = part(), first = part(), second = part();
                if (both.length < first + second) both = new byte[first + second];
                fill(both, first + second);
                row = firstAt = 0;
                rows = n;
                secondAt = first;
                ends = first + second;
                split = first;
                if (n == 0 && ends > 0) throw bad("a block with more than its rows");
            } else throw bad("an unknown block");
        }
        made += to;
        if (made > size) throw bad("longer than it was");
        sha.update(out, 0, to);
        return true;
    }

    /** The number of both at from, which ends before end; next is then the place after it */
    private long signed(int from, int end) throws IOException {
        long n = 0;
        next = from;
        for (int shift = 0, b = 128; b > 127; shift += 7) {
            if (next == end || shift > 35) throw bad("a row without its keys");
            n |= (long) ((b = both[next++] & 255) & 127) << shift;
        }
        return n >>> 1 ^ -(n & 1);
    }

    /** The block's next rows, as many as out holds */
    private void rows() throws IOException {
        int p = 0;
        for (; row < rows && p + ROW <= out.length; row++) {
            long d = signed(firstAt, split);
            firstAt = next;
            long e = signed(secondAt, ends);
            secondAt = next;
            x += d;
            y = d == 0 ? y + e : e;
            if (x < 0 || y < 0 || x >= keys.length || y >= keys.length) throw bad("a key its map does not have");
            p = put(p, keys[(int) x], '\t');
            p = put(p, keys[(int) y], '\n');
        }
        if (row == rows && (firstAt != split || secondAt != ends)) throw bad("a block with more than its rows");
        to = p;
    }

    private static final byte[] HEX = {'0', '1', '2', '3', '4', '5', '6', '7', '8', '9', 'a', 'b', 'c', 'd', 'e', 'f'};

    private int put(int p, long key, char after) {
        for (int s = 60; s >= 0; s -= 4) out[p++] = HEX[(int) (key >>> s) & 15];
        out[p++] = (byte) after;
        return p;
    }

    private void finish() throws IOException {
        if (in.read() >= 0) throw bad("bytes after its end");
        if (made != size || !Arrays.equals(sha.digest(), want)) throw bad("its SHA-256 is another");
        end = true;
    }

    @Override public int read() throws IOException { return at < to || more() ? out[at++] & 255 : -1; }

    @Override public int read(byte[] b, int off, int len) throws IOException {
        if (len == 0) return 0;
        if (at == to && !more()) return -1;
        int n = Math.min(len, to - at);
        System.arraycopy(out, at, b, off, n);
        at += n;
        return n;
    }

    @Override public int available() { return to - at; }
}
