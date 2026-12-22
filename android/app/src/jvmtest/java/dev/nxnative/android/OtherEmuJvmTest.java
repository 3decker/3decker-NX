package dev.nxnative.android;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;

/** OtherEmu (Report from another emulator) on the JVM: each check printed as "name<TAB>value". Run by dm/tools/tests/test_other_emu_report.py. */
public final class OtherEmuJvmTest {
    public static void main(String[] args) throws Exception {
        Map<String, String> f = new LinkedHashMap<>();
        f.put("game", "Mario Kart World");
        f.put("emulator", "Cherry Native");
        f.put("game_version", "");
        f.put("driver", "/storage/emulated/0/Drivers/turnip.zip");
        String r = OtherEmu.report(OtherEmu.Result.NO_START, f);
        System.out.println("report\t" + r.replace("\n", "|"));
        System.out.println("title\t" + OtherEmu.title("Mario Kart World", "Cherry Native", "1.2.0", "Qualcomm Adreno (TM) 750"));
        System.out.println("body\t" + OtherEmu.sendBody("[Other emulator] x", "format: 1", "mira /storage/emulated/0/a.nsp", "l\"1", Arrays.asList("/9j/AA==", "/9j/BB==")));

        // a Word file: its paragraphs as lines, escapes read back
        ByteArrayOutputStream zip = new ByteArrayOutputStream();
        try (ZipOutputStream z = new ZipOutputStream(zip)) {
            z.putNextEntry(new ZipEntry("[Content_Types].xml")); z.write("<x/>".getBytes(StandardCharsets.UTF_8)); z.closeEntry();
            z.putNextEntry(new ZipEntry("word/document.xml"));
            z.write(("<?xml version=\"1.0\"?><w:document><w:body><w:p><w:r><w:t>[GPU] Mali-G720 &amp; driver</w:t></w:r></w:p>"
                    + "<w:p><w:r><w:t xml:space=\"preserve\">open /storage/emulated/0/Games/MKW.xci</w:t><w:tab/><w:t>fail &lt;3&gt;</w:t></w:r></w:p>"
                    + "<w:p><w:r><w:t>caf&#233;</w:t><w:br/><w:t>end</w:t></w:r></w:p></w:body></w:document>").getBytes(StandardCharsets.UTF_8));
            z.closeEntry();
        }
        String docx = OtherEmu.docxText(new ByteArrayInputStream(zip.toByteArray()));
        System.out.println("docx\t" + docx.replace("\n", "|").replace("\t", "~"));

        // a big log: its start and its end, the middle not read
        StringBuilder big = new StringBuilder();
        for (int i = 0; i < 200_000; i++) big.append("line ").append(i).append('\n');
        String ht = OtherEmu.readHeadTail(new ByteArrayInputStream(big.toString().getBytes(StandardCharsets.UTF_8)), 1000, 1000);
        System.out.println("headtail\t" + ht.startsWith("line 0\n") + " " + ht.contains("KB in the middle not read") + " " + ht.trim().endsWith("line 199999") + " " + (ht.length() < 2200));
        String small = OtherEmu.readHeadTail(new ByteArrayInputStream("\u00ef\u00bb\u00bfhi".getBytes(StandardCharsets.ISO_8859_1)), 1000, 1000);
        System.out.println("small\t" + small);

        // the logs as sent: cleaned, repeated lines as one, within the budget
        StringBuilder log = new StringBuilder("[Cherry] start\nload /storage/emulated/0/Switch/Mario Kart World [0100ABC][v0].nsp\nprod key = 0123456789abcdef0123456789abcdef0123\nmail me@example.com\n");
        for (int i = 0; i < 50_000; i++) log.append("[GPU] frame ").append(i).append(" ok\n");
        log.append("[Cherry] out of memory\n");
        String x = OtherEmu.logs(List.of(log.toString(), "same\nsame\nsame\nsame\n"), List.of("log", "docx"), 20_000);
        System.out.println("logs\t" + x.startsWith("===== Log 1 (log) =====") + " " + x.contains("===== Log 2 (docx) =====") + " " + x.contains("out of memory")
                + " " + !x.contains("/storage") + " " + !x.contains("0123456789abcdef0123") + " " + !x.contains("me@example.com") + " " + x.contains("lines not sent")
                + " " + (x.length() <= 20_000) + " " + x.contains("repeat"));
        System.out.println("kind\t" + OtherEmu.kind("a.JPG", null) + " " + OtherEmu.kind("x.docx", "application/octet-stream") + " " + OtherEmu.kind("eden.log", "application/octet-stream")
                + " " + OtherEmu.kind("x", "image/png") + " " + OtherEmu.logType("eden.LOG", "text") + " " + OtherEmu.logType("a.txt", "text") + " " + OtherEmu.logType("a", "text"));
        System.out.println("looks\t" + OtherEmu.looksText("abc") + " " + OtherEmu.looksText("a\u0000b"));
    }
}
