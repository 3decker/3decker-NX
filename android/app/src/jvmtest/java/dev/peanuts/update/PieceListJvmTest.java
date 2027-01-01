package dev.peanuts.update;
// 3DECKER-NX: new file

import java.io.ByteArrayInputStream;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.net.UnknownHostException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeSet;

/** PieceList: what goes in and out for the consoles ticked, a release's pieces, and their download as one: whole or by a small update. Args: jvmtest/resources/patch, a folder to write in, pieces.tsv */
public final class PieceListJvmTest {
    private static void is(Object want, Object got) { if (want == null ? got != null : !want.equals(got)) throw new AssertionError("want " + want + ", got " + got); }
    private static TreeSet<String> set(String... s) { return new TreeSet<>(Arrays.asList(s)); }
    private static String sha(byte[] b) { java.security.MessageDigest md = ApkDownload.digest(); md.update(b); return ApkDownload.hex(md); }

    private static final Map<String, byte[]> NET = new HashMap<>();
    private static final List<String> ASKED = new ArrayList<>();
    private static boolean online = true;

    private static final ApkDownload.Web WEB = (url, from, etag) -> {
        if (!online) throw new UnknownHostException("offline");
        ASKED.add(url);
        byte[] b = NET.get(url);
        return new ApkDownload.Answer() {
            @Override public int code() { return b == null ? 404 : from > 0 ? 206 : 200; }
            @Override public String header(String name) { return b != null && "Content-Range".equals(name) ? "bytes " + from + "-" + (b.length - 1) + "/" + b.length : null; }
            @Override public InputStream body() { return new ByteArrayInputStream(b == null ? new byte[0] : Arrays.copyOfRange(b, (int) from, b.length)); }
            @Override public void close() { }
        };
    };

    private static final class Phone implements ApkDownload.Device {
        final long free;
        Phone(long free) { this.free = free; }
        @Override public long free() { return free; }
        @Override public void network() { }
        @Override public void sleep(long ms) { }
        @Override public long nowSeconds() { return 0; }
    }

    private static ApkDownload.Want put(String name, byte[] b) { NET.put("https://h/" + name, b); return new ApkDownload.Want("v2.1.9", name, "https://h/" + name, b.length, sha(b)); }

    private static Map<PieceList.Item, File> run(List<PieceList.Item> l, long[] last) throws Problem {
        return PieceList.run(l, u -> u.startsWith("https://h/"), WEB, new Phone(1L << 40), (n, all) -> { if (n < last[0]) throw new AssertionError("the bar went back: " + n + " after " + last[0]); last[0] = n; last[1] = all; }, () -> false);
    }

    private static Problem fails(Problem.Why why, List<PieceList.Item> l) {
        try { run(l, new long[2]); } catch (Problem p) { is(why, p.why); return p; }
        throw new AssertionError("no " + why);
    }

    private static void plans() {
        PieceList.Plan p = new PieceList.Plan(false, set("psp", "gc"), set("psp", "3ds"));   // one in and one out, in one step
        is(set("3ds"), p.add); is(set("gc"), p.remove);
        p = new PieceList.Plan(false, set("psp"), set());   // the base alone is an app
        is(set(), p.add); is(set("psp"), p.remove); is(false, p.nothing());
        is(true, new PieceList.Plan(false, set("psp"), set("psp")).nothing());
        p = new PieceList.Plan(true, set(), set("psp"));   // from the full app: the base and what is wanted, and nothing to take out by name
        is(set("psp", "base"), p.add); is(set(), p.remove);
        is(set("base"), new PieceList.Plan(true, set(), set()).add);
    }

    private static void lists(String table) throws IOException {
        Map<String, Long> m = PieceList.listed("psp\t20\n3ds\t30\n");
        is(set("3ds", "psp"), new TreeSet<>(m.keySet())); is(30L, m.get("3ds"));
        is(true, PieceList.listed("").isEmpty());
        for (String bad : new String[] {"psp\t-1\n", "psp\n", "../x\t5\n", "psp\t5\tx\n"}) {
            try { PieceList.listed(bad); } catch (IOException e) { continue; }
            throw new AssertionError("taken: " + bad);
        }
        Map<String, Long> f = new HashMap<>();
        f.put("lib/arm64-v8a/libppsspp_libretro_android.so", 100L); f.put("assets/psp-system.zip", 7L); f.put("assets/psp-system_zip", 1000L); f.put("classes.dex", 5L);
        f.put("lib/arm64-v8a/libmgba_libretro_android.so", 3L); f.put("lib/arm64-v8a/libmednafen_x_libretro_android.so", 4L);
        m = PieceList.weigh(table, f);
        is(set("psp", "classics"), new TreeSet<>(m.keySet())); is(107L, m.get("psp")); is(7L, m.get("classics"));
    }

