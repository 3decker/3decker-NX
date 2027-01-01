package dev.peanuts.mods;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.util.Arrays;

/**
 * 3DECKER-NX: the small photos of the list of mods (ModFetch, ModListUi), from GameBanana's own picture host and nowhere else.
 * <ul>
 * <li>Only the 220 px versions, over https, without following a redirect; the request holds the picture's address and the app's name, no cookie and nothing of the player.</li>
 * <li>At most {@link #MAX_BYTES} each, and its size in pixels is read from its first bytes before anything decodes it ({@link #size}).</li>
 * <li>Kept in the app's cache, {@link #KEEP_BYTES} at most, the oldest go first.</li>
 * </ul>
 * One object for each time the list is open: it stops asking after {@link #MAX_FAILS} failures in a row, and for good once closed. No Android classes but org.json.
 */
public final class ModPhotos {
    static final String HOST = "https://images.gamebanana.com/";
    static final int MAX_BYTES = 256 << 10, MAX_SIDE = 1024, MAX_FAILS = 4;
    static final long KEEP_BYTES = 8L << 20;

    private final File dir;
    private int fails;
    private volatile boolean closed;

    public ModPhotos(File cacheDir) { dir = new File(cacheDir, "mod_photos"); }

    /** The small version of a mod's first picture; empty when it has none, or its address is not one of GameBanana's pictures */
    static String url(JSONObject media) {
        JSONArray l = media == null ? null : media.optJSONArray("_aImages");
        JSONObject o = l == null || l.length() == 0 ? null : l.optJSONObject(0);
        String u = o == null || o.optString("_sFile220").isEmpty() ? "" : o.optString("_sBaseUrl") + "/" + o.optString("_sFile220");
        return ours(u) ? u : "";
    }

    /** Whether an address is a picture of GameBanana's host: plain names only, so no other host, port, user or query can be in it */
    static boolean ours(String url) {
        return url.startsWith(HOST) && url.substring(HOST.length()).matches("([A-Za-z0-9_-]+/)*[A-Za-z0-9_-]+\\.(jpg|jpeg|png|webp)");
    }

    /** No more pictures are asked for */
    public void close() { closed = true; }

    /** The picture's bytes, checked; null: none (no connection, too large, not a picture). On a worker thread */
    public byte[] get(String url) {
        if (!ModFetch.GAMEBANANA || closed || !ours(url)) return null;
        File f = new File(dir, name(url));
        try {
            if (f.isFile() && f.length() <= MAX_BYTES) {
                byte[] b = Files.readAllBytes(f.toPath());
                if (fits(b)) { f.setLastModified(System.currentTimeMillis()); return b; }
                f.delete();
            }
            synchronized (this) { if (closed || fails >= MAX_FAILS) return null; }
            byte[] b = fetch(url);
            if (!fits(b)) return null;
            synchronized (this) { fails = 0; }
            keep(f, b);
            return b;
        } catch (IOException | RuntimeException e) {
            synchronized (this) { fails++; }
            return null;
        }
    }

    byte[] fetch(String url) throws IOException {
        HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
        c.setConnectTimeout(8000); c.setReadTimeout(10000);
        c.setInstanceFollowRedirects(false);
        c.setRequestProperty("User-Agent", "3decker-NX");
        try {
            if (c.getResponseCode() != 200) throw new IOException("HTTP " + c.getResponseCode());
            try (InputStream in = c.getInputStream()) { return read(in); }
        } finally { c.disconnect(); }
    }

    static byte[] read(InputStream in) throws IOException {
        ByteArrayOutputStream o = new ByteArrayOutputStream();
        byte[] b = new byte[8192];
        for (int n; (n = in.read(b)) > 0; ) { o.write(b, 0, n); if (o.size() > MAX_BYTES) throw new IOException("too large"); }
        return o.toByteArray();
    }

