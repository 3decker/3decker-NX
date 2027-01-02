package dev.nxnative.android;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;
import java.util.zip.ZipOutputStream;

/**
 * UpdateRestore on the JVM (dm/tools/tests/test_android_update_restore.py): what a copy holds, a restore of everything and of one game, what it refuses, and a stop at every
 * change on the storage: this class as a process of its own that ends there, as when Android or the battery ends the app. Prints "ok" or throws
 */
public final class UpdateRestoreJvmTest {
    private static final String A = "0100000000010000", B = "0100000000020000", P = "0100000000030000", U = "_user_0123456789abcdef0123456789abcdef";

    private static void check(boolean c, String what) { if (!c) throw new AssertionError(what); }

    private static void write(File f, String s) throws IOException {
        if (!f.getParentFile().isDirectory() && !f.getParentFile().mkdirs()) throw new IOException("mkdirs " + f);
        Files.write(f.toPath(), s.getBytes(StandardCharsets.UTF_8));
    }

    /** Every file, its content; not the locks */
    private static Map<String, String> look(File d) throws IOException { Map<String, String> m = new TreeMap<>(); look(d, "", m); return m; }
    private static void look(File d, String at, Map<String, String> m) throws IOException {
        File[] l = d.listFiles();
        if (l != null) for (File f : l) {
            if (f.isDirectory()) look(f, at + f.getName() + "/", m);
            else if (!f.getName().endsWith(".lock")) m.put(at + f.getName(), new String(Files.readAllBytes(f.toPath()), StandardCharsets.ISO_8859_1));
        }
    }

    private static File app(File t) { return new File(t, "phone/app"); }
    private static File card(File t) { return new File(t, "phone/card/My saves"); }
    private static File state(File t) { return new File(t, "state"); }
    private static File copies(File t) { return new File(t, "copies"); }

    private static List<UpdateSaves.Source> sources(File t) {
        List<UpdateSaves.Source> l = new ArrayList<>();
        l.add(new UpdateSaves.Source("switch/saves/", new File(app(t), "saves")));
        UpdateSaves.add(l, "switch/folders/" + P + "/", card(t));
        for (String p : new String[] {"gba/saves/", "gba/states/", "gba/resume/", "cemu/mlc01/usr/save/", "dolphin/GC/", "dolphin/Wii/title/", "psp/saves/PSP/SAVEDATA/"}) l.add(new UpdateSaves.Source(p, new File(app(t), p)));
        return l;
    }

    private static UpdateRestore.Places places(File t) {
        return new UpdateRestore.Places() {
            @Override public File folder(String p) { return new File(app(t), p); }
            @Override public File save(boolean two, String id) { return id.equals(P) ? card(t) : new File(app(t), "saves/" + id); }
        };
    }

    private static UpdateRestore.Env env(File t, String stamp) { return new UpdateRestore.Env(app(t), state(t), new File(copies(t), "before-restore"), "2.1.9", stamp); }

