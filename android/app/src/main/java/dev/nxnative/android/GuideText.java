package dev.nxnative.android;

import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;

/**
 * 3DECKER-NX: a text guide for the second screen (SecondGuide): its letters, and its pages. A guide of a megabyte in one text view stops the screen for seconds, so it is cut in
 * pages at the ends of lines. Plain Java, tested on the JVM (GuideTextJvmTest)
 */
final class GuideText {
    private GuideText() {}

    static final int LINES = 120, CHARS = 9000;   // a page: whichever comes first

    /** UTF-8, UTF-16 with its mark, else the old Windows letters most text guides were written in. Line ends become \n */
    static String decode(byte[] b) {
        String s;
        if (b.length >= 2 && (b[0] == (byte) 0xFF && b[1] == (byte) 0xFE || b[0] == (byte) 0xFE && b[1] == (byte) 0xFF)) s = new String(b, StandardCharsets.UTF_16);
        else try { s = StandardCharsets.UTF_8.newDecoder().decode(ByteBuffer.wrap(b)).toString(); }
        catch (CharacterCodingException e) { s = new String(b, Charset.forName("windows-1252")); }
        if (s.startsWith("\uFEFF")) s = s.substring(1);
        return s.replace("\r\n", "\n").replace('\r', '\n');
    }

    /** Never empty, and nothing is lost: the pages one after the other are the text again */
    static List<String> pages(String s) {
        List<String> out = new ArrayList<>();
        int from = 0, lines = 0, lineEnd = -1;   // lineEnd: where the last whole line of this page ends
        for (int i = 0; i < s.length(); i++) {
            if (s.charAt(i) == '\n') { lineEnd = i + 1; lines++; }
            if (lines < LINES && i + 1 - from < CHARS) continue;
            int to = lineEnd > from ? lineEnd : i + 1;   // one line longer than a page is cut where it is
            if (to < s.length() && Character.isLowSurrogate(s.charAt(to)) && Character.isHighSurrogate(s.charAt(to - 1))) to--;
            out.add(s.substring(from, to));
            from = to;
            lines = 0;
            i = to - 1;
        }
        if (from < s.length() || out.isEmpty()) out.add(s.substring(from));
        return out;
    }
}