    public static void main(String[] a) throws Exception {
        plans();
        lists(new String(Files.readAllBytes(new File(a[2]).toPath()), StandardCharsets.UTF_8));

        File old = new File(a[0], "old.zip"), root = new File(a[1], "pieces");
        byte[] fresh = Files.readAllBytes(new File(a[0], "new.zip").toPath()), patch = Files.readAllBytes(new File(a[0], "update.patch").toPath()), gc = "the GameCube piece".getBytes(StandardCharsets.UTF_8);
        String have = sha(Files.readAllBytes(old.toPath()));
        ApkDownload.Want psp = put("3decker-nx-2.1.9-piece-psp.split", fresh), small = put("update-piece-psp-2.1.8-to-2.1.9-" + have.substring(0, 16) + ".patch", patch), g = put("3decker-nx-2.1.9-piece-gc.split", gc),
                other = put("update-piece-psp-2.1.7-to-2.1.9-0000000000000000.patch", new byte[] {1}), base = put("3decker-nx-2.1.9-base.split", "base".getBytes(StandardCharsets.UTF_8));
        List<ApkDownload.Want> release = Arrays.asList(g, other, small, psp, base);
        Map<String, File> installed = Collections.singletonMap(have, old);

        is(base, PieceList.whole(release, "base"));
        List<PieceList.Item> l = PieceList.items(set("psp", "gc"), release, installed, root, true);
        is((long) gc.length + patch.length, PieceList.size(l));
        is("gc", l.get(0).key); is(null, l.get(0).small); is(small, l.get(1).small); is("split_psp.apk", l.get(1).apk());
        is(null, PieceList.items(set("psp"), release, installed, root, false).get(0).small);
        is(null, PieceList.items(set("psp"), release, Collections.emptyMap(), root, true).get(0).small);
        try { PieceList.items(set("3ds"), release, installed, root, true); throw new AssertionError("a piece the release lacks"); } catch (Problem p) { is(Problem.Why.GONE, p.why); }

        try { PieceList.run(l, u -> true, WEB, new Phone(1 << 20), (n, all) -> { }, () -> false); throw new AssertionError("no space"); } catch (Problem p) { is(Problem.Why.NO_SPACE, p.why); }
        online = false;
        fails(Problem.Why.OFFLINE, l);
        online = true;
        long[] last = new long[2];
        Map<PieceList.Item, File> got = run(l, last);
        is(PieceList.size(l), last[0]); is(PieceList.size(l), last[1]);
        is(true, Arrays.equals(fresh, Files.readAllBytes(got.get(l.get(1)).toPath()))); is(true, Arrays.equals(gc, Files.readAllBytes(got.get(l.get(0)).toPath())));
        is(false, ASKED.contains(psp.url));
        is(true, PieceList.here(l)); is(PieceList.size(l), PieceList.have(l));
        int n = ASKED.size();
        run(l, new long[2]);
        is(n, ASKED.size());   // all here: nothing is asked again

        // a small update that does not work: said with the whole piece's size, and then the whole piece
        NET.put(small.url, new byte[patch.length]);
        for (PieceList.Item i : l) { ApkDownload.clear(i.dir); ApkDownload.clear(i.smallDir); }
        fails(Problem.Why.PATCH, l);
        l = PieceList.items(set("psp", "gc"), release, installed, root, false);
        is(true, Arrays.equals(fresh, Files.readAllBytes(run(l, new long[2]).get(l.get(1)).toPath())));
        // a piece that is not the one the release lists never stays
        for (PieceList.Item i : l) ApkDownload.clear(i.dir);
        NET.put(psp.url, new byte[fresh.length]);
        fails(Problem.Why.MISMATCH, l);
        is(false, l.get(1).here());
        System.out.println("ok");
    }
}