    /** The phone as it was when the copy was made, the copy, and the phone as it is now */
    private static File make(File t) throws IOException {
        File s = new File(app(t), "saves");
        write(new File(s, A + "/slot/a.bin"), "A old"); write(new File(s, A + "/only-then"), "then"); write(new File(s, A + "_device/d"), "A device old"); write(new File(s, A + U + "/u"), "A user old");
        write(new File(s, A + ".lock"), ""); write(new File(s, "0100000000040000.lock"), "");
        write(new File(card(t), "p.bin"), "P old");
        write(new File(app(t), "gba/saves/Dr. Hero (USA).srm"), "gba old"); write(new File(app(t), "gba/states/Dr. Hero (USA).state2"), "state old");
        write(new File(app(t), "gba/saves/backup/Dr. Hero (USA)-20260101-101010.srm"), "older"); write(new File(app(t), "gba/resume/Dr. Hero (USA).123abc.state"), "auto old");
        write(new File(app(t), "cemu/mlc01/usr/save/00050000/101c9500/user/80000001/a.dat"), "wiiu old");
        write(new File(app(t), "dolphin/GC/USA/Card A/01-GAME-x.gci"), "gc old");
        write(new File(app(t), "dolphin/Wii/title/00010000/52534245/data/s.bin"), "wii old"); write(new File(app(t), "dolphin/Wii/title/00010000/52534245/content/0.app"), "program");
        write(new File(app(t), "psp/saves/PSP/SAVEDATA/ULUS10000S0/DATA.BIN"), "psp old");
        UpdateSaves.Result r = UpdateSaves.run(sources(t), copies(t), "2.1.7", "20270101-101500", UpdateSaves.CAP, null);
        check(r.outcome == UpdateSaves.Outcome.DONE, "copied: " + r.detail);
        write(new File(s, A + "/slot/a.bin"), "A NEW"); Files.delete(new File(s, A + "/only-then").toPath()); write(new File(s, A + "/only-now"), "now"); write(new File(s, A + "_device/d"), "A device NEW");
        write(new File(s, B + "/b"), "B only now");
        write(new File(card(t), "p.bin"), "P NEW"); write(new File(card(t), ".stfolder/x"), "sync");
        write(new File(app(t), "gba/saves/Dr. Hero (USA).srm"), "gba NEW"); write(new File(app(t), "gba/saves/Other.srm"), "other now");
        write(new File(app(t), "cemu/mlc01/usr/save/00050000/101c9500/user/80000001/a.dat"), "wiiu NEW"); write(new File(app(t), "cemu/mlc01/usr/save/00050000/101c9500/user/80000001/b.dat"), "wiiu b NEW");
        write(new File(app(t), "dolphin/GC/USA/Card A/01-GAME-x.gci"), "gc NEW"); write(new File(app(t), "dolphin/GC/USA/Card A/01-LATE-x.gci"), "gc late");
        write(new File(app(t), "dolphin/Wii/title/00010000/52534245/data/s.bin"), "wii NEW"); write(new File(app(t), "dolphin/Wii/title/00010000/52534245/content/0.app"), "program NEW");
        return r.zip;
    }

    private static List<UpdateRestore.Saves> pick(List<UpdateRestore.Saves> l, String console, String game) {
        List<UpdateRestore.Saves> out = new ArrayList<>();
        for (UpdateRestore.Saves s : l) if (s.console.equals(console) && s.game.equals(game)) out.add(s);
        return out;
    }

    private static File temp(String n) throws IOException { return Files.createTempDirectory(n).toFile(); }

    private static void gone(File t) throws IOException {
        for (String k : look(t).keySet()) check(!k.contains(UpdateRestore.WORK) && !k.startsWith("state/journal") && !k.startsWith("state/moved") && !k.startsWith("state/works") && !k.endsWith(".part"), "left behind: " + k);
    }

    private static UpdateRestore.Refused.Why refused(File t, File zip, List<UpdateRestore.Saves> games, UpdateRestore.Env e) throws IOException {
        Map<String, String> before = look(new File(t, "phone"));
        try { UpdateRestore.restore(zip, games == null ? UpdateRestore.read(zip) : games, places(t), e); throw new AssertionError("not refused"); }
        catch (UpdateRestore.Refused r) { check(look(new File(t, "phone")).equals(before), "refused and changed: " + r); gone(t); return r.why; }
    }

