package dev.nxnative.android;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * Home's list on the JVM (no Android): one card per game (GameList: the same file by any spelling or link, the same title and build, collapsing an older list's
 * duplicates) and the build check of a pack against a dump (BuildCheck: a folder and the .nup made from it, the build IDs that differ, a missing update, a build
 * the app does not support). Compiled with BuildCheck, GameList, Frontend, Nup, Zstd, Pack, Profile, ShaderLibs and a stub BuildConfig by
 * dm/tools/tests/test_android_gamelist.py, which also gives the stub's profile row of the fixture's title (FIX_TID, version 65536, main and sdk of seeds 2 and 3).
 * <ul>
 * <li>{@code <repo> <scratch folder> <python>}: makes two dump folders and .nup files of them (nup_pack.py --raw), then every case; prints "ok &lt;n&gt;" and exits 0,
 *     or the first failure and exits 1</li>
 * <li>{@code real <file.nup> <scratch folder> <title ID> <version> <module=build ID>...}: BuildCheck.build of a pack with those build rows against a real .nup
 *     (read only); prints "real ok" when the check passes, else its detail and exits 1</li>
 * </ul>
 */
public final class GameListJvmTest {
    private static int n;

    /** What a sudden restart can leave of a small file (nothing, zeros at its length, a part of it): no reader throws what its callers do not take */
    private static void damaged(File pack, String tid, String key, File stamp) throws Exception {
        File title = new File(Profile.registry, tid);
        for (File f : new File[] {new File(pack, "pack.tsv"), stamp, new File(title, "title"), new File(title, key + "/import.tsv")}) {
            byte[] good = Files.readAllBytes(f.toPath());
            for (int n = -1; n < good.length; n++) {   // -1: zeros at full length, else the first n bytes
                Files.write(f.toPath(), n < 0 ? new byte[good.length] : java.util.Arrays.copyOf(good, n));
                String what = f.getName() + (n < 0 ? " of zeros" : " cut to " + n + " bytes");
                try {
                    try { Pack.read(pack); } catch (IOException e) { /* the card says it needs preparing */ }
                    Pack.libraryProblem(pack, tid); Pack.playableLibrary(pack, tid);
                    Profile p = Profile.of(tid); Profile.forBuild(tid, key);
                    check(p == null || p.name.indexOf('\0') < 0, what + ": the card's name");
                } catch (RuntimeException e) { throw new AssertionError(what, e); }
            }
            Files.write(f.toPath(), good);
        }
    }

    /** A shader library of this version, search 123456abcdef, with n empty entries (dmsh_vk_header) */
    static byte[] library(String tid, int n) {
        java.nio.ByteBuffer b = java.nio.ByteBuffer.allocate(128 + 64 * n).order(java.nio.ByteOrder.LITTLE_ENDIAN);
        int end = b.capacity();
        b.putInt(0, ShaderLibs.MAGIC).putInt(4, ShaderLibs.VERSION).putInt(72, n).putInt(76, 128).putInt(84, end).putInt(92, end).putLong(96, end);
        String[] text = {"c0ffee000001", tid, "123456abcdef", "abc123abc123"};
        int[] at = {24, 40, 56, 116};
        for (int i = 0; i < at.length; i++) { b.position(at[i]); b.put(text[i].getBytes(StandardCharsets.US_ASCII)); }
        return b.array();
    }

    static void check(boolean ok, String what) {
        if (!ok) throw new AssertionError(what);
        n++;
    }

    static final String FIX_TID = "0100000000AB0000";

    static void write(File f, byte[] b) throws IOException {
        f.getParentFile().mkdirs();
        Files.write(f.toPath(), b);
    }

    static void write(File f, String s) throws IOException { write(f, s.getBytes(StandardCharsets.UTF_8)); }

    /** An NSO-like file: NSO0 and a build ID at 0x40 (byte i = seed * 31 + i), then a body */
    static byte[] nso(int seed, int size) {
        byte[] b = new byte[size];
        b[0] = 'N'; b[1] = 'S'; b[2] = 'O'; b[3] = '0';
        for (int i = 0; i < 32; i++) b[0x40 + i] = (byte) (seed * 31 + i);
        for (int i = 0x100; i < size; i++) b[i] = (byte) (i * 7 + seed);
        return b;
    }

    static String id(int seed) {
        StringBuilder s = new StringBuilder();
        for (int i = 0; i < 16; i++) s.append(String.format("%02x", (seed * 31 + i) & 0xff));
        return s.toString();
    }

    static byte[] npdm(String tid) {
        long id = Long.parseUnsignedLong(tid, 16);
        byte[] b = new byte[0x100];
        b[0] = 'M'; b[1] = 'E'; b[2] = 'T'; b[3] = 'A';
        b[0x70] = (byte) 0x80;
        b[0x74] = 0x20;
        b[0x80] = 'A'; b[0x81] = 'C'; b[0x82] = 'I'; b[0x83] = '0';
        for (int i = 0; i < 8; i++) b[0x90 + i] = (byte) (id >>> (8 * i));
        return b;
    }

    /** A dump folder: base (main seed 1, sdk seed 3) and update 65536 (main updMain, sdk seed 3), each with a RomFS file */
    static File dump(File d, int updMain) throws IOException {
        write(new File(d, "base/exefs/main"), nso(1, 4096));
        write(new File(d, "base/exefs/sdk"), nso(3, 4096));
        write(new File(d, "base/exefs/main.npdm"), npdm(FIX_TID));
        write(new File(d, "base/romfs/a.txt"), "base\n");
        write(new File(d, "updates/65536/exefs/main"), nso(updMain, 5000));
        write(new File(d, "updates/65536/exefs/sdk"), nso(3, 4096));
        write(new File(d, "updates/65536/exefs/main.npdm"), npdm(FIX_TID));
        write(new File(d, "updates/65536/romfs/b.txt"), "update\n");
        return d;
    }

    static final String FIX2 = "0100000000AC0000";   // a game whose one supported build is its base, "1.8.0" (main seed 11), as Mario Kart World

    /** One version's files of a dump: exefs (main of this seed, sdk seed 3, main.npdm of tid) when main >= 0, a RomFS file when romfs */
    static void version(File dir, String tid, int main, boolean romfs) throws IOException {
        if (main >= 0) {
            write(new File(dir, "exefs/main"), nso(main, 4096 + main));
            write(new File(dir, "exefs/sdk"), nso(3, 4096));
            write(new File(dir, "exefs/main.npdm"), npdm(tid));
        }
        if (romfs) write(new File(dir, "romfs/Shader/x.txt"), "romfs of " + dir.getName() + "\n");
    }

