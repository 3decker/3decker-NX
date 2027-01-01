// 3DECKER-NX: a game can have two companions by different authors (Tears of the Kingdom: its companion and the Purah Pad). Each is a line of its own
package dev.peanuts;

import java.util.ArrayList;
import java.util.Collection;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

/**
 * A game's companions, one line per package name ("&lt;title ID&gt;-&lt;Name&gt;-&lt;version&gt;.dsmod.zip"): a companion is only ever compared with its own line, so
 * one never counts as the other's update. The line that was published first comes first. The rule is Eden Duo's (e20bd2574b, DualScreenModStatus.kt,
 * GPL-3.0-or-later). No Android class: CompanionLinesJvmTest runs it.
 */
public final class CompanionLines {
    private CompanionLines() {}

    /** What a line needs of a catalog entry (Catalog.Item, ui.CompanionPort.Item, build.Companions.Item) */
    public interface Release {
        String title();
        String line();
        String number();
        String day();   // when it was published ("2026-10-29T05:11:33Z"), "" when not known
    }

    /** The package name of the catalog's older files, which have none (Catalog: `&lt;TITLEID&gt;.dsmod.zip`) */
    public static String unnamed(String titleId) { return "DualScreen-" + titleId.toUpperCase(Locale.ROOT); }

    /**
     * One game's releases as its lines, the first published line first, each newest version first. A file without a name belongs to the first named line: it is
     * left out once there is one, as another folder of the same companion would load by chance
     */
    public static <R extends Release> List<List<R>> of(Collection<R> releases) {
        Map<String, List<R>> by = new LinkedHashMap<>();
        for (R r : releases) by.computeIfAbsent(r.line(), k -> new ArrayList<>()).add(r);
        if (by.size() > 1) by.entrySet().removeIf(e -> e.getKey().equals(unnamed(e.getValue().get(0).title())));
        List<List<R>> out = new ArrayList<>(by.values());
        for (List<R> l : out) l.sort((a, b) -> CompanionFile.compareVersions(b.number(), a.number()));
        out.sort((a, b) -> { int c = first(a).compareTo(first(b)); return c != 0 ? c : a.get(0).line().compareTo(b.get(0).line()); });
        return out;
    }

    private static <R extends Release> String first(List<R> line) {
        String d = "9";
        for (R r : line) if (!r.day().isEmpty() && r.day().compareTo(d) < 0) d = r.day();
        return d;
    }

    /** The entries of one title, in the list's order */
    public static <R extends Release> List<R> ofTitle(Collection<R> items, String titleId) {
        List<R> out = new ArrayList<>();
        for (R r : items) if (r.title().equalsIgnoreCase(titleId)) out.add(r);
        return out;
    }

    /** Of one title's entries (one per line): the line in use, else the wanted one, else the first; null without any */
    public static <R extends Release> R pick(List<R> lines, String inUse, String wanted) {
        for (String name : new String[] {inUse, wanted}) if (name != null) for (R r : lines) if (r.line().equals(name)) return r;
        return lines.isEmpty() ? null : lines.get(0);
    }

    /**
     * The line an installed package belongs to: its own name's (package.json "name", letters and digits: "Tears of the Kingdom Purah Pad" is the line
     * TearsOfTheKingdomPurahPad), which also finds one that an earlier version of the app put into the other line's folder; else its folder's; null when neither
     * is a line of the game
     */
    public static String lineOf(String folder, String name, Collection<String> lines) {
        String n = letters(name);
        if (!n.isEmpty()) for (String l : lines) if (letters(l).equals(n)) return l;
        return folder != null && lines.contains(folder) ? folder : null;
    }

    /** The folder a picked file goes into: the line its file name says, the line its own name says, else the folder in use, else a name made for it */
    public static String folderFor(CompanionFile.Info info, String inUse, Collection<String> lines) {
        if (info.filePackage != null && (lines.isEmpty() || lines.contains(info.filePackage))) return info.filePackage;
        String l = lineOf(null, info.name, lines);
        return l != null ? l : CompanionFile.packageName(info, inUse);
    }

    /** The line's name in words: "Tears Of The Kingdom", and for a second line with the same start only what is its own ("Purah Pad") */
    public static String label(String line, String firstLine) {
        String s = line;
        if (firstLine != null && !line.equals(firstLine) && line.length() > firstLine.length() && line.startsWith(firstLine)) s = line.substring(firstLine.length());
        return s.replaceAll("(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", " ").trim();
    }

    public static List<String> names(Collection<? extends Release> items) {
        List<String> out = new ArrayList<>();
        for (Release r : items) if (!out.contains(r.line())) out.add(r.line());
        return Collections.unmodifiableList(out);
    }

    /** A newer version of its own line than the installed one. Another version that is not newer (a test version from a file) is no update */
    public static boolean update(Release item, String installed) {
        return installed != null && !installed.equals(item.number()) && (installed.equals("?") || CompanionFile.compareVersions(item.number(), installed) > 0);
    }

    private static String letters(String s) { return s == null ? "" : s.replaceAll("[^A-Za-z0-9]", "").toLowerCase(Locale.ROOT); }
}