    public static void main(String[] args) throws Exception {
        if (args.length == 3) { child(new File(args[0]), args[1], Integer.parseInt(args[2])); return; }
        // what a copy holds
        File t = temp("restore");
        File zip = make(t);
        List<UpdateRestore.Saves> all = UpdateRestore.read(zip);
        StringBuilder names = new StringBuilder();
        for (UpdateRestore.Saves s : all) names.append(s.console).append(':').append(s.game).append(' ').append(s.files).append("; ");
        check(names.toString().equals("cemu:00050000/101c9500 1; dolphin: 1; dolphin:00010000/52534245 1; gba:Dr. Hero (USA) 4; psp:ULUS10000S0 1; switch:" + A + " 4; switch:" + P + " 1; "), "holds " + names);

        // everything
        Map<String, String> was = look(new File(t, "phone"));
        byte[] copy = Files.readAllBytes(zip.toPath());
        UpdateRestore.Result r = UpdateRestore.restore(zip, all, places(t), env(t, "20270102-090000"));
        Map<String, String> now = look(new File(t, "phone"));
        check(r.kept.isEmpty() && r.games == 7, "kept " + r.kept);
        check("A old".equals(now.get("app/saves/" + A + "/slot/a.bin")) && now.containsKey("app/saves/" + A + "/only-then") && !now.containsKey("app/saves/" + A + "/only-now"), "a save is replaced whole");
        check("A device old".equals(now.get("app/saves/" + A + "_device/d")) && "A user old".equals(now.get("app/saves/" + A + U + "/u")), "its parts");
        check("P old".equals(now.get("card/My saves/p.bin")), "a picked folder");
        check("B only now".equals(now.get("app/saves/" + B + "/b")) && "other now".equals(now.get("app/gba/saves/Other.srm")) && "gc late".equals(now.get("app/dolphin/GC/USA/Card A/01-LATE-x.gci")), "what the copy has not stays");
        check("gba old".equals(now.get("app/gba/saves/Dr. Hero (USA).srm")) && "wiiu old".equals(now.get("app/cemu/mlc01/usr/save/00050000/101c9500/user/80000001/a.dat"))
                && !now.containsKey("app/cemu/mlc01/usr/save/00050000/101c9500/user/80000001/b.dat") && "wii old".equals(now.get("app/dolphin/Wii/title/00010000/52534245/data/s.bin")), "the other consoles");
        check("program NEW".equals(now.get("app/dolphin/Wii/title/00010000/52534245/content/0.app")), "a program is no save");
        check(Arrays.equals(copy, Files.readAllBytes(zip.toPath())), "the copy is only read");
        check(r.aside.getName().equals("saves-2.1.9-20270102-090000.zip") && UpdateSaves.list(r.aside.getParentFile()).size() == 1, "aside");
        gone(t);
        // and back, from the copy made aside
        UpdateRestore.Result back = UpdateRestore.restore(r.aside, UpdateRestore.read(r.aside), places(t), env(t, "20270102-090100"));
        check(look(new File(t, "phone")).equals(was) && back.aside.isFile() && r.aside.isFile(), "undone: " + look(new File(t, "phone")));
        gone(t);
        // one game
        UpdateRestore.restore(zip, pick(all, "gba", "Dr. Hero (USA)"), places(t), env(t, "20270102-090200"));
        Map<String, String> one = look(new File(t, "phone"));
        was.put("app/gba/saves/Dr. Hero (USA).srm", "gba old");
        check(one.equals(was), "only that game");

        refusals();
        journals();
        card();
        unread();
        blocked();
        titles();
        stops();
        System.out.println("ok");
    }

    /** The files the copy's list gives, by name */
    private static Map<String, String> content(byte[] zip) throws IOException {
        File f = File.createTempFile("copy", ".zip");
        Files.write(f.toPath(), zip);
        Map<String, String> m = new TreeMap<>();
        try (java.util.zip.ZipFile z = new java.util.zip.ZipFile(f)) {
            for (ZipEntry e : java.util.Collections.list(z.entries())) if (!e.isDirectory()) m.put(e.getName(), new String(z.getInputStream(e).readAllBytes(), StandardCharsets.ISO_8859_1));
        }
        Files.delete(f.toPath());
        return m;
    }