    /**
     * The three layouts (DumpLayout), each as a folder and as a .nup of it: the base alone, an update alone that carries the whole game, both; an update with its
     * own code and the base's RomFS; the build Prepare starts from found by its build IDs wherever it is; another version refused with what it holds and the
     * supported build's display version
     */
    static void layouts(File repo, File run, String python) throws Exception {
        File root = new File(run, "layouts");
        // FIX2 1.8.0 as the base alone (the supported build is version 0)
        File baseOnly = new File(root, "base-only");
        version(new File(baseOnly, "base"), FIX2, 11, true);
        // FIX2 1.8.1 as an update alone that carries the whole game (no base), and as base + update
        File updOnly = new File(root, "update-only");
        version(new File(updOnly, "updates/65537"), FIX2, 12, true);
        File both = new File(root, "both");
        version(new File(both, "base"), FIX2, 10, true);
        version(new File(both, "updates/65537"), FIX2, 12, true);
        // FIX2 1.8.0's code in an update package with the base's RomFS: found by its build, not by its version number
        File codeInUpd = new File(root, "code-in-update");
        version(new File(codeInUpd, "base"), FIX2, 10, true);
        version(new File(codeInUpd, "updates/65537"), FIX2, 11, false);
        // FIX_TID's supported update 65536 alone
        File fixUpd = new File(root, "fix-update-only");
        write(new File(fixUpd, "updates/65536/exefs/main"), nso(2, 5000));
        write(new File(fixUpd, "updates/65536/exefs/sdk"), nso(3, 4096));
        write(new File(fixUpd, "updates/65536/exefs/main.npdm"), npdm(FIX_TID));
        write(new File(fixUpd, "updates/65536/romfs/b.txt"), "update\n");

        for (File folder : new File[] {baseOnly, updOnly, both, codeInUpd, fixUpd}) {
            File nupFile = nup(repo, folder, alone(root, folder), python);
            for (File d : new File[] {folder, nupFile}) {
                String tag = d.getName();
                check(Pack.titleIdOf(d).equals(folder == fixUpd ? FIX_TID : FIX2), tag + ": title ID " + Pack.titleIdOf(d));
                DumpLayout.Found f = DumpLayout.find(d);
                List<Long> vs = DumpLayout.versions(d);
                if (folder == baseOnly) {
                    check(vs.equals(List.of(0L)) && f.error == null && f.version == 0 && f.buildIds.get("main").startsWith(id(11)), tag + ": base only " + vs + " " + f.error);
                    check(DumpLayout.path(d, 0, "romfs").endsWith(Nup.isNup(d) ? ".nup:base/romfs" : "base/romfs"), tag + ": base romfs " + DumpLayout.path(d, 0, "romfs"));
                    check(Pack.isDump(d), tag + ": base only is a dump");
                } else if (folder == updOnly) {
                    check(vs.equals(List.of(65537L)) && Pack.isDump(d), tag + ": update only " + vs);
                    // said plainly (no build IDs in the main text: they are in detail, for Details), and Try anyway can take it
                    check(f.error != null && f.version < 0 && f.otherBuild && f.error.contains("not a build this app supports (it supports 1.8.0)") && f.error.contains("update 65537")
                            && !f.error.contains(id(12).substring(0, 16)) && f.detail.contains("update 65537 (main " + id(12).substring(0, 16))
                            && f.detail.contains("1.8.0 (the base game, version 0, main " + id(11).substring(0, 16)), tag + ": another version, said plainly: " + f.error + " | " + f.detail);
                    DumpLayout.Found any = DumpLayout.find(d, true);
                    check(any.error == null && any.untested && any.version == 65537 && any.build < 0 && any.buildIds.get("main").startsWith(id(12)),
                            tag + ": Try anyway takes the newest version, untested: " + any.error);
                    check(DumpLayout.path(d, 65537, "romfs").endsWith(Nup.isNup(d) ? ".nup:update/65537/romfs" : "updates/65537/romfs"), tag + ": its own romfs");
                } else if (folder == both) {
                    check(vs.equals(List.of(0L, 65537L)) && f.error != null && f.detail.contains("the base (main " + id(10).substring(0, 16)) && f.error.contains("update 65537"), tag + ": " + f.error);
                } else if (folder == codeInUpd) {
                    check(f.error == null && f.version == 65537 && f.buildIds.get("main").startsWith(id(11)), tag + ": the build in an update package: " + f.error);
                    check(DumpLayout.path(d, 65537, "romfs").endsWith(Nup.isNup(d) ? ".nup:base/romfs" : "base/romfs") && DumpLayout.hasRomfs(d, 65537),
                            tag + ": no RomFS of its own: the base's " + DumpLayout.path(d, 65537, "romfs"));
                    check(DumpLayout.path(d, 65537, "exefs/main").endsWith(Nup.isNup(d) ? ".nup:update/65537/exefs/main" : "updates/65537/exefs/main"), tag + ": its own code");
                    // a pack of that build, version 65537, fits it and is supported (the profile's row is version 0: same build IDs)
                    Pack p = pack(new File(run, "pack-" + tag), FIX2, "65537", "main=" + id(11), "sdk=" + id(3));
                    BuildCheck.Result r = BuildCheck.build(p, d);
                    check(r.ok(), tag + ": pack of the build in an update: " + r.kind + " " + r.detail);
                } else {
                    check(vs.equals(List.of(65536L)) && f.error == null && f.version == 65536, tag + ": supported update alone: " + f.error);
                    Pack p = pack(new File(run, "pack-" + tag), FIX_TID, "65536", "main=" + id(2), "sdk=" + id(3));
                    check(BuildCheck.build(p, d).ok(), tag + ": its pack fits");
                    check((FIX_TID + ":65536:" + id(2)).equals(BuildCheck.gameKey(d, FIX_TID)), tag + ": key " + BuildCheck.gameKey(d, FIX_TID));
                }
            }
        }
        sameBuildOtherVersion(repo, run, python, root, updOnly, both);
        // not a dump: an empty folder, a one-version folder
        File empty = new File(root, "empty");
        empty.mkdirs();
        check(DumpLayout.find(empty).error.contains("not a dump folder") && !Pack.isDump(empty), "empty folder");
        File one = new File(root, "one-version");
        version(one, FIX2, 11, true);
        check(DumpLayout.find(one).error.contains("one version's folder") && !Pack.isDump(one), "one-version folder: " + DumpLayout.find(one).error);
        // OunceCake's unflattened layout: each version's package at program/0/ (code-in-update's case); a Switch 2 Edition's program/1 is not read
        File ounce = new File(root, "ouncecake");
        version(new File(ounce, "base/program/0"), FIX2, 10, true);
        version(new File(ounce, "updates/65537/program/0"), FIX2, 11, false);
        version(new File(ounce, "updates/65537/program/1"), "0400000000AC0001", 13, true);
        DumpLayout.Found of = DumpLayout.find(ounce);
        check(Pack.isDump(ounce) && Pack.titleIdOf(ounce).equals(FIX2) && DumpLayout.versions(ounce).equals(List.of(0L, 65537L)), "ouncecake: a dump " + DumpLayout.versions(ounce));
        check(of.error == null && of.version == 65537 && of.buildIds.get("main").startsWith(id(11)), "ouncecake: the build in program/0: " + of.error);
        check(DumpLayout.path(ounce, 65537, "exefs/main").endsWith("updates/65537/program/0/exefs/main".replace('/', File.separatorChar)), "ouncecake: its code " + DumpLayout.path(ounce, 65537, "exefs/main"));
        check(DumpLayout.path(ounce, 65537, "romfs").endsWith("base/program/0/romfs".replace('/', File.separatorChar)), "ouncecake: the base's RomFS " + DumpLayout.path(ounce, 65537, "romfs"));
        Pack op = pack(new File(run, "pack-ouncecake"), FIX2, "65537", "main=" + id(11), "sdk=" + id(3));
        check(BuildCheck.build(op, ounce).ok(), "ouncecake: its pack fits");
        check(op.romfs(ounce) != null && op.romfs(ounce).getPath().endsWith("base/program/0/romfs".replace('/', File.separatorChar)), "ouncecake: the RomFS without pack.tsv's " + op.romfs(ounce));
    }

    /**
     * A build is its code, not its version number (Mario Kart World "1.8.1" that is 1.8.0's code): a dump whose modules have the supported build's IDs under
     * another version number is that build. Prepare starts from it (DumpLayout.find, with the profile build it is), and the 1.8.0 pack (version 0) plays it as it
     * is: the card's build check passes and the RomFS is that version's (its own, else the base's). Another build ID under any number is still refused
     */
    /** A folder dump's .nup, in a folder of its own: .nup files of one game beside each other find each other (an update .nup, a DLC), and these fixtures are not parts of one game */
    static File alone(File root, File folder) {
        File d = new File(root, "nup-" + folder.getName());
        d.mkdirs();
        return new File(d, folder.getName() + ".nup");
    }

    static void sameBuildOtherVersion(File repo, File run, String python, File root, File otherCode, File otherBoth) throws Exception {
        Pack v0 = pack(new File(run, "pack-v0"), FIX2, "0", "main=" + id(11), "sdk=" + id(3));
        // "1.8.1" alone: an update package with 1.8.0's modules and its own RomFS
        File alone = new File(root, "same-code-update");
        version(new File(alone, "updates/65538"), FIX2, 11, true);
        // "1.8.1" over a base: 1.8.0's base and an update with the same modules and its own RomFS
        File over = new File(root, "same-code-over-base");
        version(new File(over, "base"), FIX2, 11, true);
        version(new File(over, "updates/65538"), FIX2, 11, true);
        // the same, with no RomFS of its own: the base's
        File noRomfs = new File(root, "same-code-no-romfs");
        version(new File(noRomfs, "base"), FIX2, 11, true);
        version(new File(noRomfs, "updates/65538"), FIX2, 11, false);
        for (File folder : new File[] {alone, over, noRomfs}) {
            File nupFile = nup(repo, folder, alone(root, folder), python);
            for (File d : new File[] {folder, nupFile}) {
                String tag = d.getName();
                DumpLayout.Found f = DumpLayout.find(d);
                check(f.error == null && f.version == 65538 && f.build == 0 && f.buildIds.get("main").startsWith(id(11)), tag + ": Prepare takes it as 1.8.0: " + f.error + " v" + f.version + " b" + f.build);
                check(DumpLayout.versionWith(d, BuildCheck.builds(v0)) == 65538 && v0.gameVersion(d).equals("65538"), tag + ": the pack's build is version " + v0.gameVersion(d));
                BuildCheck.Result r = BuildCheck.build(v0, d);
                check(r.ok(), tag + ": the 1.8.0 pack plays it, no rebuild: " + r.kind + " " + r.detail);
                String romfs = v0.romfsPath(d), want = folder == noRomfs ? (Nup.isNup(d) ? ".nup:base/romfs" : "base/romfs") : (Nup.isNup(d) ? ".nup:update/65538/romfs" : "updates/65538/romfs");
                check(romfs != null && romfs.endsWith(want), tag + ": its RomFS " + romfs + ", want …" + want);
                check(BuildCheck.mod(d, v0.gameVersion(d), "main").label.contains("65538"), tag + ": the code read is the update's");
            }
        }
        // another build ID: refused under any version number (fixed-address cuts never run on another build)
        for (File folder : new File[] {otherCode, otherBoth}) {
            for (File d : new File[] {folder, alone(root, folder)}) {
                String tag = d.getName();
                check(DumpLayout.versionWith(d, BuildCheck.builds(v0)) < 0 && v0.gameVersion(d).equals("0"), tag + ": another build is not the pack's");
                BuildCheck.Result r = BuildCheck.build(v0, d);
                check(!r.ok() && (r.kind == BuildCheck.Kind.OTHER_BUILD || r.kind == BuildCheck.Kind.MISSING), tag + ": refused: " + r.kind + " " + r.detail);
                DumpLayout.Found f = DumpLayout.find(d);
                check(f.error != null && f.error.contains("not a build this app supports") && f.version < 0, tag + ": Prepare refuses: " + f.error);
            }
        }
        // the same main under another number but another sdk: another build, refused
        File mixed = new File(root, "same-main-other-sdk");
        version(new File(mixed, "updates/65538"), FIX2, 11, true);
        write(new File(mixed, "updates/65538/exefs/sdk"), nso(5, 4096));
        File mixedNup = nup(repo, mixed, new File(root, "same-main-other-sdk.nup"), python);
        for (File d : new File[] {mixed, mixedNup}) {
            check(DumpLayout.find(d).error != null && !BuildCheck.build(v0, d).ok() && v0.gameVersion(d).equals("0"), d.getName() + ": one module differs: refused");
        }
    }

