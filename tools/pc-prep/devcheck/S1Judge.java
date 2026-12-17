package dev.nxnative.android;

import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.HashMap;
import java.util.Map;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

/**
 * tools/pc-prep/devcheck: the Switch 1 launcher's own pack checks, compiled from the APK's commit, run on a pack made on the PC, without Android:
 * Pack.read, Pack.unfinishedModule, PackCheck.build (BuildCheck.build), PackCheck.shaders (Pack.libraryProblem), PackFind.shaderTier, and PackCheck.codeNow's
 * key check (RewriteKey.Accepts with the APK's tools.zip files, as PackCheck.tools picks them; a bundled-kits APK). Prints one line a check, exit 1 on a failure.
 * Usage: S1Judge <pack dir> <game .nup or folder> <APK's assets/pack/tools.zip> <key cache file>
 */
public final class S1Judge {
    static int bad = 0;
    static void say(String what, String problem) {
        if (problem == null) System.out.println("PASS " + what);
        else { System.out.println("FAIL " + what + ": " + problem); bad++; }
    }

    public static void main(String[] a) throws Exception {
        File dir = new File(a[0]), game = new File(a[1]);
        Pack p;
        try { p = Pack.read(dir); } catch (IOException e) { say("Pack.read", e.getMessage()); System.exit(1); return; }
        say("Pack.read (format, target, modules' patched.bin): " + p.titleId + " " + p.name + " v" + p.version + " made_by '" + p.madeBy + "'", null);
        String id = Pack.titleIdOf(game);
        String playable = Pack.playableIdOf(game);
        say("game's playable title " + playable + " = pack's", playable.equals(p.titleId) ? null : "the launcher's card is " + playable);
        say("Profile.of in this APK", Profile.of(p.titleId) != null ? null : "no profile (Profile.missing: " + Profile.missing(p.titleId, null) + ")");
        say("Pack.unfinishedModule", p.unfinishedModule() == null ? null : p.unfinishedModule() + ".android.key missing");
        say("PackCheck.build (BuildCheck.build: the game's build = the pack's, a build the APK supports)", BuildCheck.build(p, game).message);
        say("PackCheck.shaders (Pack.libraryProblem)", Pack.libraryProblem(dir, p.titleId));
        int tier = PackFind.shaderTier(dir, p.titleId, Pack.isDump(game));
        say("PackFind.shaderTier READY", tier == PackFind.READY ? null : "tier " + tier);
        say("Pack.madeByApp", p.madeByApp() ? null : "made_by '" + p.madeBy + "'");
        // PackCheck.codeNow without a Context
        Map<String, byte[]> t = new HashMap<>();
        try (ZipInputStream z = new ZipInputStream(new FileInputStream(a[2]))) {
            ZipEntry e;
            while ((e = z.getNextEntry()) != null) {
                String n = e.getName();
                boolean want = n.startsWith("dm/tools/") && n.indexOf('/', 9) < 0 || n.startsWith(RewriteKey.EQUIV) && n.indexOf('/', RewriteKey.EQUIV.length()) < 0
                        || n.startsWith("dm/games/") && (n.endsWith("/patches.py") || n.endsWith("/patches.tsv") || n.endsWith("/game.tsv"));
                if (want && !e.isDirectory()) t.put(n, z.readAllBytes());
            }
        }
        String gd = "dm/games/" + p.titleId + "/";
        if (!t.containsKey(gd + "game.tsv")) say("code: the APK's tools have the game's game.tsv", "no " + gd + "game.tsv");
        byte[] packGt = new File(dir, "game.tsv").isFile() ? Files.readAllBytes(new File(dir, "game.tsv").toPath()) : null;
        KeyCache cache = new KeyCache(new File(a[3]));
        for (String m : p.modules) {
            File kf = new File(dir, m + ".android.key");
            BuildCheck.Mod nso = BuildCheck.mod(game, p.gameVersion(game), m);
            if (!kf.isFile() || !nso.exists()) { say("code " + m, "no key file or no module in the game"); continue; }
            String have = new String(Files.readAllBytes(kf.toPath()), StandardCharsets.UTF_8).trim();
            RewriteKey.Accepts ok = new RewriteKey.Accepts(cache, nso::source, t, BuildConfig.NX_REWRITER.split(" "), gd, m, nso::hash, packGt);
            say("code " + m + ": key = this APK's rewriter's (RewriteKey.Accepts)", ok.test(have) ? null : "key " + have + " is not this APK's");
            Profile prof = Profile.of(p.titleId);
            if (prof != null) for (String v : prof.variants.split(",")) {
                int eq = v.indexOf('='); if (eq <= 0) continue;
                String name = v.substring(0, eq);
                File vk = new File(new File(dir, name), m + ".android.key");
                if (!vk.isFile()) { say("variant " + name + " " + m, "no key"); continue; }
                String vh = new String(Files.readAllBytes(vk.toPath()), StandardCharsets.UTF_8).trim(), suffix = " variant=" + name;
                say("variant " + name + " " + m, vh.endsWith(suffix) && ok.test(vh.substring(0, vh.length() - suffix.length())) ? null : "stale key");
            }
        }
        byte[] gt = t.get(gd + "game.tsv");
        if (gt != null && new String(gt, StandardCharsets.UTF_8).replace("\r", "").contains("\nue_ui_layout\t"))
            say("ui_shape row (ue_ui_layout profile)", p.uiShape.isEmpty() ? "no ui_shape row" : null);
        System.out.println(bad == 0 ? "ALL PASS" : bad + " FAILED");
        System.exit(bad == 0 ? 0 : 1);
    }
}
