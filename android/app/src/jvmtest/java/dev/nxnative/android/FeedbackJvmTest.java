package dev.nxnative.android;

import java.util.LinkedHashMap;
import java.util.Map;

/**
 * Feedback on the JVM: each argument is scrubbed and printed on its own line ("scrub <text>"); then a sample report, its link's length and the report read back.
 * Run by dm/tools/tests/test_android_feedback.py.
 */
public final class FeedbackJvmTest {
    public static void main(String[] a) {
        for (String s : a) System.out.println("scrub\t" + Feedback.scrub(s, 300));
        Map<String, String> f = new LinkedHashMap<>();
        f.put("game", "Game (0100000000000001)");
        f.put("gpu", "Adreno 750");
        f.put("empty", "");
        f.put("settings", "Resolution: 1x; Upscaler: SGSR 1");
        String r = Feedback.report(Feedback.Kind.PERFORMANCE, 4, f);
        System.out.println("parsed\t" + Feedback.parse(r));
        System.out.println("title\t" + Feedback.title(Feedback.Kind.PERFORMANCE, "Game", "Adreno 750", null, 4));
        Map<String, String> v4 = new LinkedHashMap<>();
        v4.put("game_version", "1.0.26.0"); v4.put("driver", "peer 203.0.113.7");
        System.out.println("version\t" + Feedback.report(Feedback.Kind.PERFORMANCE, 0, v4).replace('\n', '|'));
        StringBuilder big = new StringBuilder();
        for (int i = 0; i < 400; i++) big.append("k").append(i).append(": ").append("x".repeat(40)).append('\n');
        String u = Feedback.url(Feedback.Kind.CRASH, "t", big.toString().trim());
        System.out.println("long\t" + (u.length() <= Feedback.MAX_URL) + " " + u.startsWith(Feedback.NEW_ISSUE + "?template=1_crash.yml&title=t&report=k0%3A"));
        System.out.println("send\t" + Feedback.sendBody(Feedback.Kind.WORKS, "[Works] \"Q\"", "format: 1\nk: v", "line\tone\\ /storage/emulated/0/x.nsp"));
        // the player's words (report #128): a file name goes as one word, the clause around it stays
        System.out.println("words\t" + Feedback.scrubWords("Probé otra copia, el archivo FIFA 23 [01001C8016B4E000][v0].nsp solamente, no deja /storage/emulated/0/a b.xci y yo@example.com", 300));
        System.out.println("ram\t" + Feedback.ramGb(7_600_000_000L) + " " + Feedback.ramGb(11L << 30));
        try {   // a run log: its excerpt keeps the head and the end, drops ids, keys and file names
            java.io.File log = java.io.File.createTempFile("game", ".log");
            StringBuilder l = new StringBuilder("[nxlaunch] build 3decker-nx-1.4.3\n[nxlaunch] env DM_UID=1e977b330892972fff384f29d15db2d8\n"
                    + "[nxlaunch] env DM_ROMFS=nsp:/storage/emulated/0/Download/Some Game [0100ABC][v0].nsp\n[nxlaunch] env DM_ROMFS_OVERLAY=/storage/emulated/0/SWITCH/MY GAMES/mods/Sponge Bob/romfs\n[nxlaunch] device x; game /storage/emulated/0/SWITCH/MY GAMES/01/Some Game.nup; pack /storage/emulated/0/SWITCH/MY GAMES/01/pack\nprod key = 0123456789abcdef0123456789abcdef0123\n");
            for (int i = 0; i < 5000; i++) l.append("[dm] frame ").append(i).append(" ok\n");
            l.append("[dm] CRASH sig=7 reading /storage/emulated/0/Games/My Dump.xci\n");
            java.nio.file.Files.write(log.toPath(), l.toString().getBytes(java.nio.charset.StandardCharsets.UTF_8));
            String x = Feedback.logExcerpt(log);
            log.delete();
            System.out.println("logx\t" + x.startsWith("[nxlaunch] build 3decker-nx-1.4.3") + " " + x.contains("CRASH sig=7") + " " + x.contains("lines not sent")
                    + " " + !x.contains("DM_UID") + " " + !x.contains("DM_ROMFS=") + " " + !x.contains("0123456789abcdef0123") + " " + !x.contains("My Dump") + " " + !x.contains("/storage")
                    + " " + (x.length() <= Feedback.LOG_MAX) + " " + !x.contains("frame 100 ok")
                    + " " + (!x.contains("MY GAMES") && !x.contains("Sponge") && x.contains("env DM_ROMFS_OVERLAY=<path>\n") && x.contains("game <path>; pack <path>\n")));
            // a crash followed by a long thread dump: the lines that ran before it and the [RED] lines before it come with its header
            StringBuilder d = new StringBuilder("[nxlaunch] build 3decker-nx-1.5.5\n");
            for (int i = 0; i < 3000; i++) d.append("[dm] frame ").append(i).append(" ok\n");
            d.append("[dm] [RED] vk: early red line\n");
            for (int i = 0; i < 3000; i++) d.append("[dm] step ").append(i).append(" ok\n");
            d.append("[dm] [RED] vk: late red line\n[dm] last line before\n[dm] CRASH sig=11 addr=0x10\n[dm] bt: main+0x1\n");
            for (int i = 0; i < 2000; i++) d.append("[dm] thread 0x").append(Integer.toHexString(0x1000 + i)).append(" '").append("w".repeat(60)).append("' waits\n");
            java.nio.file.Files.write(log.toPath(), d.toString().getBytes(java.nio.charset.StandardCharsets.UTF_8));
            String y = Feedback.logExcerpt(log);
            log.delete();
            int at = y.indexOf("CRASH sig=11");
            System.out.println("logpre\t" + (at >= 0) + " " + y.contains("[dm] bt: main+0x1") + " " + (y.indexOf("last line before") > at) + " " + y.contains("late red line")
                    + " " + y.contains("early red line") + " " + y.contains("step 2999 ok") + " " + !y.contains("step 2900 ok") + " " + (y.length() <= Feedback.LOG_MAX));
            // the lines said once as the game starts its sound (reports #969 to #1075 lost them): between the head and the tail, once, and not when the tail has them
            StringBuilder q = new StringBuilder("[nxlaunch] build 3decker-nx-1.8.3\n");
            for (int i = 0; i < 100; i++) q.append("[dm] boot ").append(i).append('\n');
            q.append("[dm] audio #0 OpenAudioOut DeviceOut channels 6 real output (call site main+0x10)\n[dm] audio #0 AAudio stream: 48000 Hz, 2 channels, burst 192 frames, buffer 768 frames\n");
            q.append("[dm] [vk] compute crash memory: compute shader b940aa86d8939c47 crashed this driver in an earlier run: made without optimization\n");
            q.append("[dm] [RED] vk: GPU page fault (Mali): address 0x60639b8000, read, translation fault (nothing mapped there), level 1, source 0x300 (status 0x30002c1), 1 time (1 faults in all): no placed segment's buffer (9 segments)\n");
            // a 32-bit game short of memory (reports 2132, 2649: the refusals fell in the lines not sent)
            q.append("[dm] a32: Luigi's Mansion 2 HD's pools: transient 3 x 114 MB instead of 3 x 114 MB, textures 386 MB instead of 450 MB (the heap region is 1550 MB)\n[dm] a32: GPU memory pool ModelMemoryPool: 128 MB\n");
            q.append("[dm] [RED] StandardAllocator 0x5984000 refused 0x301000 (alignment 0x1000): the game gets null; refusals so far 3; heap free 0.4 MiB, largest block 0.3 MiB; asked from main+0x10\n");
            for (int i = 0; i < 3000; i++) q.append("[dm] frame ").append(i).append(" ok\n");
            q.append("[dm] audio #0: the stream asks for more at once than was ready\n");
            java.nio.file.Files.write(log.toPath(), q.toString().getBytes(java.nio.charset.StandardCharsets.UTF_8));
            String on = Feedback.logExcerpt(log);
            log.delete();
            System.out.println("logonce\t" + on.contains("AAudio stream: 48000 Hz, 2 channels, burst 192") + " " + on.contains("OpenAudioOut") + " " + on.contains("compute shader b940aa86d8939c47 crashed") + " " + on.contains("GPU page fault (Mali): address 0x60639b8000, read") + " " + (on.contains("the heap region is 1550 MB") && on.contains("ModelMemoryPool: 128 MB") && on.contains("refused 0x301000")) + " " + (on.split("the stream asks for more", -1).length == 2)
                    + " " + (on.indexOf("lines not sent") < on.indexOf("burst 192") && on.indexOf("burst 192") < on.indexOf("frame 2999")) + " " + (on.length() <= Feedback.LOG_MAX));
            // 3DECKER-NX: whether the start had mods or cheats goes with every report, once, wherever it is in the log; on or off and a number, nothing else
            {
            StringBuilder env = new StringBuilder("[nxlaunch] build 3decker-nx-2.1.6\n"); for (int i = 0; i < 90; i++) env.append("[nxlaunch] env DM_X").append(i).append("=1\n");
            StringBuilder play = new StringBuilder(); for (int i = 0; i < 3000; i++) play.append("[dm] frame ").append(i).append(" ok\n");
            StringBuilder st = new StringBuilder("logstart\t");
            String[] want = {Feedback.startLine(true, 3), Feedback.startLine(false, 0), Feedback.startLine(true, 0), Feedback.startLine(false, 1)};
            for (String w : want) for (String body : new String[] {env + w + "\n" + play, env + w + "\n[dm] CRASH sig=11 addr=0\n", w + "\n" + play, env + w + "\n" + play + "[dm] CRASH sig=11 addr=0\n"}) {
                java.nio.file.Files.write(log.toPath(), body.getBytes(java.nio.charset.StandardCharsets.UTF_8));
                String got = Feedback.logExcerpt(log); st.append(("\n" + got + "\n").split(java.util.regex.Pattern.quote("\n" + w + "\n"), -1).length == 2 ? "1" : "0");
            }
            log.delete();
            System.out.println(st + " " + String.join(" | ", want));
            }
            // 3DECKER-NX: the engine's line with the driver that really ran: one, the newest, without the folder of the picked driver; not twice when the tail or the head has it
            String dl = "[dm] [vk] driver: turnip Mesa driver (Mesa 27.0.0-devel (git-01638af585)), driver ID 18, conformance 1.4.0.0, driver version 0x6863063; custom (DM_VK_DRIVER)\n";
            StringBuilder dv = new StringBuilder("[nxlaunch] build 3decker-nx-2.0.5\n");
            for (int i = 0; i < 100; i++) dv.append("[dm] boot ").append(i).append('\n');
            dv.append("[dm] [vk] custom GPU driver: /data/user/0/dev.nxnative.android/files/gpu_drivers/Turnip_v27/vulkan.so (hooks in /data/app/x), pipeline cache vk_pipelines-1.bin\n");
            dv.append("[dm] [vk] driver: Qualcomm Technologies Inc. Adreno Vulkan Driver (Driver Build: 061cb3b5d1), driver ID 8; system\n");
            for (int i = 0; i < 40; i++) dv.append("[dm] audio #").append(i).append(" AAudio stream: 48000 Hz, burst ").append(i).append('\n');   // more than LOG_ONCE: the driver's line still goes
            dv.append(dl);
            for (int i = 0; i < 3000; i++) dv.append("[dm] frame ").append(i).append(" ok\n");
            java.nio.file.Files.write(log.toPath(), dv.toString().getBytes(java.nio.charset.StandardCharsets.UTF_8));
            String dx = Feedback.logExcerpt(log);
            java.nio.file.Files.write(log.toPath(), (dv + dl).getBytes(java.nio.charset.StandardCharsets.UTF_8));
            String dt = Feedback.logExcerpt(log);
            java.nio.file.Files.write(log.toPath(), ("[nxlaunch] build 3decker-nx-2.0.5\n" + dl + dv.substring(dv.indexOf("\n") + 1).replace(dl, "").replaceAll("\\[dm\\] \\[vk\\] driver: Q.*\n", "")).getBytes(java.nio.charset.StandardCharsets.UTF_8));
            String dh = Feedback.logExcerpt(log);
            log.delete();
            System.out.println("logdriver\t" + dx.contains("driver: turnip Mesa driver (Mesa 27.0.0-devel (git-01638af585)), driver ID 18") + " " + (dx.split("\\[vk\\] driver: ", -1).length == 2) + " " + !dx.contains("Turnip_v27")
                    + " " + (dx.split("AAudio stream", -1).length - 1 == Feedback.LOG_ONCE) + " " + (dt.split("\\[vk\\] driver: ", -1).length == 2) + " " + (dh.split("\\[vk\\] driver: ", -1).length == 2));
            // Mark this moment: a mark far from both ends is still sent, and counted
            StringBuilder marksLog = new StringBuilder("[nxlaunch] build 3decker-nx-1.9.2\n");
            for (int i = 0; i < 100; i++) marksLog.append("[dm] boot ").append(i).append('\n');
            marksLog.append("[nxlaunch] ").append(Feedback.markLine(1, "14:02:31", 12, 28.4f, 71, 39.2f)).append('\n');
            for (int i = 0; i < 3000; i++) marksLog.append("[dm] frame ").append(i).append(" ok\n");
            marksLog.append("[nxlaunch] ").append(Feedback.markLine(2, "14:09:00", 19, Float.NaN, Integer.MIN_VALUE, Float.NaN)).append('\n');
            java.nio.file.Files.write(log.toPath(), marksLog.toString().getBytes(java.nio.charset.StandardCharsets.UTF_8));
            String ks = Feedback.logExcerpt(log);
            int count = Feedback.marks(log);
            log.delete();
            System.out.println("logmarks\t" + (count == 2) + " " + ks.contains("mark 1 at 14:02:31, 12 min into the game: 28 fps, SoC 71 C, battery 39 C")
                    + " " + ks.contains("mark 2 at 14:09:00, 19 min into the game: no new frames") + " " + (ks.split("mark 2 at", -1).length == 2) + " " + (Feedback.marks(null) == 0));
            // a GPU hang's list of submissions (reports #1126, #1130): its newest lines only, so what ran before it stays
            StringBuilder g = new StringBuilder("[nxlaunch] build 3decker-nx-1.8.3\n");
            for (int i = 0; i < 100; i++) g.append("[dm] boot ").append(i).append('\n');
            for (int i = 0; i < 700; i++) g.append("[dm] frame ").append(i).append(" ok\n");
            g.append("[dm] [RED] vk: GPU hang\n");
            for (int i = 0; i < 500; i++) g.append("[dm] [vk] qtrace -").append(5000 - i).append(".00 ms: submission ").append(i).append(": handed to the queue\n");
            g.append("[dm] after the list\n");
            java.nio.file.Files.write(log.toPath(), g.toString().getBytes(java.nio.charset.StandardCharsets.UTF_8));
            String gh = Feedback.logExcerpt(log);
            log.delete();
            System.out.println("logtrace\t" + (gh.split("qtrace", -1).length - 1 == Feedback.LOG_QTRACE) + " " + gh.contains("submission 499:") + " " + !gh.contains("submission 439:")
                    + " " + gh.contains("[RED] vk: GPU hang") + " " + gh.contains("frame 200 ok") + " " + gh.contains("after the list") + " " + (gh.length() <= Feedback.LOG_MAX));
            // 3DECKER-NX: a hang's lines on what the GPU was doing: at most LOG_NEW with the count of the others, the most useful kept (a Switch 2 hang as vk_android writes it)
            StringBuilder hl = new StringBuilder("[nxlaunch] build 3decker-nx-2.0.5\n"); String H = "[dm] [RED] vk: GPU hang: ";
            for (int i = 0; i < 100; i++) hl.append("[dm] boot ").append(i).append('\n');
            hl.append(H).append("no progress; fence 9 not reached in 6.0 s\n").append(H).append("submission 9 (frame 7, queue serial 1): 30 draws\n").append(H).append("breadcrumbs (DM_VK_CRUMBS=2): the GPU wrote up to 50 of 90 recorded\n");
            for (int i = 46; i < 75; i++) hl.append(H).append("breadcrumb ").append(i).append(i == 50 ? " (the last written)" : i < 50 ? " (written)" : " (not reached)").append(": before a dispatch of 00\n");
            hl.append(H).append("what was recorded from submission 9 on, oldest first\n");
            for (int i = 0; i < 40; i++) { hl.append(H).append("submission 9 part 1: compute 000000000000000").append(i % 10).append(" groups ").append(i).append(",1,1, 2 buffers\n"); if (i > 36) hl.append(H).append("  that one is breadcrumb ").append(i + 11).append('\n'); }
            hl.append(H).append("40 dispatches and groups of draws from submission 9 on, 40 shown (DM_VK_HANG_DISP)\n").append(H).append("the host exits\n");
            java.nio.file.Files.write(log.toPath(), hl.toString().getBytes(java.nio.charset.StandardCharsets.UTF_8)); String hx = Feedback.logExcerpt(log); log.delete();
            int more = 0; for (String hq : hx.split("\n")) if (hq.matches(".*(GPU hang: +(breadcrumb|what was|submission 9 part|that one|40 disp)|more technical lines).*")) more++;
            System.out.println("loghang\t" + more + " " + hx.contains("(the last written)") + " " + hx.contains("groups 37,1,1") + " " + hx.contains("that one is breadcrumb 50") + " " + hx.contains("submission 9 (frame 7") + " " + hx.contains("the host exits")
                    + " " + hx.contains("(63 more technical lines are") + " " + Feedback.newLeftOut(java.util.Arrays.asList(hl.toString().split("\n")).subList(0, 110), Feedback.LOG_NEW).isEmpty());
            // 3DECKER-NX: every kind of new line at once, from the start of the log to its end, with the driver's: LOG_NEW together; the [RED] ones and the hang's go before the chatter
            StringBuilder every = new StringBuilder("[nxlaunch] build 3decker-nx-2.0.5\n[dm] the save /x is in use (a backup or restore): waiting up to 60 s for it\n[dm] the save was free after 900 ms\n");
            for (int i = 0; i < 100; i++) every.append("[dm] boot ").append(i).append('\n');
            every.append("[dm] [vk] driver: turnip Mesa driver (Mesa 27.0.0), driver ID 18\n");
            for (int i = 0; i < 8; i++) every.append("[dm] [vk] a storage buffer at 0x7").append(i).append("00 (4096 bytes): 100 are in one piece of memory: read through a copy\n[dm] [vk] 0x7").append(i).append("00+0x1000 (a draw) lies across parts of its memory pool when it is used: they are asked to be joined (ask 1)\n")
                    .append("[dm] [vk] copy over a new texture: serial ").append(i).append(" 64x64 layers 1 format 0x25: its old content (1.0 MiB) not uploaded\n[dm] [vk] texture pool slots: 1").append(i).append(" written again because their image went\n")
                    .append("[dm] [vk] compute shader 000000000000000").append(i).append(": listed for a limit, but it has no loops (DM_VK_LOOP_GUARD)\n");
            every.append("[dm] [vk] shader parts cache: its stamp renewed (1 of 2)\n[dm] fs rename to a read-only mount: x\n[dm] [RED] nvnTextureBuilderSetStorage: no memory pool given (x)\n[dm] [RED] save commit: 1 of 2 saves committed together were written, a was not\n");
            for (int i = 0; i < 20; i++) every.append(H).append("recorded before: frame ").append(i).append(" part 1: 3 draws\n");
            every.append(H).append("that address is in a pool given back\n").append(H).append("the host exits\n");
            java.nio.file.Files.write(log.toPath(), every.toString().getBytes(java.nio.charset.StandardCharsets.UTF_8)); String gotAll = Feedback.logExcerpt(log); log.delete();
            int now = 0; for (String nq : gotAll.split("\n")) if (!nq.matches(".*(build 3decker|boot \\d+|the host exits|sound, shaders|lines not sent|the end of the log).*") && !nq.trim().isEmpty()) { now++; }
            System.out.println("lognew\t" + now + " " + gotAll.contains("no memory pool given") + " " + gotAll.contains("save commit: 1 of 2") + " " + gotAll.contains("that address is") + " " + gotAll.contains("driver: turnip") + " " + !gotAll.contains("copy over a new") + " " + gotAll.contains("more technical lines are in the phone's log")
                    + " " + gotAll.contains("boot 0\n") + " " + gotAll.contains("boot 99\n") + " " + gotAll.contains("the host exits"));
            // 3DECKER-NX: each kind of new line taken out of logKinds stays on the phone, and only that kind; the lines every version sent stay
            String[][] kinds = {{"hang", "GPU hang: that address is"}, {"driver", "driver: turnip"}, {"save", "save commit: 1 of 2"}, {"memory", "no memory pool given"}, {"other", "its stamp renewed"}};
            StringBuilder few = new StringBuilder("[nxlaunch] build 3decker-nx-2.0.5\n[dm] [vk] shader parts cache: its stamp renewed (1 of 2)\n");
            for (int i = 0; i < 100; i++) few.append("[dm] boot ").append(i).append('\n');
            few.append("[dm] [vk] driver: turnip Mesa driver (Mesa 27.0.0), driver ID 18\n[dm] [RED] nvnTextureBuilderSetStorage: no memory pool given (x)\n[dm] [RED] save commit: 1 of 2 saves committed together were written, a was not\n")
                    .append(H).append("no progress; fence 9 not reached in 6.0 s\n").append(H).append("that address is in a pool given back\n").append(H).append("the host exits\n");
            java.nio.file.Files.write(log.toPath(), few.toString().getBytes(java.nio.charset.StandardCharsets.UTF_8));
            String allKinds = Feedback.logKinds; StringBuilder sw = new StringBuilder("logkinds\t");
            for (int off = -1; off <= kinds.length; off++) {   // none out, one out, all out
                StringBuilder in = new StringBuilder(); for (int k = 0; k < kinds.length; k++) if (k != off && off < kinds.length) in.append(kinds[k][0]).append(' ');
                Feedback.logKinds = in.toString();
                String got = Feedback.logExcerpt(log); boolean ok = got.contains("no progress; fence 9") && got.contains("the host exits") && got.contains("boot 99");
                for (int k = 0; k < kinds.length; k++) ok &= got.contains(kinds[k][1]) == (k != off && off < kinds.length);
                sw.append(ok).append(off < kinds.length ? " " : "");
            }
            Feedback.logKinds = allKinds; log.delete(); System.out.println(sw);
            // 3DECKER-NX: the pace cost line's new numbers (Mali) stay on the phone, and only they; with their word in logKinds they go
            String pc = "[dm] [vk] pace cost up to frame 300, a frame: recording 9.0 ms = other records 2.0 (copies 1.0; the rest, state and what the draws took over their mean, 1.0)", us = "; copied again unchanged 41 % of 512 MB looked at (large read-only 300 MB 60 %, small 100 MB 10 %, shader buffers 100 MB 5 %, textures 12 MB 0 %)", rest = "; all queue submits 12.0 a frame";
            java.nio.file.Files.write(log.toPath(), (pc + us + rest + "\n").getBytes(java.nio.charset.StandardCharsets.UTF_8));
            boolean kept = Feedback.logExcerpt(log).contains(pc + rest); Feedback.logKinds = allKinds + " copies"; boolean sent = Feedback.logExcerpt(log).contains(pc + us + rest);
            Feedback.logKinds = allKinds; log.delete(); System.out.println("logcopies\t" + kept + " " + sent);
            // 3DECKER-NX: the steps the GPU was at (vka_crumb_gpu.c): none leaves the phone, at the log's start, its end or before a crash, unless logKinds has "steps"; the hang's own lines go
            String gs = "[dm] [vk] GPU steps: on (DM_VK_BREADCRUMB=3): the GPU notes each draw\n", gr = "[dm] [RED] vk: GPU steps: NOT DONE, the first (the likeliest): step 4, draw indexed, 600 x 2, pipeline ce45db909f0eb71c vs 00000000000000a2\n";
            StringBuilder gsb = new StringBuilder("[nxlaunch] build 3decker-nx-2.0.6\n").append(gs); for (int i = 0; i < 900; i++) gsb.append("[dm] frame ").append(i).append(" ok\n");
            gsb.append(H).append("a submission returned -4 (the device is lost); fence 9 not reached in 0.0 s\n").append(gr).append(gr).append(H).append("the host exits\n[dm] CRASH sig=11\n");
            java.nio.file.Files.write(log.toPath(), gsb.toString().getBytes(java.nio.charset.StandardCharsets.UTF_8));
            String gOff = Feedback.logExcerpt(log); Feedback.logKinds = allKinds + " steps"; String gOn = Feedback.logExcerpt(log); Feedback.logKinds = allKinds; log.delete();
            System.out.println("logsteps\t" + !allKinds.contains("steps") + " " + !gOff.contains("GPU steps") + " " + (gOff.contains("the device is lost") && gOff.contains("the host exits")) + " " + gOn.contains("NOT DONE"));
            // 3DECKER-NX: what the GPU was doing at a crash (vka_crashgpu.h) and the second line of a shader the library lacks (nvn_keylook.h): on the phone only, each with its own word; the lines beside them go as before
            String cg = "[dm] GPU at crash: timeline done 41, queued 45, reserved 46; 4 handed over and not done; no GPU hang declared\n", ms = "[dm] [vk] missing shader 51a93245e2fa265f: pixel, control 2176 bytes at main+0x10, code 640 bytes at 0x7000 (in no module); key made at SetShaders, its bytes now give the same key\n",
                    old = "[dm] [RED] vk: shader 51a93245e2fa265f (program stage 0) is not in the shader library\n";
            StringBuilder cgb = new StringBuilder("[nxlaunch] build 3decker-nx-2.0.6\n").append(old).append(ms); for (int i = 0; i < 900; i++) cgb.append("[dm] frame ").append(i).append(" ok\n");
            cgb.append(old).append(ms).append("[dm] CRASH sig=6 addr=0x1\n[dm] bt: main+0x1\n").append(cg).append("[dm] stack scan sp=0x1: main+0x2\n[dm] thread 0x1\n"); for (int i = 0; i < 700; i++) cgb.append("[dm] waits ").append(i).append('\n'); cgb.append(cg).append(ms);
            java.nio.file.Files.write(log.toPath(), cgb.toString().getBytes(java.nio.charset.StandardCharsets.UTF_8));
            String cOff = Feedback.logExcerpt(log); Feedback.logKinds = allKinds + " steps"; String cGpu = Feedback.logExcerpt(log); Feedback.logKinds = allKinds + " shaders"; String cSh = Feedback.logExcerpt(log); Feedback.logKinds = allKinds; log.delete();
            System.out.println("logcrash\t" + !allKinds.contains("shaders") + " " + !cOff.contains("GPU at crash") + " " + !cOff.contains("missing shader") + " " + (cOff.contains("is not in the shader library") && cOff.contains("stack scan"))
                    + " " + (cGpu.contains("GPU at crash") && !cGpu.contains("missing shader")) + " " + (cSh.contains("missing shader") && !cSh.contains("GPU at crash")));
            // 3DECKER-NX: the mode and owner of a save file the phone would not open (hle_fs.c open_own_again): on the phone only, with the Switch 2 engine's lines allowed too; the failed open goes as before
            String prmO = "[dm] fs: a file the game keeps could not be opened (errno 13, mode 444, this app's, its folder takes new files): still refused\n[dm] fs: a file the game keeps cannot be opened (errno 13) nor looked at (errno 2)\n", prmF = "[dm] fs open x failed errno=13\n";
            StringBuilder prmB = new StringBuilder("[nxlaunch] build 3decker-nx-2.1.5\n").append(prmO).append(prmF); for (int i = 0; i < 900; i++) prmB.append("[dm] frame ").append(i).append(" ok\n");
            prmB.append(prmO).append(prmF).append("[dm] CRASH sig=6\n").append(prmO);
            java.nio.file.Files.write(log.toPath(), prmB.toString().getBytes(java.nio.charset.StandardCharsets.UTF_8));
            Feedback.logKinds = allKinds + " engine2"; String prmOff = Feedback.logExcerpt(log); Feedback.logKinds = allKinds + " perms"; String prmOn = Feedback.logExcerpt(log); Feedback.logKinds = allKinds; log.delete();
            System.out.println("logperms\t" + !allKinds.contains("perms") + " " + !prmOff.contains("a file the game keeps") + " " + prmOff.contains("failed errno=13") + " " + prmOn.contains("mode 444"));
            // 3DECKER-NX: the dispatches not run (vka_dispmiss.h) stay on the phone, at the log's start, its end and before a crash; the census of those that ran and the [RED] lines beside it go as before
            String dn = "[dm] [vk] dispatches not run up to frame 1800: 2.0 a frame of 23.0 recorded; 04297aa0af6238f5 from main+0x1d4ea48 2.0 a frame: not in the shader library\n", dr = "[dm] [vk] dispatches up to frame 1800: 21.0 a frame; most: x\n",
                    de = "[dm] [RED] vk: shader 04297aa0af6238f5 (program stage 0) is not in the shader library\n";
            StringBuilder dsb = new StringBuilder("[nxlaunch] build 3decker-nx-2.0.6\n").append(dr).append(dn); for (int i = 0; i < 900; i++) dsb.append("[dm] frame ").append(i).append(" ok\n");
            dsb.append(de).append(dr).append(dn).append("[dm] CRASH sig=11\n").append(dn);
            java.nio.file.Files.write(log.toPath(), dsb.toString().getBytes(java.nio.charset.StandardCharsets.UTF_8));
            String nOff = Feedback.logExcerpt(log); Feedback.logKinds = allKinds + " dispatches"; String nOn = Feedback.logExcerpt(log); Feedback.logKinds = allKinds; log.delete();
            System.out.println("logdispatches\t" + !allKinds.contains("dispatches") + " " + !nOff.contains("not run up to") + " " + (nOff.split("dispatches up to frame", -1).length >= 3 && nOff.contains("is not in the shader library")) + " " + nOn.contains("not run up to"));
            // 3DECKER-NX: the passes opened again on the same targets (vka_draw.c vka_rp_bar_stats) stay on the phone, at the log's start, its end and before a crash; the replay's other counts go as before
            String pr = "[dm] [vk] a pass reopened on the same targets with nothing recorded between, per frame: 3.0 (ended by a draw after a game barrier: writing memory 1.0)\n[dm] [vk] render passes split for a mesh draw, per frame, by what stopped the look-ahead before it: barrier 3.0, dispatch 1.0; look-aheads that prepared no draw: none\n", po = "[dm] [vk] replay per frame: 3.0 passes; game barriers inside a draw pass per frame: 2.0\n";
            StringBuilder psb = new StringBuilder("[nxlaunch] build 3decker-nx-2.0.6\n").append(po).append(pr); for (int i = 0; i < 900; i++) psb.append("[dm] frame ").append(i).append(" ok\n");
            psb.append(po).append(pr).append("[dm] CRASH sig=11\n").append(pr);
            java.nio.file.Files.write(log.toPath(), psb.toString().getBytes(java.nio.charset.StandardCharsets.UTF_8));
            String pOff = Feedback.logExcerpt(log); Feedback.logKinds = allKinds + " passes"; String pOn = Feedback.logExcerpt(log); Feedback.logKinds = allKinds; log.delete();
            System.out.println("logpasses\t" + !allKinds.contains("passes") + " " + (!pOff.contains("a pass reopened") && !pOff.contains("barrier 3.0")) + " " + (pOff.split("replay per frame", -1).length >= 3) + " " + (pOn.contains("a pass reopened") && pOn.contains("render passes split")));
            // 3DECKER-NX: the draws a game's render conditions left out (nvn_rcstat.h) and a texture over a longer one's start (vka_tex.c level_child) stay on the phone, at the log's start, its end and before a crash
            String rl = "[dm] [vk] render conditions per frame: 4.0 asked, 2.0 said no: 2.0 draws left out, 2.0 of them on counters no report wrote, read from memory (DM_RENDER_COND=0 draws everything)\n"
                    + "[dm] [vk] texture serial 12 512x512 format 0x42 (1 levels) begins where serial 9 does (10 levels, the GPU's content): an image of its own, not shared (DM_VK_MIP_PREFIX=1 shares it)\n"
                    + "[dm] [vk] pool slots at once: 12 written as their image was made (DM_VK_POOL_FB_NOW=2); 3 null reads with an image there\n[dm] [vk] pool read of a null slot: seen at frame 9, texture ID 7 serial 5 39x22x1 format 0x35 flags 0xc: a GPU-drawn image was there\n";
            String fl = "[dm] last reads of game files, the newest first: good.bfres +0x40 0x1000, pakchunk0-Switch.pak +0x41a2b000 0x10000\n"; rl += fl;   // and the files read last before a crash (fs_reads.h): the kind reads
            StringBuilder rsb = new StringBuilder("[nxlaunch] build 3decker-nx-2.0.6\n").append(po).append(rl); for (int i = 0; i < 900; i++) rsb.append("[dm] frame ").append(i).append(" ok\n");
            rsb.append(po).append(rl).append("[dm] CRASH sig=11\n").append(rl);
            java.nio.file.Files.write(log.toPath(), rsb.toString().getBytes(java.nio.charset.StandardCharsets.UTF_8));
            String rOff = Feedback.logExcerpt(log); Feedback.logKinds = allKinds + " parts"; String rOn = Feedback.logExcerpt(log); Feedback.logKinds = allKinds + " reads"; String fOn = Feedback.logExcerpt(log); Feedback.logKinds = allKinds; log.delete();
            System.out.println("logparts\t" + !allKinds.contains("parts") + " " + !rOff.contains("render conditions per") + " " + (!rOff.contains("begins where serial") && !rOff.contains("pool slots at once") && !rOff.contains("of a null slot")) + " " + (rOff.split("replay per frame", -1).length >= 3) + " " + (rOn.contains("render conditions per") && rOn.contains("begins where serial") && rOn.contains("pool slots at once") && rOn.contains("of a null slot")) + " " + !allKinds.contains("reads") + " " + (!rOff.contains("last reads of") && !rOn.contains("last reads of")) + " " + fOn.contains("last reads of"));
            // 3DECKER-NX: what the threads wait for once no picture comes (hle_thread.c stopped_main) and a write that faulted for ever (nvn_dirty.c): on the phone only; the line on the same stop that went before still goes
            String wl = "[dm] stopped picture: 21 s: 0x1001 'main thread' in no guest wait, runs at main+0x10 (from main+0x20), main+0x10, main+0x10; stack: main+0x30\n[dm] write that never ended: page 0x7000 was read-only with no range holding it so; made writable (1 so far)\n[dm] stopped picture: 0x1001 guest stack: [8]main+0x30 | x19=0\n",
                    wn = "[dm] no new picture for 23 s: 0x1001 'main thread' svc 14, in no guest wait, last svc 0x34 from sdk+0x1; stack:\n";
            StringBuilder spb = new StringBuilder("[nxlaunch] build 3decker-nx-2.0.6\n").append(wn).append(wl); for (int i = 0; i < 900; i++) spb.append("[dm] frame ").append(i).append(" ok\n");
            java.nio.file.Files.write(log.toPath(), spb.append(wn).append(wl).toString().getBytes(java.nio.charset.StandardCharsets.UTF_8));
            String wOff = Feedback.logExcerpt(log); Feedback.logKinds = allKinds + " waits"; String wOn = Feedback.logExcerpt(log); Feedback.logKinds = allKinds; log.delete();
            System.out.println("logwaits\t" + !allKinds.contains("waits") + " " + !wOff.contains("stopped picture") + " " + !wOff.contains("never ended") + " " + wOff.contains("no new picture for 23 s") + " " + (wOn.contains("stopped picture") && wOn.contains("never ended")));
            // 3DECKER-NX: the names of the controller calls the host does not take over (hid_service.h): on the phone only; the line there always was for them still goes
            String hidl = "[dm] sf: hid \u2192 host session 0xd0001 (a call hle_hid.c does not take over)\n[dm] hid service: command 103 (ActivateNpad) is not served: refused\n[dm] sf: hid object 1 command 103 (8 data words in): result 0x1ba0a\n",
                    hr = "[dm] [RED] sf: the game connects to service hid itself, which the host does not serve\n";
            StringBuilder hsb = new StringBuilder("[nxlaunch] build 3decker-nx-2.0.6\n").append(hidl); for (int i = 0; i < 900; i++) hsb.append("[dm] frame ").append(i).append(" ok\n");
            java.nio.file.Files.write(log.toPath(), hsb.append(hidl).append(hr).append("[dm] CRASH sig=11\n").toString().getBytes(java.nio.charset.StandardCharsets.UTF_8));
            String hOff = Feedback.logExcerpt(log); Feedback.logKinds = allKinds + " hid"; String hOn = Feedback.logExcerpt(log); Feedback.logKinds = allKinds; log.delete();
            System.out.println("loghid\t" + !allKinds.contains("hid") + " " + !hOff.contains("hid service: ") + " " + !hOff.contains("sf: hid ") + " " + hOff.contains("connects to service hid itself") + " " + hOn.contains("(ActivateNpad)"));
            // 3DECKER-NX: how often a controller's sticks report and what they cost (stick_rate.h): on the phone only; the other lines on controllers go
            String stl = "[dm] input: sticks: 250 events a second while they moved (2500), the longest space 9.0 ms; the screen's thread used 40 us of CPU for each, 1.0 % of its time\n[dm] input: sticks (DM_PAD_BATCH): 120 events a second\n", sto = "[dm] input: player 1 is a controller\n";
            StringBuilder stb = new StringBuilder("[nxlaunch] build 3decker-nx-2.1.5\n").append(stl); for (int i = 0; i < 900; i++) stb.append("[dm] frame ").append(i).append(" ok\n");
            java.nio.file.Files.write(log.toPath(), stb.append(stl).append(sto).append("[dm] CRASH sig=11\n").toString().getBytes(java.nio.charset.StandardCharsets.UTF_8));
            String tOff = Feedback.logExcerpt(log); Feedback.logKinds = allKinds + " sticks"; String tOn = Feedback.logExcerpt(log); Feedback.logKinds = allKinds; log.delete();
            System.out.println("logsticks\t" + !allKinds.contains("sticks") + " " + !tOff.contains("input: sticks") + " " + tOff.contains("player 1 is a controller") + " " + tOn.contains("input: sticks: 250"));
            // 3DECKER-NX: what Prepare counted or did not compare: on the phone only, in a game's log and in the log of the step that stopped
            String bdl = "shaders refused in Prepare: 12 of 30000; compute 3 of 400\nnote: subsdk0 build 0123456789abcdef was not compared: the profile names no build of it\n[RED] a.bfsha: a CompiledBytecode resource without a VNVN or 2NVN record; left out\n2027-01-01 16:38:58.456 capture start: 1 of the list missing, 25 programs saved, the last start cut: the game is started\n";
            java.io.File bdir = new java.io.File(java.nio.file.Files.createTempDirectory("build-kind").toFile(), "logs"), bds = new java.io.File(bdir, "shaders.log"); bdir.mkdirs();
            java.nio.file.Files.write(bds.toPath(), (bdl + "error: no space left\n").getBytes(java.nio.charset.StandardCharsets.UTF_8));
            java.nio.file.Files.write(log.toPath(), ("[nxlaunch] build 3decker-nx-2.1.5\n[nxlaunch] " + bdl + "[dm] the host exits\n").getBytes(java.nio.charset.StandardCharsets.UTF_8));
            String bOff = Feedback.logExcerpt(bds) + Feedback.logExcerpt(log); Feedback.logKinds = allKinds + " build"; String bOn = Feedback.logExcerpt(bds), bOn2 = Feedback.logExcerpt(log); Feedback.logKinds = allKinds;
            log.delete(); bds.delete(); bdir.delete(); bdir.getParentFile().delete();
            System.out.println("logbuild\t" + !allKinds.contains("build") + " " + !java.util.regex.Pattern.compile("refused in|not compared|CompiledBytecode|capture start: ").matcher(bOff).find() + " " + (bOff.contains("no space left") && bOff.contains("the host exits"))
                    + " " + bOn.contains("refused in Prepare: 12 of 30000") + " " + bOn2.contains("refused in Prepare: 12 of 30000"));
            // 3DECKER-NX: which copies a game makes and which OpenGL shader is refused: on the phone unless logKinds has "image"; with it, from the middle of the log too, all inside LOG_NEW
            StringBuilder pic = new StringBuilder("[nxlaunch] build 3decker-nx-2.0.5\n");
            for (int i = 0; i < 100; i++) pic.append("[dm] boot ").append(i).append('\n');
            pic.append("[dm] [vk] driver: turnip Mesa driver (Mesa 27.0.0), driver ID 18\n");
            for (int i = 1; i <= 32; i++) pic.append("[dm] [vk] guest copy kind ").append(i).append(": vkCmdCopyImage outside a render pass: format ").append(i).append(" tiled\n");
            pic.append("[dm] [RED] [gl] beside NVN: vertex shader 5 does not compile in the system's OpenGL ES: 0:1: 'x'\n[dm] [RED] [gl] shader 9 does not compile in the system's OpenGL ES: old\n");
            for (int i = 0; i < 900; i++) pic.append("[dm] frame ").append(i).append(" ok\n");
            String tailRed = "[dm] [RED] nvnTextureBuilderSetStorage: no memory pool given (x)\n[dm] [RED] [gl] shader 10 does not compile in the system's OpenGL ES: old\n";
            java.nio.file.Files.write(log.toPath(), (pic + tailRed).getBytes(java.nio.charset.StandardCharsets.UTF_8));
            StringBuilder im = new StringBuilder("logimage\t"); String offX = Feedback.logExcerpt(log);
            im.append(!Feedback.logKinds.contains("image")).append(' ').append(!offX.contains("guest copy kind") && !offX.contains("beside NVN")).append(' ').append(offX.contains("shader 10 does not compile")).append(' ').append(offX.contains("driver: turnip"));
            Feedback.logKinds = allKinds + " image"; String onX = Feedback.logExcerpt(log); int cp = onX.split("guest copy kind ", -1).length - 1;
            im.append(' ').append(onX.contains("beside NVN: vertex shader 5")).append(' ').append(cp == Feedback.LOG_NEW - 3 && onX.contains("guest copy kind 1:")).append(' ').append(onX.contains("no memory pool given")).append(' ').append(onX.contains("driver: turnip"));
            StringBuilder nearEnd = new StringBuilder("[nxlaunch] build 3decker-nx-2.0.5\n"); for (int i = 0; i < 100; i++) nearEnd.append("[dm] boot ").append(i).append('\n');
            nearEnd.append(pic.substring(pic.indexOf("[dm] [vk] guest copy kind 1:"), pic.indexOf("[dm] frame 0 ")));
            java.nio.file.Files.write(log.toPath(), nearEnd.toString().getBytes(java.nio.charset.StandardCharsets.UTF_8)); String endX = Feedback.logExcerpt(log);
            im.append(' ').append(endX.split("guest copy kind |beside NVN|more technical lines", -1).length - 1 == Feedback.LOG_NEW && endX.contains("beside NVN"));   // in the tail: the same 13
            java.nio.file.Files.write(log.toPath(), (pic + "[dm] CRASH signal 11\n[dm] pc 0x1\n").getBytes(java.nio.charset.StandardCharsets.UTF_8)); String crX = Feedback.logExcerpt(log);
            im.append(' ').append(crX.split("beside NVN", -1).length == 2 && crX.split("guest copy kind |beside NVN|driver: turnip", -1).length - 1 == Feedback.LOG_NEW);   // a crash later: not again among the [RED] lines before it
            Feedback.logKinds = allKinds; log.delete(); System.out.println(im);
            // spam (report #65): a block of six lines repeated hundreds of times, with logcat time/pid prefixes, between the useful lines
            StringBuilder m = new StringBuilder("[nxlaunch] build 3decker-nx-1.5.5\n");
            for (int i = 0; i < 100; i++) m.append("[dm] boot ").append(i).append('\n');
            m.append("[dm] useful one\n");
            for (int k = 0; k < 2; k++) {
                for (int i = 0; i < 400; i++) for (int j = 2; j < 8; j++)
                    m.append(String.format("12-20 10:%02d:%02d.%03d  4321  %d I nx: [dm] hid: the game disconnects npad 0x%d (player %d) /storage/emulated/0/x.nsp%n", i / 60, i % 60, j * 7, 4400 + j, j, j + 1));
                m.append(k == 0 ? "[dm] useful two\n" : "[dm] [RED] vk: useful red\n");
            }
            for (int i = 0; i < 50; i++) m.append("[dm] same line\n");
            m.append("[dm] useful three\n");
            java.nio.file.Files.write(log.toPath(), m.toString().getBytes(java.nio.charset.StandardCharsets.UTF_8));
            String z = Feedback.logExcerpt(log);
            log.delete();
            int npad = z.split("disconnects npad", -1).length - 1;
            System.out.println("logspam\t" + z.contains("useful one") + " " + z.contains("useful two") + " " + z.contains("useful red") + " " + z.contains("useful three")
                    + " " + z.contains("[dm] boot 99") + " " + (npad == 12) + " " + z.contains("[… the 6 lines above repeat 399 more times]")
                    + " " + z.contains("[… the line above repeats 49 more times]") + " " + !z.contains("/storage") + " " + (z.length() <= Feedback.LOG_MAX)
                    + " " + (z.indexOf("useful one") < z.indexOf("useful two") && z.indexOf("useful two") < z.indexOf("useful red") && z.indexOf("useful red") < z.indexOf("useful three")));
            // report #217: a build log whose run failed at a step carries the end of that step's log (logs/rewrite.log), its traceback in full, without folders
            java.io.File root = java.nio.file.Files.createTempDirectory("buildlog").toFile();
            java.io.File work = new java.io.File(root, "My Games/0100BF500207C000-work/ondevice"), logs = new java.io.File(work, "logs"), bl = new java.io.File(root, "build-logs");
            logs.mkdirs(); bl.mkdirs();
            String run = "2026-12-21 20:09:34.056 [start] build of Bloodstained (0100BF500207C000), 3decker-nx-1.6.0, engine native\n"
                    + "2026-12-21 20:09:54.198 prepare: job " + new java.io.File(work, "job.json").getPath() + " (new), pack " + root.getPath() + "/My Games/pack\n"
                    + "2026-12-21 20:17:27.771 prepare: the job failed at rewrite: Converting the game's code stopped on a bug in the app's tools (AssertionError)\n"
                    + "2026-12-21 20:17:27.824 [end] failed (tool_stopped): Converting the game's code stopped (after 7 min 53 s)\n";
            java.io.File summary = new java.io.File(bl, "0100BF500207C000.log");
            java.nio.file.Files.write(summary.toPath(), ("2026-12-20 10:00:00.000 [start] older run\n2026-12-20 10:00:01.000 prepare: job /nowhere/job.json (new), pack x\n" + run).getBytes(java.nio.charset.StandardCharsets.UTF_8));
            StringBuilder rw = new StringBuilder("rewrite: start\n");
            for (int i = 0; i < 300; i++) rw.append("  main: block ").append(i).append(" ok\n");
            rw.append("Traceback (most recent call last):\n  File \"/data/user/0/dev.x/files/kit/dm/tools/patch_nso.py\", line 812, in <module>\n    main()\n"
                    + "  File \"/data/user/0/dev.x/files/kit/dm/tools/patch_nso.py\", line 640, in main\n    assert got == want, (hex(got), hex(want))\nAssertionError: ('0x1f00', '0x1f04')\n");
            for (int i = 0; i < 60; i++) rw.append("  cleanup ").append(i).append('\n');
            rw.append("Error: patch_nso.py exit code 1 on main /storage/emulated/0/My Games/Bloodstained.nsp\n");
            java.nio.file.Files.write(new java.io.File(logs, "rewrite.log").toPath(), rw.toString().getBytes(java.nio.charset.StandardCharsets.UTF_8));
            String b = Feedback.logExcerpt(summary), st = Feedback.stepLog(summary, Feedback.STEP_MAX);
            System.out.println("steplog\t" + (st != null && b.endsWith(st)) + " " + b.contains("the end of logs/rewrite.log") + " " + b.contains("Traceback (most recent call last):")
                    + " " + b.contains("File \"patch_nso.py\", line 640, in main") + " " + b.contains("AssertionError: ('0x1f00', '0x1f04')") + " " + b.contains("cleanup 59")
                    + " " + !b.contains("block 10 ok") + " " + !b.contains("/data/") + " " + !b.contains("/storage") + " " + !b.replace(root.getPath() + "/My Games", "").contains("My Games") + " " + !b.contains("Bloodstained.nsp")
                    + " " + b.startsWith("2026-12-20 10:00:00.000 [start] older run") + " " + (b.length() <= Feedback.LOG_MAX)
                    + " " + (Feedback.logExcerpt(summary, 16_000).length() <= 16_000 && Feedback.logExcerpt(summary, 16_000).contains("AssertionError: ('0x1f00'")));
            java.io.File gameLog = new java.io.File(bl, "0100BF500207C000-20261221-201000.log");   // a run log of the same game: no step's log
            java.nio.file.Files.write(gameLog.toPath(), run.getBytes(java.nio.charset.StandardCharsets.UTF_8));
            java.nio.file.Files.write(new java.io.File(bl, "0100BF500207C001.log").toPath(), run.replace("failed at rewrite", "failed at split").getBytes(java.nio.charset.StandardCharsets.UTF_8));
            java.nio.file.Files.write(new java.io.File(bl, "0100BF500207C002.log").toPath(), (run + "2026-12-22 08:00:00.000 [start] build again\n2026-12-22 08:00:01.000 prepare: job "
                    + new java.io.File(work, "job.json").getPath() + " (resumed, it was failed), pack x\n2026-12-22 08:09:00.000 [end] done\n").getBytes(java.nio.charset.StandardCharsets.UTF_8));
            System.out.println("stepnone\t" + !Feedback.logExcerpt(gameLog).contains("logs/rewrite.log") + " " + (Feedback.stepLog(new java.io.File(bl, "0100BF500207C001.log"), 9000) == null)
                    + " " + (Feedback.stepLog(new java.io.File(bl, "0100BF500207C002.log"), 9000) == null));
            // reports #423, #424: a packer that crashed at a step has its step's log too; #316, #339: a step's log given as it is (a Switch 2 game's)
            java.io.File crashed = new java.io.File(bl, "0100BF500207C003.log"), own = new java.io.File(logs, "rewrite.log");
            java.nio.file.Files.write(crashed.toPath(), run.replace("the job failed at rewrite", "the packer's process ended at rewrite and the job has not changed").getBytes(java.nio.charset.StandardCharsets.UTF_8));
            String cr = Feedback.logExcerpt(crashed), al = Feedback.logExcerpt(own, 9000);
            System.out.println("stepcrash\t" + cr.contains("AssertionError: ('0x1f00', '0x1f04')") + " " + al.startsWith("… (the end of logs/rewrite.log") + " "
                    + al.contains("AssertionError: ('0x1f00', '0x1f04')") + " " + !al.contains("/data/") + " " + (al.length() <= 9000));
            // report #724: a split Android closed for low memory carries split_mem.py's lines: progress is said at most twice a second, a memory line every 15 s
            java.io.File killed = new java.io.File(bl, "0100BF500207C004.log"), sp = new java.io.File(logs, "split.log");
            java.nio.file.Files.write(killed.toPath(), run.replace("the job failed at rewrite", "the packer's process ended at split and the job has not changed").getBytes(java.nio.charset.StandardCharsets.UTF_8));
            String mem = "memory: build 412 MB, peak 455, swap 120; helpers 2: 300 MB, swap 5; phone 5392 MB available, swap 2104 free; pressure some 0.12 full 0.00";
            StringBuilder sl = new StringBuilder();
            for (int i = 0; i < 95; i++) { if (i % 30 == 0) sl.append(mem.replace("412", "" + (412 + i))).append('\n'); sl.append("progress: ").append(i).append("/2000\n"); }
            java.nio.file.Files.write(sp.toPath(), sl.toString().getBytes(java.nio.charset.StandardCharsets.UTF_8));
            String km = Feedback.logExcerpt(killed);
            System.out.println("stepmem\t" + km.contains(mem.replace("412", "502")) + " " + km.contains(mem.replace("412", "472")) + " " + km.contains("progress: 94/2000"));
            sp.delete();
            // report #526: a build the player paused at a step that looked hung
            java.nio.file.Files.write(crashed.toPath(), run.replace("the job failed at rewrite", "the job paused at rewrite (user)").getBytes(java.nio.charset.StandardCharsets.UTF_8));
            System.out.println("steppaused\t" + Feedback.logExcerpt(crashed).contains("AssertionError: ('0x1f00', '0x1f04')"));
            crashed.delete();
            // report #470: the importer's reason names an NCA beside words as ticket and title.keys; a line with a key's value still goes
            java.io.File nca = new java.io.File(bl, "0100BF500207C004.log");
            String hex = "0123456789abcdef0123456789abcdef";
            java.nio.file.Files.write(nca.toPath(), ("import: the importer returned -1: Game.nsp: " + hex + ".nca: no ticket for its rights id (not in the file, nor in title.keys)\n"
                    + "import: " + hex + ".cnmt.nca (wrong key?)\ntitle_kek_00 = " + hex + "\nrights " + hex + " of " + hex + ".nca\n").getBytes(java.nio.charset.StandardCharsets.UTF_8));
            String nl = Feedback.logExcerpt(nca);
            System.out.println("ncaline\t" + nl.contains("<nca>: no ticket for its rights id (not in the file") + " " + nl.contains("<nca> (wrong key?)")
                    + " " + !nl.contains("title_kek_00") + " " + !nl.contains(hex) + " " + !nl.contains("rights 0"));
            nca.delete();
            // the names a player typed never go with a report, as the engines of before 1.7.1 and other emulators write them; the lines around stay whole
            String id = "0123456789abcdef0123456789abcdef";
            String[] named = {"[nxlaunch] env DM_USERS=" + id + ":Zoé Q 'x' \"y\"," + id + ":Zoé%2C (2) /data/Zoé.nsp", "[nxlaunch] env DM_USER=" + id, "[nxlaunch] env DM_NICK=Zoé",
                    "[dm] account: 2 user(s), the game starts with Zoé (master key) (" + id + ")", "[dm] account: user selector: Zoé 😀 (1 of 2 offered)",
                    "[dm] [RED] account: DM_USERS entry \"zz:Zoé\" is not <32 hex digits>:<name>: left out", "[dm] swkbd: title 'Name?' initial 'Zoé' limit 10 min 1 → OK 'Zoé'",
                    "[dm] swkbd: inline keyboard 0x7f → OK 'Zoé'", "[dm] swkbd: the game's text check refused 'Zoé' (result 1): \"no\"", "[dm] mp: node 2 joins (\"Zoé\", LocalCommunicationVersion 3) as x",
                    "[ 1.0] Config <Info> WebService.x_username: Zoé, la de Q", "called, username='Zoé', uuid=1", "[dm] account: 2 user(s), the game starts with user 2 (" + id + ")", "[dm] the end"};
            java.io.File nm = java.io.File.createTempFile("game", ".log");
            java.nio.file.Files.write(nm.toPath(), String.join("\n", named).getBytes(java.nio.charset.StandardCharsets.UTF_8));
            String ne = Feedback.logExcerpt(nm);
            nm.delete();
            System.out.println("names\t" + ne.replace("\n", "|"));
            System.out.println("namesame\t" + (!ne.contains("Zo") && ne.equals(Feedback.textExcerpt(ne, 9000)) && !Feedback.sendBody(Feedback.Kind.CRASH, "[Crash] G", "f: 1", named[0] + "\n" + named[3], null).contains("Zo")
                    && !Feedback.report(Feedback.Kind.CRASH, 0, java.util.Collections.singletonMap("crash_line", named[6])).contains("Zo")));
            // report #518: figures of an earlier session are not the newest run's
            String l1 = "0100BF500207C000-20261223-160000.log", l2 = "0100BF500207C000-20261223-170000.log";
            long at4 = new java.text.SimpleDateFormat("yyyyMMdd-HHmmss").parse("20261223-160000").getTime();
            java.util.function.BiFunction<Long, String, Map<String, String>> st4 = (end, name) -> { Map<String, String> m4 = new LinkedHashMap<>(); m4.put("ended", String.valueOf(end)); if (name != null) m4.put("log", name); return m4; };
            System.out.println("ofrun\t" + Feedback.ofRun(st4.apply(at4 + 1200_000, l1), l1) + " " + Feedback.ofRun(st4.apply(at4 + 1200_000, l1), l2) + " " + Feedback.ofRun(st4.apply(at4 + 1200_000, null), l1)
                    + " " + Feedback.ofRun(st4.apply(at4 + 1200_000, null), l2) + " " + Feedback.ofRun(st4.apply(at4, l1), null));
            java.io.File prep = new java.io.File(logs, "prep.log"), play = new java.io.File(logs, "play.log");
            java.nio.file.Files.write(prep.toPath(), "[nxlaunch] build 1\n[nxlaunch] env DM_GLSLC_CAPTURE=/x\n[nxlaunch] env DM_AUDIO=0\n".getBytes());
            java.nio.file.Files.write(play.toPath(), "[nxlaunch] build 1\n[nxlaunch] env DM_ROOT=/x\n".getBytes());
            System.out.println("preplog\t" + Feedback.preparationLog(prep) + " " + Feedback.preparationLog(play) + " " + Feedback.preparationLog(new java.io.File(logs, "none.log"))); prep.delete(); play.delete();
            String sa = SendOnce.key("report", "a", "bc", null), sb = SendOnce.key("report", "ab", "c", "");
            System.out.println("once\t" + SendOnce.begin(sa) + " " + SendOnce.begin(sa) + " " + SendOnce.begin(sb) + " " + (SendOnce.begin(SendOnce.key("report", "a", "bc", "")))); SendOnce.end(sa);
            System.out.println("again\t" + SendOnce.begin(sa));
            for (java.io.File gone : new java.io.File[] {new java.io.File(logs, "rewrite.log"), summary, gameLog, new java.io.File(bl, "0100BF500207C001.log"), new java.io.File(bl, "0100BF500207C002.log")}) gone.delete();
            System.out.println("sendlog\t" + Feedback.sendBody(Feedback.Kind.CRASH, "[Crash] G", "format: 1", "", "a\nb").endsWith(",\"log\":\"a\\nb\"}"));
            System.out.println("sendcont\t" + Feedback.sendBody(Feedback.Kind.CRASH, "[Crash] G", "format: 1", "", null, 311).endsWith(",\"what\":\"\",\"continues\":311}")
                    + " " + !Feedback.sendBody(Feedback.Kind.CRASH, "[Crash] G", "format: 1", "", "a", 0).contains("continues"));
            // 3DECKER-NX: the game's own files that it did not find: the last such line of the log, each name checked again, and neither it nor the older engine's line in the excerpt
            java.io.File mf = new java.io.File(logs, "missing.log"); String gf = Feedback.GAME_FILES, sd = "[dm] before the abort: files it asked for that are not there: [save:/Ana.sav]\n";
            java.nio.file.Files.write(mf.toPath(), ("[nxlaunch] build 1\n" + gf + "romfs:/old.bin\n" + sd + "[dm] [RED] kept\n" + gf + "romfs:/Paks/pak chunk7.ucas | dlc:/a.bin\n[dm] CRASH sig=11\n").getBytes());
            String mv = Feedback.missingFiles(mf); Map<String, String> mr = new LinkedHashMap<>(); mr.put("game", "G"); mr.put(Feedback.MISSING, mv);
            System.out.println("missing\t" + Feedback.report(Feedback.Kind.CRASH, 0, mr).replace('\n', '|'));
            String mx = Feedback.logExcerpt(mf);
            System.out.println("missinglog\t" + mx.contains("CRASH sig=11") + " " + mx.contains("[RED] kept") + " " + !mx.contains("not found, the newest") + " " + !mx.contains("before the abort") + " " + !mx.contains("Ana"));
            java.nio.file.Files.write(mf.toPath(), ("[nxlaunch] build 1\n" + gf + "/storage/emulated/0/Ana/x.pak | save:/Ana.sav | sdcard:/Ana.bin | romfs:/a`b | romfs:/<b> | C:\\Ana\\x.pak | romfs:/" + "a".repeat(88) + " | romfs:/"
                    + "a".repeat(89) + " | romfs:/1 | romfs:/2 | romfs:/3 | dlc:/4 | romfs:/5\n").getBytes());
            System.out.println("missingbad\t" + Feedback.missingFiles(mf)); mr.put(Feedback.MISSING, "save:/Ana.sav | /storage/emulated/0/Ana");
            System.out.println("missingrep\t" + Feedback.report(Feedback.Kind.CRASH, 0, mr).contains("Ana"));
            java.nio.file.Files.write(mf.toPath(), ("[nxlaunch] build 1\n[dm] guest: " + gf + "romfs:/a\n" + sd).getBytes());
            System.out.println("missingnone\t" + Feedback.missingFiles(mf) + " " + Feedback.missingFiles(null)); mf.delete();
        } catch (java.io.IOException | java.text.ParseException e) { throw new RuntimeException(e); }
    }
}
