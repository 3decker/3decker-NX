// 3DECKER-NX: the small update (Patch, SmallUpdate) on the JVM (peanuts/tests/test_app_update.py); args: the folder jvmtest/resources/patch; prints "ok <n>" or throws
package dev.peanuts.update;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.UnknownHostException;
import java.nio.file.Files;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.function.BooleanSupplier;
import java.util.zip.Deflater;

public final class SmallUpdateJvmTest {
    private static int n;
    private static final BooleanSupplier GO = () -> false;

    private static void eq(Object want, Object got, String what) {
        n++;
        if (want == null ? got != null : !want.equals(got)) throw new AssertionError(what + ": want " + want + ", got " + got);
    }

    interface Step { void run() throws Exception; }

    private static void bad(Step s, String what) throws Exception {
        n++;
        try { s.run(); } catch (Patch.Bad e) { return; }
        throw new AssertionError(what + ": was taken");
    }

    private static Problem fails(Problem.Why why, Step s, String what) throws Exception {
        try { s.run(); } catch (Problem e) { eq(why, e.why, what + " (" + e.getMessage() + ")"); return e; }
        throw new AssertionError(what + ": did not fail");
    }

    static File oldFile, newFile, patchFile, tmp;
    static byte[] old, fresh, patch;

    static String sha(byte[] b) { java.security.MessageDigest md = ApkDownload.digest(); md.update(b); return ApkDownload.hex(md); }

    static byte[] apply(File base, byte[] p) throws IOException { return apply(base, p, sha(fresh), fresh.length); }
    static byte[] apply(File base, byte[] p, String sha, long size) throws IOException {
        File f = new File(tmp, "p");
        Files.write(f.toPath(), p);
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        Patch.apply(base, f, sha, size, out, null, GO);
        return out.toByteArray();
    }

    static byte[] zip(byte[] b) {
        Deflater d = new Deflater();
        d.setInput(b);
        d.finish();
        ByteArrayOutputStream o = new ByteArrayOutputStream();
        byte[] t = new byte[4096];
        while (!d.finished()) o.write(t, 0, d.deflate(t));
        d.end();
        return o.toByteArray();
    }

    /** A patch of these steps, with honest sizes and sums for a result of size bytes */
    static byte[] made(long size, String sha, byte[] steps, byte[] diff, byte[] add) throws IOException {
        ByteArrayOutputStream b = new ByteArrayOutputStream();
        DataOutputStream o = new DataOutputStream(b);
        byte[][] z = {zip(steps), zip(diff), zip(add)};
        o.writeBytes("3DNXPAT1");
        o.writeLong(old.length);
        o.write(bytes(sha(old)));
        o.writeLong(size);
        o.write(bytes(sha));
        for (byte[] x : z) o.writeLong(x.length);
        for (byte[] x : z) o.write(x);
        return b.toByteArray();
    }

    static byte[] bytes(String hex) { byte[] b = new byte[hex.length() / 2]; for (int i = 0; i < b.length; i++) b[i] = (byte) Integer.parseInt(hex.substring(2 * i, 2 * i + 2), 16); return b; }

    /** A step: its kind, then its numbers */
    static byte[] steps(long... v) {
        ByteArrayOutputStream b = new ByteArrayOutputStream();
        for (int i = 0; i < v.length; ) {
            int what = (int) v[i++];
            b.write(what);
            for (int k = what == 0 || what > 3 ? 0 : what == 3 ? 1 : 2; k > 0; k--) { long x = v[i++]; while (x > 127) { b.write((int) (x & 127) | 128); x >>>= 7; } b.write((int) x); }
        }
        return b.toByteArray();
    }

