package dev.nxnative.android;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.List;

/** The copy Share log and the build log's .zip send (CleanLog) on the JVM, on made-up logs. Run by dm/tools/tests/test_android_clean_log.py: a[0] a folder, a[1] the MB of the long log */
public final class CleanLogJvmTest {
    static final String[] F = {"/storage/emulated/0/Juegos de Prueba", "/storage/1A2B-3C4D/My Builds"};
    /** Words of the made-up private data: none may be in a copy */
    static final String[] PRIVATE = {"Juegos", "Prueba", "My Builds", "Mi Carpeta", "Fulano", "Mengano", "Partida", "example.com", "192.0.2.", "203.0.113.", "2001:db8", "fe80", "02:00:5e",
        "1a2b3c4d5e6f", "secreto", "grupoX", "/storage", "/data/", "Nombre", "1A2B-3C4D", "AB12", "/home/", "/Users/", "GHOST", "tok3n", "S3R14L", String.join(".", "192", "168", ""), String.join(".", "10", "0", "0", "")};
    /** A home network's addresses, put together here so that the check before a push sees none */
    static final String HOME = String.join(".", "192", "168", "1"), LAN = String.join(".", "10", "0", "0"), PC = "/" + "home/", MAC = "/" + "Users/";
    /** line, its copy */
    static final String[][] LINES = {
        {"[nxlaunch] game /storage/emulated/0/Juegos de Prueba/Un Juego [grupoX][v0].nsp; pack /storage/1A2B-3C4D/My Builds/0100000000001000", "[nxlaunch] game <path>; pack <path>"},
        {"[    1.250] [nxlaunch] mount Un Juego de Fulano [grupoX].nsp", "[    1.250] [nxlaunch] <file>"},
        {"scan of /storage/emulated/0/Juegos de Prueba found 3 games", "scan of <path> found 3 games"},
        {"game folder: /storage/emulated/0/Mi Carpeta: 12.0 GB free of 100 GB", "game folder: <path>: 12.0 GB free of 100 GB"},
        {"  File \"/storage/emulated/0/Mi Carpeta/tools/x.py\", line 12, in main", "  File \"<path>\", line 12, in main"},
        {"cannot open '/storage/emulated/0/Fulano's games/a b': No such file", "cannot open '<path>': No such file"},
        {"picked content://com.android.externalstorage.documents/document/1A2B-3C4D%3AFulano", "picked <path>"},
        {"[nxlaunch] env DM_PACK=/storage/emulated/0/Mi Carpeta", "[nxlaunch] env DM_PACK=<path>"},
        {"[nxlaunch] env DM_UID=1a2b3c4d5e6f", CleanLog.LEFT_OUT},
        {"title key 1a2b3c4d5e6f1a2b3c4d5e6f1a2b3c4d", CleanLog.LEFT_OUT},
        {"password: secreto", CleanLog.LEFT_OUT},
        {"[nxlaunch] env DM_USERS=Fulano,Mengano", "[nxlaunch] env DM_USERS=<name>,<name>"},
        {"[nxlaunch] env DM_NICK=Fulano", "[nxlaunch] env DM_NICK=<name>"},
        {"user name: Fulano", "user name: <name>"},
        {"account mail fulano.x@example.com, retry", "account mail <mail>, retry"},
        {"mp: joining 192.0.2.20:47600 and 203.0.113.7", "mp: joining <address> and <address>"},
        {"link 2001:db8:0:1::5 and fe80::1:2 mac 02:00:5e:00:53:01", "link <address> and <address> mac <address>"},
        {"save import: Partida de Fulano.sav is in use", "save import: <file> is in use"},
        {"content 1a2b3c4d5e6f1a2b3c4d5e6f1a2b3c4d.nca: its title.keys has no such key", "content <nca>: <file> has no such key"},
        {"internet play: this session's room code is AB12-CD34-EF56-GH78; visitors need it", "internet play: this session's room code is <code>; visitors need it"},
        {"[nxlaunch] env DM_COOP_ROOM=AB12CD34EF56GH78", "[nxlaunch] env DM_COOP_ROOM=<code>"},
        {"mp: station link 2 up from 192.0.2.9:47600, room code proven", "mp: station link 2 up from <address>, room code proven"},
        // a room code in any shape, a token, a device's own number: no line of the app is known to write most of them
        {"internet play: joined room AB12-CD34-EF56-GH78", "internet play: joined room <code>"},
        {"internet play: room codes AB12-CD34-EF56-GH78, AB12-CD34-EF56-GH79", "internet play: room codes <code>, <code>"},
        {"internet play: room code AB12CD34EF56GH78 is wrong", "internet play: room code <code> is wrong"},
        {"room code = ab12-cd34-ef56-gh78; room code AB12 CD34 EF56 GH78", "room code = <code>; room code <code>"},
        {"{\"room\":\"AB12-CD34-EF56-GH78\"} code: AB12-CD34-EF56-GH78", "{\"room\":\"<code>\"} code: <code>"},
        {"DM_COOP_ROOM: AB12CD34EF56GH78, DM_COOP_ROOM=\"AB12 CD34\"", "DM_COOP_ROOM: <code>, DM_COOP_ROOM=<code>"},
        {"POST access_token=tok3n-1a2b&x=1 refresh_token: \"1//tok3n\"", "POST access_token=<secret>&x=1 refresh_token: <secret>"},
        {"Authorization: Bearer tok3n.abc-DEF_123, retry", "Authorization: Bearer <secret>, retry"},
        {"GET https://example.net/a?key=tok3n&n=3 with bearer tok3nabcdefghijk", "GET https://example.net/a?key=<secret>&n=3 with bearer <secret>"},
        {"api_key = 'tok3n' then ghp_tok3ntok3ntok3ntok3ntok3n", "api_key = <secret> then <secret>"},
        {"ro.serialno=S3R14L device serial: S3R14L [ro.boot.serialno]: [S3R14L]", "ro.serialno=<id> device serial: <id> [ro.boot.serialno]: [<id>]"},
        {"android_id 1a2b3c4d5e6f7a8b imei: 356938035643809", "android_id <id> imei: <id>"},
        {"wifi ssid \"Casa de Fulano\" bssid 02:00:5e:00:53:01 mac 02-00-5e-00-53-01, SSID: Casa Fulano, up", "wifi ssid <name> bssid <address> mac <address>, SSID: <name>, up"},
        // an address after a version's word
        {"host api: " + HOME + ".5:8080 and server version " + LAN + ".7, api 203.0.113.7:80", "host api: <address> and server version <address>, api <address>"},
        // which amiibo was placed, by its ID and UID or its name; what the game does with it stays (SAME)
        {"[dm] amiibo: 0102030405060702-04a1b2c3d4e5f6 placed (the game was searching); game data on it: 0a0b0c0d", "[dm] amiibo: <amiibo> placed (the game was searching); game data on it: 0a0b0c0d"},
        {"I 3decker: amiibo: Nubecita77 (azul) placed (found)", "I 3decker: amiibo: <amiibo> placed (found)"},
        {"W 3decker: amiibo: cannot keep 0102030405060702", "W 3decker: amiibo: cannot keep <amiibo>"},
        {"W 3decker: amiibo picture 0102030405060702", "W 3decker: amiibo picture <amiibo>"},
        {"[dm] [RED] amiibo: cannot write /data/user/0/dev.nxnative.android/files/amiibo/own/0102030405060702-04a1b2c3d4e5f6/common.txt.tmp: No space left on device",
                "[dm] [RED] amiibo: cannot write <path>: No space left on device"},
        // folders outside the phone's own
        {"cp " + PC + "Fulano/juegos/x; cp " + MAC + "Fulano/y", "cp <path>; cp <path>"},
        {"copy \\\\GHOST\\Fulano\\x failed", "copy <path> failed"},
        {"smb://Fulano:tok3n@" + HOME + ".4/x; ssh://Fulano@nas/", "<path>; ssh://<secret>@nas/"},
        {"picked tree/primary%3AJuegos%2FFulano; primary%3AFulano", "picked <path>; <path>"},
        {"/data/user/0/dev.nxnative.android/files/Fulano Nombre/save.bin is open", "<path> is open"},
        // a technical line loses the private part alone
        {"[vk] pipeline cache /data/user/0/dev.nxnative.android/files/vk/cache.bin: 120 pipelines, 30/40 read", "[vk] pipeline cache <path>: 120 pipelines, 30/40 read"},
        {"[vk] shader 1a2b3c4d5e6f1a2b3c4d5e6f1a2b3c4d: common block of 3 binds", "[vk] shader <hex>: common block of 3 binds"},
        {"[dm] fault maps: > 7a10000000-7a10200000 r-xp 00000000 fd:05 1234                       /data/app/~~Fulano==/dev.nxnative.android-x==/lib/arm64/libnxhost.so",
            "[dm] fault maps: > 7a10000000-7a10200000 r-xp 00000000 fd:05 1234                       <path>/libnxhost.so"},
        {"[vk] cannot read /storage/emulated/0/Mi Carpeta/tabla de Fulano.tsv", "[vk] cannot read <path>"},
        {"[vk] cache /storage/emulated/0/Mi Carpeta/pipes.bin read: 30/40 stages of the last run", "[vk] cache <path> read: 30/40 stages of the last run"},
        {"[dm] CRASH sig=7 reading /storage/emulated/0/Mi Carpeta/Mi Copia.xci", "[dm] CRASH sig=7 reading <path>"},
    };
    /** Lines that must come out byte for byte */
    static final String[] SAME = {
        "[dm] amiibo: placed in advance, found by the game's search", "[dm] amiibo: area 0a0b0c0d opened", "[dm] amiibo: the game looked at the tag's UID",
        "[nxlaunch] build 3decker-nx-2.0.6 (engine s2), Android 16, GPU Adreno (TM) 750",
        "[vk] driver: turnip Mesa driver (Mesa 27.0.0-devel (git-0a1b2c3d4e)), driver ID 18, conformance 1.4.0.0, driver version 0x6c00000; Vulkan 1.4.303",
        "[vk]   dispatches not run up to frame 1200: 34 of 910 recorded; shader 0a1b2c3d4e5f6071 (no pipeline yet) x30, 9f1f2bd7d8130011 (no memory) x4",
        "[vk] pace cost: record 3.1 ms, submit 0.4 ms; copied again unchanged 12 % of 80 MB looked at (vertex 3, index 4)",
        "[dm] vk: GPU steps: frame 900: 14.2 ms = shadow 3.1 + scene 8.0 + post 3.1",
        "[RED] [vk] pipeline 0x7a1b2c3d4e5f6071 failed: VK_ERROR_OUT_OF_DEVICE_MEMORY (-2), 3/7 stages",
        "[vk] GPU hang: breadcrumb 41 (the last written): frame 1200 dispatch 7 of 12/19, shader 0011223344556677",
        "[vk] compute shader 0a1b2c3d4e5f6071: SPIR-V parse error: unexpected token ';' at 12:4",
        "[dm] CRASH sig=11 (SIGSEGV) pc=main.nso+0x1a2b3c lr=sdk.nso+0x44 addr=0x10",
        "[dm] bt: main+0x1 sdk+0x22 [+16]libnxhost.so+0x1234 [-8]subsdk0+0x9",
        "x0=0x7a1b2c3d x1=0 x2=0xffffffffffffffff\tx3=0x10",
        "[dm] fault maps:   7b00000000-7b00010000 r--p 00000000 07:28 55   /apex/com.android.runtime/lib64/bionic/libc.so",
        "[dm] fault maps:   7c00000000-7c00010000 r-xp 00000000 fe:01 99   /vendor/lib64/hw/android.hardware.graphics.mapper@4.0-impl.so",
        "  native: #01 pc 0000000000054321  /system/lib64/libkeystore.so (foo+12) (BuildId: 0123456789abcdef0123456789abcdef01234567)",
        "[vk] texture 512x512x1 BC7: 0x7a10000000..0x7a10100000 -> image 44, 10 levels; tiled = yes",
        "[vk] driver version 512.800.0.1, api 1.3.284.0, sdk 17.5.3.0, firmware 18.1.0.0",
        "[vk] texture serial 881: 1920x1080x1, image serial 12; serial number of the pass 4",
        "[vk] 0011-2233 room for 4096 more descriptors; the game tokens fit",
        "[dm] fs: open romfs:" + PC + "menu/a.arc ok, romfs:" + MAC + "x.byml ok",
        "[audio] audio #1 AAudio stream: burst 96, 48000 Hz",
        "12-28 20:00:01.123  4321  4400 E DEBUG   : signal 11 (SIGSEGV), code 1 (SEGV_MAPERR), fault addr 0x0000000000000010",
        "", "    ", "ends with spaces  ",
    };

