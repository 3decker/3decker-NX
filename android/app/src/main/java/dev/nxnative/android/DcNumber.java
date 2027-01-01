package dev.nxnative.android;

import java.io.File;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * 3DECKER-NX: a Dreamcast game's own number ("MK-51000"), which its texture pack's folder is named with: in the header at the start of the disc's game track, for a .gdi or a
 * .cue and the tracks beside it. A .chd is packed and a .cdi keeps the track at no fixed place: null. Pure, for the JVM test (dm/tools/tests/test_android_texpacks.py)
 */
final class DcNumber {
    private DcNumber() {}

    private static final Pattern CUE = Pattern.compile("^\\s*FILE\\s+(?:\"([^\"]+)\"|(\\S+))", Pattern.CASE_INSENSITIVE | Pattern.MULTILINE);

    static String of(File f) {
        try {
            String n = f.getName().toLowerCase(Locale.ROOT);
            if (!n.endsWith(".gdi") && !n.endsWith(".cue") || f.length() > 1 << 20) return null;
            String text = new String(Files.readAllBytes(f.toPath()), StandardCharsets.UTF_8);
            List<String> tracks = n.endsWith(".gdi") ? DcDisc.gdiFiles(text) : new ArrayList<>();
            if (n.endsWith(".cue")) for (Matcher m = CUE.matcher(text); m.find(); ) tracks.add(m.group(1) != null ? m.group(1) : m.group(2));
            for (String t : tracks) { String id = header(new File(f.getParentFile(), t)); if (id != null) return id; }
        } catch (IOException | RuntimeException e) { /* not readable: no number */ }
        return null;
    }

    private static String header(File track) {
        byte[] b = new byte[16 + 0x50];
        try (RandomAccessFile r = new RandomAccessFile(track, "r")) { r.readFully(b); } catch (IOException e) { return null; }
        for (int at : new int[] {0, 16}) {   // a sector as its data alone, or whole with its 16 bytes of sync first
            if (!new String(b, at, 15, StandardCharsets.US_ASCII).equals("SEGA SEGAKATANA")) continue;
            String id = new String(b, at + 0x40, 10, StandardCharsets.US_ASCII).trim();
            return id.isEmpty() ? null : id;
        }
        return null;
    }
}