    static final String FIX3 = "0100000000AD0000";   // a game with a romfs_check row (System/RegionLangMask.txt 4 main), update 65536 (main seed 2) supported
    static final String FIX4 = "0100000000AE0000";   // a game with a key:<name> romfs_check row (Fs.bin.zst key:ReleaseName 002), build 131072 (main seed 2) supported

    /** RegionLangMask.txt as Donkey Kong Bananza has it: line 4 is the first 20 bytes of its main's build ID */
    static String mask(int seed, String level) {
        StringBuilder s = new StringBuilder();
        for (int i = 0; i < 20; i++) s.append(String.format("%02x", (seed * 31 + i) & 0xff));
        return "JPja USen\nNormal\n" + level + "\n" + s;
    }

    /** A FIX3 dump: base (main seed 1, its mask) and update 65536 (main seed 2) whose RomFS mask is updMask (null: no such file; "" : no RomFS of its own) */
    static File fix3(File d, String updMask) throws IOException {
        write(new File(d, "base/exefs/main"), nso(1, 4096));
        write(new File(d, "base/exefs/sdk"), nso(3, 4096));
        write(new File(d, "base/exefs/main.npdm"), npdm(FIX3));
        write(new File(d, "base/romfs/System/RegionLangMask.txt"), mask(1, "100"));
        write(new File(d, "updates/65536/exefs/main"), nso(2, 5000));
        write(new File(d, "updates/65536/exefs/sdk"), nso(3, 4096));
        write(new File(d, "updates/65536/exefs/main.npdm"), npdm(FIX3));
        if (updMask == null) write(new File(d, "updates/65536/romfs/other.txt"), "x");
        else if (!updMask.isEmpty()) write(new File(d, "updates/65536/romfs/System/RegionLangMask.txt"), updMask);
        return d;
    }

    /** The RomFS check (game.tsv romfs_check, RomfsCheck): the patched update's data passes; the base's copy, a missing file, or the base's RomFS under an update's code are refused by Prepare (find) and the card (build), in folders and .nup files */
    static void romfsChecks(File repo, File run, String python) throws Exception {
        File root = new File(run, "romfs");
        Pack p = null;
        String[][] cases = {{"good", mask(2, "320")}, {"base-copy", mask(1, "100")}, {"missing", null}, {"no-own-romfs", ""}};
        for (String[] c : cases) {
            File folder = fix3(new File(root, c[0]), c[1]);
            File nupFile = nup(repo, folder, new File(root, c[0] + ".nup"), python);
            if (p == null) p = pack(new File(run, "pack-fix3"), FIX3, "65536", "main=" + id(2), "sdk=" + id(3));
            for (File d : new File[] {folder, nupFile}) {
                String tag = d.getName();
                DumpLayout.Found f = DumpLayout.find(d);
                BuildCheck.Result r = BuildCheck.build(p, d);
                if (c[0].equals("good")) {
                    check(f.error == null && f.version == 65536, tag + ": patched data passes: " + f.error);
                    check(r.ok(), tag + ": card: " + r.kind + " " + r.detail);
                } else {
                    String want = (Nup.isNup(d) ? "This game .nup's update data" : "This game folder's update data") + " is not version 65536's full update RomFS (System/RegionLangMask.txt: ";
                    check(f.error != null && f.error.startsWith(want) && f.error.contains("expected main's build ID " + id(2).substring(0, 16)), tag + ": Prepare: " + f.error);
                    check(c[0].equals("missing") ? f.error.contains(": missing,") : f.error.contains("line 4 is \"" + mask(1, "").substring(mask(1, "").lastIndexOf('\n') + 1) + "\""),
                            tag + ": says what it found: " + f.error);
                    check(f.error.endsWith(Nup.isNup(d) ? "again as the patched RomFS." : "again as the patched RomFS, or use the .nup."), tag + ": what to do: " + f.error);
                    check(r.kind == BuildCheck.Kind.ROMFS && "Game data of another version".equals(r.label()) && r.detail.startsWith("System/RegionLangMask.txt"), tag + ": card: " + r.kind + " " + r.detail);
                }
            }
        }
        check(RomfsCheck.sameBuild("E25C90C1C136638885659FD55BF8A03B3403489D", "e25c90c1c136638885659fd55bf8a03b") && !RomfsCheck.sameBuild("e25c90c1", "e25c90c1c1366388")
                && !RomfsCheck.sameBuild("100", "e25c90c1c1366388"), "sameBuild");
    }

    /** A MessagePack map as Fire Emblem Fortune's Weave's Fs.bin begins: a nested map, an array, a string; then ReleaseName, then an array of two numbers */
    static byte[] fsBin(String release) {
        java.io.ByteArrayOutputStream o = new java.io.ByteArrayOutputStream();
        int[] head = {0x84, 0xa6, 'C', 'o', 'n', 'f', 'i', 'g', 0x81, 0xa1, 'a', 0xdc, 0x00, 0x02, 0xcd, 0x01, 0x00, 0xc2,
                0xac, 'C', 'o', 'n', 't', 'e', 'n', 't', 's', 'N', 'a', 'm', 'e', 0xd9, 0x03, 'a', 'p', 'p'};
        for (int x : head) o.write(x);
        o.write(0xab); o.writeBytes("ReleaseName".getBytes(StandardCharsets.UTF_8));
        o.write(0xa0 | release.length()); o.writeBytes(release.getBytes(StandardCharsets.UTF_8));
        o.write(0xaf); o.writeBytes("ReleaseVersions".getBytes(StandardCharsets.UTF_8));
        o.write(0x92); o.write(0x02); o.write(0x00);
        return o.toByteArray();
    }

    /** One zstd frame of one raw block holding b (as a .zst whose content did not compress): magic, a single-segment header with a 1-byte content size, the block */
    static byte[] zstdRaw(byte[] b) {
        byte[] f = new byte[4 + 2 + 3 + b.length];
        f[0] = 0x28; f[1] = (byte) 0xb5; f[2] = 0x2f; f[3] = (byte) 0xfd; f[4] = 0x20; f[5] = (byte) b.length;
        int h = b.length << 3 | 1;   // last block, raw
        f[6] = (byte) h; f[7] = (byte) (h >> 8); f[8] = (byte) (h >> 16);
        System.arraycopy(b, 0, f, 9, b.length);
        return f;
    }