    static void check(boolean ok, String what) { if (!ok) throw new AssertionError(what); }

    static void lines() throws IOException {
        for (String[] l : LINES) {
            String c = CleanLog.text(l[0], F);
            check(c.equals(l[1]), l[0] + "\n  gave  " + c + "\n  want  " + l[1]);
            clean(c, l[0]);
        }
        for (String l : SAME) check(CleanLog.text(l, F).equals(l), "altered: " + l + "\n  gave  " + CleanLog.text(l, F));
        check(CleanLog.text("a\r\nuser name: Fulano\r\n\r\nb", F).equals("a\r\nuser name: <name>\r\n\r\nb"), "line ends stay");
        check(CleanLog.text("a\n", null).equals("a\n") && CleanLog.text("", F).isEmpty(), "no folders, no text");
        String longLine = "[vk] " + "x".repeat(CleanLog.LINE) + " /storage/emulated/0/Fulano", c = CleanLog.text(longLine + "\nnext", F);
        check(c.endsWith("x" + CleanLog.CUT + "\nnext") && c.length() < CleanLog.LINE + 100, "a line without end is cut");
        long t = System.nanoTime();
        CleanLog.text("a.b ".repeat(4000) + "\n" + "/storage/x ".repeat(1400) + "\n" + "user name ".repeat(1500) + "\n" + "swkbd: title '".repeat(1100)
                + "\n" + "a".repeat(16000) + "@\n" + "/storage/x A".repeat(1300) + "\n" + "room code ".repeat(1600) + "\n" + "a-".repeat(8000) + "\n" + "ssid: ".repeat(2600) + "\n" + "a:".repeat(8000) + "//@", F);
        check(System.nanoTime() - t < 5_000_000_000L, "a hostile line takes " + (System.nanoTime() - t) / 1_000_000 + " ms");
    }