    private static void refusals() throws Exception {
        File t = temp("refuse");
        File zip = make(t);
        List<UpdateRestore.Saves> all = UpdateRestore.read(zip);
        // damaged: a byte of a file's data, also of a game that was not chosen; cut short; a name that leads out
        byte[] good = Files.readAllBytes(zip.toPath());
        File bad = new File(t, "bad.zip");
        int refused = 0;
        for (int at = 60; at < good.length; at += 61) {
            byte[] b = good.clone();
            b[at] ^= 0x55;
            Files.write(bad.toPath(), b);
            Map<String, String> before = look(new File(t, "phone"));
            try { UpdateRestore.verify(bad, (d, n) -> {}); } catch (UpdateRestore.Refused e) { check(e.why == UpdateRestore.Refused.Why.DAMAGED, "why"); refused++; }
            check(look(new File(t, "phone")).equals(before), "only read");
        }
        check(refused > 10, "damage is seen: " + refused);
        // one bit anywhere, its list and its names too: refused, or the very same files
        Map<String, String> files = content(good);
        int same = 0, list = new String(good, StandardCharsets.ISO_8859_1).indexOf("PK\001\002");   // every byte of the list, some of the files
        for (int i = 0; i < good.length; i += i < list ? 7 : 1) {
            byte[] x = good.clone();
            x[i] ^= 1 << i % 8;
            Files.write(bad.toPath(), x);
            try { UpdateRestore.verify(bad, (d, n) -> {}); UpdateRestore.read(bad); } catch (UpdateRestore.Refused e) { continue; }
            same++;
            check(content(x).equals(files), "a damaged copy is taken, byte " + i);
        }
        check(same < (good.length - list) * 2 / 3, "most damage is refused: " + same + " of " + good.length + " taken");
        int data = new String(good, StandardCharsets.ISO_8859_1).indexOf("psp/saves/PSP/SAVEDATA/ULUS10000S0/DATA.BIN") + "psp/saves/PSP/SAVEDATA/ULUS10000S0/DATA.BIN".length() + 2;
        byte[] b = good.clone();
        b[data] ^= 0x55;
        Files.write(bad.toPath(), b);
        check(refused(t, bad, pick(all, "switch", A), env(t, "1")) == UpdateRestore.Refused.Why.DAMAGED, "another game's file is damaged");
        Files.write(bad.toPath(), Arrays.copyOf(good, good.length / 2));
        check(refused(t, bad, all, env(t, "1")) == UpdateRestore.Refused.Why.DAMAGED, "cut short");
        for (String n : new String[] {"gba/saves/../../x", "/gba/saves/x", "gba/saves\\x", "gba//saves/x"}) {
            try (ZipOutputStream z = new ZipOutputStream(Files.newOutputStream(bad.toPath()))) { z.putNextEntry(new ZipEntry(n)); z.write(1); z.closeEntry(); }
            check(refused(t, bad, null, env(t, "1")) == UpdateRestore.Refused.Why.DAMAGED, n);
        }
        // a game open, before or meanwhile, also right after the journal
        for (int k = 1; k <= 3; k++) {
            int[] n = {k};
            UpdateRestore.Env e = env(t, "20270103-00000" + k);
            e.free = () -> { if (--n[0] == 0) throw new UpdateRestore.Refused(UpdateRestore.Refused.Why.IN_USE, "open"); };
            check(refused(t, zip, all, e) == UpdateRestore.Refused.Why.IN_USE, "open at " + k);

        }
        // a save that changed after it was copied aside
        UpdateRestore.Env e = env(t, "3");
        int[] n = {0};
        e.free = () -> { if (++n[0] == 1) return; };
        e.progress = (d, total) -> { if (d == total) try { write(new File(app(t), "gba/saves/Dr. Hero (USA).srm"), "played just now"); } catch (IOException x) { throw new AssertionError(x); } };
        try { UpdateRestore.restore(zip, all, places(t), e); throw new AssertionError("not refused"); } catch (UpdateRestore.Refused x) { check(x.why == UpdateRestore.Refused.Why.CHANGED, "changed: " + x); }
        check("played just now".equals(look(app(t)).get("gba/saves/Dr. Hero (USA).srm")) && "A NEW".equals(look(app(t)).get("saves/" + A + "/slot/a.bin")), "nothing changed");
        gone(t);
        // a save in use; a place out of reach
        try (SaveStore.Lock l = SaveStore.lock(new File(app(t), "saves/" + A))) { check(l != null && refused(t, zip, all, env(t, "4")) == UpdateRestore.Refused.Why.IN_USE, "locked"); }
        UpdateRestore.Places none = new UpdateRestore.Places() {
            @Override public File folder(String p) { return places(t).folder(p); }
            @Override public File save(boolean two, String id) { return id.equals(P) ? null : places(t).save(two, id); }
        };
        Map<String, String> before = look(new File(t, "phone"));
        try { UpdateRestore.restore(zip, all, none, env(t, "5")); throw new AssertionError("not refused"); } catch (UpdateRestore.Refused x) { check(x.why == UpdateRestore.Refused.Why.OUT_OF_REACH, "reach"); }
        check(look(new File(t, "phone")).equals(before), "nothing changed");
        // a journal's leftover that is no journal
        write(new File(state(t), "moved"), "");
        UpdateRestore.restore(zip, all, places(t), env(t, "6"));
        check("A old".equals(look(app(t)).get("saves/" + A + "/slot/a.bin")), "an old mark does not count");
        gone(t);
    }