    static void format() throws Exception {
        eq(true, Arrays.equals(fresh, apply(oldFile, patch)), "the new one, byte for byte");
        eq(true, patch.length < fresh.length / 2, "a small one");
        eq((long) old.length, Patch.head(patchFile).fromSize, "made from");
        eq(sha(old), Patch.head(patchFile).fromSha, "its sum");

        // small ones made here: a copy, a difference, new bytes
        byte[] want = Arrays.copyOfRange(old, 10, 30);
        want[15] += 3;
        want[19] = 'x';
        byte[] diff = new byte[9];
        diff[5] = 3;
        eq(true, Arrays.equals(want, apply(oldFile, made(20, sha(want), steps(1, 10, 10, 2, 20, 9, 3, 1, 0), diff, new byte[] {'x'}), sha(want), 20)), "each kind of step");
        bad(() -> apply(oldFile, made(20, sha(old), steps(1, 10, 10, 2, 20, 9, 3, 1, 0), diff, new byte[] {'x'}), sha(old), 20), "a wrong sum");

        // what a patch may not say
        String s = sha(want);
        byte[] none = {};
        Object[][] no = {
                {"from after the base", steps(1, old.length, 1, 0)}, {"past the base's end", steps(1, old.length - 5, 20, 0)}, {"far past it", steps(1, 1L << 55, 20, 0)},
                {"more than the result", steps(1, 0, 21, 0)}, {"in all more than the result", steps(1, 0, 15, 1, 0, 15, 0)}, {"a huge step", steps(1, 0, (1L << 56) - 1, 0)},
                {"a step of nothing", steps(1, 0, 0, 0)}, {"less than the result", steps(1, 0, 19, 0)}, {"no end", steps(1, 0, 20)}, {"no step at all", none}, {"an unknown step", steps(4)},
                {"more after the end", steps(1, 10, 20, 0, 0)}, {"differences that are not there", steps(2, 0, 20, 0)}, {"new bytes that are not there", steps(3, 20, 0)},
                {"a number without an end", new byte[] {1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1}}};
        for (Object[] x : no) bad(() -> apply(oldFile, made(20, s, (byte[]) x[1], none, none), s, 20), (String) x[0]);
        bad(() -> apply(oldFile, made(20, s, steps(1, 10, 20, 0), new byte[1], none), s, 20), "differences no step uses");
        byte[] many = new byte[Patch.MAX_STEPS * 2 + 3];
        for (int i = 0; i + 1 < many.length; i += 2) { many[i] = 3; many[i + 1] = 1; }
        byte[] bomb = new byte[Patch.MAX_STEPS + 1];
        bad(() -> apply(oldFile, made(bomb.length, sha(bomb), many, none, bomb), sha(bomb), bomb.length), "steps without end");
        bad(() -> apply(oldFile, patch, sha(old), fresh.length), "for another release");
        bad(() -> apply(oldFile, patch, sha(fresh), fresh.length + 1), "for another size");

        // its parts' lengths: below nothing, past the file, sums that run over
        for (int at : new int[] {88, 96, 104}) for (long v : new long[] {-1, Long.MAX_VALUE, Long.MIN_VALUE, patch.length, 0}) {
            byte[] p = patch.clone();
            java.nio.ByteBuffer.wrap(p).putLong(at, v);
            bad(() -> apply(oldFile, p), "a part's length " + v);
        }
        for (int at : new int[] {8, 48}) for (long v : new long[] {-1, 0, Long.MAX_VALUE, 5}) {
            byte[] p = patch.clone();
            java.nio.ByteBuffer.wrap(p).putLong(at, v);
            bad(() -> apply(oldFile, p), "a size of " + v);
        }

        // cut short, with more at its end, and damaged anywhere: never another file
        for (int k = 0; k < patch.length; k += k < 200 ? 1 : 997) { int cut = k; bad(() -> apply(oldFile, Arrays.copyOf(patch, cut)), "cut at " + k); }
        bad(() -> apply(oldFile, Arrays.copyOf(patch, patch.length + 1)), "a byte more");
        int refused = 0;
        for (int k = 0; k < patch.length; k += k < 200 ? 1 : 101) {
            byte[] p = patch.clone();
            p[k] ^= 1 << k % 8;
            try { eq(true, Arrays.equals(fresh, apply(oldFile, p)), "damaged at " + k); } catch (Patch.Bad e) { refused++; }
        }
        eq(true, refused > 200, "damage is seen: " + refused);

        // another base: another app, one byte off, shorter
        bad(() -> apply(newFile, patch), "the new app as the base");
        File off = new File(tmp, "off");
        byte[] o = old.clone();
        o[200] ^= 1;
        Files.write(off.toPath(), o);
        bad(() -> apply(off, patch), "a base that is one bit off");
        Files.write(off.toPath(), Arrays.copyOf(old, old.length - 1));
        bad(() -> apply(off, patch), "a shorter base");

        // the disk is full, and a stop
        fails(Problem.Why.NO_SPACE, () -> Patch.apply(oldFile, patchFile, sha(fresh), fresh.length, new OutputStream() {
            @Override public void write(int b) throws IOException { throw new IOException("write failed: ENOSPC (No space left on device)"); }
        }, null, GO), "a full disk");
        fails(Problem.Why.CANCELLED, () -> Patch.apply(oldFile, patchFile, sha(fresh), fresh.length, new ByteArrayOutputStream(), null, () -> true), "stopped");
    }

