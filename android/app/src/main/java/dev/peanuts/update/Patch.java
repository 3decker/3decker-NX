package dev.peanuts.update;
// 3DECKER-NX: new file

import java.io.BufferedInputStream;
import java.io.Closeable;
import java.io.DataInputStream;
import java.io.EOFException;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.io.RandomAccessFile;
import java.security.MessageDigest;
import java.util.function.BooleanSupplier;
import java.util.zip.Inflater;
import java.util.zip.InflaterInputStream;

/**
 * An update that carries only what changed: the new APK is put together from the installed one (the base) and a patch (tools/release/make_patches.py writes it;
 * peanuts-docs/development/UPDATES.md, "Small updates", has the format). A patch is untrusted input: every length and offset is checked before it is used, nothing but the given output is
 * written, memory is a few small buffers whatever the patch says, and the result counts only when its size and SHA-256 are those the release gives for
 * the whole APK. No Android classes (UpdateJvmTest).
 */
final class Patch {
    private Patch() {}

    private static final byte[] MAGIC = {'3', 'D', 'N', 'X', 'P', 'A', 'T', '1'};
    static final int HEAD = 8 + 8 + 32 + 8 + 32 + 3 * 8;
    /** Steps a patch may have: real ones have under 200,000 */
    static final int MAX_STEPS = 4_000_000;
    private static final int END = 0, COPY = 1, ADD = 2, NEW = 3;

    /** What is wrong with the patch, or with the base for it: the whole APK is the way then. Never a full disk or a stop, which are Problems */
    static final class Bad extends IOException {
        private static final long serialVersionUID = 1L;
        Bad(String why) { super("patch: " + why); }
    }

    /** What a patch says of itself */
    static final class Head {
        final long fromSize, toSize, steps, diff, fresh;
        final String fromSha, toSha;
        Head(DataInputStream in, long file) throws IOException {
            byte[] m = new byte[8];
            in.readFully(m);
            if (!java.util.Arrays.equals(m, MAGIC)) throw new Bad("not one this app reads");
            fromSize = in.readLong(); fromSha = hex(in); toSize = in.readLong(); toSha = hex(in);
            steps = in.readLong(); diff = in.readLong(); fresh = in.readLong();
            long rest = file - HEAD;   // each length against what is left, so that no sum can run over
            for (long n : new long[] {steps, diff, fresh}) { if (n < 0 || n > rest) throw new Bad("a part of " + n + " bytes, " + rest + " left"); rest -= n; }
            if (rest != 0) throw new Bad(rest + " bytes too many");
            if (fromSize <= 0 || fromSize > ApkDownload.MAX || toSize <= 0 || toSize > ApkDownload.MAX) throw new Bad("sizes " + fromSize + ", " + toSize);
        }
        private static String hex(DataInputStream in) throws IOException {
            byte[] b = new byte[32];
            in.readFully(b);
            StringBuilder s = new StringBuilder();
            for (byte x : b) s.append(Character.forDigit(x >> 4 & 15, 16)).append(Character.forDigit(x & 15, 16));
            return s.toString();
        }
    }

    static Head head(File patch) throws IOException {
        try (DataInputStream in = new DataInputStream(new Part(patch, 0, Math.min(HEAD, patch.length())))) { return new Head(in, patch.length()); }
        catch (EOFException e) { throw new Bad("cut short"); }
    }

    /** The bytes [at, at + n) of a file, as a stream with its own place in it */
    private static final class Part extends InputStream {
        private final RandomAccessFile f;
        private long left;
        Part(File file, long at, long n) throws IOException {
            f = new RandomAccessFile(file, "r");
            try { f.seek(at); } catch (IOException e) { f.close(); throw e; }
            left = n;
        }
        @Override public int read() throws IOException { byte[] b = new byte[1]; return read(b, 0, 1) < 0 ? -1 : b[0] & 255; }
        @Override public int read(byte[] b, int off, int len) throws IOException {
            if (len == 0) return 0;
            if (left <= 0) return -1;
            int k = f.read(b, off, (int) Math.min(len, left));
            if (k > 0) left -= k;
            return k;
        }
        @Override public void close() throws IOException { f.close(); }
    }