    /** A copy made while a save's commit was half way; and a save of now left so */
    private static void journals() throws Exception {
        File t = temp("journal"), s = new File(app(t), "saves");
        write(new File(s, A + "/x"), "half"); write(new File(s, A + ".new/x"), "whole"); write(new File(s, A + ".new/y"), "whole y");
        write(new File(s, A + ".pend1"), new File("/somewhere/else/saves/" + A + ".new").getPath());
        List<UpdateSaves.Source> l = new ArrayList<>();
        l.add(new UpdateSaves.Source("switch/saves/", s));
        File zip = UpdateSaves.run(l, copies(t), "1", "20270101-101500", UpdateSaves.CAP, null).zip;
        SaveStore.deleteTree(new File(s, A)); SaveStore.deleteTree(new File(s, A + ".new")); check(new File(s, A + ".pend1").delete(), "test");
        write(new File(s, A + "/x"), "now"); write(new File(s, A + "_device/d"), "device of now");
        UpdateRestore.Result r = UpdateRestore.restore(zip, UpdateRestore.read(zip), places(t), env(t, "1"));
        Map<String, String> m = look(s);
        check("whole".equals(m.get(A + "/x")) && "whole y".equals(m.get(A + "/y")) && !m.containsKey(A + ".pend1") && !m.containsKey(A + "_device/d"), "the commit is finished first: " + m);
        try (ZipFile z = new ZipFile(r.aside)) { check(z.getEntry("switch/saves/" + A + "_device/d") != null, "the device save went aside"); }
        gone(t);
    }

    /** Stopped after its journal, and the folder it had a picked save ready in is gone with its card: the others go in, that one waits, and can be given up; stopped at each step too */
    private static void card() throws Exception {
        for (int at = 1, stops = 0; ; at++) {
            File t = temp("card"), zip = make(t);
            Map<String, String> was = look(new File(t, "phone"));
            IllegalStateException cut = new IllegalStateException("cut");
            UpdateRestore.step = () -> { if (UpdateRestore.pending(state(t))) throw cut; };
            try { UpdateRestore.restore(zip, UpdateRestore.read(zip), places(t), env(t, "20270105-000000")); throw new AssertionError("not cut"); } catch (IllegalStateException e) { check(e == cut, "cut"); }
            UpdateRestore.step = () -> {};
            check(!(UpdateRestore.stop(state(t)) == UpdateRestore.Stop.GONE) && UpdateRestore.waiting(state(t)).size() > 3, "all wait");
            File work = null;
            for (File f : card(t).getParentFile().listFiles()) if (f.getName().startsWith(UpdateRestore.WORK)) work = f;
            check(work != null, "ready on the card");
            SaveStore.deleteTree(work);
            for (int k = 0; k < 2; k++) try { UpdateRestore.recover(state(t)); throw new AssertionError("no card"); } catch (IOException e) { check(!(e instanceof UpdateRestore.Refused), "out of reach"); }
            check((UpdateRestore.stop(state(t)) == UpdateRestore.Stop.GONE) && UpdateRestore.waiting(state(t)).size() == 1, "one waits: " + UpdateRestore.waiting(state(t)));
            check("A old".equals(look(app(t)).get("saves/" + A + "/slot/a.bin")), "the others are in");
            whole(t, was, at);
            int[] n = {at};
            UpdateRestore.step = () -> { if (--n[0] == 0) throw new IllegalStateException("stop"); };
            boolean whole = false;
            try { UpdateRestore.without(state(t)); UpdateRestore.clean(state(t)); whole = true; } catch (IllegalStateException e) { stops++; } finally { UpdateRestore.step = () -> {}; }
            whole(t, was, at);
            if (!whole) { try { UpdateRestore.recover(state(t)); } catch (IOException e) { check((UpdateRestore.stop(state(t)) == UpdateRestore.Stop.GONE), "only for the card"); } UpdateRestore.without(state(t)); UpdateRestore.clean(state(t)); }
            check(!UpdateRestore.pending(state(t)) && UpdateRestore.waiting(state(t)).isEmpty(), "it ended");
            String p = card(t).getPath().substring(new File(t, "phone").getPath().length() + 1).replace('\\', '/');
            for (Map.Entry<String, String> e : was.entrySet()) if (e.getKey().startsWith(p + "/")) check(e.getValue().equals(look(new File(t, "phone")).get(e.getKey())), "the card's save stays: " + e.getKey());
            UpdateRestore.restore(zip, pick(UpdateRestore.read(zip), "switch", A), places(t), env(t, "20270105-000001"));   // and another restore works
            gone(t);
            SaveStore.deleteTree(t);
            if (whole) { check(stops > 3, "stops: " + stops); return; }
        }
    }