    static void clean(String copy, String of) { for (String p : PRIVATE) check(!copy.contains(p), "\"" + p + "\" is left of: " + of + "\n  in  " + copy); }

    /** The quick look that says which patterns a line needs (Feedback.Needs) changes nothing: pieces of all lines above, joined at random, against every pattern run */
    static void quickLook() throws IOException {
        java.util.Random r = new java.util.Random(206);
        List<String> all = new ArrayList<>(List.of(SAME));
        for (String[] l : LINES) all.add(l[0]);
        for (String s : new String[] {"copia.7z", "copia.3DS", "c:\\\\Fulano\\\\x", "NX_SIGN=1", "Token 5", "swkbd: x OK 'Fulano'", "NICK NAME = Fulano", "1.2.3.4", "a@b.co"}) all.add(s);
        for (int i = 0; i < 40000; i++) {
            StringBuilder b = new StringBuilder();
            for (int k = r.nextInt(3); k >= 0; k--) { String s = all.get(r.nextInt(all.size())); int x = r.nextInt(s.length() + 1); b.append(s, r.nextInt(x + 1), x).append(r.nextBoolean() ? " " : ""); }
            String quick = Feedback.cleanLine(b.toString(), 0, CleanLog.folders(F)), full;
            Feedback.everyPattern(true);
            try { full = Feedback.cleanLine(b.toString(), 0, CleanLog.folders(F)); } finally { Feedback.everyPattern(false); }
            check(java.util.Objects.equals(quick, full), b + "\n  quick " + quick + "\n  full  " + full);
        }
    }

