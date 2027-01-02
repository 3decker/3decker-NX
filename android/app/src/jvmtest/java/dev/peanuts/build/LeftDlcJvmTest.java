package dev.peanuts.build;

import java.io.File;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

/** 3DECKER-NX: "Prepare without this DLC" (LeftDlc, issue #157), on the JVM: peanuts/tests/test_left_dlc.py runs it */
public final class LeftDlcJvmTest {
    private static final String A = "010078D000F8900A", B = "010078D000F89017", DMG = BuildListener.FILE_DAMAGED;
    private static File dir;

    private static void check(boolean ok, String what) { if (!ok) throw new AssertionError(what); }
    private static File file(String name, int size, long time) throws Exception {
        File f = new File(dir, name);
        f.getParentFile().mkdirs();
        Files.write(f.toPath(), new byte[size]);
        check(f.setLastModified(time), name);
        return f;
    }
    private static Reimport.Part dlc(String id, File f) { return new Reimport.Part(Reimport.DLC, id, 0, f); }
    private static String card(String importer, int whole) { return Compressed.failure(importer, "Kart", true, whole); }

    public static void main(String[] args) throws Exception {
        dir = new File(args[0]);
        File base = file("Kart.nsp", 9, 1000000), upd = file("Kart v2.nsp", 8, 1000000), bad = file("a/Pack A.nsp", 7, 1000000), b = file("a/Pack B.nsz", 6, 1000000);
        List<File> others = Arrays.asList(base, upd, null);
        List<Reimport.Part> found = Arrays.asList(dlc(A, bad), dlc(B, b));
        String why = "hash level 1 of its RomFS does not match its checksum", stop = "Pack A.nsp: the DLC 010078d000f8900a is damaged: " + why;

        // which DLC stopped it: the importer's ID, in each of the card's three wordings, and never in the log's
        for (int whole = 0; whole < 3; whole++) check(A.equals(LeftDlc.which(DMG, card(stop, whole), Collections.emptyList(), others)), "the ID said, " + whole);
        check(!Compressed.failure(stop, "Kart", true).contains(A) && !Compressed.failure(stop, "Kart", true).contains("This DLC's ID"), "the log's words stay as they were");
        // a DLC with a kind of encryption the app does not read: it can stay out too, and is not called damaged
        String kind = "Pack A.nsp: the DLC 010078d000f8900a: its RomFS uses encryption type 5 (not supported)";
        check(A.equals(LeftDlc.which(DMG, card(kind, 0), Collections.emptyList(), others)) && !card(kind, 0).contains("is damaged, so Kart"), card(kind, 0));
        check(!Compressed.failure(kind, "Kart", true).contains(A), "nor its ID in the log");
        // the game or its update: none, whatever DLC there is
        for (String s : new String[] {"Kart.nsp: the base game is damaged: " + why, "Kart v2.nsp: the update v131072 is damaged: " + why})
            for (int whole = 0; whole < 3; whole++) check(LeftDlc.which(DMG, card(s, whole), found, others) == null, s);
        // a stop that names only the file: the DLC in it, when it is the only one and the game is not in it
        String nsz = card("Pack B.nsz: 0011.ncz does not match its checksum: the file is damaged or incomplete.", 0), tik = card("Pack A.nsp: 0011.nca: no ticket for its rights id (not in the file)", 0);
        check(B.equals(LeftDlc.which(DMG, nsz, found, others)), "a compressed DLC: " + nsz);
        check(A.equals(LeftDlc.which(DMG, tik, found, others)), "a DLC with no ticket: " + tik);
        check(LeftDlc.which(DMG, tik, Arrays.asList(dlc(A, bad), dlc(B, bad)), others) == null, "two DLC in the file: not sure");
        check(LeftDlc.which(DMG, tik, found, Arrays.asList(base, bad)) == null, "the game is in that file too");
        check(LeftDlc.which(DMG, card("Kart.nsp: 0011.nca: no ticket for its rights id (x)", 0), found, others) == null, "the base's file");
        check(LeftDlc.which(DMG, card("Pack A.nsp: read failed at 12", 0), found, others) == null, "a card taken out is not the DLC's fault");
        check(LeftDlc.which(BuildListener.OTHER, card(stop, 1), found, others) == null && LeftDlc.which(DMG, null, found, others) == null, "another stop");

        // it stays out with the file that stopped it, also after a second one is left out, and comes back with another file
        List<String> none = Collections.emptyList(), notes = LeftDlc.noted(none, A, found), skip = Collections.singletonList(A);
        check(notes.size() == 1 && LeftDlc.noted(notes, found.get(0)) && !LeftDlc.noted(notes, found.get(1)), "the file is noted");
        check(LeftDlc.still(skip, notes, found) == skip, "the same file: still out");
        List<String> both = LeftDlc.noted(notes, B, found), two = Arrays.asList(A, B);
        check(both.size() == 2 && LeftDlc.still(two, both, found) == two, "a second DLC: both out");
        File good = file("b/Pack A.nsp", 7, 2000000);
        List<Reimport.Part> more = new ArrayList<>(found);
        more.add(dlc(A, good));
        check(LeftDlc.still(two, both, more).equals(Collections.singletonList(B)), "a good copy beside it: A goes in again, B does not");
        more.sort(java.util.Comparator.comparing(p -> LeftDlc.noted(both, p)));
        check(more.get(0).file.equals(good), "the good file before the noted ones");
        check(LeftDlc.still(skip, LeftDlc.noted(notes, A, more), more) == skip, "that one stopped too: out again");
        file("a/Pack A.nsp", 7, 3000000);
        check(LeftDlc.still(skip, notes, found).isEmpty(), "the file copied again over it: in");
        check(LeftDlc.still(skip, notes, Collections.emptyList()) == skip, "no file here now: nothing changes");
        // left out on the game page: no note, and no file brings it back
        check(LeftDlc.still(skip, none, more) == skip && LeftDlc.still(two, LeftDlc.forgotten(both, A), more) == two, "the player's own choice stays");
        System.out.println("ok");
    }
}
