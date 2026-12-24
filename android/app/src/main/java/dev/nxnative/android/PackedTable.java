package dev.nxnative.android;

import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.SequenceInputStream;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Arrays;

/**
 * 3DECKER-NX: a profile's shader_map.tsv out of the APK's tools.zip, where the build packed it (tools/pc-prep/packed_table.py, which describes the form). The bytes read
 * are the table's own, exactly: at the end their count and SHA-256 are compared with the ones the build recorded, and a table with others is an IOException that names it,
 * never a wrong table. So a reader must read to the end before it uses what it read. A block at a time (packed_table.py: 16,384 rows, 1 MB of endings): the largest map,
 * 104 MB, takes a few MB of heap. No Android classes: peanuts/tests/test_packed_table.py runs it. The Switch 2 side has the same file (the test compares them).
 */
public final class PackedTable extends InputStream {
    private static final byte[] MAGIC = {(byte) 0x93, '3', 'D', 'T', 1};
    private static final int MAX = 1 << 24;   // the most one part of a block may take
    private static final int LINE = 1 << 17;  // room for a row: its source is 64 KB at most, two names of 255 bytes, a number and a key

    private final InputStream in;
    private final String name;
    private final MessageDigest sha;
    private final long size;
    private final byte[] want = new byte[32];
    private final byte[][] pkg, stage;
    private final int[] count;
    private long made;
    private boolean end;
    private byte[] out = new byte[1 << 18];   // the text ready to be read: [at, to)
    private int at, to;
    private byte[] source = new byte[1 << 10];   // the row before's
    // the block being read: its rows from row to rows
    private int row, rows, prefixAt, prefixes, endAt, ends;
    private byte[] kinds = {}, prefix = {}, ending = {}, keys = {};

    /** The table's text, read from in's place to its end: unpacked when the zip has it packed, as it is when not. in is not closed */
    public static InputStream open(InputStream in, String name) throws IOException {
        byte[] head = new byte[MAGIC.length];
        int n = 0;
        for (int k; n < head.length && (k = in.read(head, n, head.length - n)) > 0; ) n += k;
        if (n < 4 || head[0] != MAGIC[0] || head[1] != MAGIC[1] || head[2] != MAGIC[2] || head[3] != MAGIC[3])
            return new SequenceInputStream(new ByteArrayInputStream(head, 0, n), new Kept(in));
        return new PackedTable(in, name, n == head.length && head[4] == MAGIC[4]);
    }

    /** in, which stays open when its reader closes this */
    private static final class Kept extends java.io.FilterInputStream {
        Kept(InputStream in) { super(in); }
        @Override public void close() {}
    }

    private PackedTable(InputStream in, String name, boolean known) throws IOException {
        this.in = in;
        this.name = name;
        if (!known) throw bad("a form this version does not know");
        try { sha = MessageDigest.getInstance("SHA-256"); } catch (NoSuchAlgorithmException e) { throw new IOException(e); }
        size = (long) number() << 32 | number() & 0xffffffffL;
        fill(want, want.length);
        int n = one();
        pkg = new byte[n][];
        stage = new byte[n][];
        count = new int[n];
        for (int i = 0; i < n; i++) {
            fill(pkg[i] = new byte[one()], pkg[i].length);
            fill(stage[i] = new byte[one()], stage[i].length);
        }
    }

    private IOException bad(String why) {
        return new IOException("The app's list for this game is damaged. Install the app again, then tap Retry.\n" + name + ": " + why);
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

    private byte[] fill(byte[] b, int n, boolean grow) throws IOException {
        if (b.length < n) b = new byte[n];
        fill(b, n);
        return b;
    }

    /** More text into out, which has none left; false at the table's end, checked */
    private boolean more() throws IOException {
        if (end) return false;
        at = to = 0;
        while (to == 0) {
            if (row < rows) { rows(); break; }
            int what = one();
            if (what == 'E') { finish(); return false; }
            else if (what == 'L') out = fill(out, to = part(), true);
            else if (what == 'R') {
                row = prefixAt = endAt = 0;
                int n = part();
                if (n > MAX / 8) throw bad("a block of " + n + " rows");
                prefixes = part();
                ends = part();
                kinds = fill(kinds, n, true);
                prefix = fill(prefix, prefixes, true);
                ending = fill(ending, ends, true);
                keys = fill(keys, n * 8, true);
                rows = n;
            } else throw bad("an unknown block");
        }
        made += to;
        if (made > size) throw bad("longer than it was");
        sha.update(out, 0, to);
        return true;
    }

    /** The block's next rows, as many as out holds */
    private void rows() throws IOException {
        if (out.length < 2 * LINE) out = new byte[2 * LINE];
        byte[] o = out;
        int p = 0;
        while (row < rows && p <= o.length - LINE) {
            int same = 0;
            for (int shift = 0, b = 128; b > 127; shift += 7) {
                if (prefixAt == prefixes || shift > 21) throw bad("a row without its prefix length");
                same |= ((b = prefix[prefixAt++] & 255) & 127) << shift;
            }
            int from = endAt;
            while (endAt < ends && ending[endAt] != '\n') endAt++;
            if (endAt == ends) throw bad("a row without its end");
            int len = same + endAt - from, k = kinds[row] & 255;
            if (same > sourceLen || len > 65536 || k >= pkg.length) throw bad("a row that cannot be");
            if (len > source.length) source = Arrays.copyOf(source, Math.max(len, 2 * source.length));
            System.arraycopy(ending, from, source, same, endAt++ - from);
            sourceLen = len;
            p = put(o, p, pkg[k]);
            o[p++] = '\t';
            p = put(o, p, Integer.toString(count[k]++).getBytes(StandardCharsets.US_ASCII));
            o[p++] = '\t';
            p = put(o, p, stage[k]);
            o[p++] = '\t';
            for (int i = row * 8, to = i + 8; i < to; i++) { o[p++] = HEX[keys[i] >> 4 & 15]; o[p++] = HEX[keys[i] & 15]; }
            o[p++] = '\t';
            System.arraycopy(source, 0, o, p, len);
            p += len;
            o[p++] = '\n';
            row++;
        }
        if (row == rows && (prefixAt != prefixes || endAt != ends)) throw bad("a block with more than its rows");
        to = p;
    }

    private static final byte[] HEX = "0123456789abcdef".getBytes(StandardCharsets.US_ASCII);
    private int sourceLen;

    private static int put(byte[] o, int p, byte[] b) {
        System.arraycopy(b, 0, o, p, b.length);
        return p + b.length;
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