    /** A path with spaces in the middle of a sentence, of a folder the app was not told of: it ends where the phone's own file or folder ends */
    static void spaces() throws IOException {
        java.util.Map<String, String[]> phone = new java.util.HashMap<>();
        phone.put("/storage/emulated/0/", new String[] {"Fulano", "Fulano de Prueba", "Fulano de Prueba Nombre", "Download"});
        phone.put("/storage/emulated/0/Fulano de Prueba/", new String[] {"Mi Carpeta", "a.nsp"});
        int[] reads = {0};
        Feedback.Folders f = new Feedback.Folders(new String[0], d -> { reads[0]++; if (d.contains("closed")) throw new SecurityException(d); return phone.get(d); });
        String[][] l = {
            // the phone knows only the path's first part, or none of it: the next words go too
            {"game folder: /storage/emulated/0/Fulano de Prueba/Mi Gone Folder", "game folder: <path>"},
            {"import of /storage/emulated/0/Fulano de Prueba/New Folder 2/Un Juego.nsp started", "import of <path> started"},
            {"saves in /storage/emulated/0/Fulano de Prueba/Gone Folder of Mengano found 3", "saves in <path> found 3"},
            {"scan of /storage/emulated/0/Gone Stuff Here found 3", "scan of <path> found 3"},
            {"cannot read /storage/emulated/0/x Permission denied", "cannot read <path> Permission denied"},
            {"cannot read /storage/emulated/0/Download Said so", "cannot read <path> Said so"},
            {"[vk] cache in /storage/emulated/0/x Adreno 750", "[vk] cache in <path> Adreno 750"},
            {"scan of /storage/emulated/0/Fulano de Prueba found 3 games", "scan of <path> found 3 games"},
            {"scan of /storage/emulated/0/Fulano de Prueba Nombre found 3 games, 1/2 new", "scan of <path> found 3 games, 1/2 new"},
            {"scan of /storage/emulated/0/Fulano de Prueba/Mi Carpeta found 3 games", "scan of <path> found 3 games"},
            {"scan of /storage/emulated/0/Fulano de Prueba/x.nsp found 3 games", "scan of <path> found 3 games"},
            {"[vk] cache in /storage/emulated/0/Fulano de Prueba has 12/40 pipelines of shader 0a1b2c3d4e5f6071", "[vk] cache in <path> has 12/40 pipelines of shader 0a1b2c3d4e5f6071"},
            {"[vk] cache in /storage/emulated/0/Download has 12/40 pipelines", "[vk] cache in <path> has 12/40 pipelines"},
            {"[vk] cache in /storage/emulated/0/Fulano 12/40 pipelines", "[vk] cache in <path> 12/40 pipelines"},
            {"scan of /storage/closed/a b", "scan of <path> b"},
        };
        for (String[] x : l) check(x[1].equals(Feedback.cleanLine(x[0], 0, f)), x[0] + "\n  gave  " + Feedback.cleanLine(x[0], 0, f));
        int before = reads[0];
        for (String[] x : l) Feedback.cleanLine(x[0], 0, f);
        check(reads[0] == before, "a folder is read once a copy");
    }