    /** One compressed part of the patch */
    private static final class Unpacked implements Closeable {
        private final Inflater z = new Inflater();
        private final InputStream in;
        Unpacked(File f, long at, long n) throws IOException {
            InputStream raw;
            try { raw = new Part(f, at, n); } catch (IOException e) { z.end(); throw e; }
            in = new BufferedInputStream(new InflaterInputStream(raw, z, 1 << 16), 1 << 16);
        }
        void fill(byte[] b, int n) throws IOException {
            for (int at = 0, k; at < n; at += k) if ((k = in.read(b, at, n - at)) <= 0) throw new Bad("a part ends early");
        }
        int one() throws IOException { int c = in.read(); if (c < 0) throw new Bad("a part ends early"); return c; }
        /** A number: seven bits a byte, the low ones first, at most 2^56 */
        long number() throws IOException {
            long v = 0;
            for (int s = 0; s < 56; s += 7) { int c = one(); v |= (long) (c & 127) << s; if (c < 128) return v; }
            throw new Bad("a number without an end");
        }
        void end() throws IOException { if (in.read() >= 0) throw new Bad("a part has more than the steps use"); }
        @Override public void close() throws IOException { try { in.close(); } finally { z.end(); } }
    }

    /** The base, read at any place through one small window: most steps go on near the last one */
    private static final class Base implements Closeable {
        private final RandomAccessFile f;
        private final byte[] b = new byte[1 << 17];
        private long at; private int n;
        Base(File file) throws IOException { f = new RandomAccessFile(file, "r"); }
        void read(long off, byte[] to, int len) throws IOException {
            for (int done = 0; done < len; ) {
                long p = off + done;
                if (p < at || p >= at + n) {
                    f.seek(p);
                    at = p;
                    n = Math.max(0, f.read(b));
                    if (n == 0) throw new Bad("the installed app ends early");
                }
                int from = (int) (p - at), k = Math.min(len - done, n - from);
                System.arraycopy(b, from, to, done, k);
                done += k;
            }
        }
        @Override public void close() throws IOException { f.close(); }
    }

    /**
     * Writes the new APK to out (and nowhere else) from base and patch; sha256 and size: the whole APK's, as the release lists them. Returns when all of it is written and right. Bad: what was
     * written is to be deleted. A write that fails and a stop are Problems.
     */
    static void apply(File base, File patch, String sha256, long size, OutputStream out, ApkDownload.Progress p, BooleanSupplier stop) throws IOException {
        Head h = head(patch);
        if (h.toSize != size || !h.toSha.equals(sha256)) throw new Bad("it makes another file");
        if (h.fromSize != base.length()) throw new Bad("made from an app of " + h.fromSize + " bytes, this one has " + base.length());
        MessageDigest md = ApkDownload.digest();
        byte[] a = new byte[1 << 16], d = new byte[1 << 16];
        long n = 0, shown = 0;
        try (Base old = new Base(base); Unpacked steps = new Unpacked(patch, HEAD, h.steps); Unpacked diff = new Unpacked(patch, HEAD + h.steps, h.diff);
             Unpacked fresh = new Unpacked(patch, HEAD + h.steps + h.diff, h.fresh)) {
            for (int count = 0; ; count++) {
                int what = steps.one();
                if (what == END) break;
                if (what > NEW || count >= MAX_STEPS) throw new Bad(what > NEW ? "step " + what : "too many steps");
                long from = what == NEW ? 0 : steps.number(), len = steps.number();
                if (len <= 0 || len > size - n) throw new Bad("a step of " + len + " bytes at " + n);
                if (what != NEW && (from > h.fromSize || len > h.fromSize - from)) throw new Bad("a step from outside the app");
                while (len > 0) {
                    if (stop.getAsBoolean()) throw new Problem(Problem.Why.CANCELLED, "");
                    int k = (int) Math.min(len, a.length);
                    if (what == NEW) fresh.fill(a, k); else old.read(from, a, k);
                    if (what == ADD) { diff.fill(d, k); for (int i = 0; i < k; i++) a[i] += d[i]; }
                    md.update(a, 0, k);
                    try { out.write(a, 0, k); } catch (IOException e) { throw ApkDownload.full(e, size - n); }
                    from += k; len -= k; n += k;
                    if (p != null && n - shown >= 1 << 20) { shown = n; p.at(n, size); }
                }
            }
            steps.end(); diff.end(); fresh.end();
        } catch (EOFException | java.util.zip.ZipException e) { throw new Bad("damaged (" + e.getMessage() + ")"); }
        if (n != size) throw new Bad(n + " bytes of " + size);
        String got = ApkDownload.hex(md);
        if (!got.equals(sha256)) throw new Bad("SHA-256 " + got + ", the release says " + sha256);
        if (p != null) p.at(n, size);
    }
}