    private static void cut(File t, File zip) throws IOException {
        IllegalStateException cut = new IllegalStateException("cut");
        UpdateRestore.step = () -> { if (UpdateRestore.pending(state(t))) throw cut; };
        try { UpdateRestore.restore(zip, UpdateRestore.read(zip), places(t), env(t, "20270105-000000")); throw new AssertionError("not cut"); } catch (IllegalStateException e) { check(e == cut, "cut"); } finally { UpdateRestore.step = () -> {}; }
    }

    /** How many work folders are on the phone */
    private static int works(File t) { int n = 0; for (File d : new File[] {app(t), card(t).getParentFile()}) for (File f : d.listFiles()) if (f.getName().startsWith(UpdateRestore.WORK)) n++; return n; }

    /** A journal that cannot be read, before or after the moves: no way on by itself, and one the player picks, stopped at each step; the work folders stay, and no later restore clears them */
    private static void unread() throws Exception {
        for (int marked = 0; marked < 2; marked++) for (int at = 1; ; at++) {
            File t = temp("unread"), zip = make(t);
            Map<String, String> was = look(new File(t, "phone"));
            cut(t, zip);
            if (marked == 1) write(new File(state(t), "moved"), "");
            write(new File(state(t), "journal"), "# 3decker-NX restore 1\nbad");
            check(UpdateRestore.stop(state(t)) == UpdateRestore.Stop.UNREAD, "unread");
            int n = works(t);
            check(n == 2, "work folders: " + n);
            int[] k = {at};
            UpdateRestore.step = () -> { if (--k[0] == 0) throw new IllegalStateException("stop"); };
            boolean whole = false;
            try { check(!UpdateRestore.without(state(t)).isEmpty(), "told"); whole = true; } catch (IllegalStateException e) { /* stopped */ } finally { UpdateRestore.step = () -> {}; }
            UpdateRestore.without(state(t));
            check(UpdateRestore.stop(state(t)) == UpdateRestore.Stop.NONE && UpdateRestore.waiting(state(t)).isEmpty(), "ended");
            UpdateRestore.clean(state(t)); UpdateRestore.sweep(state(t), new File(copies(t), "before-restore"));
            whole(t, was, at);
            UpdateRestore.restore(zip, pick(UpdateRestore.read(zip), "switch", A), places(t), env(t, "20270105-000001"));
            check(works(t) == n, "the work folders stay");
            SaveStore.deleteTree(t);
            if (whole) { check(at > 3, "steps: " + at); break; }
        }
    }

    /** One unit that can never be moved (its place became a file): the others go in, it is left out with its files, also stopped at each step */
    private static void blocked() throws Exception {
        for (int at = 1; ; at++) {
            File t = temp("blocked"), zip = make(t), psp = new File(app(t), "psp/saves/PSP/SAVEDATA/ULUS10000S0");
            cut(t, zip);
            SaveStore.deleteTree(psp);
            write(psp, "a file");
            Map<String, String> was = look(new File(t, "phone"));
            try { UpdateRestore.recover(state(t)); throw new AssertionError("moved"); } catch (IOException e) { /* as it must */ }
            check(UpdateRestore.stop(state(t)) == UpdateRestore.Stop.BLOCKED && UpdateRestore.waiting(state(t)).size() == 1, "one is blocked: " + UpdateRestore.waiting(state(t)));
            int[] k = {at};
            UpdateRestore.step = () -> { if (--k[0] == 0) throw new IllegalStateException("stop"); };
            boolean whole = false;
            try { check(UpdateRestore.without(state(t)).size() == 1, "one left out"); UpdateRestore.clean(state(t)); whole = true; } catch (IllegalStateException e) { /* stopped */ } finally { UpdateRestore.step = () -> {}; }
            if (!whole) { UpdateRestore.without(state(t)); UpdateRestore.clean(state(t)); }
            Map<String, String> m = look(new File(t, "phone"));
            check(!UpdateRestore.pending(state(t)) && "a file".equals(m.get("app/psp/saves/PSP/SAVEDATA/ULUS10000S0")) && "A old".equals(m.get("app/saves/" + A + "/slot/a.bin")), "the rest is in: " + m);
            check(works(t) == 1 && m.entrySet().stream().anyMatch(e -> e.getKey().contains(UpdateRestore.WORK) && e.getValue().equals("psp old")), "what was ready stays: " + m);
            for (Map.Entry<String, String> e : was.entrySet()) if (e.getKey().startsWith("app/saves/" + B)) check(e.getValue().equals(m.get(e.getKey())), "another game");
            UpdateRestore.restore(zip, pick(UpdateRestore.read(zip), "switch", A), places(t), env(t, "20270105-000001"));
            SaveStore.deleteTree(t);
            if (whole) { check(at > 3, "steps: " + at); return; }
        }
    }