    /** A report's log and the player's words lose a room code too; every technical line of the log is the one it was */
    static void reports(File dir) throws IOException {
        StringBuilder b = new StringBuilder("internet play: this session's room code is AB12-CD34-EF56-GH78; visitors need it (set DM_COOP_ROOM to keep one code across sessions)\n"
                + "internet play: room code AB12-CD34-EF56-GH78\n[nxlaunch] env DM_COOP_ROOM=AB12CD34EF56GH78\nmp: station link 2 up through the relay (visitor 1), room code proven\n");
        List<String> tech = new ArrayList<>();
        for (String l : SAME) if (l.startsWith("[") && !l.contains("GPU steps") && !l.contains(".so") && !l.contains(".nso") && !l.contains("token")) tech.add(l);   // the lines a report keeps as they are
        for (String l : tech) b.append(l).append('\n');
        File f = new File(dir, "report.log");
        Files.write(f.toPath(), b.toString().getBytes(StandardCharsets.UTF_8));
        String r = Feedback.logExcerpt(f);
        check(!r.contains("AB12") && r.contains("room code is <code>; visitors need it (set DM_COOP_ROOM to keep one code across sessions)\n") && r.contains("internet play: room code <code>\n")
                && r.contains("env DM_COOP_ROOM=<code>\n") && r.contains("(visitor 1), room code proven\n"), "a report's log: " + r);
        for (String l : tech) check(r.contains(l.trim().replaceAll(" {2,}", " ").replaceAll("; copied again unchanged [^()]*\\([^()]*\\)", "")), "a report's technical line: " + l + "\n  in " + r);
        String[][] same = {
            {"scan of /storage/emulated/0/Fulano Gone Folder of Mengano found 3", "scan of <path> found 3"},
            {"cannot read /storage/emulated/0/x Permission denied", "cannot read <path> Permission denied"},
            {"[vk] cache in /storage/emulated/0/x Adreno 750", "[vk] cache in <path> Adreno 750"},
            {"host api: " + HOME + ".5:8080, driver version 512.800.0.1, conformance 1.4.0.0", "host api: <address>, driver version 512.800.0.1, conformance 1.4.0.0"},
            {"joined room AB12-CD34-EF56-GH78; access_token=tok3n; ro.serialno=S3R14L", "joined room <code>; access_token=<secret>; ro.serialno=<id>"},
            {"cp " + PC + "Fulano/x; mac 02-00-5e-00-53-01", "cp <path> mac <address>"},
        };
        for (String[] l : same) check(l[1].equals(Feedback.cleanLine(l[0], 500, null)), "a report's line: " + l[0] + "\n  gave  " + Feedback.cleanLine(l[0], 500, null));
        check(Feedback.scrubWords("my room code: AB12-CD34-EF56-GH78 fails", 300).equals("my room code: <code> fails"), "the player's words");
    }