    /** The key:<name> form of a romfs_check row (Fire Emblem Fortune's Weave's Fs.bin.zst key:ReleaseName 002): read from a MessagePack map, plain or in a zstd frame */
    static void romfsKeyChecks(File run) throws Exception {
        File root = new File(run, "romfs-key");
        write(new File(root, "good/Fs.bin.zst"), zstdRaw(fsBin("002")));
        write(new File(root, "plain/Fs.bin"), fsBin("002"));
        write(new File(root, "base/Fs.bin.zst"), zstdRaw(fsBin("000")));
        write(new File(root, "notmap/Fs.bin.zst"), zstdRaw(new byte[] {(byte) 0x92, 1, 2}));
        check("002".equals(RomfsCheck.key(new File(root, "good").getPath(), "Fs.bin.zst", "ReleaseName")), "key: read through the zstd frame, past a nested map, an array and a str8");
        check("002".equals(RomfsCheck.key(new File(root, "plain").getPath(), "Fs.bin", "ReleaseName")), "key: a plain MessagePack file");
        check("app".equals(RomfsCheck.key(new File(root, "good").getPath(), "Fs.bin.zst", "ContentsName")), "key: a str8 value");
        check(RomfsCheck.key(new File(root, "good").getPath(), "Fs.bin.zst", "Config") == null && RomfsCheck.key(new File(root, "good").getPath(), "Fs.bin.zst", "Nope") == null,
                "key: a value that is no string, and a key the map lacks, are null");
        boolean threw = false;
        try { RomfsCheck.key(new File(root, "notmap").getPath(), "Fs.bin.zst", "ReleaseName"); } catch (IOException e) { threw = true; }
        check(threw, "key: a file that is not a map is an error");
        Profile prof = Profile.of(FIX4);
        check(prof != null && prof.romfsChecks.equals("Fs.bin.zst|key:ReleaseName|002"), "FIX4's profile has the key row");
        check(RomfsCheck.check(prof, new File(root, "good").getPath(), null, 131072) == null, "check: release 002 passes");
        String bad = RomfsCheck.check(prof, new File(root, "base").getPath(), null, 131072);
        check(bad != null && bad.startsWith("This game folder's update data is not version 131072's full update RomFS (Fs.bin.zst: ReleaseName is \"000\", expected \"002\")"), "check: release 000 is refused: " + bad);
        bad = RomfsCheck.check(prof, new File(root, "plain").getPath(), null, 131072);
        check(bad != null && bad.contains("(Fs.bin.zst: missing, expected \"002\" under ReleaseName)"), "check: a RomFS without the file is refused: " + bad);
        // Forgejo #417's shape: base/ holds update 131072's code (FIX4's only build) beside a RomFS of release 000; Prepare and the card name 131072, the build's own version
        for (String rel : new String[] {"000", "002"}) {
            File d = new File(root, "code-in-base-" + rel);
            write(new File(d, "base/exefs/main"), nso(2, 5000));
            write(new File(d, "base/exefs/sdk"), nso(3, 4096));
            write(new File(d, "base/exefs/main.npdm"), npdm(FIX4));
            write(new File(d, "base/romfs/Fs.bin.zst"), zstdRaw(fsBin(rel)));
            DumpLayout.Found f = DumpLayout.find(d);
            Pack p = pack(new File(root, "pack-" + rel), FIX4, "0", "main=" + id(2), "sdk=" + id(3));
            write(new File(new File(root, "pack-" + rel), "pack.tsv"), new String(Files.readAllBytes(new File(new File(root, "pack-" + rel), "pack.tsv").toPath()), StandardCharsets.UTF_8).replace("updates/0/romfs", "base/romfs"));
            p = Pack.read(new File(root, "pack-" + rel));
            BuildCheck.Result r = BuildCheck.build(p, d);
            if (rel.equals("002")) {
                check(f.error == null && f.version == 0 && f.build == 131072, "code in base/ with release 002's RomFS passes Prepare: " + f.error);
                check(r.ok(), "and the card: " + r.kind + " " + r.detail);
            } else {
                String want = "This game folder's update data is not version 131072's full update RomFS (Fs.bin.zst: ReleaseName is \"000\", expected \"002\")";
                check(f.error != null && f.error.startsWith(want), "code in base/ with release 000's RomFS: Prepare names 131072: " + f.error);
                check(r.kind == BuildCheck.Kind.ROMFS && r.detail.startsWith("Fs.bin.zst: ReleaseName is \"000\""), "and the card refuses it: " + r.kind + " " + r.detail);
            }
        }
    }

    static File nup(File repo, File dump, File out, String python) throws IOException, InterruptedException {
        Process p = new ProcessBuilder(python, "-I", new File(repo, "dm/tools/nup_pack.py").getPath(), dump.getPath(), out.getPath(), "--raw").redirectErrorStream(true).start();
        String o = new String(p.getInputStream().readAllBytes(), StandardCharsets.UTF_8);
        if (p.waitFor() != 0 || !out.isFile()) throw new AssertionError("nup_pack.py failed: " + o);
        return out;
    }

    /** A pack folder (pack.tsv with these build rows, empty patched.bin files) */
    static Pack pack(File dir, String tid, String version, String... builds) throws IOException {
        StringBuilder t = new StringBuilder("format\t1\ntitle_id\t" + tid + "\nname\tFixture\nversion\t" + version + "\ntarget\tandroid\n");
        List<String> mods = new ArrayList<>();
        for (String b : builds) { t.append("build\t").append(b).append('\n'); mods.add(b.substring(0, b.indexOf('='))); }
        t.append("modules\t").append(String.join(" ", mods)).append("\nromfs\tupdates/").append(version).append("/romfs\n");
        write(new File(dir, "pack.tsv"), t.toString());
        for (String m : mods) write(new File(dir, m + ".patched.bin"), new byte[0]);
        return Pack.read(dir);
    }

    /** A list entry */
    static final class E implements GameList.View {
        final String tid, dir;
        final long used;
        final boolean ready;

        E(String tid, String dir, long used, boolean ready) { this.tid = tid; this.dir = dir; this.used = used; this.ready = ready; }

        @Override public String titleId() { return tid; }
        @Override public String gameDir() { return dir; }
        @Override public long used() { return used; }
        @Override public String toString() { return dir; }
    }

    static List<String> dirs(List<E> l) { List<String> out = new ArrayList<>(); for (E e : l) out.add(e.dir); return out; }

    /** 3DECKER-NX: a second copy takes the first one's entry (Game.put); once it is removed the first is back as it was. No file, so it also runs on Windows */
    static void replaced() {
        String t = "0100000000AB0000";
        E first = new E(t, "/g/first.nup", 5, true), second = new E(t, "/h/second.nup", 6, true), third = new E(t, "/i/third.nup", 7, true);
        E other = new E("0100000000AC0000", "/g/other.nup", 1, true), last = new E("0100000000AD0000", "/g/last.nup", 1, true);
        List<GameList.Replaced<E>> kept = GameList.replaced(new ArrayList<>(), second, List.of(first));
        List<E> on = List.of(other, second, last);
        List<GameList.Replaced<E>> k = new ArrayList<>(kept);
        List<E> l = GameList.without(on, x -> x == second, k, x -> true);
        check(dirs(l).equals(List.of(other.dir, first.dir, last.dir)) && l.get(1) == first && k.isEmpty(), "back in its place, the same entry: " + dirs(l));
        check(GameList.without(on, x -> x == other, new ArrayList<>(kept), x -> true).equals(List.of(second, last)), "another game removed: nothing comes back");
        check(GameList.without(on, x -> x == second, new ArrayList<>(kept), x -> x != first).equals(List.of(other, last)), "its file is gone: it does not come back");
        check(GameList.without(List.of(first, second), x -> x == second, new ArrayList<>(kept), x -> true).equals(List.of(first)), "on the list already: once");
        check(GameList.without(on, x -> x == second || x == first, new ArrayList<>(kept), x -> true).equals(List.of(other, last)), "both removed");
        // a third copy after the second: each removal gives back the one before
        List<GameList.Replaced<E>> three = GameList.replaced(kept, third, List.of(second));
        l = GameList.without(List.of(third), x -> x == third, three, x -> true);
        check(l.equals(List.of(second)), "third removed: " + dirs(l));
        l = GameList.without(l, x -> x == second, three, x -> true);
        check(l.equals(List.of(first)) && three.isEmpty(), "second removed: " + dirs(l));
        // the first added again over the second: removing it gives the second back, and then there is none left to give
        List<GameList.Replaced<E>> again = GameList.replaced(kept, first, List.of(second));
        l = GameList.without(List.of(first), x -> x == first, again, x -> true);
        check(l.equals(List.of(second)), "the second comes back: " + dirs(l));
        check(GameList.without(l, x -> x == second, again, x -> true).isEmpty() && again.isEmpty(), "no circle");
        check(GameList.replaced(new ArrayList<>(), first, List.of(new E(t, "/g//first.nup", 1, true))).isEmpty(), "the same file added again replaces nothing");
        List<GameList.Replaced<E>> many = new ArrayList<>();
        for (int i = 0; i < 100; i++) many = GameList.replaced(many, new E(t, "/n/" + i, 1, true), List.of(new E(t, "/o/" + i, 1, true)));
        check(many.size() == 64 && many.get(63).was.dir.equals("/o/99"), "a limit, the newest stay");
    }

    public static void main(String[] a) throws Exception {
        if (a.length > 0 && a[0].equals("replaced")) { replaced(); System.out.println("ok " + n); return; }
        if (a.length > 0 && a[0].equals("remakeoffer")) { remakeOffer(new File(a[1])); System.out.println("ok " + n); return; }
        if (a.length > 0 && a[0].equals("registered")) {
            Profile.registry = new File(a[1]);
            String key = Profile.dumpKey(new File(a[2]), a[3]);
            check(Profile.of(a[3]).generated && Profile.forBuild(a[3], key).shaderTotal == 3, "new process reads registered title and build stamp");
            return;
        }
        if (a.length > 0 && a[0].equals("real")) { real(a); return; }
        File repo = new File(a[0]), run = new File(a[1]);
        String python = a[2];
        buildCheck(repo, run, python);
        layouts(repo, run, python);
        romfsChecks(repo, run, python);
        romfsKeyChecks(run);
        gameList(run);
        generated(repo, new File(run, "switch"), python, "0100000000CA0000");
        generated(repo, new File(run, "switch2"), python, "0400000000CA0000");
        program1(new File(run, "program1"));
        unlistedVersion(repo, new File(run, "unlisted-version"), python);
        System.out.println("ok " + n);
    }