    private static void titles() {
        check("0100000000010000".equals(UpdateRestore.title("switch/saves/0100000000010000_device")) && "010000000001ABCD".equals(UpdateRestore.title("switch/folders/010000000001abcd/My saves"))
                && "0400000000010000".equals(UpdateRestore.title("switch2/beside/saves/0400000000010000")) && "0100AAAAAAAAA000".equals(UpdateRestore.title("switch/folders/0100AAAAAAAAA000/0100BBBBBBBBB000")) && UpdateRestore.title("gba/saves/0100000000010000.srm") == null, "titles");
    }

    private static void child(File t, String stamp, int at) throws Exception {
        int[] n = {0};
        UpdateRestore.step = () -> { if (++n[0] == at) Runtime.getRuntime().halt(7); };
        File zip = UpdateSaves.list(copies(t)).get(0);
        UpdateRestore.restore(zip, UpdateRestore.read(zip), places(t), env(t, stamp));
    }

    /** What the journal holds back is told by its marks; nothing of the saves of now may be gone before the copy aside is there, nor ever be in neither */
    private static void whole(File t, Map<String, String> was, int at) throws IOException {
        Map<String, String> m = look(new File(t, "phone"));
        List<String> texts = new ArrayList<>(m.values());
        for (File f : UpdateSaves.list(new File(copies(t), "before-restore"))) try (ZipFile z = new ZipFile(f)) {
            for (java.util.Enumeration<? extends ZipEntry> e = z.entries(); e.hasMoreElements(); ) { byte[] b = new byte[100]; int k = z.getInputStream(e.nextElement()).read(b); texts.add(new String(b, 0, Math.max(0, k), StandardCharsets.ISO_8859_1)); }
        }
        for (Map.Entry<String, String> e : was.entrySet()) check(texts.contains(e.getValue()), "lost at stop " + at + ": " + e.getKey());
    }

    private static void stops() throws Exception {
        File ref = temp("ref");
        File zip = make(ref);
        Map<String, String> was = look(new File(ref, "phone"));
        UpdateRestore.restore(zip, UpdateRestore.read(zip), places(ref), env(ref, "20270104-000000"));
        Map<String, String> then = look(new File(ref, "phone"));
        int before = 0, after = 0;
        for (int at = 1; ; at++) {
            File t = temp("stop");
            make(t);
            Process p = new ProcessBuilder(new File(System.getProperty("java.home"), "bin/java").getPath(), "-XX:TieredStopAtLevel=1", "-cp", System.getProperty("java.class.path"), UpdateRestoreJvmTest.class.getName(), t.getPath(), "20270104-000000", String.valueOf(at)).inheritIO().start();
            int end = p.waitFor();
            if (end == 0) { check(look(new File(t, "phone")).equals(then), "finished"); break; }
            check(end == 7, "child at " + at + ": " + end);
            whole(t, was, at);
            boolean journal = UpdateRestore.pending(state(t));
            // the next start: stopped again at each of its own steps, then let through
            for (int j = 1; ; j++) {
                int[] n = {j};
                UpdateRestore.step = () -> { if (--n[0] == 0) throw new IllegalStateException("stop"); };
                try { UpdateRestore.recover(state(t)); UpdateRestore.clean(state(t)); UpdateRestore.sweep(state(t), new File(copies(t), "before-restore")); break; }
                catch (IllegalStateException e) { whole(t, was, at); }
                finally { UpdateRestore.step = () -> {}; }
            }
            Map<String, String> got = look(new File(t, "phone"));
            boolean old = got.equals(was), done = got.equals(then);
            check(journal ? done : old || done, "stop at " + at + (journal ? ", with" : ", without") + " a journal: " + got);
            if (done) after++; else before++;
            gone(t);
            check(UpdateSaves.list(copies(t)).size() == 1, "the copy is there");
            SaveStore.deleteTree(t);
        }
        check(before > 10 && after > 20, before + " stops before, " + after + " after");
        System.err.println(before + " stops before the journal, " + after + " after it");
    }
}
