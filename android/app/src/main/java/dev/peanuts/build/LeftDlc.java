package dev.peanuts.build;

import java.io.File;
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;
import java.util.Locale;
import java.util.TreeSet;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * 3DECKER-NX (issue #157): "Prepare without this DLC" on the card of a build that one DLC's file stopped: which DLC it is, and how long it stays out. The ID goes into
 * the choice of the game page (PeanutsPrefs.skipDlc) and the files that gave it then are noted (size and date), so that DLC goes in again by itself once another
 * file of it is there; one the player leaves out on the page has no note and stays out. No file is changed, and nothing of this goes into a report. No Android
 * class: LeftDlcJvmTest drives it.
 */
public final class LeftDlc {
    private LeftDlc() {}

    /** {@link Compressed#dlcId}'s sentence */
    private static final Pattern SAID = Pattern.compile("This DLC's ID is ([0-9A-F]{16})\\.");

    /**
     * The title ID of the DLC whose file stopped this build, null when it was no DLC or it is not sure which. message: the card's (Compressed.failure): it names the
     * DLC, or begins with the name of a file that holds one DLC and neither the game nor its update. dlcs: those found as files of their own; base, update: the
     * files the build took those from. A storage that went away is no fault of the DLC
     */
    public static String which(String code, String message, Collection<Reimport.Part> dlcs, Collection<File> others) {
        if (!BuildListener.FILE_DAMAGED.equals(code) || message == null || message.contains(" could not be read to its end")) return null;
        Matcher m = SAID.matcher(message);
        if (m.find()) return m.group(1);
        TreeSet<String> ids = new TreeSet<>();
        for (Reimport.Part p : dlcs) {
            if (p.file == null || p.titleId.isEmpty() || !message.startsWith(p.file.getName() + " ")) continue;
            for (File o : others) if (o != null && o.getName().equals(p.file.getName())) return null;
            ids.add(p.titleId);
        }
        return ids.size() == 1 ? ids.first() : null;
    }

    private static String note(String id, File f) { return id.toUpperCase(Locale.ROOT) + "|" + f.length() + "|" + f.lastModified(); }

    /** notes with the files that give this DLC now */
    public static List<String> noted(List<String> notes, String id, Collection<Reimport.Part> dlcs) {
        TreeSet<String> out = new TreeSet<>(notes);
        for (Reimport.Part p : dlcs) if (p.file != null && p.file.isFile() && p.titleId.equalsIgnoreCase(id)) out.add(note(id, p.file));
        return new ArrayList<>(out);
    }

    /** notes without this DLC's: the player decided on the game page */
    public static List<String> forgotten(List<String> notes, String id) {
        List<String> out = new ArrayList<>();
        for (String n : notes) if (!n.startsWith(id.toUpperCase(Locale.ROOT) + "|")) out.add(n);
        return out;
    }

    /** The DLC left out (skip) without those the card left out and another file gives now; the same list when none comes back */
    public static List<String> still(List<String> skip, List<String> notes, Collection<Reimport.Part> dlcs) {
        if (skip.isEmpty() || notes.isEmpty()) return skip;
        List<String> out = new ArrayList<>(skip);
        for (Reimport.Part p : dlcs) {
            if (p.file == null || p.titleId.isEmpty() || !out.contains(p.titleId) || forgotten(notes, p.titleId).size() == notes.size()) continue;
            if (p.file.isFile() && !notes.contains(note(p.titleId, p.file))) out.remove(p.titleId);
        }
        return out.size() == skip.size() ? skip : out;
    }

    /** Whether this file stopped a build for this DLC: such a file goes last, as the importer takes a DLC from the first file that has it */
    public static boolean noted(List<String> notes, Reimport.Part p) { return !notes.isEmpty() && p.file != null && notes.contains(note(p.titleId, p.file)); }
}