    /**
     * 3DECKER-NX: a library of this version made from older tables of the profile (game.tsv remake_offer, Profile column 36): the game plays with it and the new one is
     * offered, nothing starts by itself; "Not now" holds for these tables alone. Without the row the same library keeps the game waiting, as before
     */
    static void remakeOffer(File dir) throws Exception {
        String tid = "0400000000CB0000";
        Profile p = Profile.curated(tid);
        File lib = new File(dir, "shaders/v-c0ffee000001/dmsh_vk.lib");
        check(p.shaderTotal == 5 && p.shaderInputs.equals("0123456789ab") && p.remakeOffer.equals("123456abcdef"), "the row's column: " + p.remakeOffer);
        check(Pack.remakeOffered(dir, tid) == null && Pack.playableLibrary(dir, tid) == null && Pack.offerId(dir, tid).equals("c0ffee000001"), "no library, no offer");
        write(lib, library(tid, 5));
        check(Pack.libraryProblem(dir, tid) != null && lib.equals(Pack.remakeOffered(dir, tid)) && lib.equals(Pack.playableLibrary(dir, tid)), "older tables: the library plays");
        check(Pack.shaderUpdateAvailable(dir, tid, null) && !Pack.deltaAutomatic(dir, tid, null), "the new one is offered and does not start by itself");
        check(Pack.offerId(dir, tid).equals("c0ffee000001 0123456789ab"), "a Not now of this version alone does not hide it");
        p.remakeOffer = "";
        check(Pack.libraryProblem(dir, tid) != null && Pack.playableLibrary(dir, tid) == null && !Pack.shaderUpdateAvailable(dir, tid, null), "without the row: it waits for its library");
        p.remakeOffer = "123456abcdef";
        // a profile without shader tables: any library of the game is current, unless the row offers one made with its keys as they are now
        tid = "0400000000CC0000"; p = Profile.curated(tid); dir = new File(dir, "no-tables"); lib = new File(dir, "shaders/v-c0ffee000001/dmsh_vk.lib");
        write(lib, library(tid, 5)); write(new File(lib.getParentFile(), "inputs.tsv"), "game\t" + tid + "\ninputs\t123456abcdef\n");
        check(p.shaderTotal == 0 && p.remakeOffer.equals("older") && Pack.libraryProblem(dir, tid) != null && lib.equals(Pack.playableLibrary(dir, tid))
                && Pack.shaderUpdateAvailable(dir, tid, null), "made before: it plays, the new one is offered");
        write(new File(lib.getParentFile(), "profile.tsv"), "inputs\t0123456789ab\n");
        check(Pack.libraryProblem(dir, tid) == null && Pack.playableLibrary(dir, tid) == null && !Pack.shaderUpdateAvailable(dir, tid, null), "made with these keys: nothing to offer");
        p.remakeOffer = "";
        Files.delete(new File(lib.getParentFile(), "profile.tsv").toPath());
        check(Pack.libraryProblem(dir, tid) == null && !Pack.shaderUpdateAvailable(dir, tid, null), "without the row: as before");
    }

    /** FIX2's npdm for a 64-bit program, as DumpLayout.discover asks */
    static void aarch64(File exefs) throws IOException {
        byte[] meta = npdm(FIX2);
        meta[0xc] = 1;
        write(new File(exefs, "main.npdm"), meta);
    }

    /**
     * 3DECKER-NX: a version of a listed game that its profile does not list (Profile.accept, after Asterwake c77d0fd6d and e18edf516). Refused until the player says yes;
     * then a game without a profile: its own build key, pack and work folders, and nothing of the profile. The listed version keeps its profile all along: before
     * the yes, after it, and with both packs there
     */
    static void unlistedVersion(File repo, File run, String python) throws Exception {
        Profile.registry = new File(run, "registry");
        File title = new File(Profile.registry, FIX2);
        File known = new File(run, "known"), other = new File(run, "other"), both = new File(run, "both");
        version(new File(known, "base"), FIX2, 11, true);
        version(new File(other, "base"), FIX2, 10, true);
        version(new File(other, "updates/65537"), FIX2, 12, true);
        aarch64(new File(other, "updates/65537/exefs"));
        version(new File(both, "base"), FIX2, 11, true);
        version(new File(both, "updates/65537"), FIX2, 12, true);
        aarch64(new File(both, "updates/65537/exefs"));
        File otherNup = nup(repo, other, alone(run, other), python);
        Pack p0 = pack(new File(run, "pack-known"), FIX2, "0", "main=" + id(11), "sdk=" + id(3));

        // before any yes: as always, and looking at a dump registers nothing
        DumpLayout.Found k = DumpLayout.find(known), o = DumpLayout.find(other);
        check(k.error == null && k.version == 0 && k.build == 0 && k.profile == null && !k.untested, "known version: " + k.error);
        check(o.otherBuild && o.error != null && !title.exists(), "unknown version: asked first, nothing written: " + o.error);
        check(!Profile.of(FIX2).generated && p0.host() == Profile.curated(FIX2), "the title's profile");

        for (File d : new File[] {other, otherNup}) {
            // the question's yes: the newest version, without the profile; until it is accepted nothing changes
            DumpLayout.Found f = DumpLayout.findUnlisted(d);
            check(f.error == null && f.untested && !f.otherBuild && f.version == 65537 && f.profile.generated && f.profile.name.equals("Fixture Two") && f.buildIds.get("main").startsWith(id(12)),
                    d.getName() + ": accepted as untested: " + f.error);
            check(Profile.dumpKey(d, FIX2) == null && DumpLayout.find(d).otherBuild, d.getName() + ": the check alone is no yes");
            Profile.accept(d, f.profile);
            DumpLayout.Found again = DumpLayout.find(d);
            check(f.profile.buildKey.equals(Profile.dumpKey(d, FIX2)) && again.error == null && again.untested && again.profile.buildKey.equals(f.profile.buildKey), d.getName() + ": asked once: " + again.error);
            // nothing of the profile reaches it: no builds, addresses, plans, edits or settings of a listed version
            Profile own = Profile.forBuild(FIX2, f.profile.buildKey);
            check(own.generated && own.romfsChecks.isEmpty() && own.fpsProfileCaps.length == 0 && own.skipLayers.isEmpty() && !own.cheats && own.shaderInputs.isEmpty()
                    && !own.buildMap().containsKey(0L), d.getName() + ": no data of the profile");
        }
        check(Profile.fpsPlan(FIX2) == null, "a listed title's timing plan is never handed to the generic host");
        String key = Profile.dumpKey(other, FIX2);

        // the known version, with the other one there: its profile, its pack, its folders (dumpKey null: packs/<title>, <title>-work)
        k = DumpLayout.find(known);
        check(k.error == null && k.version == 0 && k.profile == null && !k.untested && Profile.dumpKey(known, FIX2) == null, "known version unchanged: " + k.error);
        check(p0.host() == Profile.curated(FIX2) && Pack.profileFor(p0.dir, FIX2) == Profile.curated(FIX2) && BuildCheck.build(p0, known).ok(), "known pack unchanged: " + BuildCheck.build(p0, known).detail);
        check(!Profile.of(FIX2).generated, "the title still has its profile");
        // a dump that holds a listed version is that version, whatever was said
        for (DumpLayout.Found f : new DumpLayout.Found[] {DumpLayout.find(both), DumpLayout.findUnlisted(both), DumpLayout.findUnlisted(known)})
            check(f.error == null && f.version == 0 && f.profile == null && !f.untested, "the listed version of a dump with both: " + f.error);

        // the other version's own pack: which host a pack is for is the pack's own answer
        Pack p1 = pack(new File(run, "pack-other"), FIX2, "65537", "main=" + id(12), "sdk=" + id(3));
        check(p1.host() == Profile.curated(FIX2) && BuildCheck.build(p1, other).kind == BuildCheck.Kind.UNSUPPORTED, "an older Try anyway's pack stays as it was: Play asks");
        DumpLayout.Found old = DumpLayout.find(other, true);
        check(old.error == null && old.untested && old.profile == null && old.version == 65537, "and its job goes on as it began: " + old.error);
        Files.write(new File(p1.dir, "pack.tsv").toPath(), ("source_build\tmain=" + id(12) + "\nsource_build\tsdk=" + id(3) + "\n").getBytes(StandardCharsets.US_ASCII), java.nio.file.StandardOpenOption.APPEND);
        p1 = Pack.read(p1.dir);
        check(key.equals(p1.generatedKey()) && p1.host().generated && Pack.host(p1.dir, FIX2).generated && BuildCheck.build(p1, other).ok() && BuildCheck.build(p1, otherNup).ok(),
                "the unknown version's pack plays: " + BuildCheck.build(p1, other).detail);
        check(!BuildCheck.build(p1, known).ok() && !BuildCheck.build(p0, other).ok(), "neither pack plays the other's dump");
        // the page or game open in this process
        Pack.use(p1.dir, FIX2);
        check(Profile.of(FIX2).generated && Pack.playableIdOf(other).equals(FIX2) && p0.host() == Profile.curated(FIX2), "the unknown version's page");
        Pack.use(p0.dir, FIX2);
        check(!Profile.of(FIX2).generated, "back at the known version");
        Pack.use(new File(run, "none"), FIX2);
        check(!Profile.of(FIX2).generated, "no pack: the title's profile");

        // the save is copied before the unknown version's first Play, once; never for the known one
        File save = new File(run, "saves/" + FIX2), backups = new File(run, "save-backups/" + FIX2);
        java.util.Set<String> done = java.util.Collections.emptySet();
        String b1 = VersionSave.build(p1.dir, FIX2);
        check(key.equals(b1) && VersionSave.build(p0.dir, FIX2) == null && VersionSave.build(new File(run, "none"), FIX2) == null, "only the unknown version's pack asks: " + b1);
        check(!VersionSave.due(done, b1, save), "no save folder: nothing to copy");
        check(save.mkdirs() && !VersionSave.due(done, b1, save), "an empty save: nothing to copy");
        write(new File(save, "slot/progress.bin"), "level 40");
        check(VersionSave.due(done, b1, save) && !VersionSave.due(done, null, save), "a save: copied first, for the unknown version alone");
        write(new File(run, "a-file"), "x");
        try { SaveStore.backup(save, new File(run, "a-file/" + FIX2), "20261228-210000"); check(false, "a copy into a place that cannot be made"); } catch (IOException e) { n++; }
        check(VersionSave.due(done, b1, save) && new String(Files.readAllBytes(new File(save, "slot/progress.bin").toPath()), StandardCharsets.UTF_8).equals("level 40"),
                "a copy that failed: the save as it was, and still due");
        SaveStore.Backup copy = SaveStore.backup(save, backups, "20261228-210001");
        done = VersionSave.with(done, b1, save);
        check(!VersionSave.due(done, b1, save) && VersionSave.due(done, b1, new File(save.getPath())) == false, "once");
        File user2 = new File(run, "saves/" + FIX2 + "_user_2");
        write(new File(user2, "slot/progress.bin"), "level 3");
        check(VersionSave.due(done, b1, user2) && VersionSave.due(done, "131072-" + b1.substring(b1.indexOf('-') + 1), save), "another user's save and another build have their own first time");
        write(new File(save, "slot/progress.bin"), "written by the unknown version");
        check(SaveStore.list(backups).size() == 1, "Restore saves lists it");
        SaveStore.restore(copy.dir, save, backups, "20261228-210002");
        check(new String(Files.readAllBytes(new File(save, "slot/progress.bin").toPath()), StandardCharsets.UTF_8).equals("level 40"), "and brings the progress back");

        // another unlisted version in the same dump: asked again
        write(new File(other, "updates/65537/exefs/main"), nso(13, 4109));
        check(DumpLayout.find(other).otherBuild && !BuildCheck.build(p1, other).ok(), "a further version is asked about");
        // an app version whose profile lists the build: the profile's again
        write(new File(title, key + "/import.tsv"), "Fixture Two\n65537 main=" + id(11) + " sdk=" + id(3) + "\n");
        check(!Profile.unlisted(FIX2, key) && Profile.dumpKey(otherNup, FIX2) == null && p1.host() == Profile.curated(FIX2), "a build the app has learnt is its profile's");
        Profile.registry = null;
    }

