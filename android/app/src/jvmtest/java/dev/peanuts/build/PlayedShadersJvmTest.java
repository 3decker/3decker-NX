package dev.peanuts.build;

import java.io.File;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.List;

/** PlayedShaders on the JVM (peanuts/tests/test_played_shaders_java.py): a start's lines, the limit in all, and what is offered and when. Prints "ok" */
public final class PlayedShadersJvmTest {
    static final String G = "0100F00DF00D0001", V = "cbe3ef255d8a";
    static void check(boolean ok, String what) { if (!ok) throw new AssertionError(what); }
    static void put(File f, long n) throws IOException { f.getParentFile().mkdirs(); try (RandomAccessFile r = new RandomAccessFile(f, "rw")) { r.setLength(n); } }
    static void save(File saved, String key) throws IOException { put(new File(saved, key + ".ctl"), 3); put(new File(saved, key + ".code"), 5); }

    public static void main(String[] a) throws IOException {
        File root = Files.createTempDirectory("played_jvm").toFile(), nb = new File(root, "no_backup"), ext = new File(root, "ext");
        check(PlayedShaders.env(nb, ext, G, V, false).isEmpty() && !nb.exists(), "off: no line and no folder");
        check(PlayedShaders.env(nb, ext, "0400F00DF00D0001", V, true).isEmpty(), "Switch 2 has its own way");
        File saved = PlayedShaders.saved(nb, ext, G), lib = PlayedShaders.lib(nb, G);
        check(PlayedShaders.env(nb, ext, G, V, true).equals(List.of("DM_NVN_SHDUMP=" + saved, "DM_NVN_SHDUMP_MAX=512")) && saved.isDirectory() && saved.getPath().startsWith(nb.getPath()), "on: into no_backup, limited");
        String mua = "010060700AC50000";
        check(PlayedShaders.env(nb, ext, mua, V, false).equals(List.of("DM_NVN_SHDUMP=" + RuntimeShaderMap.playDir(ext, mua))), "a game whose map has such shaders: as before");

        for (int n : new int[] {10, 2}) put(new File(lib, n + "/v-" + V + "/dmsh_vk.lib"), 1);
        put(new File(lib, "3/v-000000000000/dmsh_vk.lib"), 1);
        String want = PlayedShaders.ENV + "=" + new File(lib, "10/v-" + V + "/dmsh_vk.lib") + ":" + new File(lib, "2/v-" + V + "/dmsh_vk.lib");
        check(PlayedShaders.env(nb, ext, G, V, false).equals(List.of(want)), "what was added stays used when saving is off, newest first, this version's only: " + PlayedShaders.env(nb, ext, G, V, false));

        check(PlayedShaders.offer(saved, lib, V) == 0, "nothing saved");
        save(saved, "00000000000000aa"); save(saved, "00000000000000bb"); put(new File(saved, "00000000000000cc.ctl"), 3); put(new File(saved, "x.code"), 3);
        check(PlayedShaders.offer(saved, lib, V) == 2, "whole pairs only");
        PlayedShaders.asked(lib, 2);
        check(PlayedShaders.offer(saved, lib, V) == 0, "not now: not again");
        save(saved, "00000000000000dd");
        check(PlayedShaders.offer(saved, lib, V) == 3, "until there are more");
        Files.write(new File(lib, "seen-" + V + ".tsv").toPath(), "00000000000000aa\tadded\n00000000000000bb\tfailed\n00000000000000dd\tretry\n".getBytes(StandardCharsets.UTF_8));
        PlayedShaders.asked(lib, 0);
        check(PlayedShaders.offer(saved, lib, V) == 1 && PlayedShaders.added(lib, V) == 1, "what the tool saw is not offered again");

        File pack = new File(root, "pack");
        put(new File(pack, "shaders/v-000000000000/dmsh_vk.lib"), 1);
        check(!PlayedShaders.current(pack.getPath(), V) && !PlayedShaders.current(null, V), "an older library that still plays: nothing is offered yet");
        put(new File(pack, "shaders/v-" + V + "/dmsh_vk.lib"), 1);
        check(PlayedShaders.current(pack.getPath(), V), "this version's");

        for (int i = 2; i <= 5; i++) put(new File(nb, "played/0100F00DF00D000" + i + "/saved/x.code"), 32L << 20);
        check(!PlayedShaders.room(new File(nb, "played"), G) && PlayedShaders.env(nb, ext, G, V, true).equals(List.of(want)), "full in all: nothing more is saved, what was added is used");
        System.out.println("ok");
    }
}