    // ---- the whole way

    static final String BASE = "https://github.com/o/r/releases/download/v2/";
    static File dir, small;
    static Map<String, byte[]> site;
    static List<String> asked;
    static IOException net;
    static long free;
    static final ApkDownload.Device PHONE = new ApkDownload.Device() {
        @Override public long free() { return free; }
        @Override public void network() { }
        @Override public void sleep(long ms) { }
        @Override public long nowSeconds() { return 0; }
    };
    static final ApkDownload.Web WEB = (url, from, etag) -> {
        asked.add(url.substring(BASE.length()) + (from > 0 ? " " + from : ""));
        if (net != null) throw net;
        byte[] b = site.get(url.substring(BASE.length()));
        return new ApkDownload.Answer() {
            @Override public int code() { return b == null ? 404 : from > 0 ? 206 : 200; }
            @Override public String header(String h) { return h.equals("Content-Range") && b != null ? "bytes " + from + "-" + (b.length - 1) + "/" + b.length : null; }
            @Override public InputStream body() { return new ByteArrayInputStream(b, (int) from, b.length - (int) from); }
            @Override public void close() { }
        };
    };

    static String name() { return "update-2.1.4-to-2.1.5-" + sha(old).substring(0, 16) + ".patch"; }
    static ApkDownload.Want apk() { return new ApkDownload.Want("v2", "a.apk", BASE + "a.apk", fresh.length, sha(fresh)); }
    static ApkDownload.Want want(byte[] p) { return new ApkDownload.Want("v2", name(), BASE + name(), p.length, sha(p)); }

    static void clean() throws IOException {
        File t = Files.createTempDirectory("small").toFile();
        dir = new File(t, "a");
        small = new File(t, "b");
        site = new HashMap<>();
        site.put("a.apk", fresh);
        site.put(name(), patch);
        asked = new java.util.ArrayList<>();
        net = null;
        free = 1L << 40;
    }

    static File run(ApkDownload.Want p) throws Problem { return run(p, oldFile, GO); }
    static File run(ApkDownload.Want p, File base, BooleanSupplier stop) throws Problem { return SmallUpdate.run(dir, small, p, apk(), base, u -> u.startsWith(BASE), WEB, PHONE, null, (a, b) -> { }, stop); }

    static List<String> files(File d) { String[] l = d.list(); if (l == null) return Arrays.asList(); Arrays.sort(l); return Arrays.asList(l); }

    /** Nothing of it is left, and the whole download then works */
    static void whole(String what) throws Exception {
        eq(false, ApkDownload.apk(dir).exists(), what + ": no APK");
        eq(false, SmallUpdate.build(dir).exists(), what + ": no half file");
        eq(true, Arrays.equals(fresh, Files.readAllBytes(ApkDownload.run(dir, apk(), u -> true, WEB, PHONE, null, GO).toPath())), what + ": the whole download");
    }