    /**
     * A Switch 2 Edition's program 1 without a profile of its own (Edition, Ondevice.prepareProgram): DumpLayout.find with program 1 takes its title ID, its
     * version (the update folder that holds it, as pack_android.py --program packs it) and its own modules, and registers that build for the generic host; the
     * pack --program 1 makes (pack.tsv's version that version, its program and application rows) is of that build key, and BuildCheck checks it against
     * program 1's folder, not program 0's newest version. Program 0 is found as before; a dump without program 1 is refused
     */
    static void program1(File run) throws Exception {
        Profile.registry = new File(run, "registry");
        String app = "0100000000CB0000", p1 = "0400000000CB0001";
        File dump = new File(run, "edition"), prog = new File(dump, "updates/65536/program/1");
        version(new File(dump, "base/program/0"), app, 16, true);
        version(prog, p1, 17, true);
        byte[] meta = npdm(p1);
        meta[0xc] = 1;   // AArch64
        write(new File(prog, "exefs/main.npdm"), meta);
        DumpLayout.Found f = DumpLayout.find(dump, false, 1);
        check(f.error == null && f.titleId.equals(p1) && f.version == 65536 && f.buildIds.keySet().equals(new java.util.HashSet<>(List.of("main", "sdk")))
                && f.buildIds.get("main").startsWith(id(17)) && f.profile.generated && f.profile.buildKey.equals(Profile.dumpKey(dump, p1)), "program 1 on the generic host: " + f.error);
        check(DumpLayout.find(dump).titleId.equals(app) && Profile.dumpKey(dump, app) == null, "program 0 found as before, not registered by program 1");
        Pack pack = pack(new File(run, "edition-pack"), p1, "65536", "main=" + id(17), "sdk=" + id(3));
        Files.write(new File(pack.dir, "pack.tsv").toPath(), ("source_build\tmain=" + id(17) + "\nsource_build\tsdk=" + id(3) + "\nprogram\t1\napplication\t" + app + "\n")
                .getBytes(StandardCharsets.US_ASCII), java.nio.file.StandardOpenOption.APPEND);
        pack = Pack.read(pack.dir);
        check(pack.program == 1 && f.profile.buildKey.equals(pack.generatedKey()) && Pack.profileFor(pack.dir, p1) != null, "the --program 1 pack is of the registered build");
        BuildCheck.Result b = BuildCheck.build(pack, dump);
        check(b.ok(), "program 1's pack fits program 1's folder: " + b.kind + " " + b.detail);
        File plain = new File(run, "no-edition");
        version(new File(plain, "base"), app, 16, true);
        String none = DumpLayout.find(plain, false, 1).error;
        check(none != null && none.contains("no program 1"), "a dump without program 1: " + none);
        Profile.registry = null;
    }

