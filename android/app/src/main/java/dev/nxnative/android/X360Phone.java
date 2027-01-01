package dev.nxnative.android;

import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * 3DECKER-NX: the phones that are shown Xbox 360 (X360). The emulator is made for a computer: the other Android project on the same source asks for a Snapdragon 8 Gen 2
 * or later and says it was not tried on a Mali; the console's 512 MB are kept beside the game's pictures and its translated code. So: an Adreno 740 or a later one of the
 * same row, 8 GB of memory (Android counts about 7), and Android 10. Nothing here was measured by us. Pure, for the JVM test (dm/tools/tests/test_android_x360.py)
 */
final class X360Phone {
    private X360Phone() {}

    static final int API = 29;
    static final long RAM = 7L << 30;
    static final int ADRENO = 740;
    /** The chips with one, for a phone whose driver does not say its GPU: 8 Gen 2, 8 Gen 3, 8 Elite, 8 Elite Gen 5, and the handhelds' QCS8550 and SG8275 */
    private static final Pattern CHIPS = Pattern.compile("SM8550|SM8650|SM8750|SM8850|QCS8550|SG8275");

    static boolean fits(int api, long ram, String gpu, String chip) {
        if (api < API || ram < RAM) return false;
        int n = adreno(gpu);
        return n > 0 ? n >= ADRENO && n < 1000 : chip != null && CHIPS.matcher(chip.toUpperCase(Locale.ROOT)).find();
    }

    /** "Adreno740v2" and "Adreno (TM) 740": 740; 0 for another GPU */
    static int adreno(String gpu) {
        Matcher m = Pattern.compile("(?i)adreno\\D*(\\d{3})(?!\\d)").matcher(gpu == null ? "" : gpu);
        return m.find() ? Integer.parseInt(m.group(1)) : 0;
    }

    /** "MemTotal:  11534336 kB" in bytes; 0 when it is not that */
    static long memory(String line) {
        Matcher m = Pattern.compile("^MemTotal:\\s*(\\d{1,12}) kB").matcher(line == null ? "" : line);
        return m.find() ? Long.parseLong(m.group(1)) << 10 : 0;
    }
}
