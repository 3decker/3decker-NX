package dev.nxnative.android;

import java.io.File;
import java.io.IOException;
import java.util.Collections;
import java.util.HashSet;
import java.util.Set;

/**
 * 3DECKER-NX: the save before a version of the game that its profile does not list plays for the first time (Profile.accept). Every version of a game plays the one save of
 * its title, and one a newer version wrote may not open in an older one, so a save that is there is copied first, by Back up saves' own copy (SaveStore.backup) and to its
 * place (SaveUi.target): Restore saves lists it. Once per build and save folder. The screens are SaveUi.copyFirst's
 */
final class VersionSave {
    private VersionSave() {}

    /** The build of a pack made without its title's profile (Pack.host); null for every other pack, whose save is never asked about */
    static String build(File packDir, String titleId) {
        if (!Profile.hasUnlisted(titleId)) return null;   // no pack read for a game without one
        try {
            Pack p = Pack.read(packDir);
            return p.host() != null && p.host().generated ? p.generatedKey() : null;
        } catch (IOException e) { return null; }
    }

    private static String mark(String build, File save) { return build + "|" + save.getPath(); }

    /** Whether this build's Play must copy the save first. done: the marks kept so far (with) */
    static boolean due(Set<String> done, String build, File save) {
        return build != null && save != null && hasSave(save) && !done.contains(mark(build, save));
    }

    /** The marks with this build and save: it was copied, or the player chose to play without a copy */
    static Set<String> with(Set<String> done, String build, File save) {
        Set<String> s = new HashSet<>(done == null ? Collections.emptySet() : done);
        s.add(mark(build, save));
        return s;
    }

    /** Whether the save folder, or the device save beside it, has a file: empty folders are no save */
    static boolean hasSave(File save) {
        try {
            for (File p : SaveStore.parts(save).values()) if (SaveStore.holdsFiles(p)) return true;
            return false;
        } catch (IOException e) { return true; }   // cannot be read: not "no save"; what is done with it says so
    }
}
