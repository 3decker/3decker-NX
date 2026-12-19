package dev.nxnative.android;

import java.io.File;
import java.io.IOException;
import java.util.List;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * 3DECKER-NX: a picked game file's title ID, read before anything is copied or decrypted, so the launcher can say at once that a game belongs on the other
 * console's side or is not in the tested list. In order: a .nup's or plain NSP's own ID (Pack.titleIdOf, its TOC), the ticket an NSP or XCI carries
 * (&lt;rights ID&gt;.tik: its first 16 hex digits are the title ID), then a 16-digit title ID in the file name ("Game [0100...][v0].nsp"). An update's ID
 * (0x800 set) is given as its game's. Null when none of them says.
 */
final class TitleProbe {
    private TitleProbe() {}

    private static final Pattern IN_NAME = Pattern.compile("(?<![0-9A-Fa-f])(0[14]00[0-9A-Fa-f]{12})(?![0-9A-Fa-f])");

    static String of(File f) {
        if (f == null) return null;
        try { String id = Pack.titleIdOf(f); if (id != null && id.length() == 16) return game(id); }
        catch (IOException | RuntimeException ignored) { /* encrypted or not a package: the ticket next */ }
        if (!f.isDirectory()) {
            try (Nup.Source r = Nup.source(f)) {
                for (Nsp.Ent e : entries(r)) {
                    String n = e.name;
                    if (n != null && n.toLowerCase(Locale.ROOT).endsWith(".tik") && n.length() >= 20 && n.substring(0, 16).matches("[0-9A-Fa-f]{16}"))
                        return game(n.substring(0, 16));
                }
            } catch (IOException | RuntimeException ignored) { /* no ticket to read */ }
        }
        Matcher m = IN_NAME.matcher(f.getName());
        return m.find() ? game(m.group(1)) : null;
    }

    /** The entries of an NSP (its PFS0) or of an XCI's secure partition: names only, nothing decrypted */
    private static List<Nsp.Ent> entries(Nup.Source r) throws IOException {
        byte[] magic = Nsp.rd(r, 0, 4, "header");
        if (Nup.u32(magic, 0) == 0x30534650L) return Nsp.pfs(r, 0, r.size, "NSP");
        byte[] h = Nsp.rd(r, 0x100, 0x40, "XCI header");
        if (Nup.u32(h, 0) != 0x44414548L) throw new IOException("not an NSP or XCI");
        long root = Nup.u64(h, 0x30), headerSize = Nup.u64(h, 0x38);
        for (Nsp.Ent e : Nsp.fs0(r, root, r.size - root, headerSize, "XCI root", true))
            if (e.name.equals("secure")) return Nsp.fs0(r, e.off, e.size, e.size, "XCI secure partition", true);
        throw new IOException("no secure partition");
    }

    /** An update's title ID as its game's (0x800 cleared), upper case */
    static String game(String id) {
        try { return String.format(Locale.ROOT, "%016X", Long.parseUnsignedLong(id, 16) & ~0x800L); }
        catch (NumberFormatException e) { return id.toUpperCase(Locale.ROOT); }
    }

    /** A Switch 1 title that is not part of a Switch 2 Edition this APK runs (whose Switch 1 program is added here, beside its Edition) */
    static boolean switch1Only(String id) {
        return id != null && id.startsWith("01") && Profile.otherPrograms(id).isEmpty();
    }

    /** A Switch 2 title this APK has no curated profile of: the generic host may still try it */
    static boolean untested(String id) {
        return id != null && id.startsWith("04") && Profile.curated(id) == null;
    }
}