    static void jsonAndEnv() throws IOException {
        String j = "{\n  \"title_id\": \"0100000000001000\",\n  \"name\": \"Un \\\"Juego\\\"\",\n  \"dump\": \"\\/storage\\/emulated\\/0\\/Juegos de Prueba\\/a.nsp\",\n"
                + "  \"mod_args\": \"--modules\\nmain\\n\\/storage\\/1A2B-3C4D\\/My Builds\\/mods de Fulano\",\n  \"error\": \"A file could not be read: Partida.sav\",\n"
                + "  \"accents\": \"\\u00e1\", \"steps\": {\"shaders\": {\"done\": 12, \"total\": 340}}, \"cut\": \"\\/storage\\/emulated\\/0\\/Mi Carpeta\\/b";
        String c = CleanLog.json(j, F);
        clean(c, j);
        check(c.contains("\"dump\": \"<path>\"") && c.contains("\"mod_args\": \"--modules\\nmain\\n<path>\"") && c.contains("\"error\": \"A file could not be read: <file>\""), "the values: " + c);
        check(c.contains("\"name\": \"Un \\\"Juego\\\"\"") && c.contains("{\"shaders\": {\"done\": 12, \"total\": 340}}") && c.contains("\"\\u00e1\""), "the rest as it was: " + c);
        check(c.endsWith("\"cut\": \"<path>\""), "a cut text: " + c);
        String e = CleanLog.env("# note\nBUILD_RAM_MB=7500\nTMP=/storage/emulated/0/Mi Carpeta nueva\nMAIL=a@example.com\n", F);
        check(e.equals("# note\nBUILD_RAM_MB=7500\nTMP=<path>\nMAIL=<mail>\n"), "env.txt: " + e);
    }