    private static boolean fits(byte[] b) {
        int[] s = size(b);
        return s != null && s[0] > 0 && s[1] > 0 && s[0] <= MAX_SIDE && s[1] <= MAX_SIDE;
    }

    private synchronized void keep(File f, byte[] b) {
        File t = new File(dir, f.getName() + ".new");
        try {
            dir.mkdirs();
            Files.write(t.toPath(), b);
            Files.move(t.toPath(), f.toPath(), StandardCopyOption.REPLACE_EXISTING);
        } catch (IOException e) { t.delete(); return; }   // no room: shown all the same
        File[] l = dir.listFiles();
        if (l == null) return;
        long[] age = new long[l.length];
        Integer[] order = new Integer[l.length];
        long all = 0;
        for (int i = 0; i < l.length; i++) { age[i] = l[i].lastModified(); order[i] = i; all += l[i].length(); }
        Arrays.sort(order, (x, y) -> Long.compare(age[x], age[y]));
        for (int i = 0; i < l.length && all > KEEP_BYTES; i++) { File old = l[order[i]]; if (old.equals(f)) continue; all -= old.length(); old.delete(); }
    }

    private static String name(String url) {
        try {
            StringBuilder s = new StringBuilder();
            for (byte x : java.security.MessageDigest.getInstance("SHA-256").digest(url.getBytes(StandardCharsets.UTF_8))) s.append(String.format("%02x", x & 0xff));
            return s.toString();
        } catch (java.security.NoSuchAlgorithmException e) { throw new IllegalStateException(e); }
    }

    private static int at(byte[] b, int i) { return b[i] & 0xff; }

    /** Width and height of a JPEG, PNG or WebP from its header; null when it is none of them */
    static int[] size(byte[] b) {
        if (b.length < 30) return null;
        if (at(b, 0) == 0x89 && b[1] == 'P' && b[2] == 'N' && b[3] == 'G' && b[12] == 'I' && b[13] == 'H' && b[14] == 'D' && b[15] == 'R')
            return new int[] {(at(b, 16) << 24) | at(b, 17) << 16 | at(b, 18) << 8 | at(b, 19), (at(b, 20) << 24) | at(b, 21) << 16 | at(b, 22) << 8 | at(b, 23)};
        if (b[0] == 'R' && b[1] == 'I' && b[2] == 'F' && b[3] == 'F' && b[8] == 'W' && b[9] == 'E' && b[10] == 'B' && b[11] == 'P' && b[12] == 'V' && b[13] == 'P' && b[14] == '8') {
            if (b[15] == ' ') return new int[] {(at(b, 26) | at(b, 27) << 8) & 0x3fff, (at(b, 28) | at(b, 29) << 8) & 0x3fff};
            if (b[15] == 'L') { int v = at(b, 21) | at(b, 22) << 8 | at(b, 23) << 16 | at(b, 24) << 24; return new int[] {(v & 0x3fff) + 1, (v >> 14 & 0x3fff) + 1}; }
            if (b[15] == 'X') return new int[] {(at(b, 24) | at(b, 25) << 8 | at(b, 26) << 16) + 1, (at(b, 27) | at(b, 28) << 8 | at(b, 29) << 16) + 1};
            return null;
        }
        if (at(b, 0) != 0xff || at(b, 1) != 0xd8) return null;
        for (int i = 2; i + 9 < b.length; ) {   // JPEG: its segments up to the frame's
            if (at(b, i) != 0xff) return null;
            int m = at(b, i + 1);
            if (m == 0xff) { i++; continue; }
            if (m >= 0xc0 && m <= 0xcf && m != 0xc4 && m != 0xc8 && m != 0xcc) return new int[] {at(b, i + 7) << 8 | at(b, i + 8), at(b, i + 5) << 8 | at(b, i + 6)};
            int len = at(b, i + 2) << 8 | at(b, i + 3);
            if (len < 2 || m == 0xda || m == 0xd9) return null;
            i += 2 + len;
        }
        return null;
    }
}