    static void generated(File repo, File run, String python, String tid) throws Exception {
        Profile.registry = new File(run, "registry");
        check(!Profile.canGenerate("0200000000CA0000") && !Profile.canGenerate("0100000000CA000G"), "invalid program IDs");
        File dump = new File(run, "unlisted"), base = new File(dump, "base"), upd = new File(dump, "updates/65536");
        version(base, tid, 16, true);
        byte[] meta = npdm(tid);
        check(DumpLayout.find(dump).error.contains("32-bit") && Profile.of(tid) == null, "invalid architecture cannot register");
        meta[0xc] = 1;
        System.arraycopy("Fixture".getBytes(StandardCharsets.US_ASCII), 0, meta, 0x20, 7);
        write(new File(base, "exefs/main.npdm"), meta);
        write(new File(base, "exefs/rtld"), nso(19, 512));
        DumpLayout.Found initial = DumpLayout.find(dump);
        check(initial.error == null && initial.profile.generated && initial.profile.status.equals("bring-up"), "new title is provisional: " + initial.error);
        check(initial.profile.prepareOnImport(0) && initial.profile.shaderInputs.isEmpty(), "full Prepare before shader discovery");
        File nup = nup(repo, dump, new File(run, "unlisted.nup"), python);
        DumpLayout.Found fromNup = DumpLayout.find(nup);
        check(fromNup.error == null && fromNup.profile.buildKey.equals(initial.profile.buildKey), "NUP and folder agree: " + fromNup.error);
        File picked = new File(run, "app-storage/picked.nup");
        Nup.opener = new Nup.Opener() {
            public boolean owns(File file) { return file.equals(picked); }
            public Nup.Source open(File file) throws IOException {
                java.io.RandomAccessFile input = new java.io.RandomAccessFile(nup, "r");
                return new Nup.Source(input.getChannel(), input.length(), "picked-test.nup", input);
            }
        };
        try {
            DumpLayout.Found fromPicker = DumpLayout.find(picked);
            check(!picked.exists() && fromPicker.error == null && fromPicker.profile.buildKey.equals(initial.profile.buildKey), "document picker uses descriptor-only path: " + fromPicker.error);
        } finally { Nup.opener = null; }
        check(Profile.of(tid).name.equals("Fixture") && Profile.of(tid).generated, "registry lookup without dump discovery");
        Pack pack = pack(new File(run, "generated-pack"), tid, "0", "main=" + id(16), "sdk=" + id(3));
        check(Pack.profileFor(pack.dir, tid) == null, "no source manifest cannot resolve a generated pack");
        Files.write(new File(pack.dir, "pack.tsv").toPath(), ("source_build\tmain=" + id(16) + "\nsource_build\tsdk=" + id(3)
                + "\nsource_build\trtld=" + id(19) + "\n").getBytes(StandardCharsets.US_ASCII), java.nio.file.StandardOpenOption.APPEND);
        pack = Pack.read(pack.dir);
        check(initial.profile.buildKey.equals(pack.generatedKey()) && BuildCheck.build(pack, dump).ok(), "all source modules identify the pack, including the unloaded rtld");
        for (String m : pack.modules) write(new File(pack.dir, m + ".android.key"), "k");
        write(new File(pack.dir, ".rewrite-" + pack.modules[0] + "/" + pack.modules[0] + ".patched.bin"), "new");
        check(pack.modules.length > 0 && pack.unfinishedModule() == null, "a rewrite beside the old code leaves it whole");
        File swapping = new File(pack.dir, Pack.SWAPPING);
        write(swapping, "");
        check(pack.modules[0].equals(pack.unfinishedModule()), "code that is being replaced is not whole");
        Files.delete(swapping.toPath());
        check(pack.unfinishedModule() == null, "and is again once it is all there");
        File stamp = new File(new File(initial.profile.gamesDir, tid), "split.tsv");
        write(stamp, "game\t" + tid + "\ninputs\t123456abcdef\ncount\t3\n");
        check(Pack.profileFor(pack.dir, tid).shaderTotal == 3 && Profile.of(tid).shaderInputs.isEmpty(), "shader metadata belongs only to its build");
        File lib = new File(pack.dir, "shaders/v-c0ffee000001/dmsh_vk.lib"), lost = new File(lib.getParentFile(), "failed.tsv");
        write(lib, library(tid, 2));
        check(Pack.libraryProblem(pack.dir, tid) != null && Pack.incomplete(pack.dir, tid) == null, "a library that lacks a shader of the search with no word about it is refused");
        write(lost, "00000000000000bb\tps\ttranslation failed\tbad code\n");
        check(Pack.libraryProblem(pack.dir, tid) == null && Pack.incomplete(pack.dir, tid).contains("read: 0") && Pack.incomplete(pack.dir, tid).contains("translated: 1"),
                "one that says which shader did not build plays, and the player is told: " + Pack.libraryProblem(pack.dir, tid));
        // Try anyway with most of the set missing (12 of 20): the finished pack is current each time it is asked, so no opening offers to prepare it again
        StringBuilder rows = new StringBuilder();
        for (int i = 0; i < 12; i++) rows.append(String.format("%016x\tps\ttranslation failed\tbad code\n", i));
        write(stamp, "game\t" + tid + "\ninputs\t123456abcdef\ncount\t20\n");
        write(lib, library(tid, 8)); write(lost, rows.toString());
        for (int open = 0; open < 2; open++)
            check(Pack.libraryProblem(pack.dir, tid) == null && Pack.incomplete(pack.dir, tid).contains("translated: 12"), "12 of 20 left out by choice: plays, counted: " + Pack.libraryProblem(pack.dir, tid));
        write(lib, library(tid, 7));
        check(Pack.libraryProblem(pack.dir, tid) != null, "a shader that is neither in the library nor listed still counts as missing");
        write(lib, library(tid, 2)); write(lost, "00000000000000bb\tps\ttranslation failed\tbad code\n");
        write(stamp, "game\t" + tid + "\ninputs\t123456abcdef\ncount\t3\nunreadable\t2\n");
        check(Pack.incomplete(pack.dir, tid).contains("read: 2") && !Pack.asksAll(pack.dir, tid), "what the search could not read is counted: " + Pack.incomplete(pack.dir, tid));
        Files.delete(lost.toPath()); Files.delete(lib.toPath());
        write(stamp, "game\t" + tid + "\ninputs\t123456abcdef\ncount\t0\nunreadable\t1\n");
        check(Pack.asksAll(pack.dir, tid) && "123456abcdef".equals(Pack.profileFor(pack.dir, tid).shaderInputs) && Pack.libraryProblem(pack.dir, tid) != null
                && Pack.shadersOnDemand(pack.dir, tid, null) && Pack.incomplete(pack.dir, tid).contains("found no shaders"), "a finished search that found no shader: the layer has its inputs and Play is not held back");
        write(stamp, "game\t" + tid + "\ninputs\t123456abcdef\ncount\t0\n");
        check(!Pack.asksAll(pack.dir, tid) && !Pack.shadersOnDemand(pack.dir, tid, null), "an empty search that does not say it is unfinished is none");
        write(stamp, "game\t" + tid + "\ninputs\t123456abcdef\ncount\t3\n");
        Process fresh = new ProcessBuilder(new File(System.getProperty("java.home"), "bin/java").getPath(), "-cp", System.getProperty("java.class.path"),
                GameListJvmTest.class.getName(), "registered", Profile.registry.getPath(), nup.getPath(), tid).inheritIO().start();
        check(fresh.waitFor() == 0, "fresh process lookup");
        damaged(pack.dir, tid, initial.profile.buildKey, stamp);
        if (!Profile.switch2(tid)) {
            File dual = new File(run, "edition");
            String edition = "0400000000CA0001";
            version(new File(dual, "base/program/0"), tid, 16, true);
            write(new File(dual, "base/program/0/exefs/main.npdm"), meta);
            version(new File(dual, "base/program/1"), edition, 17, true);
            check(Pack.playableIdOf(dual).equals(edition), "a registered generic base does not displace an Edition card");
            check(Profile.notIncluded(tid, null).equals(DumpLayout.find(dual).error) && Profile.dumpKey(dual, tid) == null,
                    "a program 1 card cannot prepare a program 0 pack");
        }
        version(upd, tid, 18, false);
        write(new File(upd, "exefs/main.npdm"), meta);
        DumpLayout.Found update = DumpLayout.find(dump);
        check(update.error == null && update.version == 65536 && !update.profile.buildKey.equals(initial.profile.buildKey), "update uses its own profile");
        check(!BuildCheck.build(pack, dump).ok() && BuildCheck.build(pack, nup).ok(), "older pack still matches the older dump only");
        // 3DECKER-NX: the same update as a .nup beside the .nup the pack was made from: the pack goes on until the player prepares the game again
        File shelf = new File(run, "shelf"), alone = new File(shelf, "alone.nup"), beside = new File(shelf, "beside.nup");
        Files.createDirectories(shelf.toPath());
        Files.copy(nup.toPath(), alone.toPath());
        check(DumpLayout.find(alone).version == 0 && BuildCheck.build(pack, alone).ok(), "prepared from the .nup alone");
        File files = new File(upd, "romfs/b.txt");   // an update .nup holds the whole RomFS (NUP.md); this dump's has the base's otherwise
        write(files, "update\n");
        Process packer = new ProcessBuilder(python, new File(repo, "dm/tools/nup_pack.py").getPath(), dump.getPath(), beside.getPath(), "--raw", "--only", "update").redirectErrorStream(true).start();
        String said = new String(packer.getInputStream().readAllBytes(), StandardCharsets.UTF_8);
        check(packer.waitFor() == 0, "nup_pack.py: " + said);
        Files.delete(files.toPath()); Files.delete(files.getParentFile().toPath());
        check(DumpLayout.newest(alone) == 65536 && DumpLayout.newestOwn(alone) == 0, "the update is found beside it");
        check(BuildCheck.build(pack, alone).ok(), "an update beside it does not stop the prepared game: " + BuildCheck.build(pack, alone).message);
        check(DumpLayout.find(alone, false, 0, DumpLayout.played(pack, alone)).version == 0 && BuildCheck.build(pack, alone).ok(), "an automatic update keeps the pack's version");
        check(DumpLayout.moves(pack, alone, 65536) && DumpLayout.find(alone).version == 65536, "Prepare takes the update");
        check(update.profile.shaderInputs.isEmpty() && Profile.forBuild(tid, initial.profile.buildKey).shaderTotal == 3, "different versions cannot borrow inputs");
        write(new File(upd, "exefs/sdk"), nso(21, 512));
        DumpLayout.Found changed = DumpLayout.find(dump);
        check(!changed.profile.buildKey.equals(update.profile.buildKey), "same main and version with a different SDK identifies a different build");
        write(new File(upd, "exefs/sdk"), new byte[0]);
        check(DumpLayout.find(dump).error.contains("Truncated"), "a malformed module fails import");
        write(new File(upd, "exefs/main.npdm"), npdm(FIX_TID));
        check(DumpLayout.find(dump).error.contains("another title"), "version title mismatch refused");
        check(!Profile.of("040074A01BF12000").generated, "curated profile wins");
        Profile.registry = null;
    }

