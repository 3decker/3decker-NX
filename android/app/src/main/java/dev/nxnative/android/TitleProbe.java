package dev.nxnative.android;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * 3DECKER-NX: a picked game file's title ID, read before anything is copied, built or decrypted, so Add game can say at once that a game belongs on the Switch
 * 2 side or has no profile here. In order: a .nup's, plain NSP's or dump's own ID (Pack.titleIdOf), the ticket an NSP or XCI carries (&lt;rights ID&gt;.tik:
 * its first 16 hex digits are the title ID; only the PFS0/HFS0 names are read, nothing is decrypted), then a 16-digit title ID in the file name
 * ("Game [0100...][v0].nsp"). An update's ID (0x800 set) is given as its game's. Null when none of them says.
 */
final class TitleProbe {
    private TitleProbe() {}

    private static final Pattern IN_NAME = Pattern.compile("(?<![0-9A-Fa-f])(0[14]00[0-9A-Fa-f]{12})(?![0-9A-Fa-f])");

    static String of(File f) {
        if (f == null) return null;
        try { String id = Pack.titleIdOf(f); if (id != null && id.length() == 16) return game(id); }
        catch (IOException | RuntimeException ignored) { /* encrypted or not a package: the ticket next */ }
        if (f.isFile() || Nup.picked(f)) {
            try (Nup.Source r = Nup.source(f)) {
                String id = ticket(r);
                if (id != null) return game(id);
            } catch (IOException | RuntimeException ignored) { /* no ticket to read */ }
        }
        Matcher m = IN_NAME.matcher(f.getName());
        return m.find() ? game(m.group(1)) : null;
    }

    /** A picked document's title ID (one without a path: Downloads, Recent): its ticket, else its display name's ID; null when neither says */
    static String of(android.content.Context c, android.net.Uri u) {
        String name = null;
        try (android.database.Cursor cur = c.getContentResolver().query(u, new String[] {android.provider.OpenableColumns.DISPLAY_NAME}, null, null, null)) {
            if (cur != null && cur.moveToFirst()) name = cur.getString(0);
        } catch (RuntimeException ignored) { /* no name */ }
        try {
            android.os.ParcelFileDescriptor pfd = c.getContentResolver().openFileDescriptor(u, "r");
            if (pfd != null) {
                java.io.FileInputStream in = new java.io.FileInputStream(pfd.getFileDescriptor());
                java.io.Closeable both = () -> { in.close(); pfd.close(); };
                try (Nup.Source r = new Nup.Source(in.getChannel(), pfd.getStatSize(), "", both)) {
                    String id = ticket(r);
                    if (id != null) return game(id);
                }
            }
        } catch (IOException | RuntimeException ignored) { /* not readable as an NSP or XCI */ }
        Matcher m = IN_NAME.matcher(name == null ? "" : name);
        return m.find() ? game(m.group(1)) : null;
    }

    /** A picked document's display name, or its last path segment */
    static String nameOf(android.content.Context c, android.net.Uri u) {
        try (android.database.Cursor cur = c.getContentResolver().query(u, new String[] {android.provider.OpenableColumns.DISPLAY_NAME}, null, null, null)) {
            if (cur != null && cur.moveToFirst() && cur.getString(0) != null) return cur.getString(0);
        } catch (RuntimeException ignored) { /* no name */ }
        return u.getLastPathSegment();
    }

    /** The first ticket's title ID among an NSP's PFS0 names or an XCI's secure partition names, null for none */
    private static String ticket(Nup.Source r) throws IOException {
        byte[] magic = rd(r, 0, 4);
        if (Nup.u32(magic, 0) == 0x30534650L) return ticketIn(r, 0, false);
        byte[] h = rd(r, 0x100, 0x40);
        if (Nup.u32(h, 0) != 0x44414548L) return null;   // HEAD: an XCI
        long root = Nup.u64(h, 0x30);
        String[] secure = new String[1];
        long[] at = new long[2];
        names(r, root, true, (n, off, size) -> { if (n.equals("secure")) { secure[0] = n; at[0] = off; at[1] = size; } });
        return secure[0] == null ? null : ticketIn(r, at[0], true);
    }

    private static String ticketIn(Nup.Source r, long base, boolean hfs) throws IOException {
        String[] out = new String[1];
        names(r, base, hfs, (n, off, size) -> {
            if (out[0] == null && n.toLowerCase(Locale.ROOT).endsWith(".tik") && n.length() >= 20 && n.substring(0, 16).matches("[0-9A-Fa-f]{16}")) out[0] = n.substring(0, 16);
        });
        return out[0];
    }

    private interface Entry { void at(String name, long off, long size); }

    /** Each entry of the PFS0 (or HFS0) at base: its name, and its data's place in the file */
    private static void names(Nup.Source r, long base, boolean hfs, Entry e) throws IOException {
        byte[] h = rd(r, base, 0x10);
        if (h[0] != (hfs ? 'H' : 'P') || h[1] != 'F' || h[2] != 'S' || h[3] != '0') throw new IOException("no " + (hfs ? "HFS0" : "PFS0") + " header");
        long n = Nup.u32(h, 4), ss = Nup.u32(h, 8);
        int stride = hfs ? 0x40 : 0x18;
        if (n > 4096 || ss > (1 << 20)) throw new IOException("header too large");
        byte[] t = rd(r, base + 0x10, stride * n + ss);
        long data = base + 0x10 + stride * n + ss;
        int names = (int) (stride * n);
        for (int i = 0; i < n; i++) {
            long off = Nup.u64(t, stride * i), size = Nup.u64(t, stride * i + 8);
            int no = (int) Nup.u32(t, stride * i + 16);
            if (no < 0 || no >= ss) continue;
            int end = names + no;
            while (end < t.length && t[end] != 0) end++;
            e.at(new String(t, names + no, end - names - no, StandardCharsets.UTF_8), data + off, size);
        }
    }

    private static byte[] rd(Nup.Source r, long off, long n) throws IOException {
        if (off < 0 || n < 0 || off > r.size || n > r.size - off || n > (1 << 22)) throw new IOException("a read outside the file");
        byte[] b = new byte[(int) n];
        r.read(off, b, 0, b.length);
        return b;
    }

    /** An update's title ID as its game's (0x800 cleared), upper case */
    static String game(String id) {
        try { return String.format(Locale.ROOT, "%016X", Long.parseUnsignedLong(id, 16) & ~0x800L); }
        catch (NumberFormatException e) { return id.toUpperCase(Locale.ROOT); }
    }
}