    static void way() throws Exception {
        clean();
        long[] seen = {-1, -1, 0};
        File got = SmallUpdate.run(dir, small, want(patch), apk(), oldFile, u -> u.startsWith(BASE), WEB, PHONE, (a, b) -> seen[2] = b, (a, b) -> { if (seen[0] < 0) seen[0] = a; seen[1] = a; }, GO);
        eq(true, Arrays.equals(fresh, Files.readAllBytes(got.toPath())), "the new APK");
        eq(Arrays.asList(name()), asked, "only the patch is asked for");
        eq((long) patch.length, seen[2], "the download's size is the patch's");
        eq(0L, seen[0], "building starts"); eq((long) fresh.length, seen[1], "and ends");
        eq(Arrays.asList("update.apk", "update.tsv"), files(dir), "as a whole download leaves it");
        eq((long) fresh.length, ApkDownload.have(dir, apk()), "known after a restart");
        eq(0, files(small).size(), "the patch is gone");
        asked.clear();
        run(want(patch));
        eq(0, asked.size(), "made already: nothing asked");
        eq(true, Arrays.equals(fresh, Files.readAllBytes(ApkDownload.run(dir, apk(), u -> true, WEB, PHONE, null, GO).toPath())) && asked.isEmpty(), "the whole download finds it");

        // the app closed while it was put together: the half file goes, the patch is there
        clean();
        fails(Problem.Why.CANCELLED, () -> run(want(patch), oldFile, () -> files(small).contains("update.apk")), "stopped while it was made");
        eq(false, SmallUpdate.build(dir).exists(), "no half file");
        eq((long) patch.length, ApkDownload.have(small, want(patch)), "the patch is kept");
        Files.write(SmallUpdate.build(dir).toPath(), new byte[5000]);
        asked.clear();
        net = new UnknownHostException("github.com");
        eq(true, Arrays.equals(fresh, Files.readAllBytes(run(want(patch)).toPath())), "goes on without the network");

        // the network: said as always, what came is kept, no whole download behind the player's back
        clean();
        net = new UnknownHostException("github.com");
        fails(Problem.Why.OFFLINE, () -> run(want(patch)), "no network");
        eq(false, asked.contains("a.apk"), "the whole one is not asked for");

        // everything else: the whole version, with its size, when the player says so
        clean();
        site.remove(name());
        Problem p = fails(Problem.Why.PATCH, () -> run(want(patch)), "not there");
        eq(Problem.Next.WHOLE, p.why.next, "its button");
        eq("Nothing was installed. The whole version can be downloaded instead: " + Problem.mb(fresh.length) + ".", p.text, "its size");
        eq(false, asked.contains("a.apk"), "not before the player says so");
        whole("not there");
        clean();
        site.put(name(), new byte[patch.length]);
        fails(Problem.Why.PATCH, () -> run(want(patch)), "another file than the release lists");
        whole("another file");
        clean();
        byte[] broken = patch.clone();
        broken[broken.length - 40] ^= 4;
        site.put(name(), broken);
        fails(Problem.Why.PATCH, () -> run(want(broken)), "a broken one, listed as it is");
        whole("a broken one");
        clean();
        fails(Problem.Why.PATCH, () -> run(want(patch), newFile, GO), "another app installed");
        whole("another app");
        clean();
        fails(Problem.Why.PATCH, () -> run(want(patch), new File("/nowhere/base.apk"), GO), "an installed app that cannot be read");
        whole("not readable");

        // space: what is missing is said; room for the whole one only
        clean();
        free = SmallUpdate.need(want(patch), apk(), 0) - 1;
        fails(Problem.Why.PATCH, () -> run(want(patch)), "room for the whole APK only");
        free = ApkDownload.need(apk(), 0) - 1;
        fails(Problem.Why.NO_SPACE, () -> run(want(patch)), "no room for either");
        eq(0, asked.size(), "nothing asked");
        free = SmallUpdate.need(want(patch), apk(), 0);
        run(want(patch));
    }

    static void pick() {
        String h = sha(old);
        ApkDownload.Want fits = want(patch), other = new ApkDownload.Want("v2", "update-2.1.3-to-2.1.5-" + sha(fresh).substring(0, 16) + ".patch", BASE + "x", 200, sha(patch));
        eq(fits, SmallUpdate.pick(Arrays.asList(other, fits), apk(), h), "the one made from this app");
        eq(null, SmallUpdate.pick(Arrays.asList(other), apk(), h), "none for it");
        eq(null, SmallUpdate.pick(Arrays.asList(fits), apk(), null), "an unknown app");
        eq(null, SmallUpdate.pick(Arrays.asList(new ApkDownload.Want("v2", name(), BASE, fresh.length, sha(patch))), apk(), h), "as big as the whole one");
        eq(null, SmallUpdate.pick(Arrays.asList(new ApkDownload.Want("v2", name(), BASE, 500, null)), apk(), h), "without a sum");
        eq(null, SmallUpdate.pick(Arrays.asList(fits), new ApkDownload.Want("v2", "a.apk", BASE, 5, null), h), "a release without a sum");
        for (String no : new String[] {"a.apk", "update-2.1.4-to-2.1.5.patch", "update-2.1.4-to-2.1.5-0123.patch", "../update-2.1.4-to-2.1.5-0123456789abcdef.patch", "update-2.1.4-to-2.1.5-0123456789abcdef.patch.apk"}) eq(false, SmallUpdate.named(no), no);
        eq(true, SmallUpdate.named("update-mali-2.1.4-to-2.1.5-0123456789abcdef.patch"), "a flavor's");
    }

    public static void main(String[] a) throws Exception {
        oldFile = new File(a[0], "old.zip"); newFile = new File(a[0], "new.zip"); patchFile = new File(a[0], "update.patch");
        old = Files.readAllBytes(oldFile.toPath()); fresh = Files.readAllBytes(newFile.toPath()); patch = Files.readAllBytes(patchFile.toPath());
        tmp = Files.createTempDirectory("patch").toFile();
        format();
        way();
        pick();
        System.out.println("ok " + n);
    }
}