    static void buildCheck(File repo, File run, String python) throws Exception {
        File d1 = dump(new File(run, "Game"), 2), d2 = dump(new File(run, "GameOther"), 9);
        File n1 = nup(repo, d1, new File(run, "Game.nup"), python), n2 = nup(repo, d2, new File(run, "GameOther.nup"), python);
        Pack p = pack(new File(run, "pack"), FIX_TID, "65536", "main=" + id(2), "sdk=" + id(3));

        // The pack fits the folder and the .nup made from it (the card's "Pack is for another build" for a .nup game)
        check(BuildCheck.build(p, d1).ok(), "folder: " + BuildCheck.build(p, d1).detail);
        BuildCheck.Result r = BuildCheck.build(p, n1);
        check(r.ok(), ".nup: " + r.kind + " " + r.detail);
        check(PackCheck_buildEquivalent(p, n1) == null, "PackCheck.build's message for a fitting .nup is null");

        // Another build: the kind, the label, and every module that differs with both IDs in the detail
        r = BuildCheck.build(p, n2);
        check(r.kind == BuildCheck.Kind.OTHER_BUILD, "other build: " + r.kind);
        check("Pack is for another build".equals(r.label()), r.label());
        check(r.detail.contains("main: pack " + id(2).substring(0, 16)) && r.detail.contains("game " + id(9).substring(0, 16)) && !r.detail.contains("sdk"), r.detail);
        check(r.message.contains("Build IDs that differ: main"), r.message);
        Pack both = pack(new File(run, "pack2"), FIX_TID, "65536", "main=" + id(4), "sdk=" + id(5));
        r = BuildCheck.build(both, d1);
        check(r.kind == BuildCheck.Kind.OTHER_BUILD && r.detail.contains("main: pack " + id(4).substring(0, 16)) && r.detail.contains("sdk: pack " + id(5).substring(0, 16)) && r.detail.contains("updates/65536/exefs/sdk"), r.detail);

        // A version the dump does not have: another kind and label, not "another build"
        Pack later = pack(new File(run, "pack3"), FIX_TID, "131072", "main=" + id(7));   // (a build the dump has under another number would be found there: sameBuildOtherVersion)
        r = BuildCheck.build(later, n1);
        check(r.kind == BuildCheck.Kind.MISSING && r.detail.contains("update/131072/exefs/main") && !r.label().contains("another build"), r.kind + " " + r.detail);
        r = BuildCheck.build(later, d1);
        check(r.kind == BuildCheck.Kind.MISSING, "folder missing: " + r.kind);

        // The base game's build (version 0: base/exefs, a .nup's base package), which the profile does not support: unsupported, said with the versions
        Pack base = pack(new File(run, "pack4"), FIX_TID, "0", "main=" + id(1));
        r = BuildCheck.build(base, n1);
        check(r.kind == BuildCheck.Kind.UNSUPPORTED && r.detail.contains("app supports 65536"), r.kind + " " + r.detail);

        // A damaged .nup: unreadable, not "another build"
        File bad = new File(run, "Bad.nup");
        byte[] b = Files.readAllBytes(n1.toPath());
        b[0x20] ^= 1;   // the TOC's SHA-256
        Files.write(bad.toPath(), b);
        r = BuildCheck.build(p, bad);
        check(r.kind == BuildCheck.Kind.UNREADABLE && r.detail.contains("SHA-256"), r.kind + " " + r.detail);

        // The game key: a folder and its .nup are one game; another update build is another
        String k1 = BuildCheck.gameKey(d1, FIX_TID), kn = BuildCheck.gameKey(n1, FIX_TID), k2 = BuildCheck.gameKey(d2, FIX_TID);
        check(k1 != null && k1.equals(FIX_TID + ":65536:" + id(2)), "folder key " + k1);
        check(k1.equals(kn), "nup key " + kn + " vs " + k1);
        check(!k1.equals(k2) && k2.equals(BuildCheck.gameKey(n2, FIX_TID)), "other key " + k2);
        check(BuildCheck.gameKey(new File(run, "none"), FIX_TID) == null, "no dump: no key");
        File baseOnly = new File(run, "BaseOnly");
        write(new File(baseOnly, "base/exefs/main"), nso(1, 4096));
        check((FIX_TID + ":0:" + id(1)).equals(BuildCheck.gameKey(baseOnly, FIX_TID)), "base-only key " + BuildCheck.gameKey(baseOnly, FIX_TID));
    }

    /** PackCheck.build is BuildCheck.build's message (PackCheck itself needs Android: its one line is repeated here) */
    static String PackCheck_buildEquivalent(Pack p, File game) { return BuildCheck.build(p, game).message; }

    static void gameList(File run) throws Exception {
        // One name per file: the shared storage's aliases, "//", a trailing '/', a symbolic link
        check(GameList.samePath("/sdcard/Switch2/nup-test/DKB.nup", "/storage/emulated/0/Switch2/nup-test/DKB.nup"), "alias");
        check(GameList.samePath("/storage/emulated/0/Switch2//DonkeyKongBananza/", "/storage/self/primary/Switch2/DonkeyKongBananza"), "slashes");
        check(!GameList.samePath("/storage/emulated/0/Switch2/A", "/storage/emulated/0/Switch2/B"), "two files");
        File real = new File(run, "linked/real"), link = new File(run, "link");
        real.mkdirs();
        Files.createSymbolicLink(link.toPath(), real.toPath());
        check(GameList.samePath(link.getPath(), real.getPath() + "/"), "link");

        // matches: the same file, or the same title and build; another title with the same key, or an unknown key, is not
        Map<String, String> keys = new HashMap<>();
        keys.put("/storage/emulated/0/Switch2/DonkeyKongBananza", "DKB:458752:e25c");
        keys.put("/storage/emulated/0/Switch2/nup-test/DKB.nup", "DKB:458752:e25c");
        keys.put("/storage/emulated/0/Switch2/old/DKB", "DKB:0:a1dd");
        keys.put("/storage/emulated/0/Switch2/MKW.nup", "MKW:0:d00e");
        List<E> list = new ArrayList<>(List.of(
                new E("040074A01BF12000", "/storage/emulated/0/Switch2/DonkeyKongBananza", 0, false),
                new E("0400C3F00006E000", "/sdcard/Switch2/MKW.nup", 0, false)));
        java.util.function.Function<E, String> keyOf = e -> keys.get(Frontend.normal(e.dir));
        check(GameList.matches(list, "040074A01BF12000", "/sdcard/Switch2/nup-test/DKB.nup", "DKB:458752:e25c", keyOf).equals(List.of(0)), "same build");
        check(GameList.matches(list, "0400C3F00006E000", "/storage/emulated/0/Switch2/MKW.nup/", null, keyOf).equals(List.of(1)), "same file, key unknown");
        check(GameList.matches(list, "040074A01BF12000", "/storage/emulated/0/Switch2/old/DKB", "DKB:0:a1dd", keyOf).isEmpty(), "another build is not matched");
        check(GameList.matches(list, "0400C3F00006E000", "/x", "DKB:458752:e25c", keyOf).isEmpty(), "another title with the same key");
        check(GameList.others(list, "040074A01BF12000", "/storage/emulated/0/Switch2/old/DKB", "DKB:0:a1dd", keyOf).equals(List.of(0)), "another dump: asked");
        check(GameList.others(list, "040074A01BF12000", "/sdcard/Switch2/nup-test/DKB.nup", "DKB:458752:e25c", keyOf).isEmpty(), "the same build: not asked");

        // collapse: the four cards of DKB, MKW, DKB, MKW (a folder and its .nup, two spellings of one .nup) become two; the ready one is kept
        List<E> four = List.of(
                new E("040074A01BF12000", "/storage/emulated/0/Switch2/DonkeyKongBananza", 5, false),
                new E("0400C3F00006E000", "/storage/emulated/0/Switch2/MKW.nup", 0, false),
                new E("040074A01BF12000", "/storage/emulated/0/Switch2/nup-test/DKB.nup", 1, true),
                new E("0400C3F00006E000", "/sdcard/Switch2/MKW.nup", 0, true));
        List<E> two = GameList.collapse(four, keyOf, e -> e.ready);
        check(two.size() == 2 && two.get(0) == four.get(2) && two.get(1) == four.get(3), "ready kept: " + two);
        // none ready: the one played last; same time: the one added last
        List<E> none = List.of(four.get(0), new E("040074A01BF12000", "/sdcard/Switch2/nup-test/DKB.nup", 1, false));
        check(GameList.collapse(none, keyOf, e -> e.ready).equals(List.of(none.get(0))), "used kept");
        List<E> tie = List.of(new E("0400C3F00006E000", "/storage/emulated/0/Switch2/MKW.nup", 0, false), new E("0400C3F00006E000", "/sdcard/Switch2/MKW.nup", 0, false));
        check(GameList.collapse(tie, keyOf, e -> e.ready).equals(List.of(tie.get(1))), "latest kept");
        // another build of one title, and entries whose build cannot be told, stay
        List<E> keep = List.of(four.get(0), new E("040074A01BF12000", "/storage/emulated/0/Switch2/old/DKB", 0, false), new E("040074A01BF12000", "/gone/a", 0, false),
                new E("040074A01BF12000", "/gone/b", 0, false));
        check(GameList.collapse(keep, keyOf, e -> e.ready).size() == 4, "nothing merged");
        // transitive: a folder, its .nup by one spelling and by another
        List<E> chain = List.of(four.get(0), four.get(2), new E("040074A01BF12000", "/sdcard/Switch2/nup-test//DKB.nup", 9, false));
        check(GameList.collapse(chain, keyOf, e -> e.ready).equals(List.of(chain.get(1))), "transitive");
    }

    static void real(String[] a) throws Exception {
        File game = new File(a[1]), run = new File(a[2]);
        String[] builds = java.util.Arrays.copyOfRange(a, 5, a.length);
        Pack p = pack(new File(run, "realpack"), a[3], a[4], builds);
        BuildCheck.Result r = BuildCheck.build(p, game);
        String k = BuildCheck.gameKey(game, a[3]);
        if (!r.ok()) { System.out.println("real " + r.kind + ": " + r.detail + " | " + r.message); System.exit(1); }
        DumpLayout.Found f = DumpLayout.find(game);   // what Prepare checks: the layout, the build, the RomFS (romfs_check)
        if (f.error != null || f.version != Long.parseLong(a[4])) { System.out.println("real find: " + f.version + " " + f.error); System.exit(1); }
        System.out.println("real ok key=" + k);
    }
}