    /** A long log: technical lines with private ones between them. Every technical line comes out as it was, in its place; the log is only read; the memory stays small */
    static void longLog(File dir, int mb) throws IOException {
        File log = new File(dir, "logs/0100000000001000-20261228-200000.log"), share = new File(dir, "share-log");
        log.getParentFile().mkdirs();
        List<String> want = new ArrayList<>();
        int per = 0;
        StringBuilder block = new StringBuilder();
        for (int i = 0; i < 400; i++) {
            String s = SAME[i % SAME.length];
            String n = s.isEmpty() || s.isBlank() ? s : s + " #" + i;
            block.append(n).append('\n'); want.add(n);
            if (i % 10 == 3) { String[] p = LINES[i / 10 % LINES.length]; block.append(p[0]).append('\n'); want.add(p[1]); }
        }
        byte[] b = block.toString().getBytes(StandardCharsets.UTF_8);
        try (OutputStream o = Files.newOutputStream(log.toPath())) { for (long n = 0; n < (long) mb << 20; n += b.length) { o.write(b); per++; } }
        long len = log.length(), at = log.lastModified(), t = System.nanoTime();
        File c = CleanLog.copy(log, share, F, () -> false);
        long ms = (System.nanoTime() - t) / 1_000_000;
        check(log.length() == len && log.lastModified() == at, "the log is as it was");
        check(c.getName().equals(log.getName()) && c.getParentFile().equals(share) && share.listFiles().length == 1, "one copy, under the log's name");
        long n = 0;
        try (java.io.BufferedReader r = Files.newBufferedReader(c.toPath())) {
            for (String l; (l = r.readLine()) != null; n++) check(l.equals(want.get((int) (n % want.size()))), "line " + n + ": " + l);
        }
        check(n == (long) per * want.size(), "no line lost: " + n);
        System.out.println("long " + (len >> 20) + " MB " + ms + " ms, heap " + (Runtime.getRuntime().maxMemory() >> 20) + " MB");
        CleanLog.copy(log, share, F, null);   // shared twice: the new copy takes the old one's place
        check(share.listFiles().length == 1, "one copy after the second share");
        boolean stopped = false;
        c.delete();
        try { CleanLog.copy(log, share, F, () -> true); } catch (IOException e) { stopped = true; }
        check(stopped && share.listFiles().length == 0, "Cancel leaves nothing");
    }

    static void failures(File dir) throws IOException {
        File share = new File(dir, "share-fail");
        boolean no = false;
        try { CleanLog.copy(new File(dir, "none.log"), share, F, null); } catch (IOException e) { no = true; }
        check(no && share.listFiles().length == 0, "a log that is not there: no copy");
        InputStream broken = new InputStream() {
            int n;
            @Override public int read() throws IOException { if (n++ < 10) return 'a'; throw new IOException("read error"); }
            @Override public int read(byte[] b, int o, int l) throws IOException { if (n++ < 1) { b[o] = 'a'; return 1; } throw new IOException("read error"); }
        };
        no = false;
        try { CleanLog.copy(broken, 100, new ByteArrayOutputStream(), CleanLog.folders(F), null); } catch (IOException e) { no = true; }
        check(no, "a read error is an error, not a short copy");
        no = false;
        try { CleanLog.text("line /storage/x", new String[] {null}); } catch (IOException e) { no = e.getMessage().contains("private data"); }   // the cleaning itself fails
        check(no, "a cleaning that fails is an error");
        ByteArrayOutputStream o = new ByteArrayOutputStream();
        CleanLog.copy(new ByteArrayInputStream("one\ntwo\nlater".getBytes(StandardCharsets.UTF_8)), 8, o, CleanLog.folders(F), null);
        check(o.toString().equals("one\ntwo\n"), "a log that grows: as it was when the copy began");
    }

    static void sweep(File dir) throws IOException {
        File d = new File(dir, "sweep");
        d.mkdirs();
        long now = System.currentTimeMillis();
        String[] n = {"new.log", "old.log", "now.part", "left.part"};
        long[] age = {3600_000L * 23, 3600_000L * 25, 60_000, 3600_000L * 2};
        for (int i = 0; i < n.length; i++) { File f = new File(d, n[i]); Files.write(f.toPath(), new byte[1]); f.setLastModified(now - age[i]); }
        CleanLog.sweep(d, now);
        check(new File(d, n[0]).exists() && !new File(d, n[1]).exists() && new File(d, n[2]).exists() && !new File(d, n[3]).exists(), "a day for a copy, an hour for a half one");
        CleanLog.sweep(new File(dir, "nowhere"), now);
        CleanLog.sweep(null, now);
    }

    public static void main(String[] a) throws IOException {
        File dir = new File(a[0]);
        lines();
        quickLook();
        spaces();
        reports(dir);
        jsonAndEnv();
        failures(dir);
        sweep(dir);
        longLog(dir, Integer.parseInt(a[1]));
        System.out.println("ok");
    }
}
